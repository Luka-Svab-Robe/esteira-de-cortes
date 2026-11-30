"""Medições por tentativa, em arquivos independentes e sem conteúdo editorial ou segredos."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
import math
import re
import time
from uuid import uuid4

from . import log, util

_projeto: ContextVar = ContextVar("projeto_medido", default=None)
_atual: ContextVar = ContextVar("medida_atual", default=None)


@contextmanager
def medir(projeto, etapa: str, tipo: str = "etapa", **detalhes):
    """Persiste início antes do trabalho; uma interrupção deixa a tentativa explicitamente incompleta."""
    inicio = time.perf_counter()
    registro = {"versao": 1, "id": uuid4().hex, "etapa": etapa, "tipo": tipo,
                "estado": "iniciada", "inicio_em": util.agora_iso()}
    registro.update({k: v for k, v in detalhes.items() if k in ("indice", "provedor", "modelo")})
    anterior = _atual.get()
    if anterior:
        registro["pai"] = anterior["id"]
    caminho = projeto.p("metricas", registro["id"] + ".json")
    util.salvar_json(caminho, registro)
    token_projeto = _projeto.set(projeto)
    token_atual = _atual.set(registro)
    erro = None
    try:
        yield registro
    except BaseException as exc:
        erro = exc
        registro.update(estado="falhou", erro_tipo=type(exc).__name__)
        raise
    else:
        registro["estado"] = "concluida"
    finally:
        registro.update(fim_em=util.agora_iso(), duracao_segundos=round(max(0, time.perf_counter() - inicio), 6))
        try:
            util.salvar_json(caminho, registro)
        except OSError:
            if erro is None:
                raise
            log.aviso("Não consegui finalizar a medição; a tentativa continua marcada como incompleta.")
        finally:
            _atual.reset(token_atual)
            _projeto.reset(token_projeto)


def etapa(nome: str):
    def decorar(funcao):
        @wraps(funcao)
        def medida(projeto, *args, **kwargs):
            with medir(projeto, nome):
                return funcao(projeto, *args, **kwargs)
        return medida
    return decorar


@contextmanager
def medir_llm(cliente):
    projeto = _projeto.get()
    if projeto is None:
        yield  # sugestões fora de uma etapa ainda não possuem projeto para atribuição
    else:
        with medir(projeto, "modelo_linguagem", "llm", provedor=cliente.provedor, modelo=cliente.modelo):
            yield


def registrar_uso(**contagens):
    """Só aceita contadores numéricos conhecidos devolvidos pelo fornecedor."""
    atual = _atual.get()
    if atual is None or atual["tipo"] != "llm":
        return
    permitidos = {"entrada_tokens", "saida_tokens", "cache_leitura_tokens", "cache_criacao_tokens"}
    uso = atual.setdefault("uso", {})
    for chave, valor in contagens.items():
        if chave in permitidos and type(valor) is int and valor >= 0:
            uso[chave] = uso.get(chave, 0) + valor


def ler_registros(projeto):
    registros, avisos = [], []
    for caminho in sorted(projeto.p("metricas").glob("*.json")):
        if not re.fullmatch(r"[0-9a-f]{32}\.json", caminho.name) or caminho.is_symlink():
            continue
        try:
            registro = util.ler_json(caminho)
            if not isinstance(registro, dict) or registro.get("versao") != 1:
                raise ValueError("Medição incompatível.")
            registros.append(registro)
        except (OSError, ValueError):
            avisos.append("Medição ilegível/incompatível: relatório parcial.")
    return registros, avisos


def resumir(projeto):
    registros, avisos = ler_registros(projeto)
    etapas = {}
    cortes = {"tentativas": 0, "reaproveitados": 0, "falhas": 0}
    for r in registros:
        if r.get("tipo") == "etapa":
            grupo = etapas.setdefault(r.get("etapa", "desconhecida"), {
                "tentativas": 0, "concluidas": 0, "falhas": 0, "incompletas": 0, "segundos": 0})
            grupo["tentativas"] += 1
            grupo[{"concluida": "concluidas", "falhou": "falhas"}.get(r.get("estado"), "incompletas")] += 1
            duracao = r.get("duracao_segundos")
            if type(duracao) in (int, float) and math.isfinite(duracao) and duracao >= 0:
                grupo["segundos"] += duracao
        elif r.get("tipo") == "corte":
            cortes["tentativas"] += 1
            cortes["reaproveitados"] += bool(r.get("reaproveitado"))
            cortes["falhas"] += r.get("estado") == "falhou"
    if not registros:
        avisos.append("Este projeto ainda não possui medições; trabalhos antigos não são estimados retroativamente.")
    if any(g["incompletas"] for g in etapas.values()):
        avisos.append("Há tentativa sem conclusão; a duração total ainda é desconhecida.")
    return {"projeto": projeto.id, "etapas": etapas, "cortes": cortes, "registros": len(registros),
            "minutos_humanos": _minutos_humanos(projeto), "rede_bytes": None, "avisos": avisos}


def _minutos_humanos(projeto):
    from .tempo_humano import minutos
    return minutos(projeto)
