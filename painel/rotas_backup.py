"""Aba Conta → Backup (só administrador): criar e conferir cópias dos registros da instalação.

A cópia reúne dados de todas as contas e canais, por isso só o administrador a vê. Restaurar não tem botão:
é feito em pasta nova, com o painel parado, a pedido explícito (python esteira.py backup restaurar …).
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path
import re

from fastapi import APIRouter, HTTPException

from esteira import util
from esteira.config import RAIZ
from painel import contas, sessao

router = APIRouter()
_NOME = re.compile(r"registros-\d{4}-\d{2}-\d{2}_\d{6}")


def _pasta() -> Path:
    return RAIZ / "backups"


def _resumo(pasta: Path) -> dict | None:
    manifesto = util.ler_json(pasta / "manifesto.json", None)
    if not _NOME.fullmatch(pasta.name) or pasta.is_symlink() or not isinstance(manifesto, dict):
        return None
    arquivos = manifesto.get("arquivos") if isinstance(manifesto.get("arquivos"), list) else []
    return {"nome": pasta.name, "arquivos": len(arquivos),
            "bytes": sum(a.get("bytes", 0) for a in arquivos if isinstance(a, dict) and type(a.get("bytes")) is int),
            "criado_em": dt.datetime.fromtimestamp((pasta / "manifesto.json").stat().st_mtime, dt.timezone.utc).isoformat()}


@router.get("/api/backups")
def listar():
    sessao.exigir_admin()
    if not _pasta().is_dir():
        return {"copias": []}
    copias = [r for r in (_resumo(p) for p in _pasta().iterdir() if p.is_dir()) if r]
    return {"copias": sorted(copias, key=lambda c: c["nome"], reverse=True)}


@router.post("/api/backups")
def criar():
    from esteira import backup_operacional as bo
    from esteira.trava_publicacao import ErroPublicacao

    sessao.exigir_admin()
    sessao.registrar_tentativa(f"backup|{sessao.usuario_atual()['id']}", limite=6, janela=600,
                               mensagem="Muitas cópias seguidas; espere alguns minutos.")
    destino = bo.destino_padrao(RAIZ)
    try:
        r = bo.criar(RAIZ, destino, contas.PASTA_DADOS)
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None
    except ValueError as exc:
        raise HTTPException(400, {"mensagem": str(exc)}) from None
    except Exception:
        raise HTTPException(500, {"mensagem": "Não consegui criar a cópia. Confira o espaço em disco e tente de novo."}) from None
    return {"ok": True, "copia": _resumo(destino), "canais": r["canais"], "projetos": r["projetos"],
            "banco_contas": r["banco_contas"]}


@router.post("/api/backups/{nome}/conferir")
def conferir(nome: str):
    from esteira import backup_operacional as bo

    sessao.exigir_admin()
    pasta = _pasta() / nome
    if not _NOME.fullmatch(nome) or not pasta.is_dir() or pasta.is_symlink():
        raise HTTPException(404, {"mensagem": "Cópia não encontrada."})
    try:
        r = bo.conferir(pasta)
    except ValueError as exc:
        raise HTTPException(409, {"mensagem": f"A cópia não passou na conferência: {exc}"}) from None
    return {"ok": True, "arquivos": r["arquivos"]}
