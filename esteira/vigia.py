"""Vigia dos agendados enquanto o painel está aberto, independente de produzir lives."""
from contextlib import contextmanager
import threading

from . import log
from .canal import Canal
from .modulos import restricoes_youtube
from .modulos.m6_publicacao import recuperar_canal

INTERVALO_SEGUNDOS = 600


def ciclo():
    for canal_id in Canal.listar():
        try:
            canal = Canal.carregar(canal_id)
            recuperar_canal(canal)
            if canal.editorial.get("tipo_canal") == "cortes" and restricoes_youtube.proximo_a_publicar(canal):
                restricoes_youtube.conferir(canal)
        except Exception as exc:
            log.aviso(f"Vigia de {canal_id}: consulta pendente ({type(exc).__name__}).")


@contextmanager
def em_segundo_plano():
    parar = threading.Event()

    def executar():
        while not parar.is_set():
            ciclo()
            parar.wait(INTERVALO_SEGUNDOS)

    thread = threading.Thread(target=executar, daemon=True, name="vigia-agendados")
    thread.start()
    try:
        yield
    finally:
        parar.set()
        thread.join(timeout=2)
