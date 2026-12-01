"""Subtotal explícito com preços fornecidos pelo operador; valores não medidos continuam pendentes."""
from __future__ import annotations

from decimal import Decimal
import re

from .metricas import ler_registros, resumir_rede

_TARIFAS_USO = {"entrada_tokens": "entrada_milhao", "saida_tokens": "saida_milhao",
                "cache_leitura_tokens": "cache_leitura_milhao", "cache_criacao_tokens": "cache_criacao_milhao"}


def _numero(valor, campo):
    if type(valor) not in (int, float):
        raise ValueError(f"{campo} precisa ser um número não negativo e finito.")
    numero = Decimal(str(valor))
    if not numero.is_finite() or numero < 0:
        raise ValueError(f"{campo} precisa ser um número não negativo e finito.")
    return numero


def calcular(projetos, precos: dict, aprovados: int, minutos_humanos: float | None = None) -> dict:
    if type(aprovados) is not int or aprovados < 0:
        raise ValueError("A quantidade informada de aprovados precisa ser um inteiro não negativo.")
    if not isinstance(precos, dict) or not re.fullmatch(r"[A-Z]{3}", str(precos.get("moeda", ""))):
        raise ValueError("Informe a moeda no arquivo de preços, por exemplo BRL.")
    modelos = precos.get("modelos", {})
    if not isinstance(modelos, dict):
        raise ValueError("O campo modelos precisa relacionar provedor/modelo às tarifas.")
    hora_maquina = _numero(precos["processamento_hora"], "processamento_hora") if "processamento_hora" in precos else None
    hora_humana = _numero(precos["humano_hora"], "humano_hora") if "humano_hora" in precos else None
    minutos = _numero(minutos_humanos, "minutos_humanos") if minutos_humanos is not None else None
    unicos = {p.pasta: p for p in projetos}
    medidos = None
    if minutos is None:  # sem valor informado, usa o tempo ativo medido no painel
        from .tempo_humano import minutos as minutos_medidos
        por_projeto = {p.id: minutos_medidos(p) for p in unicos.values()}
        if any(v is not None for v in por_projeto.values()):
            medidos = sum(v for v in por_projeto.values() if v is not None)
            minutos = Decimal(str(medidos))
            sem = [pid for pid, v in por_projeto.items() if v is None]
    tarifa_rede = _numero(precos["rede_gb"], "rede_gb") if "rede_gb" in precos else None
    pendencias = ["Subtotal parcial: armazenamento e caminhos ainda não instrumentados não estão incluídos."]
    if medidos is not None:
        pendencias.append("Tempo humano medido no painel: trabalho fora dele (YouTube, agente, arquivos) não entra.")
        pendencias.extend(f"{pid}: sem tempo humano medido no painel." for pid in sem)
    registros = []
    for p in unicos.values():
        lista, avisos = ler_registros(p)
        pendencias.extend(avisos)
        if not lista:
            pendencias.append(f"{p.id}: sem medições; custo anterior desconhecido.")
        registros.extend(lista)
    segundos = Decimal(0)
    tem_etapa = False
    duracao_conhecida = False
    ia, ia_conhecida = Decimal(0), False
    tem_llm = False
    for r in registros:
        if r.get("tipo") == "etapa":
            tem_etapa = True
            try:
                segundos += _numero(r.get("duracao_segundos"), "duracao_segundos")
                duracao_conhecida = True
            except ValueError:
                pendencias.append("Tentativa de etapa incompleta/sem duração: custo de processamento parcial.")
        elif r.get("tipo") == "llm":
            tem_llm = True
            modelo = f"{r.get('provedor', '')}/{r.get('modelo', '')}"
            tarifas = modelos.get(modelo, {})
            if not isinstance(tarifas, dict):
                raise ValueError(f"Tarifas inválidas para {modelo}.")
            uso = r.get("uso") or {}
            if not isinstance(uso, dict) or not {"entrada_tokens", "saida_tokens"}.issubset(uso):
                pendencias.append(f"{modelo}: uso não retornado ou incompleto; cobrança desconhecida.")
            if not isinstance(uso, dict):
                continue
            for contador, tarifa in _TARIFAS_USO.items():
                if contador not in uso:
                    continue
                try:
                    tokens = _numero(uso[contador], contador)
                except ValueError:
                    pendencias.append(f"{modelo}: contador de uso inválido; cobrança parcial.")
                    continue
                if tokens == 0:
                    continue
                if tarifa not in tarifas:
                    pendencias.append(f"{modelo}: falta a tarifa {tarifa}; cobrança parcial.")
                else:
                    ia += tokens * _numero(tarifas[tarifa], f"{modelo}/{tarifa}") / Decimal(1000000)
                    ia_conhecida = True
            # Zero é conhecido apenas quando os contadores principais existem e todo o uso observado é zero.
            if ({"entrada_tokens", "saida_tokens"}.issubset(uso)
                    and all(type(uso[k]) is int and uso[k] == 0 for k in _TARIFAS_USO if k in uso)):
                ia_conhecida = True
    rede = resumir_rede(registros)
    if rede is None:
        pendencias.append("Bytes de rede sem medição nestes projetos; custo de rede desconhecido.")
    else:
        if rede["sem_medicao"]:
            pendencias.append(f"{rede['sem_medicao']} transferência(s) de rede sem contagem: custo de rede parcial.")
        if rede["aproximado"]:
            pendencias.append("Parte dos bytes de rede vem do tamanho dos arquivos (sem cabeçalhos do protocolo).")
        if tarifa_rede is None:
            pendencias.append("Falta a tarifa rede_gb (use 0 se a internet não cobra por volume).")
    if hora_maquina is None:
        pendencias.append("Falta a tarifa processamento_hora.")
    if not tem_etapa:
        pendencias.append("Não há medições de duração de etapas; processamento desconhecido.")
    if minutos is None or hora_humana is None:
        pendencias.append("Tempo humano ativo ou tarifa humano_hora não informado.")
    if aprovados == 0:
        pendencias.append("Lote sem aprovados informados: custo por aprovado não calculável.")
    custos = {"processamento": segundos / 3600 * hora_maquina if hora_maquina is not None and duracao_conhecida else None,
              "humano": minutos / 60 * hora_humana if minutos is not None and hora_humana is not None else None,
              "ia": ia if ia_conhecida or not tem_llm and duracao_conhecida else None,
              "rede": (Decimal(rede["baixados_bytes"] + rede["enviados_bytes"]) / Decimal(10 ** 9) * tarifa_rede
                       if rede is not None and tarifa_rede is not None else None)}
    conhecidos = [v for v in custos.values() if v is not None]
    subtotal = sum(conhecidos, Decimal(0)) if conhecidos else None
    return {"moeda": precos["moeda"], "projetos": [p.id for p in unicos.values()],
            "custos": {k: float(v) if v is not None else None for k, v in custos.items()},
            "subtotal_conhecido": float(subtotal) if subtotal is not None else None, "aprovados_informados": aprovados,
            "por_aprovado_subtotal": float(subtotal / aprovados) if aprovados and subtotal is not None else None,
            "minutos_humanos_informados": minutos_humanos, "minutos_humanos_medidos": medidos,
            "segundos_etapas_medidos": float(segundos), "rede_bytes_medidos": rede,
            "precos_informados": precos, "parcial": True, "pendencias": list(dict.fromkeys(pendencias)),
            "formula": "(segundos das etapas / 3600 × processamento_hora) + "
                       "(minutos humanos ativos / 60 × humano_hora) + "
                       "Σ(tokens retornados / 1.000.000 × tarifa do modelo) + "
                       "(bytes de rede baixados e enviados / 10^9 × rede_gb). "
                       "Subtotal por aprovado = subtotal conhecido / aprovados informados. Falhas e descartes permanecem na soma."}
