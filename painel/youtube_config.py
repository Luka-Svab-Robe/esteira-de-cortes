"""Configuração local do acesso ao Google; nunca devolve o conteúdo do arquivo ao painel."""
from __future__ import annotations

import json
import os
import re

from esteira import util, youtube_conexao
from esteira.modulos import m6_publicacao as youtube

MAX_BYTES = 64 * 1024
_AUTH = {"https://accounts.google.com/o/oauth2/auth", "https://accounts.google.com/o/oauth2/v2/auth"}
_TOKEN = {"https://oauth2.googleapis.com/token", "https://accounts.google.com/o/oauth2/token"}
_RETORNOS = {"http://localhost", "http://localhost/", "http://127.0.0.1", "http://127.0.0.1/", "http://[::1]", "http://[::1]/"}


def validar(bruto: bytes) -> dict:
    try:
        dados = json.loads(bruto.decode("utf-8-sig"))
    except (ValueError, UnicodeError):
        raise ValueError("O arquivo não é um JSON válido. Baixe novamente o arquivo do cliente no Google Cloud.") from None
    instalado = dados.get("installed") if isinstance(dados, dict) else None
    if not isinstance(instalado, dict) or "web" in dados:
        raise ValueError("Escolha o JSON de um cliente do tipo App para computador. Arquivos web ou de conta de serviço não servem aqui.")
    cliente = instalado.get("client_id")
    segredo = instalado.get("client_secret")
    if (not isinstance(cliente, str) or len(cliente) > 512
            or not re.fullmatch(r"[A-Za-z0-9_-]+\.apps\.googleusercontent\.com", cliente)
            or not isinstance(segredo, str) or not segredo.strip() or len(segredo) > 1024):
        raise ValueError("O arquivo está incompleto. Baixe o JSON do cliente de computador, sem editar seus campos.")
    if (not isinstance(instalado.get("auth_uri"), str) or instalado["auth_uri"] not in _AUTH
            or not isinstance(instalado.get("token_uri"), str) or instalado["token_uri"] not in _TOKEN):
        raise ValueError("Os endereços do arquivo não são os oficiais do Google. Baixe um novo JSON no Google Cloud.")
    retornos = instalado.get("redirect_uris")
    if not isinstance(retornos, list) or not retornos or any(not isinstance(r, str) or r not in _RETORNOS for r in retornos):
        raise ValueError("O cliente precisa permitir retorno neste computador. Crie um cliente App para computador no Google.")
    return {"installed": {"client_id": cliente, "client_secret": segredo, "auth_uri": instalado["auth_uri"],
                          "token_uri": instalado["token_uri"], "redirect_uris": retornos}}


def guardar(canal, dados):
    pasta = canal.pasta_credenciais
    pasta.mkdir(parents=True, exist_ok=True, mode=0o700)
    destino = pasta / "client_secret.json"
    util.salvar_json(destino, dados)
    os.chmod(destino, 0o600)
    youtube_conexao.descartar_pendente(canal)


def situacao(canal, conexao: dict) -> dict:
    arquivo = youtube.caminho_segredo(canal)
    perfil_atual = youtube_conexao.perfil_conectado(canal)
    pendente = youtube_conexao.ler_pendente(canal)
    token = util.ler_json(canal.caminho_token_youtube, {}) or {}
    if pendente and token.get("esteira_tentativa") == pendente["tentativa"]:
        pendente = {}
    perfil = pendente.get("perfil", perfil_atual)
    conectado = canal.caminho_token_youtube.is_file()
    valido = False
    if conectado:
        try:
            youtube_conexao.validar_token_configurado(canal, token)
            valido = True
        except youtube.ErroAutorizacao:
            pass
    return {"configurado": arquivo.is_file(),
            "origem": "canal" if arquivo == canal.pasta_credenciais / "client_secret.json" else "instalacao" if arquivo.is_file() else "nenhuma",
            "conectado": conectado, "verificado": bool(pendente or (valido and conexao.get("verificado_em") and not conexao.get("erro"))),
            "pendente": bool(pendente), "tentativa": pendente.get("tentativa", ""),
            "perfil": {k: perfil.get(k, "") for k in ("id", "titulo", "handle")},
            "perfil_atual": {k: perfil_atual.get(k, "") for k in ("id", "titulo", "handle")},
            "horarios": canal.publicacao.get("horarios_shorts", []), "dias": canal.publicacao.get("dias_semana", []),
            "fuso": canal.publicacao.get("fuso_horario", "America/Sao_Paulo"),
            "revisao_obrigatoria": bool(canal.automacao.get("revisao_humana_obrigatoria", True)),
            "conexao": {k: conexao.get(k, "") for k in ("em_andamento", "url", "erro", "verificado_em")}}


def erro_conexao(exc) -> str:
    if isinstance(exc, youtube.ErroAutorizacao):
        return str(exc)
    codigo = getattr(exc, "error", "")
    mensagens = {
        "access_denied": "O acesso não foi autorizado. Abra o Google novamente e confira as permissões para publicar e gerenciar vídeos.",
        "invalid_client": "O Google recusou a configuração. Baixe novamente o JSON do cliente de computador e importe no primeiro passo.",
        "redirect_uri_mismatch": "O cliente tem o tipo de aplicativo incorreto. Volte ao primeiro passo e use App para computador.",
        "invalid_grant": "A autorização expirou ou foi revogada. Autorize novamente a conta do canal.",
    }
    if isinstance(codigo, str) and codigo in mensagens:
        return mensagens[codigo]
    if isinstance(exc, (TimeoutError, OSError)):
        return "A conexão não terminou. Confira a internet, feche a página antiga do Google e tente autorizar novamente."
    return "Não foi possível confirmar o acesso ao canal. Confira a API do YouTube no Google Cloud e as permissões. Se a conexão venceu, autorize a conta novamente."
