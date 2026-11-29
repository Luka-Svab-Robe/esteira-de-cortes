"""Tempo humano ativo por live, medido no painel (B10).

O painel conta só intervalos curtos entre interações (cliques, teclas, digitação) no cartão de uma live e envia o
acumulado a cada minuto. Aqui somamos por pessoa e por dia, em `metricas/humano.json`. Guarda apenas segundos e o
identificador interno da conta: nenhum conteúdo, texto digitado ou página visitada.

Limite conhecido: trabalho fora do painel (assistir no YouTube, conversar com o agente, editar arquivos) não entra.
"""
from __future__ import annotations

import math
import threading

from . import util

ARQUIVO = "metricas/humano.json"
MAX_POR_ENVIO = 300  # o painel envia a cada minuto; um envio maior é recusado
_trava = threading.Lock()


def registrar(projeto, usuario, segundos) -> dict:
    if type(segundos) not in (int, float) or not math.isfinite(segundos) or not 0 < segundos <= MAX_POR_ENVIO:
        raise ValueError(f"Tempo inválido: envie de 0 a {MAX_POR_ENVIO} segundos.")
    usuario = str(usuario or "local")[:64]
    dia = util.agora_iso()[:10]
    with _trava:
        dados = projeto.ler(ARQUIVO, {}) or {}
        if not isinstance(dados, dict) or not isinstance(dados.get("por_usuario", {}), dict):
            dados = {}
        dados.setdefault("versao", 1)
        pessoa = dados.setdefault("por_usuario", {}).setdefault(usuario, {"segundos": 0.0, "dias": {}})
        pessoa["segundos"] = round(float(pessoa.get("segundos", 0)) + float(segundos), 1)
        pessoa["dias"][dia] = round(float(pessoa["dias"].get(dia, 0)) + float(segundos), 1)
        dados["atualizado_em"] = util.agora_iso()
        projeto.salvar(ARQUIVO, dados)
    return {"segundos": pessoa["segundos"]}


def minutos(projeto) -> float | None:
    """Minutos ativos medidos nesta live (None quando nunca houve medição)."""
    dados = projeto.ler(ARQUIVO, None)
    if not isinstance(dados, dict) or not isinstance(dados.get("por_usuario"), dict):
        return None
    total = 0.0
    for pessoa in dados["por_usuario"].values():
        valor = pessoa.get("segundos") if isinstance(pessoa, dict) else None
        if type(valor) in (int, float) and math.isfinite(valor) and valor >= 0:
            total += valor
    return round(total / 60, 2)
