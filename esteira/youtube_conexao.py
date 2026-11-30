"""Confirmação durável do destino de publicação, sem ativar credenciais candidatas."""
from __future__ import annotations

import hashlib
import json
import os
import time
import uuid

from . import util


def _erro(mensagem):
    from .modulos.m6_publicacao import ErroAutorizacao
    return ErroAutorizacao(mensagem)


def _cliente(canal):
    from .modulos.m6_publicacao import caminho_segredo
    return (util.ler_json(caminho_segredo(canal), {}) or {}).get("installed", {})


def _assinatura(dados):
    return hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()


def _assinatura_cliente(canal):
    c = _cliente(canal)
    return _assinatura({k: c.get(k) for k in ("client_id", "client_secret", "auth_uri", "token_uri")})


def perfil_conectado(canal):
    cache = util.ler_json(canal.pasta_credenciais / "canal_youtube.json", {}) or {}
    token = util.ler_json(canal.caminho_token_youtube, {}) or {}
    vinculado = token.get("esteira_perfil") or {}
    return cache if not vinculado or cache.get("id") == vinculado.get("id") else vinculado


def _assinatura_ativa(canal):
    token = util.ler_json(canal.caminho_token_youtube, {}) or {}
    return _assinatura({**{k: token.get(k) for k in ("client_id", "client_secret", "refresh_token", "token_uri")},
                        "canal_id": perfil_conectado(canal).get("id")})


def validar_token_configurado(canal, token=None):
    from .modulos.m6_publicacao import ESCOPOS
    token = token if token is not None else util.ler_json(canal.caminho_token_youtube, {}) or {}
    cliente = _cliente(canal)
    if (not cliente.get("client_id") or any(token.get(k) != cliente.get(k) for k in ("client_id", "client_secret", "token_uri"))):
        raise _erro("A autorização salva pertence a outra configuração. Autorize novamente no Google para usar este arquivo.")
    escopos = token.get("scopes") or []
    if isinstance(escopos, str):
        escopos = escopos.split()
    if not token.get("refresh_token") or not isinstance(escopos, list) or not set(ESCOPOS).issubset(escopos):
        raise _erro("A autorização salva não permite publicação contínua e gerenciamento de vídeos. Autorize novamente no Google.")


def _caminho(canal):
    return canal.pasta_credenciais / "youtube_pendente.json"


def descartar_pendente(canal):
    _caminho(canal).unlink(missing_ok=True)


def guardar_pendente(canal, token_json, perfil):
    token = json.loads(token_json)
    validar_token_configurado(canal, token)
    dados = {"tentativa": uuid.uuid4().hex, "criado_em": time.time(), "token": token,
             "perfil": {k: perfil.get(k, "") for k in ("id", "titulo", "handle", "foto_url")},
             "cliente": _assinatura_cliente(canal), "anterior": _assinatura_ativa(canal)}
    util.salvar_json(_caminho(canal), dados)
    os.chmod(_caminho(canal), 0o600)


def ler_pendente(canal):
    dados = util.ler_json(_caminho(canal), {}) or {}
    if (not dados or time.time() - dados.get("criado_em", 0) > 3600
            or dados.get("cliente") != _assinatura_cliente(canal)):
        return {}
    ativo = util.ler_json(canal.caminho_token_youtube, {}) or {}
    if ativo.get("esteira_tentativa") != dados["tentativa"] and dados.get("anterior") != _assinatura_ativa(canal):
        return {}
    return dados


def confirmar(canal, tentativa, canal_remoto_id):
    from .projeto import Projeto
    dados = ler_pendente(canal)
    if (not dados or not tentativa or tentativa != dados.get("tentativa")
            or not canal_remoto_id or canal_remoto_id != dados.get("perfil", {}).get("id")):
        raise _erro("Essa confirmação não está mais disponível. Reabra o assistente e confira o canal novamente.")
    ativo = util.ler_json(canal.caminho_token_youtube, {}) or {}
    # Repetir a mesma confirmação após perda da resposta não deve trocar de identidade.
    if ativo.get("esteira_tentativa") == tentativa:
        return dados["perfil"]
    if dados.get("anterior") != _assinatura_ativa(canal):
        raise _erro("A conexão mudou em outra janela. Autorize novamente antes de confirmar.")
    validar_token_configurado(canal, dados["token"])
    id_atual = perfil_conectado(canal).get("id")
    if ativo and id_atual != canal_remoto_id and any(p.tem_envios_youtube() for p in Projeto.listar(canal.id)):
        raise _erro("Este canal já possui envios no YouTube. Cadastre outro canal na Esteira para usar um destino diferente e preservar o histórico.")
    # Token e identidade são ativados em uma única substituição atômica.
    perfil = {k: dados["perfil"].get(k, "") for k in ("id", "titulo", "handle")}
    util.salvar_json(canal.caminho_token_youtube, {**dados["token"], "esteira_perfil": perfil,
                                                "esteira_tentativa": tentativa})
    os.chmod(canal.caminho_token_youtube, 0o600)
    try:
        from .modulos.m6_publicacao import guardar_perfil
        guardar_perfil(canal, dados["perfil"])
    except Exception:
        # A identidade atômica do token permanece correta se o cache visual falhar.
        pass
    return perfil
