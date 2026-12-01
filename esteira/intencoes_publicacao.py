"""Registro local de intenção de envio, sem URLs de sessão ou credenciais."""
from __future__ import annotations

from uuid import uuid4

from . import util
from .trava_publicacao import ErroPublicacao

ARQUIVO = "publicacao/intencoes.json"
PENDENTES = ("enviando", "resultado_desconhecido")


class ResultadoIncerto(ErroPublicacao):
    pass


class EnvioRecusado(ErroPublicacao):
    """Resposta remota explícita de recusa, que permite tentar novamente depois."""


def verificar(projeto):
    if any(i.get("estado") in PENDENTES for i in (projeto.ler(ARQUIVO, {}) or {}).values()):
        mensagem = ("Resultado de envio desconhecido. É necessário conferir o YouTube e reconciliar o ID "
                    "antes de enviar novamente ou confirmar o cancelamento.")
        projeto.definir_estado("publicacao_incerta", mensagem)
        raise ResultadoIncerto(mensagem)


def verificar_canal(canal):
    from .projeto import Projeto

    for projeto in projetos_do_canal(canal.id):
        if any(i.get("estado") in PENDENTES for i in (projeto.ler(ARQUIVO, {}) or {}).values()):
            raise ResultadoIncerto(f"O canal tem um envio com resultado desconhecido em {projeto.id}. Resolva essa pendência antes de novos envios.")


def canal_remoto(youtube):
    itens = youtube.channels().list(part="id", mine=True).execute().get("items", [])
    if len(itens) != 1 or not itens[0].get("id"):
        raise ErroPublicacao("Não foi possível confirmar a identidade do canal de publicação conectado.")
    return itens[0]["id"]


def validar_canal(projeto, youtube):
    esperados = {i["canal_remoto_id"] for i in (projeto.ler(ARQUIVO, {}) or {}).values() if i.get("canal_remoto_id")}
    atual = canal_remoto(youtube) if esperados else None
    if esperados and esperados != {atual}:
        raise ErroPublicacao("O canal conectado mudou desde o envio. Reconecte o canal original para reconciliar ou cancelar.")
    return atual


def enviar(projeto, youtube, arquivo, corpo, rotulo, chave, versao, enviar_video):
    from .contas_publicacao import VisaoDestino, validar
    if isinstance(projeto, VisaoDestino):
        from .canal import Canal
        validar(projeto, Canal.carregar(projeto.canal_id))
        if canal_remoto(youtube) != projeto.conta['conta_id']:
            raise ErroPublicacao('O YouTube conectado não corresponde à conta aprovada. Reconecte a conta original.')
    intencoes = projeto.ler(ARQUIVO, {}) or {}
    anterior = intencoes.get(chave, {})
    verificar(projeto)
    if anterior.get("estado") == "concluido":
        if anterior.get("versao") != versao:
            raise ErroPublicacao("Envio anterior de outra versão: cancele o agendamento antes de substituir.")
        return anterior
    if not arquivo.is_file() or arquivo.stat().st_size == 0:
        raise ErroPublicacao(f"O arquivo de {rotulo} está ausente ou vazio.")
    registro = {"tentativa": uuid4().hex, "estado": "enviando", "versao": versao,
                "canal_remoto_id": validar_canal(projeto, youtube) or canal_remoto(youtube),
                "iniciado_em": util.agora_iso(), "publicar_em": corpo["status"].get("publishAt"),
                "tipo": "video" if chave == "video" else "short",
                "indice": int(chave.split("_")[-1]) if chave != "video" else None}
    intencoes[chave] = registro
    projeto.salvar(ARQUIVO, intencoes)
    try:
        video_id = enviar_video(youtube, arquivo, corpo, rotulo)
    except EnvioRecusado:
        registro["estado"] = "recusado"
        projeto.salvar(ARQUIVO, intencoes)
        raise
    except Exception as exc:
        # A falha pode ocorrer depois do aceite. Não persistir mensagem/URL de sessão.
        registro["estado"] = "resultado_desconhecido"
        projeto.salvar(ARQUIVO, intencoes)
        raise ResultadoIncerto("Resultado de envio desconhecido; conferir o YouTube antes de tentar novamente.") from exc
    registro.update(estado="concluido", id=video_id, concluido_em=util.agora_iso())
    projeto.salvar(ARQUIVO, intencoes)
    from . import metricas

    metricas.registrar_arquivo(projeto, arquivo, enviado=True, origem="envio_youtube")
    return registro


def incorporar_ids(projeto, youtube_status):
    """Recupera resultados duráveis mesmo se status.json não recebeu o ID antes da queda."""
    intencoes = projeto.ler(ARQUIVO, {}) or {}
    for i in intencoes.values():
        if i.get("estado") != "concluido" or not i.get("id"):
            continue
        if i.get("tipo") == "video":
            youtube_status.setdefault("video", {"id": i["id"], "publicar_em": i.get("publicar_em")})
        elif not any(s.get("id") == i["id"] for s in youtube_status.get("shorts", [])):
            youtube_status.setdefault("shorts", []).append({
                "indice": i["indice"], "id": i["id"], "versao": i.get("versao"),
                "publicar_em": i.get("publicar_em"), "url": f"https://youtube.com/shorts/{i['id']}"})
    return youtube_status


def projetos_do_canal(canal_id):
    from .contas_publicacao import projetos_do_canal as listar_destinos
    return listar_destinos(canal_id, 'youtube')
