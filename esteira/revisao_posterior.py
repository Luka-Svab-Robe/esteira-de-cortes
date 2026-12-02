"""Conferência posterior (B08): Short a Short, depois que o vídeo já foi ao YouTube.

Serve para o piloto de qualidade conferir Shorts agendados, publicados ou retirados — inclusive os que passaram
pelo "Validar tudo". Fica em `revisao_posterior.json`, separado da conferência que libera a aprovação
(`revisao_humana.json`): registrar aqui não muda aprovação, estado do projeto, agenda nem vídeo. Se a pessoa
marcar problema num Short ainda agendado, a resposta sugere retirá-lo da agenda; a retirada continua sendo uma
ação separada, dela.
"""
from __future__ import annotations

from . import util
from .revisao_humana import CRITERIOS, SITUACOES
from .trava_publicacao import ErroPublicacao, exclusiva_por_canal

ARQUIVO = "revisao_posterior.json"


def _registros(projeto) -> dict:
    dados = projeto.ler(ARQUIVO, {})
    if not isinstance(dados, dict) or any(not isinstance(v, list) or any(not isinstance(i, dict) for i in v)
                                         for v in dados.values()):
        raise ErroPublicacao("O registro de conferência posterior está inválido. Confira-o antes de continuar.")
    return dados


def _enviado(projeto, indice: int) -> dict | None:
    return next((s for s in (projeto.status.get("youtube") or {}).get("shorts", [])
                 if int(s.get("indice", 0)) == indice and s.get("id")), None)


def estado(itens: dict) -> str:
    valores = list((itens or {}).values())
    if "rejeitar" in valores:
        return "rejeitado"
    if "corrigir" in valores:
        return "corrigir"
    if set(itens or {}) == set(CRITERIOS) and all(v == "ok" for v in valores):
        return "conferido"
    return "pendente"


def situacao(projeto, indice: int) -> dict | None:
    """Última conferência posterior do Short, ou None. Avisa quando o envio mudou depois dela."""
    try:
        historico = _registros(projeto).get(str(int(indice)), [])
    except ErroPublicacao:
        return {"estado": "invalido"}
    if not historico:
        return None
    ultima = historico[-1]
    enviado = _enviado(projeto, int(indice)) or {}
    atual = ultima.get("id_youtube") == enviado.get("id")
    return {**ultima, "estado": estado(ultima.get("itens")) if atual else "desatualizada"}


@exclusiva_por_canal
def registrar(projeto, canal, indice, itens, motivo, *, revisor=None) -> dict:
    if projeto.canal_id != canal.id:
        raise ErroPublicacao("O projeto não pertence ao canal informado.")
    indice = int(indice)
    enviado = _enviado(projeto, indice)
    if not enviado:
        raise ErroPublicacao("Este Short ainda não foi ao YouTube: confira-o na etapa Revisão.")
    if not isinstance(itens, dict) or set(itens) != set(CRITERIOS) or any(v not in SITUACOES for v in itens.values()):
        raise ValueError("Preencha os seis critérios da conferência com uma situação válida.")
    if not isinstance(motivo, str) or len(motivo) > 2000:
        raise ValueError("Use até 2000 caracteres no motivo da conferência.")
    if any(v in ("corrigir", "rejeitar") for v in itens.values()) and not motivo.strip():
        raise ValueError("Descreva o motivo da correção ou rejeição.")
    dados = _registros(projeto)
    registro = {"id_youtube": enviado["id"], "versao": enviado.get("versao"), "itens": dict(itens),
                "motivo": motivo.strip(), "revisor": revisor, "conferido_em": util.agora_iso(), "origem": "posterior"}
    dados.setdefault(str(indice), []).append(registro)
    projeto.salvar(ARQUIVO, dados)
    resultado = {**registro, "estado": estado(itens)}
    if resultado["estado"] in ("corrigir", "rejeitado") and not enviado.get("restricao"):
        resultado["sugestao"] = ("Este Short ainda está no YouTube. Se o problema impede a publicação, use "
                                 "\"Tirar da agenda\" (fica privado; nada é apagado).")
    projeto.evento(f"Conferência posterior do Short {indice}: {resultado['estado']}")
    return resultado
