"""Logs amigáveis em português, no terminal e em arquivo por projeto."""
from __future__ import annotations

import logging
from contextlib import contextmanager
import sys
import threading
from pathlib import Path
from weakref import WeakKeyDictionary

_log = logging.getLogger("esteira")
_arquivos: dict[str, logging.Handler] = {}
_donos: WeakKeyDictionary[threading.Thread, str] = WeakKeyDictionary()
_trava_arquivos = threading.RLock()

SIMBOLOS = {"etapa": "▶", "ok": "✔", "aviso": "⚠", "erro": "✖", "info": "•"}


class _ArquivoPorEmissao(logging.FileHandler):
    """O painel fica aberto por dias; nenhum projeto deve prender seu arquivo no Windows."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            super().emit(record)
        finally:
            # Handler.handle já protege a emissão com seu lock.
            if self.stream is not None:
                self.stream.close()
                self.stream = None


class _DaThread(logging.Filter):
    def __init__(self, chave: str):
        super().__init__()
        self.chave = chave

    def filter(self, record: logging.LogRecord) -> bool:
        with _trava_arquivos:
            return _donos.get(threading.current_thread()) == self.chave


def _limpar_arquivos() -> None:
    """Chamado sob a trava; assinaturas de threads encerradas não acumulam handlers."""
    for thread in list(_donos):
        if not thread.is_alive():
            del _donos[thread]
    ativos = set(_donos.values())
    for chave in list(_arquivos):
        if chave not in ativos:
            manipulador = _arquivos.pop(chave)
            _log.removeHandler(manipulador)
            manipulador.close()


def preparar_console() -> None:
    """Evita erros de acentuação/símbolos em consoles Windows antigos."""
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass


def configurar(nivel: int = logging.INFO) -> None:
    if any(isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler) for h in _log.handlers):
        return
    preparar_console()
    manipulador = logging.StreamHandler(sys.stdout)
    manipulador.setFormatter(logging.Formatter("%(message)s"))
    _log.addHandler(manipulador)
    _log.setLevel(nivel)
    _log.propagate = False


@contextmanager
def console_em(fluxo):
    """Redireciona mensagens de uma CLI para não misturá-las à saída JSON."""
    configurar()
    manipuladores = [(h, h.stream) for h in _log.handlers
                     if isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler)]
    try:
        for h, _ in manipuladores:
            h.setStream(fluxo)
        yield
    finally:
        for h, anterior in manipuladores:
            h.setStream(anterior)


def anexar_arquivo(caminho: Path) -> None:
    configurar()
    chave = str(caminho.resolve())
    with _trava_arquivos:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        # Um job por thread: o projeto substitui também a cópia do log do worker.
        _donos[threading.current_thread()] = chave
        _limpar_arquivos()
        if chave not in _arquivos:
            manipulador = _ArquivoPorEmissao(caminho, encoding="utf-8", delay=True)
            manipulador.addFilter(_DaThread(chave))
            manipulador.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
            _log.addHandler(manipulador)
            _arquivos[chave] = manipulador


def remover_arquivo(caminho: Path) -> None:
    chave = str(caminho.resolve())
    with _trava_arquivos:
        thread = threading.current_thread()
        if _donos.get(thread) == chave:
            del _donos[thread]
        _limpar_arquivos()


def etapa(msg: str) -> None:
    configurar()
    _log.info(f"\n{SIMBOLOS['etapa']} {msg}")


def ok(msg: str) -> None:
    configurar()
    _log.info(f"  {SIMBOLOS['ok']} {msg}")


def info(msg: str) -> None:
    configurar()
    _log.info(f"  {SIMBOLOS['info']} {msg}")


def aviso(msg: str) -> None:
    configurar()
    _log.warning(f"  {SIMBOLOS['aviso']} {msg}")


def erro(msg: str) -> None:
    configurar()
    _log.error(f"  {SIMBOLOS['erro']} {msg}")


def debug(msg: str) -> None:
    configurar()
    _log.debug(msg)
