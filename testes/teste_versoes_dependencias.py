"""B06 — conjunto validado, atualização com reversão e reversão manual, com pip e testes substituídos."""
import datetime as dt
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from esteira import versoes_dependencias as vd


class PipFalso:
    """Guarda os pacotes 'instalados' e responde a freeze/install como o pip faria."""

    def __init__(self, instalados, novas=None, falhar_upgrade=False):
        self.instalados = dict(instalados)
        self.novas = novas or {}
        self.falhar_upgrade = falhar_upgrade
        self.comandos = []

    def __call__(self, comando, **kw):
        comando = [str(c) for c in comando]
        self.comandos.append(comando[1:])
        if comando[1:4] == ["-m", "pip", "freeze"]:
            saida = "-e git+https://exemplo.invalid/x#egg=x\n" + "".join(f"{n}=={v}\n" for n, v in self.instalados.items())
            return subprocess.CompletedProcess(comando, 0, saida, "")
        if comando[1:4] == ["-m", "pip", "install"]:
            if "--upgrade" in comando:
                if self.falhar_upgrade:
                    return subprocess.CompletedProcess(comando, 1, "", "")
                self.instalados.update(self.novas)
            else:
                self.instalados.update(vd.ler(Path(comando[-1]).read_text(encoding="utf-8")))
            return subprocess.CompletedProcess(comando, 0, "", "")
        raise AssertionError(f"comando inesperado: {comando}")


class VersoesDependencias(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="versoes_dep_")
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        for nome, valor in (("ARQUIVO_VALIDADO", base / "instalador" / "versoes-validadas.txt"),
                            ("PASTA_HISTORICO", base / "logs" / "dependencias")):
            p = patch.object(vd, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        self.agora = dt.datetime(2026, 11, 29, 15, 0, 0)

    def test_registrar_so_com_testes_passando(self):
        pip = PipFalso({"FastAPI": "0.165.0", "yt_dlp": "2026.11.23"})
        r = vd.registrar("py", pip, executar_testes=lambda *a: False, agora=self.agora)
        self.assertFalse(r["registrado"])
        self.assertFalse(vd.ARQUIVO_VALIDADO.exists())
        r = vd.registrar("py", pip, executar_testes=lambda *a: True, agora=self.agora)
        self.assertEqual(r["pacotes"], 2)
        self.assertEqual(vd.ler(vd.ARQUIVO_VALIDADO.read_text("utf-8")), {"fastapi": "0.165.0", "yt-dlp": "2026.11.23"})

    def test_conferir_mostra_diferencas(self):
        self.assertFalse(vd.conferir("py", PipFalso({}))["validado"])
        pip = PipFalso({"a": "1", "b": "2"})
        vd.registrar("py", pip, executar_testes=lambda *a: True, agora=self.agora)
        self.assertTrue(vd.conferir("py", pip)["igual"])
        pip.instalados.update(b="3", c="1")
        self.assertEqual(vd.conferir("py", pip)["diferencas"], [
            {"pacote": "b", "instalada": "3", "validada": "2"}, {"pacote": "c", "instalada": "1", "validada": None}])

    def test_atualizar_com_testes_ok_mantem_versoes_novas(self):
        pip = PipFalso({"a": "1"}, novas={"a": "2"})
        r = vd.atualizar("py", pip, executar_testes=lambda *a: True, agora=self.agora)
        self.assertEqual((r["atualizado"], pip.instalados), (True, {"a": "2"}))
        self.assertEqual(vd.ler(Path(r["anterior"]).read_text("utf-8")), {"a": "1"})

    def test_testes_falhando_voltam_as_versoes_anteriores(self):
        pip = PipFalso({"a": "1", "b": "5"}, novas={"a": "2", "novo": "1"})
        r = vd.atualizar("py", pip, executar_testes=lambda *a: False, agora=self.agora)
        self.assertFalse(r["atualizado"])
        self.assertTrue(r["revertido"], r)
        self.assertEqual((pip.instalados["a"], pip.instalados["b"]), ("1", "5"))
        self.assertIn("testes", r["motivo"])

    def test_instalacao_falhando_tambem_reverte(self):
        pip = PipFalso({"a": "1"}, falhar_upgrade=True)
        r = vd.atualizar("py", pip, executar_testes=lambda *a: True, agora=self.agora)
        self.assertEqual((r["atualizado"], r["revertido"], pip.instalados), (False, True, {"a": "1"}))

    def test_reverter_para_o_validado(self):
        with self.assertRaisesRegex(ValueError, "conjunto validado"):
            vd.reverter("py", PipFalso({}))
        pip = PipFalso({"a": "1"})
        vd.registrar("py", pip, executar_testes=lambda *a: True, agora=self.agora)
        pip.instalados["a"] = "9"
        r = vd.reverter("py", pip, agora=self.agora)
        self.assertEqual((r["revertido"], pip.instalados["a"]), (True, "1"))
        self.assertEqual(vd.ler(Path(r["anterior"]).read_text("utf-8")), {"a": "9"}, "guarda o estado antes de reverter")

    def test_leitura_ignora_editaveis_links_e_comentarios(self):
        self.assertEqual(vd.ler("# x\n-e .\npacote @ file:///tmp/p.whl\nOk_Pkg==1.0\n"), {"ok-pkg": "1.0"})


if __name__ == "__main__":
    unittest.main()
