"""Relatório do piloto de qualidade (B08): o que a revisão humana encontrou nos Shorts de um canal.

Lê só registros locais: a última conferência de cada Short (revisao_humana.json, ou a posterior em
revisao_posterior.json quando for mais recente), pendências editoriais da
edição, aprovação, envio e o tempo humano ativo medido no painel. Inclui rejeitados, correções e lives
descartadas — o objetivo é escolher a próxima melhoria a partir dos erros reais, não mostrar só o que deu certo.
Nada é aprovado, enviado ou alterado.
"""
from __future__ import annotations

from collections import Counter

from . import tempo_humano
from .projeto import Projeto
from .revisao_humana import CRITERIOS


def _ultima(historico) -> dict | None:
    if not isinstance(historico, list) or not historico or not isinstance(historico[-1], dict):
        return None
    return historico[-1]


def gerar(canal_id: str, projetos: list[Projeto] | None = None) -> dict:
    projetos = projetos if projetos is not None else Projeto.listar(canal_id)
    resumo = Counter()
    criterios = {c: Counter() for c in CRITERIOS}
    pendencias = Counter()
    motivos, lives = [], []
    minutos = 0.0
    medidas = 0
    for p in sorted(projetos, key=lambda x: x.pasta.name):
        estado = p.estado
        revisoes = p.ler("revisao_humana.json", {}) or {}
        revisoes = revisoes if isinstance(revisoes, dict) else {}
        posteriores = p.ler("revisao_posterior.json", {}) or {}
        posteriores = posteriores if isinstance(posteriores, dict) else {}
        resultados = {int(r["indice"]): r for r in (p.ler("shorts/shorts.json", []) or [])
                      if isinstance(r, dict) and "indice" in r}
        aprovados = p.status.get("versoes_shorts") or {}
        enviados = {int(s.get("indice", 0)) for s in (p.status.get("youtube") or {}).get("shorts", []) if s.get("id")}
        # registros antigos não têm origem: o mesmo instante em vários Shorts indica "Validar tudo"
        instantes = Counter(u.get("conferido_em") for u in (_ultima(h) for h in revisoes.values())
                            if u and not u.get("origem") and u.get("conferido_em"))
        live = {"projeto": p.id, "estado": estado, "shorts": len(resultados), "conferidos": 0, "corrigir": 0,
                "rejeitados": 0, "sem_conferencia": 0}
        for indice, resultado in sorted(resultados.items()):
            resumo["shorts"] += 1
            resumo["descartados"] += estado == "descartado"
            for pendencia in (resultado.get("editorial") or {}).get("pendencias", []):
                pendencias[pendencia] += 1
            resumo["aprovados"] += bool((aprovados.get(str(indice)) or {}).get("aprovacao_humana"))
            resumo["enviados"] += indice in enviados
            ultima = _ultima(revisoes.get(str(indice)))
            posterior = _ultima(posteriores.get(str(indice)))
            # A conferência posterior (Short a Short, já no YouTube) vale quando é a mais recente.
            if posterior and (not ultima or str(posterior.get("conferido_em", "")) >= str(ultima.get("conferido_em", ""))):
                ultima = {**posterior, "origem": "posterior"}
                resumo["conferencias_posteriores"] += 1
            itens = (ultima or {}).get("itens") or {}
            if not ultima:
                situacao = "sem_conferencia"
            elif "rejeitar" in itens.values():
                situacao = "rejeitados"
            elif "corrigir" in itens.values():
                situacao = "corrigir"
            elif set(itens) == set(CRITERIOS) and all(v == "ok" for v in itens.values()):
                situacao = "conferidos"
            else:
                situacao = "sem_conferencia"
            resumo[situacao] += 1
            live[situacao] += 1
            if situacao == "conferidos":
                resumo["conferidos_em_lote"] += ultima.get("origem") == "lote"
                resumo["conferencias_herdadas"] += ultima.get("origem") == "atualizacao_textos"
                resumo["lote_provavel"] += not ultima.get("origem") and instantes.get(ultima.get("conferido_em"), 0) > 1
            for criterio, valor in itens.items():
                if criterio in criterios:
                    criterios[criterio][valor] += 1
            motivo = str((ultima or {}).get("motivo") or "").strip()
            if motivo and situacao in ("corrigir", "rejeitados"):
                motivos.append({"projeto": p.id, "indice": indice, "situacao": situacao, "motivo": motivo[:300],
                                "criterios": sorted(c for c, v in itens.items() if v in ("corrigir", "rejeitar"))})
        medido = tempo_humano.minutos(p)
        if medido is not None:
            minutos += medido
            medidas += 1
        live["minutos_humanos"] = medido
        lives.append(live)
    decididos = resumo["conferidos"] + resumo["corrigir"] + resumo["rejeitados"]
    avisos = []
    if resumo["sem_conferencia"]:
        avisos.append(f"{resumo['sem_conferencia']} Short(s) sem conferência humana completa: ficam fora das taxas.")
    if medidas < len(lives):
        avisos.append("Tempo humano medido só no painel e só nas lives com medição; trabalho fora dele não entra.")
    if resumo["lote_provavel"]:
        avisos.append(f"{resumo['lote_provavel']} conferência(s) antigas registradas no mesmo instante em vários Shorts: "
                      "provavelmente 'Validar tudo'.")
    if resumo["conferidos_em_lote"]:
        avisos.append(f"{resumo['conferidos_em_lote']} conferência(s) feitas com 'Validar tudo': todos os critérios marcados "
                      "de uma vez; para o piloto, confira Short a Short.")
    if resumo["conferencias_posteriores"]:
        avisos.append(f"{resumo['conferencias_posteriores']} Short(s) conferidos depois de ir ao YouTube (conferência "
                      "posterior, Short a Short); ela não muda aprovação nem agenda.")
    avisos.append("A checagem técnica não inspeciona imagem nem som: problemas visuais só aparecem pela conferência humana.")
    return {"canal": canal_id, "lives": lives, "totais": {k: resumo[k] for k in (
                "shorts", "conferidos", "conferidos_em_lote", "lote_provavel", "conferencias_herdadas", "conferencias_posteriores", "corrigir", "rejeitados", "sem_conferencia", "aprovados", "enviados", "descartados")},
            "taxas": {"aceitos": round(resumo["conferidos"] / decididos, 3) if decididos else None,
                      "rejeitados": round(resumo["rejeitados"] / decididos, 3) if decididos else None},
            "criterios": {c: {"rotulo": CRITERIOS[c], **{k: criterios[c][k] for k in ("ok", "corrigir", "rejeitar", "pendente")}}
                          for c in CRITERIOS},
            "pendencias_editoriais": dict(pendencias.most_common()),
            "motivos": motivos, "minutos_humanos": round(minutos, 1) if medidas else None,
            "minutos_por_short_conferido": round(minutos / decididos, 1) if medidas and decididos else None,
            "avisos": avisos}
