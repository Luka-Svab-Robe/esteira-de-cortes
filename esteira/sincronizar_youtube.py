"""Sincroniza o registro local com o estado REAL dos Shorts no YouTube, só lendo o YouTube.

O YouTube nunca é alterado aqui (só `videos.list`). O que muda é o registro da esteira, para refletir o que
está lá: um Short marcado como "retirado" que alguém tornou público no Studio passa a constar como publicado;
um que ficou privado ou sumiu fora da esteira sai da agenda local. Cada Short guarda `youtube_real` com o estado
lido e a hora da consulta.
"""
from __future__ import annotations

import datetime as dt

from . import util
from .trava_publicacao import exclusiva_por_canal

ESTADOS = {"publico": "público", "agendado": "agendado", "privado": "privado", "nao_encontrado": "não encontrado"}


def consultar(youtube, ids) -> dict:
    """{id: {"privacidade", "publicar_em", "upload"}} dos IDs encontrados no canal conectado (só leitura)."""
    achados = {}
    for lote in util.lotes(list(dict.fromkeys(ids)), 50):
        resposta = youtube.videos().list(part="status", id=",".join(lote)).execute()
        itens = resposta.get("items")
        if not isinstance(itens, list):
            raise ValueError("Resposta incompleta do YouTube.")
        for item in itens:
            st = item.get("status") or {}
            achados[item["id"]] = {"privacidade": st.get("privacyStatus"), "publicar_em": st.get("publishAt"),
                                   "upload": st.get("uploadStatus")}
    return achados


def estado_real(info: dict | None, agora: dt.datetime | None = None) -> str:
    if not info:
        return "nao_encontrado"
    if info.get("privacidade") in ("public", "unlisted"):
        return "publico"
    agora = agora or dt.datetime.now(dt.timezone.utc)
    try:
        quando = dt.datetime.fromisoformat(str(info.get("publicar_em") or "").replace("Z", "+00:00"))
        if quando.tzinfo and quando > agora:
            return "agendado"
    except ValueError:
        pass
    return "privado"


@exclusiva_por_canal
def sincronizar_projeto(projeto, canal, youtube, agora: dt.datetime | None = None) -> list[dict]:
    """Atualiza os Shorts com ID deste projeto conforme o YouTube. Devolve as mudanças feitas no registro local."""
    from .historico import Historico

    status_yt = projeto.status.get("youtube") or {}
    shorts = [s for s in status_yt.get("shorts", []) if s.get("id")]
    if not shorts:
        return []
    reais = consultar(youtube, [s["id"] for s in shorts])
    agora = agora or dt.datetime.now(dt.timezone.utc)
    momento = util.agora_iso()
    mudancas = []
    liberar = []
    for s in shorts:
        info = reais.get(s["id"])
        estado = estado_real(info, agora)
        s["youtube_real"] = {"estado": estado, "privacidade": (info or {}).get("privacidade"),
                             "publicar_em": (info or {}).get("publicar_em"), "conferido_em": momento}
        antes = "retirado" if s.get("restricao") else "na agenda"
        if estado in ("publico", "agendado") and s.get("restricao"):
            s["restricao_anterior"] = s.pop("restricao")
            s["fora_da_esteira"] = True
            if estado == "agendado":
                s["publicar_em"] = info["publicar_em"]
            mudancas.append({"indice": s["indice"], "id": s["id"], "antes": antes, "agora": estado})
        elif estado in ("privado", "nao_encontrado") and not s.get("restricao"):
            s["restricao"] = ("ficou privado no YouTube (mudado fora da esteira)" if estado == "privado"
                              else "não foi encontrado no YouTube")
            s["retirado_em"] = momento
            s["fora_da_esteira"] = True
            liberar.append(s["id"])
            mudancas.append({"indice": s["indice"], "id": s["id"], "antes": antes, "agora": estado})
        elif estado == "agendado" and info.get("publicar_em") and info["publicar_em"] != s.get("publicar_em"):
            s["publicar_em"] = info["publicar_em"]
            mudancas.append({"indice": s["indice"], "id": s["id"], "antes": "data diferente", "agora": "agendado"})
    projeto.atualizar_status(youtube=status_yt)
    if liberar:
        historico = Historico(canal.caminho_db)
        for vid in liberar:
            historico.cancelar_agendamento_video(vid)
    for m in mudancas:
        projeto.alertar("publicacao", f"Short {m['indice']}: no YouTube está {ESTADOS[m['agora']]} "
                                      f"(a esteira tinha como {m['antes']}). Registro local sincronizado.")
    return mudancas


def sincronizar_canal(canal, youtube) -> dict:
    """Todos os projetos do canal com Shorts no YouTube; um projeto ocupado é pulado e informado."""
    from .contas_publicacao import projetos_do_canal
    from .trava_publicacao import CanalOcupado

    resultado = {"projetos": 0, "mudancas": [], "ocupados": []}
    for p in projetos_do_canal(canal.id):
        if getattr(p, "conta", None) or not any(s.get("id") for s in (p.status.get("youtube") or {}).get("shorts", [])):
            continue
        try:
            mudou = sincronizar_projeto(p, canal, youtube)
        except CanalOcupado:
            resultado["ocupados"].append(p.id)
            continue
        resultado["projetos"] += 1
        resultado["mudancas"] += [{**m, "projeto": p.id} for m in mudou]
    return resultado
