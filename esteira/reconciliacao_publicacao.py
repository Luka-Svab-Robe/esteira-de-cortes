"""Associa um ID encontrado por uma pessoa à tentativa de envio interrompida.

A API confirma canal e situação remota; só a pessoa pode conferir o conteúdo.
Nenhuma operação deste módulo envia, aprova ou altera vídeos no YouTube.
"""
from __future__ import annotations

import copy
import datetime as dt
import hmac
import re
from types import SimpleNamespace

from . import intencoes_publicacao as intencoes, util
from .projeto import Projeto
from .trava_publicacao import ErroPublicacao, exclusiva_por_canal, trava_publicacao
from .versoes_publicacao import versao_previa


def pendencias(projeto):
    campos = ("estado", "tentativa", "tipo", "indice", "versao", "iniciado_em", "publicar_em", "canal_remoto_id")
    return [{"envio": chave, **{c: registro.get(c) for c in campos}}
            for chave, registro in (projeto.ler(intencoes.ARQUIVO, {}) or {}).items()
            if registro.get("estado") in intencoes.PENDENTES]


def _sem_outro_vinculo(projeto, chave, video_id):
    from .contas_publicacao import projetos_do_canal
    for outro in projetos_do_canal():
        registros = outro.ler(intencoes.ARQUIVO, {}) or {}
        if any(r.get("id") == video_id and ((outro.id, getattr(outro, "conta", {}).get("chave")) != (projeto.id, getattr(projeto, "conta", {}).get("chave")) or c != chave)
               for c, r in registros.items()):
            raise ErroPublicacao("Este ID já está associado a outro envio. Confira o vídeo e o projeto.")
        youtube = outro.status.get("youtube") or {}
        for envio, registro in [("video", youtube.get("video") or {}),
                               *[(f"short_{s.get('indice')}", s) for s in youtube.get("shorts", [])]]:
            if (outro.id, getattr(outro, "conta", {}).get("chave")) == (projeto.id, getattr(projeto, "conta", {}).get("chave")) and envio == chave and registro.get("id") and registro["id"] != video_id:
                raise ErroPublicacao("Este envio já tem outro ID associado. Confira o histórico antes de reconciliar.")
            if registro.get("id") == video_id and ((outro.id, getattr(outro, "conta", {}).get("chave")) != (projeto.id, getattr(projeto, "conta", {}).get("chave")) or envio != chave):
                raise ErroPublicacao("Este ID já está associado a outro envio. Confira o vídeo e o projeto.")
        # IDs cancelados não podem voltar como se fossem resultado de uma tentativa nova.
        for cancelado in [outro.status.get("youtube_cancelado") or {},
                          *outro.status.get("youtube_cancelamentos", [])]:
            ids = [(cancelado.get("video") or {}).get("id"),
                   *[s.get("id") for s in cancelado.get("shorts", [])]]
            if video_id in ids:
                raise ErroPublicacao("Este ID já pertence ao histórico de um envio cancelado.")


def _incorporar(projeto):
    youtube = intencoes.incorporar_ids(projeto, copy.deepcopy(projeto.status.get("youtube") or {}))
    projeto.atualizar_status(youtube=youtube)


@exclusiva_por_canal
def conferir(projeto, canal, chave, video_id, *, confirmacao=None):
    from .modulos import m6_publicacao as m6

    if projeto.canal_id != canal.id:
        raise ErroPublicacao("O projeto não pertence ao canal informado.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", video_id or ""):
        raise ErroPublicacao("Informe somente o ID do vídeo encontrado no YouTube.")
    if confirmacao is not None and not re.fullmatch(r"[0-9a-f]{16}", str(confirmacao)):
        raise ErroPublicacao("Código de confirmação inválido; faça nova conferência.")
    registros = projeto.ler(intencoes.ARQUIVO, {}) or {}
    registro = registros.get(chave) or {}
    # Permite concluir a persistência local após queda, usando a mesma confirmação.
    if (confirmacao and registro.get("estado") == "concluido" and registro.get("id") == video_id
            and hmac.compare_digest(str(confirmacao), registro.get("confirmacao_reconciliacao", ""))):
        _incorporar(projeto)
        if projeto.estado == "publicacao_incerta" and not any(r.get("estado") in intencoes.PENDENTES for r in registros.values()):
            projeto.atualizar_status(estado="cancelamento_pendente" if projeto.ler("cancelamento.json") else "pendente_revisao")
        return {"confirmado": True, "ja_registrado": True, "id": video_id}
    if registro.get("estado") not in intencoes.PENDENTES:
        raise ErroPublicacao("Este envio não está com resultado desconhecido. Confira a lista de pendências.")
    if (not registro.get("tentativa") or not registro.get("canal_remoto_id") or not registro.get("versao")
            or registro.get("tipo") not in ("video", "short")
            or chave != ("video" if registro.get("tipo") == "video" else f"short_{registro.get('indice')}")):
        raise ErroPublicacao("Registro antigo incompleto: não é possível confirmar tentativa, canal e versão com segurança.")
    _sem_outro_vinculo(projeto, chave, video_id)
    youtube = m6.servico(canal)
    remoto_id = intencoes.validar_canal(projeto, youtube)
    resposta = youtube.videos().list(part="snippet,status", id=video_id).execute()
    itens = resposta.get("items")
    if not isinstance(itens, list) or len(itens) != 1 or itens[0].get("id") != video_id:
        raise ErroPublicacao("Vídeo não encontrado no canal conectado ou consulta incompleta.")
    item = itens[0]
    if (item.get("snippet") or {}).get("channelId") != remoto_id:
        raise ErroPublicacao("O vídeo encontrado pertence a outro canal.")
    status = item.get("status") or {}
    if status.get("privacyStatus") not in ("private", "public", "unlisted") or not item["snippet"].get("title"):
        raise ErroPublicacao("Consulta incompleta: confira novamente o vídeo e sua situação no YouTube.")
    publicar_em = status.get("publishAt")
    if publicar_em:
        try:
            data = dt.datetime.fromisoformat(publicar_em.replace("Z", "+00:00"))
            if data.tzinfo is None or status["privacyStatus"] != "private":
                raise ValueError("agenda sem fuso ou sem privacidade")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ErroPublicacao("A consulta retornou uma data de publicação inválida; confira novamente.") from exc
    remoto = {"id": video_id, "canal_id": remoto_id, "titulo": item["snippet"]["title"],
              "privacidade": status["privacyStatus"], "publicar_em": publicar_em,
              "envio": status.get("uploadStatus")}
    retrato = {"projeto": projeto.id, "envio": chave, "intencao": registro, "remoto": remoto,
               "previa": versao_previa(projeto), "cancelamento": projeto.ler("cancelamento.json"),
               "aprovacoes": projeto.status.get("versoes_shorts"),
               "video": util.hash_arquivo(projeto.video_final) if registro["tipo"] == "video" and projeto.video_final.is_file() else None}
    codigo = util.hash_dados(retrato)
    resultado = {"confirmado": False, "projeto": projeto.id, "envio": chave, "versao": registro["versao"],
                 "remoto": remoto, "confirmacao": codigo,
                 "aviso": "Confira o conteúdo e a versão no YouTube. Confirmar associa o ID e exige nova revisão; não envia nem altera o vídeo remoto."}
    if confirmacao is None:
        return resultado
    if not hmac.compare_digest(str(confirmacao), codigo):
        raise ErroPublicacao("A tentativa, versão ou consulta mudou. Faça nova conferência antes de confirmar.")
    novo = {**registro, "estado": "concluido", "id": video_id, "reconciliado_em": util.agora_iso(),
            "confirmacao_reconciliacao": codigo, "publicar_em_planejado": registro.get("publicar_em"),
            "publicar_em": publicar_em, "privacidade_conferida": status["privacyStatus"]}
    registros[chave] = novo
    estado = ("cancelamento_pendente" if projeto.ler("cancelamento.json") else
              "publicacao_incerta" if any(r.get("estado") in intencoes.PENDENTES for r in registros.values()) else
              "pendente_revisao")
    from . import projeto as projetos
    # Dois canais locais podem estar conectados ao mesmo canal remoto.
    with trava_publicacao(SimpleNamespace(pasta=projetos.PASTA_PROJETOS), nome_arquivo=".associacoes-youtube.lock"):
        _sem_outro_vinculo(projeto, chave, video_id)
        # Até o ID ser durável, o painel deve continuar oferecendo a reconciliação.
        projeto.atualizar_status(estado="cancelamento_pendente" if projeto.ler("cancelamento.json") else "publicacao_incerta",
            versoes_shorts={n: {**v, "aprovada": None} for n, v in (projeto.status.get("versoes_shorts") or {}).items()})
        projeto.salvar(intencoes.ARQUIVO, registros)
        _incorporar(projeto)
        projeto.atualizar_status(estado="cancelamento_pendente" if projeto.ler("cancelamento.json") else estado)
    return {**resultado, "confirmado": True}
