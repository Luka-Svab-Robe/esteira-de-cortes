"""Aquisição do worker não tem janela entre checar e criar a marca."""
import multiprocessing
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from esteira import automacao


def _segurar(pasta, pronto):
    with automacao.Trava(SimpleNamespace(pasta=Path(pasta))):
        pronto.set()
        time.sleep(30)


class TravaWorker(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.canal = SimpleNamespace(pasta=Path(self.tmp.name))

    def test_segundo_worker_recusado_antes_de_primeiro_gravar_marca(self):
        pronto, liberar = threading.Event(), threading.Event()
        escrever = Path.write_text
        erros = []

        def marca_lenta(caminho, *args, **kwargs):
            if caminho.name == ".worker.lock" and threading.current_thread().name == "primeiro-worker":
                pronto.set()
                if not liberar.wait(10):
                    raise AssertionError("marca não foi liberada")
            return escrever(caminho, *args, **kwargs)

        def executar():
            try:
                with automacao.Trava(self.canal):
                    pass
            except BaseException as exc:
                erros.append(exc)

        with patch.object(Path, "write_text", marca_lenta):
            thread = threading.Thread(target=executar, name="primeiro-worker")
            thread.start()
            try:
                self.assertTrue(pronto.wait(10))
                with self.assertRaisesRegex(RuntimeError, "worker|ocupado"):
                    with automacao.Trava(self.canal):
                        self.fail("dois workers entraram no mesmo canal")
            finally:
                liberar.set()
                thread.join(10)
        self.assertFalse(thread.is_alive())
        self.assertEqual(erros, [])
        self.assertFalse((self.canal.pasta / ".worker.lock").exists())

    def test_processo_vivo_com_marca_antiga_continua_exclusivo_e_queda_libera(self):
        ctx = multiprocessing.get_context("spawn")
        pronto = ctx.Event()
        processo = ctx.Process(target=_segurar, args=(str(self.canal.pasta), pronto))
        processo.start()
        try:
            self.assertTrue(pronto.wait(10))
            marca = self.canal.pasta / ".worker.lock"
            antigo = time.time() - 8 * 3600
            os.utime(marca, (antigo, antigo))
            with self.assertRaisesRegex(RuntimeError, "worker|ocupado"):
                with automacao.Trava(self.canal):
                    self.fail("trabalho vivo expirou pela idade da marca")
        finally:
            processo.terminate()
            processo.join(10)
        self.assertFalse(processo.is_alive())
        # Não sinalizar Event depois de terminate: semáforos podem ficar adquiridos no Windows.
        with automacao.Trava(self.canal):
            self.assertTrue((self.canal.pasta / ".worker.lock").exists())
        self.assertFalse((self.canal.pasta / ".worker.lock").exists())

    def test_erro_ao_gravar_marca_libera_trava_e_erro_do_trabalho_remove_marca(self):
        with patch.object(Path, "write_text", side_effect=OSError("falha sintética")):
            with self.assertRaises(OSError):
                with automacao.Trava(self.canal):
                    pass
        with self.assertRaisesRegex(ValueError, "trabalho"):
            with automacao.Trava(self.canal):
                raise ValueError("trabalho falhou")
        with automacao.Trava(self.canal):
            pass
        self.assertFalse((self.canal.pasta / ".worker.lock").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
