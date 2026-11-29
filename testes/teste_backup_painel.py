"""Aba Conta → Backup: rotas só do administrador, com instalação sintética e sem rede."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_DADOS = tempfile.TemporaryDirectory(prefix="backup_painel_dados_")
os.environ.setdefault("PLATAFORMA_DADOS", _DADOS.name)

from fastapi import HTTPException

from painel import rotas_backup, sessao


class BackupPeloPainel(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="backup_painel_")
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        canal = self.raiz / "canais" / "canal"
        canal.mkdir(parents=True)
        (canal / "identidade.yaml").write_text("canal: {}\n", encoding="utf-8")
        projeto = self.raiz / "projetos" / "canal" / "live"
        projeto.mkdir(parents=True)
        (projeto / "status.json").write_text('{"estado": "agendado"}', encoding="utf-8")
        (self.raiz / "dados").mkdir()
        for alvo in (patch.object(rotas_backup, "RAIZ", self.raiz),
                     patch.object(rotas_backup.contas, "PASTA_DADOS", self.raiz / "dados")):
            alvo.start()
            self.addCleanup(alvo.stop)
        sessao._tentativas.clear()
        self.como({"id": 1, "papel": "admin"})

    def como(self, usuario):
        token = sessao.USUARIO.set(usuario)
        self.addCleanup(sessao.USUARIO.reset, token)

    def test_criar_listar_e_conferir(self):
        self.assertEqual(rotas_backup.listar(), {"copias": []})
        r = rotas_backup.criar()
        self.assertEqual((r["canais"], r["projetos"], r["copia"]["arquivos"]), (1, 1, 2))
        copias = rotas_backup.listar()["copias"]
        self.assertEqual([c["nome"] for c in copias], [r["copia"]["nome"]])
        self.assertEqual(rotas_backup.conferir(r["copia"]["nome"])["arquivos"], 2)

    def test_membro_nao_ve_nem_cria(self):
        self.como({"id": 2, "papel": "usuario"})
        for acao in (rotas_backup.listar, rotas_backup.criar, lambda: rotas_backup.conferir("registros-2026-01-01_000000")):
            with self.assertRaises(HTTPException) as erro:
                acao()
            self.assertEqual(erro.exception.status_code, 403)
        self.assertFalse((self.raiz / "backups").exists())

    def test_nome_invalido_e_copia_adulterada(self):
        for nome in ("..", "registros-x", "outra-pasta"):
            with self.subTest(nome), self.assertRaises(HTTPException) as erro:
                rotas_backup.conferir(nome)
            self.assertEqual(erro.exception.status_code, 404)
        nome = rotas_backup.criar()["copia"]["nome"]
        (self.raiz / "backups" / nome / "arquivos" / "projetos/canal/live/status.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(HTTPException) as erro:
            rotas_backup.conferir(nome)
        self.assertEqual(erro.exception.status_code, 409)

    def test_producao_em_andamento_vira_409(self):
        (self.raiz / "canais" / "canal" / ".worker.lock").write_text("1", encoding="utf-8")
        with self.assertRaises(HTTPException) as erro:
            rotas_backup.criar()
        self.assertEqual(erro.exception.status_code, 409)

    def test_pastas_estranhas_ficam_fora_da_lista(self):
        (self.raiz / "backups" / "qualquer").mkdir(parents=True)
        (self.raiz / "backups" / "registros-2026-01-01_000000").mkdir()  # sem manifesto
        self.assertEqual(rotas_backup.listar(), {"copias": []})


if __name__ == "__main__":
    unittest.main()
