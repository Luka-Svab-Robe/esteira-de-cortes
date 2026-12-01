"""Cópia verificável de registros selecionados; não descobre dados da instalação.

O chamador mantém a origem sem alterações entre arquivos. Cada SQLite possui
snapshot consistente próprio, inclusive WAL; não há transação global entre bancos.
"""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import tempfile
import time

_SEGREDOS = {".env", ".chave_plataforma", "credenciais"}
_RESERVADOS = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
               *(f"lpt{i}" for i in range(1, 10))}
_EXTENSOES = {".json", ".yaml", ".yml", ".txt", ".db",
              # identidade visual e músicas do canal (assets/ e trilhas/): pequenas e não se refazem a partir da live
              ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ttf", ".otf", ".mp3", ".wav", ".ogg", ".m4a", ".flac"}


def _nome(nome: str) -> str:
    if not isinstance(nome, str) or not nome:
        raise ValueError("Caminho de registro inválido.")
    partes = nome.split("/")
    for parte in partes:
        if (parte in ("", ".", "..") or parte.casefold() in _SEGREDOS
                or parte.endswith((".", " ")) or any(ord(c) < 32 or c in '\\:<>"|?*' for c in parte)
                or parte.split(".")[0].casefold() in _RESERVADOS):
            raise ValueError("Caminho não permitido na cópia de registros.")
    if Path(nome).suffix.casefold() not in _EXTENSOES:
        raise ValueError("Tipo de arquivo não permitido na cópia de registros.")
    return nome


def _nomes(nomes) -> None:
    vistos = set()
    for nome in nomes:
        normal = _nome(nome).casefold()
        if normal in vistos:
            raise ValueError("Registros com caminhos repetidos ou ambíguos.")
        vistos.add(normal)
    for nome in vistos:
        partes = nome.split("/")
        if any("/".join(partes[:i]) in vistos for i in range(1, len(partes))):
            raise ValueError("Um registro foi usado como diretório de outro.")


def _sem_links(caminho: Path) -> None:
    for parte in (caminho, *caminho.parents):
        try:
            info = parte.lstat()
        except FileNotFoundError:
            continue
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
                or (stat.S_ISREG(info.st_mode) and info.st_nlink > 1)):
            raise ValueError("Links, vínculos físicos e junções não são permitidos na cópia ou restauração.")


def _novo(destino: Path) -> Path:
    destino = Path(os.path.abspath(destino))
    _sem_links(destino)
    if destino.exists():
        raise ValueError("Escolha uma pasta nova; nenhum destino existente será sobrescrito.")
    return destino


def _hash(arquivo: Path) -> str:
    resumo = hashlib.sha256()
    with arquivo.open("rb") as entrada:
        for bloco in iter(lambda: entrada.read(1024 * 1024), b""):
            resumo.update(bloco)
    return resumo.hexdigest()


def _copiar(entrada: Path, saida: Path) -> None:
    saida.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with entrada.open("rb") as fonte, saida.open("xb") as alvo:
        os.chmod(saida, 0o600)
        shutil.copyfileobj(fonte, alvo)


def _banco(entrada: Path, saida: Path) -> None:
    saida.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with saida.open("xb"):
        pass
    os.chmod(saida, 0o600)
    limite = time.monotonic() + 30

    def progresso(_estado, _restante, _total):
        if time.monotonic() > limite:
            raise ValueError("O banco permaneceu ocupado; repita com a origem parada.")

    try:
        with closing(sqlite3.connect(entrada.as_uri() + "?mode=ro", uri=True, timeout=5)) as fonte, \
                closing(sqlite3.connect(saida)) as alvo:
            fonte.backup(alvo, pages=256, progress=progresso, sleep=0.05)
            if alvo.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("O banco copiado não passou na verificação de integridade.")
    except sqlite3.Error:
        raise ValueError("Não foi possível copiar um banco SQLite íntegro.") from None


def criar_copia(arquivos: dict[str, Path], destino: Path) -> dict:
    """Copia apenas registros explicitamente selecionados, sem incluir a chave."""
    if not arquivos:
        raise ValueError("Selecione pelo menos um registro para copiar.")
    _nomes(arquivos)
    destino = _novo(destino)
    fontes = {}
    for nome, caminho in arquivos.items():
        caminho = Path(os.path.abspath(caminho))
        # A unidade pode conter dois-pontos; componentes com fluxos NTFS não.
        if any(":" in parte for parte in caminho.parts[1:]):
            raise ValueError("Fluxos alternativos não são permitidos na origem da cópia.")
        _sem_links(caminho)
        # No Windows, resolve também expande aliases 8.3 antes da exclusão.
        caminho = caminho.resolve(strict=True)
        if any(parte.casefold() in _SEGREDOS for parte in caminho.parts):
            raise ValueError("Credenciais, ambiente e chave de cifra ficam fora desta cópia.")
        if not caminho.is_file():
            raise ValueError("Um registro selecionado não é um arquivo disponível.")
        if caminho == destino or destino in caminho.parents:
            raise ValueError("A cópia deve ficar separada dos registros de origem.")
        if (caminho.suffix.casefold() == ".db") != (Path(nome).suffix.casefold() == ".db"):
            raise ValueError("Preserve o tipo de banco no nome do registro.")
        fontes[nome] = caminho
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".copia-", dir=destino.parent) as tmp:
        etapa = Path(tmp)
        manifesto = {"versao": 1, "chave_incluida": False, "arquivos": []}
        for nome, fonte in sorted(fontes.items()):
            saida = etapa / "arquivos" / nome
            (_banco if fonte.suffix.casefold() == ".db" else _copiar)(fonte, saida)
            manifesto["arquivos"].append({"caminho": nome, "bytes": saida.stat().st_size,
                                           "sha256": _hash(saida)})
        arquivo_manifesto = etapa / "manifesto.json"
        arquivo_manifesto.write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")
        os.chmod(arquivo_manifesto, 0o600)
        # copytree recusa inclusive pasta vazia existente, sem sobrescrita entre processos.
        shutil.copytree(etapa, destino)
    return {"arquivos": len(manifesto["arquivos"]), "chave_incluida": False}


def restaurar_copia(copia: Path, destino: Path) -> dict:
    """Confere todos os registros antes de criar um destino novo e isolado."""
    copia = Path(os.path.abspath(copia))
    _sem_links(copia / "manifesto.json")
    destino = _novo(destino)
    if destino == copia or copia in destino.parents or destino in copia.parents:
        raise ValueError("Restaure em pasta separada da cópia.")
    try:
        manifesto = json.loads((copia / "manifesto.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError("Manifesto de recuperação ausente ou inválido.") from None
    if (not isinstance(manifesto, dict) or manifesto.get("versao") != 1
            or manifesto.get("chave_incluida") is not False
            or not isinstance(manifesto.get("arquivos"), list) or not manifesto["arquivos"]):
        raise ValueError("Formato de cópia não reconhecido.")
    registros = manifesto["arquivos"]
    if not all(isinstance(r, dict) and isinstance(r.get("caminho"), str)
               and type(r.get("bytes")) is int and r["bytes"] >= 0
               and isinstance(r.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", r["sha256"])
               for r in registros):
        raise ValueError("Lista de registros inválida no manifesto.")
    _nomes(r["caminho"] for r in registros)
    for r in registros:
        arquivo = copia / "arquivos" / r["caminho"]
        _sem_links(arquivo)
        if not arquivo.is_file() or arquivo.stat().st_size != r["bytes"] or _hash(arquivo) != r["sha256"]:
            raise ValueError("A integridade de um registro não confere com o manifesto.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".restauracao-", dir=destino.parent) as tmp:
        etapa = Path(tmp)
        for r in registros:
            entrada = copia / "arquivos" / r["caminho"]
            _sem_links(entrada)
            saida = etapa / r["caminho"]
            _copiar(entrada, saida)
            if saida.stat().st_size != r["bytes"] or _hash(saida) != r["sha256"]:
                raise ValueError("A cópia mudou durante a restauração; destino não criado.")
        shutil.copytree(etapa, destino)
    return {"arquivos": len(registros), "chave_incluida": False}
