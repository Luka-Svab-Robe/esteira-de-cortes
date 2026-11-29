"""Exclusão por canal, entre threads e processos, liberada pelo SO após uma queda.

O arquivo fica na pasta existente do canal e nunca é apagado: apagar um arquivo
travado permitiria que outro processo travasse um arquivo diferente no mesmo nome.
"""
from __future__ import annotations

from contextlib import contextmanager
import errno
from functools import wraps
from inspect import signature
import os
from pathlib import Path
import threading


class ErroPublicacao(RuntimeError):
    pass


class CanalOcupado(ErroPublicacao):
    pass


_registro = {}
_registro_lock = threading.Lock()
_locais = threading.local()
_OCUPADO = ("O canal está ocupado com uma operação de publicação. Aguarde o envio "
            "ou a alteração da agenda terminar e tente novamente.")


def _travar_arquivo(arquivo):
    if os.name == "nt":
        import msvcrt

        arquivo.seek(0)
        msvcrt.locking(arquivo.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(arquivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _liberar_arquivo(arquivo):
    if os.name == "nt":
        import msvcrt

        arquivo.seek(0)
        msvcrt.locking(arquivo.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(arquivo.fileno(), fcntl.LOCK_UN)


@contextmanager
def trava_publicacao(canal, *, nome_arquivo=".publicacao.lock", reentrante=True):
    """Recusa imediatamente outra operação no canal; admite chamadas na mesma thread."""
    caminho = Path(canal.pasta).resolve() / nome_arquivo
    chave = os.path.normcase(str(caminho))
    with _registro_lock:
        trava = _registro.setdefault(chave, threading.RLock())
    if not trava.acquire(blocking=False):
        raise CanalOcupado(_OCUPADO)
    try:
        ativas = getattr(_locais, "ativas", None)
        if ativas is None:
            ativas = _locais.ativas = set()
        if chave in ativas:
            if not reentrante:
                raise CanalOcupado(_OCUPADO)
            yield
            return
        try:
            arquivo = caminho.open("a+b")
        except OSError as exc:
            raise ErroPublicacao("Não consegui abrir a trava de publicação deste canal.") from exc
        with arquivo:
            # A trava de um byte do Windows precisa de um byte existente.
            if os.fstat(arquivo.fileno()).st_size == 0:
                arquivo.write(b"\0")
                arquivo.flush()
            try:
                _travar_arquivo(arquivo)
            except OSError as exc:
                if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise CanalOcupado(_OCUPADO) from exc
                raise ErroPublicacao("Não consegui obter a trava de publicação deste canal.") from exc
            ativas.add(chave)
            try:
                yield
            finally:
                ativas.remove(chave)
                _liberar_arquivo(arquivo)
    finally:
        trava.release()


def exclusiva_por_canal(funcao):
    """Protege entradas públicas com argumento `canal`, inclusive quando passado por nome."""
    parametros = signature(funcao)

    @wraps(funcao)
    def protegida(*args, **kwargs):
        canal = parametros.bind(*args, **kwargs).arguments["canal"]
        with trava_publicacao(canal):
            return funcao(*args, **kwargs)

    return protegida
