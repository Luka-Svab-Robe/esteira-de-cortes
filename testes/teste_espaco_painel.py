"""Aba Conta → Espaço em disco: rotas só do administrador, com projetos sintéticos."""
import datetime as dt
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_DADOS = tempfile.TemporaryDirectory(prefix="espaco_painel_dados_")
os.environ.setdefault("PLATAFORMA_DADOS", _DADOS.name)

from fastapi import HTTPException

from painel import rotas_espaco, sessao


class EspacoPeloPainel(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="espaco_painel_")
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        (base / "canais" / "canal").mkdir(parents=True)
        self.raiz = base / "projetos"
        self.pasta = self.raiz / "canal" / "live"
        antigo = (dt.datetime.now() - dt.timedelta(days=60)).timestamp()
        for nome, conteudo in (("status.json", b'{"estado":"agendado"}'), ("render/x.mp4", b"r" * 10),
                               ("fonte/live.mp4", b"f" * 20)):
            arquivo = self.pasta / nome
            arquivo.parent.mkdir(parents=True, exist_ok=True)
            arquivo.write_bytes(conteudo)
            os.utime(arquivo, (antigo, antigo))
        p = patch.object(rotas_espaco, "PASTA_PROJETOS", self.raiz)
        p.start()
        self.addCleanup(p.stop)
        sessao._tentativas.clear()
        self.como({"id": 1, "papel": "admin"})

    def como(self, usuario):
        token = sessao.USUARIO.set(usuario)
        self.addCleanup(sessao.USUARIO.reset, token)

    def test_ver_e_limpar_com_o_codigo(self):
        d = rotas_espaco.ver(30)
        self.assertEqual((d["total_bytes"], d["candidatos_bytes"]), (51, 10))
        self.assertTrue(d["codigo"])
        with self.assertRaises(HTTPException) as erro:
            rotas_espaco.limpar({"dias": 30, "codigo": "outro"})
        self.assertEqual(erro.exception.status_code, 409)
        self.assertTrue((self.pasta / "render/x.mp4").exists())
        r = rotas_espaco.limpar({"dias": 30, "codigo": d["codigo"]})
        self.assertEqual((r["removidos"], r["bytes_removidos"]), (1, 10))
        self.assertFalse((self.pasta / "render/x.mp4").exists())
        self.assertTrue((self.pasta / "fonte/live.mp4").exists())
        self.assertEqual(rotas_espaco.ver(30)["codigo"], "")

    def test_membro_nao_ve_nem_limpa(self):
        self.como({"id": 2, "papel": "usuario"})
        for acao in (lambda: rotas_espaco.ver(30), lambda: rotas_espaco.limpar({"dias": 30, "codigo": "x"})):
            with self.assertRaises(HTTPException) as erro:
                acao()
            self.assertEqual(erro.exception.status_code, 403)
        self.assertTrue((self.pasta / "render/x.mp4").exists())

    def test_dias_invalidos(self):
        for dias in (0, -1, "abc", None, 99999):
            with self.subTest(dias), self.assertRaises(HTTPException) as erro:
                rotas_espaco.limpar({"dias": dias, "codigo": "x"})
            self.assertEqual(erro.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
