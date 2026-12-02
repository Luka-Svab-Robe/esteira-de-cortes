"""B10 — backup operacional dos registros, com uma instalação inteiramente sintética."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from esteira import backup_operacional as bo
from esteira.trava_publicacao import ErroPublicacao, trava_publicacao


class BackupOperacional(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="backup_operacional_")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.raiz = self.base / "instalacao"
        canal = self.raiz / "canais" / "canal"
        self.gravar(canal / "identidade.yaml", "canal:\n  nome: Canal\n")
        self.gravar(canal / "fontes.yaml", "fontes: []\n")
        self.gravar(canal / "credenciais" / "youtube_token.json", '{"token": "segredo"}')
        self.gravar(self.raiz / "canais" / "sem_identidade" / "fontes.yaml", "fontes: []\n")
        self.gravar(self.raiz / ".env", "ANTHROPIC_API_KEY=segredo")
        self.gravar(self.raiz / "dados" / ".chave_plataforma", "chave-secreta")
        projeto = self.raiz / "projetos" / "canal" / "live"
        self.gravar(projeto / "status.json", '{"estado": "agendado"}')
        self.gravar(projeto / "publicacao" / "intencoes.json", '{"short_1": {"estado": "concluido", "id": "v1"}}')
        self.gravar(projeto / "metadados.json", '{"shorts": []}')
        (projeto / "shorts").mkdir(parents=True)
        (projeto / "shorts" / "corte_1.mp4").write_bytes(b"video")
        self.gravar(projeto / "fonte" / "info.json", "{}")
        self.historico = self.banco(canal / "historico.db", "producoes")
        self.contas = self.banco(self.raiz / "dados" / "plataforma.db", "usuarios")

    def gravar(self, caminho, texto):
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(texto, encoding="utf-8")

    def banco(self, caminho, tabela):
        caminho.parent.mkdir(parents=True, exist_ok=True)
        conexao = sqlite3.connect(caminho)
        conexao.execute("PRAGMA journal_mode=WAL")
        conexao.execute(f"CREATE TABLE {tabela} (nome TEXT)")
        conexao.execute(f"INSERT INTO {tabela} VALUES ('registro')")
        conexao.commit()
        self.addCleanup(conexao.close)  # WAL aberto durante a cópia
        return conexao

    def criar(self, destino=None):
        return bo.criar(self.raiz, destino or self.base / "copia", self.raiz / "dados")

    def test_copia_so_registros_sem_midia_nem_segredos(self):
        r = self.criar()
        self.assertEqual((r["canais"], r["projetos"], r["banco_contas"], r["chave_incluida"]), (1, 1, True, False))
        nomes = {a["caminho"] for a in json.loads((self.base / "copia" / "manifesto.json").read_text("utf-8"))["arquivos"]}
        self.assertEqual(nomes, {"canais/canal/identidade.yaml", "canais/canal/fontes.yaml", "canais/canal/historico.db",
                                 "projetos/canal/live/status.json", "projetos/canal/live/metadados.json",
                                 "projetos/canal/live/publicacao/intencoes.json", "dados/plataforma.db"})
        conteudo = b"".join(p.read_bytes() for p in (self.base / "copia").rglob("*") if p.is_file())
        self.assertNotIn(b"segredo", conteudo)
        self.assertNotIn(b"chave-secreta", conteudo)

    def test_logo_e_musicas_do_canal_entram_sem_links_nem_grandes(self):
        canal = self.raiz / "canais" / "canal"
        (canal / "assets" / "previas").mkdir(parents=True)
        (canal / "assets" / "avatar.jpg").write_bytes(b"jpg")
        (canal / "assets" / "previas" / "centro.png").write_bytes(b"png")
        (canal / "trilhas").mkdir()
        (canal / "trilhas" / "synthwave noturna.mp3").write_bytes(b"mp3")
        (canal / "trilhas" / "LEIA-ME.txt").write_text("leia", encoding="utf-8")
        (canal / "trilhas" / "clipe.mp4").write_bytes(b"video")  # vídeo não é identidade do canal
        (canal / "trilhas" / "grande.mp3").write_bytes(b"x" * 11)
        os.link(canal / "assets" / "avatar.jpg", canal / "assets" / "vinculo.jpg")  # vínculo físico: pulado
        with patch.object(bo, "LIMITE_ARQUIVO_CANAL", 10):
            self.criar()
        nomes = {a["caminho"] for a in json.loads((self.base / "copia" / "manifesto.json").read_text("utf-8"))["arquivos"]}
        extras = {n for n in nomes if "/assets/" in n or "/trilhas/" in n}
        self.assertEqual(extras, {"canais/canal/trilhas/synthwave noturna.mp3", "canais/canal/trilhas/LEIA-ME.txt",
                                  "canais/canal/assets/previas/centro.png"})
        destino = self.base / "restaurado"
        bo.restaurar(self.base / "copia", destino)
        self.assertEqual((destino / "canais/canal/trilhas/synthwave noturna.mp3").read_bytes(), b"mp3")

    def test_conferir_e_restaurar_em_pasta_nova(self):
        self.criar()
        self.assertEqual(bo.conferir(self.base / "copia")["arquivos"], 7)
        destino = self.base / "restaurado"
        bo.restaurar(self.base / "copia", destino)
        self.assertEqual((destino / "projetos/canal/live/publicacao/intencoes.json").read_text("utf-8"),
                         '{"short_1": {"estado": "concluido", "id": "v1"}}')
        with closing(sqlite3.connect(destino / "canais/canal/historico.db")) as db:
            self.assertEqual(db.execute("SELECT nome FROM producoes").fetchall(), [("registro",)])
        with self.assertRaisesRegex(ValueError, "pasta nova"):
            bo.restaurar(self.base / "copia", destino)

    def test_copia_adulterada_nao_confere(self):
        self.criar()
        (self.base / "copia" / "arquivos" / "projetos/canal/live/status.json").write_text('{"estado":"x"}', "utf-8")
        with self.assertRaisesRegex(ValueError, "integridade"):
            bo.conferir(self.base / "copia")

    def test_producao_em_andamento_ou_canal_ocupado_recusa(self):
        marca = self.raiz / "canais" / "canal" / ".worker.lock"
        marca.write_text("1", encoding="utf-8")
        with self.assertRaisesRegex(ErroPublicacao, "produção em andamento"):
            self.criar()
        marca.unlink()
        pronto, liberar = threading.Event(), threading.Event()

        def segurar():
            with trava_publicacao(SimpleNamespace(pasta=self.raiz / "canais" / "canal")):
                pronto.set()
                liberar.wait(5)

        t = threading.Thread(target=segurar)
        t.start()
        pronto.wait(5)
        try:
            with self.assertRaisesRegex(ErroPublicacao, "operação em andamento"):
                self.criar()
        finally:
            liberar.set()
            t.join(5)
        self.assertFalse((self.base / "copia").exists())
        self.assertTrue(self.criar()["arquivos"])

    def test_destino_existente_nao_e_sobrescrito(self):
        (self.base / "copia").mkdir()
        with self.assertRaisesRegex(ValueError, "pasta nova"):
            self.criar()

    def test_destino_padrao_fica_em_backups(self):
        import datetime as dt
        caminho = bo.destino_padrao(self.raiz, dt.datetime(2026, 11, 29, 10, 5, 3))
        self.assertEqual(caminho, self.raiz / "backups" / "registros-2026-11-29_100503")


if __name__ == "__main__":
    unittest.main()
