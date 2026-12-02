"""Dar uma data a um envio que existe no YouTube mas ficou sem agendamento (B03).

Acontece quando um ID perdido é recuperado pela reconciliação sem publishAt: a publicação para e pede conferência.
Depois da aprovação humana da versão, esta ação explícita agenda **o mesmo vídeo** no próximo horário livre do canal
(videos.update só com status; nada é reenviado). Exige: versão atual aprovada e igual à enviada, vídeo do canal
conectado, ainda privado e sem data. Grava localmente só depois da confirmação do YouTube.
"""
from __future__ import annotations

import datetime as dt

from . import intencoes_publicacao as intencoes
from .trava_publicacao import ErroPublicacao, exclusiva_por_canal

CAMPOS_STATUS = ("embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids", "containsSyntheticMedia")


@exclusiva_por_canal
def agendar(projeto, canal, indice: int, youtube=None, agora: dt.datetime | None = None) -> dict:
    from . import versoes_publicacao as versoes
    from .modulos import m6_publicacao as m6
    from .revisao_humana import exigir_conferencias

    indice = int(indice)
    if projeto.canal_id != canal.id:
        raise ErroPublicacao("O projeto não pertence ao canal informado.")
    if projeto.ler("cancelamento.json") or projeto.estado in ("cancelamento_pendente", "publicacao_incerta", "descartado"):
        raise ErroPublicacao("Resolva o cancelamento ou o envio incerto antes de agendar.")
    intencoes.verificar(projeto)
    short = next((s for s in (projeto.status.get("youtube") or {}).get("shorts", [])
                  if int(s.get("indice", 0)) == indice and s.get("id")), None)
    if not short or short.get("restricao") or short.get("publicado_em"):
        raise ErroPublicacao("Este Short não tem um envio disponível para agendar.")
    if m6._parse_data(short.get("publicar_em")):
        raise ErroPublicacao("Este Short já tem data agendada.")
    atuais = versoes.descrever(projeto, canal)
    aprovada = ((projeto.status.get("versoes_shorts") or {}).get(str(indice)) or {}).get("aprovada")
    if not aprovada or aprovada != atuais.get(str(indice)):
        raise ErroPublicacao("Aprove a versão atual deste Short na Revisão antes de agendar o envio.")
    if short.get("versao") != aprovada:
        raise ErroPublicacao("O envio encontrado não corresponde à versão aprovada. Cancele-o antes de enviar outra.")
    from .contas_publicacao import VisaoDestino
    if isinstance(projeto, VisaoDestino):
        from .canal import Canal
        origem = projeto.origem
        exigir_conferencias(origem, versoes.descrever(origem, Canal.carregar(origem.canal_id)))
    else:
        exigir_conferencias(projeto, atuais)

    youtube = youtube or m6.servico(canal)
    canal_id = intencoes.validar_canal(projeto, youtube) or intencoes.canal_remoto(youtube)
    itens = youtube.videos().list(part="snippet,status", id=short["id"]).execute().get("items")
    if not isinstance(itens, list) or len(itens) != 1 or itens[0].get("id") != short["id"]:
        raise ErroPublicacao("Não achei este envio no YouTube. Confira o canal conectado.")
    if (itens[0].get("snippet") or {}).get("channelId") != canal_id:
        raise ErroPublicacao("Este envio pertence a outro canal. Conecte o canal original.")
    status = itens[0].get("status") or {}
    if status.get("uploadStatus") in ("rejected", "failed", "deleted"):
        raise ErroPublicacao("O YouTube recusou este envio; ele não pode ser agendado.")
    if status.get("privacyStatus") != "private" or status.get("publishAt"):
        raise ErroPublicacao("No YouTube este vídeo já está público ou com data. Atualize a agenda antes de mudar.")

    cfg = canal.publicacao
    agora = agora or dt.datetime.now(dt.timezone.utc)
    historico = m6.Historico(canal.caminho_db)
    ocupados = [a["quando"] for a in historico.agendamentos_futuros()]
    try:
        ocupados += m6.agenda_youtube(youtube)
    except Exception:
        pass  # a agenda local continua valendo
    apos = agora + dt.timedelta(hours=float(cfg.get("antecedencia_min_horas", 3)))
    quando = m6.proximos_horarios(cfg["horarios_shorts"], cfg["dias_semana"], cfg["fuso_horario"], ocupados, apos, 1,
                                  int(cfg.get("intervalo_min_minutos", 60)))[0]
    novo = {**{k: v for k, v in status.items() if k in CAMPOS_STATUS}, "privacyStatus": "private",
            "publishAt": m6._iso_utc(quando)}
    resposta = youtube.videos().update(part="status", body={"id": short["id"], "status": novo}).execute()
    if resposta.get("id") != short["id"] or not (resposta.get("status") or {}).get("publishAt"):
        raise ErroPublicacao("O YouTube não confirmou a data. Atualize a agenda e confira o vídeo antes de tentar de novo.")

    status_yt = projeto.status.get("youtube") or {}
    projeto.atualizar_status(youtube={**status_yt, "shorts": [
        {**s, "publicar_em": quando.isoformat()} if s.get("id") == short["id"] else s for s in status_yt.get("shorts", [])]})
    registros = projeto.ler(intencoes.ARQUIVO, {}) or {}
    for registro in registros.values():
        if registro.get("id") == short["id"]:
            registro["publicar_em"] = quando.isoformat()
    if registros:
        projeto.salvar(intencoes.ARQUIVO, registros)
    titulo = next((s.get("titulo", "") for s in (projeto.ler("metadados.json", {}) or {}).get("shorts", [])
                   if int(s["indice"]) == indice), "")
    historico.registrar_agendamento(projeto.id, "short", short["id"], titulo, m6._iso_utc(quando))
    projeto.evento(f"Envio do Short {indice} agendado para {quando.isoformat()} (mesmo vídeo, sem reenvio)")
    from . import vigia

    vigia.ligar_se_preciso(canal)
    return {"ok": True, "publicar_em": quando.isoformat(), "id": short["id"]}
