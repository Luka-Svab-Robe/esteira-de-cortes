"""Atualizações concorrentes da automação não perdem pausa ou pendência de outro canal."""
import multiprocessing
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from esteira import automacao, util


def _gravar(pasta, canal, dados, iniciou, leu=None, liberar=None):
    automacao.PASTA_AUTOMACAO = Path(pasta)
    original = automacao._estado
    def leitura_lenta():
        estado = original()
        leu.set()
        if not liberar.wait(10):
            raise RuntimeError("leitura fictícia não liberada")
        return estado
    iniciou.set()
    if leu is None:
        automacao._salvar_estado(canal, **dados)
    else:
        with patch.object(automacao, "_estado", side_effect=leitura_lenta):
            automacao._salvar_estado(canal, **dados)


class EstadoAutomacao(unittest.TestCase):
    def test_worker_e_pausa_em_processos_distintos_preservam_as_duas_mudancas(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "estado.json"
            util.salvar_json(arquivo, {"ana": {"ativo": True}, "bia": {"ativo": True}})
            ctx = multiprocessing.get_context("spawn")
            inicio1, inicio2, leu, liberar = [ctx.Event() for _ in range(4)]
            worker = ctx.Process(target=_gravar, args=(pasta, "ana", {"pendencia_contexto": "Configure Conexões"}, inicio1, leu, liberar))
            pausa = ctx.Process(target=_gravar, args=(pasta, "bia", {"ativo": False}, inicio2))
            worker.start()
            try:
                self.assertTrue(leu.wait(10))
                pausa.start()
                self.assertTrue(inicio2.wait(10))
                pausa.join(0.3)
                liberar.set()
                for p in (worker, pausa):
                    p.join(10)
                    self.assertFalse(p.is_alive())
                    self.assertEqual(p.exitcode, 0)
                estado = util.ler_json(arquivo)
                self.assertFalse(estado["bia"]["ativo"], "início de worker desfez a pausa de outro canal")
                self.assertEqual(estado["ana"]["pendencia_contexto"], "Configure Conexões")
                self.assertTrue(estado["ana"]["ativo"])
            finally:
                liberar.set()
                for p in (worker, pausa):
                    if p.pid:
                        p.join(2)
                        if p.is_alive():
                            p.terminate()
                            p.join(5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
