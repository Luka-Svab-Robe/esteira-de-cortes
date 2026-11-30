"""Aba Conta → Espaço em disco (só administrador): quanto os projetos ocupam e limpeza dos intermediários antigos.

A limpeza usa o código da prévia mostrada: se a lista mudou, nada é apagado. Fontes, vídeos finais e registros
nunca entram; cada arquivo é reconferido sob a trava do canal (esteira/espaco.py)."""
from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException

from esteira.config import PASTA_PROJETOS
from painel import sessao

router = APIRouter()


def _dias(valor) -> int:
    try:
        dias = int(valor)
    except (TypeError, ValueError):
        raise HTTPException(400, {"mensagem": "Informe a idade mínima em dias."}) from None
    if not 1 <= dias <= 3650:
        raise HTTPException(400, {"mensagem": "Use de 1 a 3650 dias."})
    return dias


@router.get("/api/espaco")
def ver(dias: int = 30):
    from esteira.espaco import codigo_limpeza, inventariar

    sessao.exigir_admin()
    dados = inventariar(PASTA_PROJETOS, None, _dias(dias))
    projetos = sorted(({"projeto": p["projeto"], "estado": p["estado"], "total_bytes": p["total_bytes"],
                        "candidatos_bytes": p["candidatos_bytes"], "candidatos": len(p["candidatos"])}
                       for p in dados["projetos"]), key=lambda p: p["total_bytes"], reverse=True)
    return {"dias": dados["retencao_dias"], "total_bytes": dados["total_bytes"],
            "candidatos_bytes": dados["candidatos_bytes"], "codigo": codigo_limpeza(dados), "projetos": projetos}


@router.post("/api/espaco/limpar")
def limpar(corpo: dict = Body(...)):
    from esteira.espaco import limpar as limpar_intermediarios

    sessao.exigir_admin()
    sessao.registrar_tentativa(f"limpeza|{sessao.usuario_atual()['id']}", limite=6, janela=600)
    try:
        return {"ok": True, **limpar_intermediarios(PASTA_PROJETOS, None, _dias(corpo.get("dias")),
                                                     str(corpo.get("codigo") or "")[:40])}
    except ValueError as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None
