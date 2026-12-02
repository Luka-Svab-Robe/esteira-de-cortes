"""Backup de registros e recuperação exclusivamente com dados temporários."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class Backup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name)
        self.origem = self.raiz / "origem"
        self.origem.mkdir()
        self.copia = self.raiz / "copia"
        self.destino = self.raiz / "restaurado"

    def arquivo(self, nome, conteudo=b'{"estado":"publicacao_incerta"}'):
        arquivo = self.origem / nome
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_bytes(conteudo)
        return arquivo

    def test_recupera_registros_sem_origem_e_preserva_resultado_incerto(self):
        from esteira.backup import criar_copia, restaurar_copia

        nomes = ["canais/teste/identidade.yaml", "projetos/teste/live/status.json",
                 "projetos/teste/live/publicacao/intencoes.json"]
        arquivos = {nome: self.arquivo(nome) for nome in nomes}
        criar_copia(arquivos, self.copia)
        for arquivo in arquivos.values():
            arquivo.unlink()
        relatorio = restaurar_copia(self.copia, self.destino)
        self.assertEqual(relatorio["arquivos"], 3)
        for nome in nomes:
            self.assertEqual((self.destino / nome).read_bytes(), b'{"estado":"publicacao_incerta"}')

    def test_sqlite_inclui_wal_confirmado_sem_precisar_fechar_origem(self):
        from esteira.backup import criar_copia, restaurar_copia

        banco = self.origem / "plataforma.db"
        con = sqlite3.connect(banco)
        self.addCleanup(con.close)
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA wal_autocheckpoint=0")
        con.execute("CREATE TABLE conexoes (valor TEXT)")
        con.execute("INSERT INTO conexoes VALUES ('conexao-cifrada-ficticia')")
        con.commit()
        self.assertTrue(Path(str(banco) + "-wal").exists())
        criar_copia({"dados/plataforma.db": banco}, self.copia)
        restaurar_copia(self.copia, self.destino)
        recuperado = sqlite3.connect(self.destino / "dados/plataforma.db")
        try:
            self.assertEqual(recuperado.execute("SELECT valor FROM conexoes").fetchone()[0],
                             "conexao-cifrada-ficticia")
            self.assertEqual(recuperado.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        finally:
            recuperado.close()

    def test_rejeita_nomes_perigosos_segredos_e_colisoes_antes_de_gravar(self):
        from esteira.backup import criar_copia

        arquivo = self.arquivo("registro.json")
        for nome in ("../fora.json", "/absoluto.json", "C:/fora.json", "a\\fora.json",
                     "a/./b.json", "a//b.json", "dados/.chave_plataforma", ".env",
                     "canais/teste/credenciais/token.json", "credenciais/client_secret.json",
                     "a/NUL.json", "a/nome. ", "a/token.json:fluxo"):
            with self.subTest(nome=nome), self.assertRaises(ValueError):
                criar_copia({nome: arquivo}, self.copia)
            self.assertFalse(self.copia.exists())
        with self.assertRaises(ValueError):
            criar_copia({"a/Status.json": arquivo, "a/status.json": arquivo}, self.copia)

    def test_nao_disfarca_segredo_pelo_nome_de_destino(self):
        from esteira.backup import criar_copia

        for nome in (".env", "dados/.chave_plataforma", "credenciais/token.json"):
            arquivo = self.arquivo(nome, b"segredo-ficticio")
            with self.subTest(nome=nome), self.assertRaises(ValueError):
                criar_copia({"registro.json": arquivo}, self.copia)

    @unittest.skipUnless(os.name == "nt", "Aliases 8.3 são específicos do Windows")
    def test_nome_curto_windows_nao_contorna_exclusao_da_chave_e_credenciais(self):
        import ctypes
        from esteira.backup import criar_copia

        for nome in ("dados/.chave_plataforma", "credenciais/token.json"):
            arquivo = self.arquivo(nome, b"segredo-ficticio")
            buffer = ctypes.create_unicode_buffer(32768)
            tamanho = ctypes.windll.kernel32.GetShortPathNameW(str(arquivo), buffer, len(buffer))
            if not tamanho:
                self.skipTest("Não foi possível obter nome curto no volume temporário")
            curto = Path(buffer.value)
            if any(p.casefold() in {".chave_plataforma", "credenciais"} for p in curto.parts):
                self.skipTest("Volume temporário não gera aliases 8.3 para este caminho")
            self.assertEqual(curto.resolve(strict=True), arquivo.resolve(strict=True))
            with self.subTest(nome=nome), self.assertRaises(ValueError):
                criar_copia({"registro.json": curto}, self.copia)
            self.assertFalse(self.copia.exists())

    @unittest.skipUnless(os.name == "nt", "Fluxos NTFS são específicos do Windows")
    def test_fluxo_ntfs_nao_contorna_exclusao_de_segredos(self):
        from esteira.backup import criar_copia

        for nome in (".env", "dados/.chave_plataforma"):
            arquivo = self.arquivo(nome, b"segredo-ficticio")
            fluxo = Path(str(arquivo) + "::$DATA")
            with self.subTest(nome=nome), self.assertRaises(ValueError):
                criar_copia({"registro.json": fluxo}, self.copia)
            self.assertFalse(self.copia.exists())

    def test_vinculo_fisico_nao_disfarca_arquivo_sensivel(self):
        from esteira.backup import criar_copia

        segredo = self.arquivo("dados/.chave_plataforma", b"segredo-ficticio")
        alias = self.origem / "registro.json"
        try:
            os.link(segredo, alias)
        except OSError:
            self.skipTest("Sistema de arquivos sem suporte a vínculos físicos")
        with self.assertRaises(ValueError):
            criar_copia({"registro.json": alias}, self.copia)
        self.assertFalse(self.copia.exists())

    def test_hash_funciona_sem_file_digest_do_python_311(self):
        from unittest.mock import patch
        from esteira.backup import criar_copia, restaurar_copia

        with patch.object(hashlib, "file_digest", None, create=True):
            criar_copia({"status.json": self.arquivo("status.json")}, self.copia)
            self.assertEqual(restaurar_copia(self.copia, self.destino)["arquivos"], 1)

    @unittest.skipUnless(os.name == "nt", "Junções são específicas do Windows")
    def test_juncao_recusada_sem_api_is_junction_do_python_312(self):
        import _winapi
        from unittest.mock import patch
        from esteira.backup import criar_copia

        arquivo = self.arquivo("pasta/status.json")
        juncao = self.raiz / "juncao"
        _winapi.CreateJunction(str(arquivo.parent), str(juncao))
        with patch.object(Path, "is_junction", None, create=True), self.assertRaises(ValueError):
            criar_copia({"status.json": juncao / "status.json"}, self.copia)
        self.assertFalse(self.copia.exists())

    def test_copia_e_restauracao_nunca_sobrescrevem_destino_existente(self):
        from esteira.backup import criar_copia, restaurar_copia

        arquivo = self.arquivo("status.json")
        criar_copia({"status.json": arquivo}, self.copia)
        with self.assertRaises(ValueError):
            criar_copia({"status.json": arquivo}, self.copia)
        self.destino.mkdir()
        preservado = self.destino / "meu-arquivo.txt"
        preservado.write_bytes(b"preservar")
        with self.assertRaises(ValueError):
            restaurar_copia(self.copia, self.destino)
        self.assertEqual(preservado.read_bytes(), b"preservar")

    def test_conteudo_adulterado_nao_deixa_restauracao_parcial(self):
        from esteira.backup import criar_copia, restaurar_copia

        criar_copia({"status.json": self.arquivo("status.json")}, self.copia)
        (self.copia / "arquivos/status.json").write_bytes(b"adulterado")
        with self.assertRaises(ValueError):
            restaurar_copia(self.copia, self.destino)
        self.assertFalse(self.destino.exists())

    def test_manifesto_invalido_nao_escapa_nem_cria_destino(self):
        from esteira.backup import criar_copia, restaurar_copia

        criar_copia({"status.json": self.arquivo("status.json")}, self.copia)
        manifesto = self.copia / "manifesto.json"
        original = json.loads(manifesto.read_text(encoding="utf-8"))
        for alterado in ({}, {**original, "versao": 999},
                         {**original, "arquivos": [{"caminho": "../fora.json", "bytes": 0,
                            "sha256": hashlib.sha256(b"").hexdigest()}]},
                         {**original, "arquivos": original["arquivos"] * 2}):
            manifesto.write_text(json.dumps(alterado), encoding="utf-8")
            with self.subTest(alterado=alterado), self.assertRaises(ValueError):
                restaurar_copia(self.copia, self.destino)
            self.assertFalse(self.destino.exists())

    def test_links_na_origem_e_na_copia_sao_recusados(self):
        from esteira.backup import criar_copia, restaurar_copia

        arquivo = self.arquivo("status.json")
        link = self.raiz / "link.json"
        try:
            link.symlink_to(arquivo)
        except OSError:
            self.skipTest("Windows sem permissão de criar links simbólicos")
        with self.assertRaises(ValueError):
            criar_copia({"status.json": link}, self.copia)
        criar_copia({"status.json": arquivo}, self.copia)
        item = self.copia / "arquivos/status.json"
        item.unlink()
        item.symlink_to(arquivo)
        with self.assertRaises(ValueError):
            restaurar_copia(self.copia, self.destino)

    def test_ensaio_publico_nao_le_dados_reais_e_nao_expoe_chaves(self):
        from esteira.ensaio_recuperacao import ensaiar
        from unittest.mock import patch
        from esteira import config

        with patch.object(config, "RAIZ", self.raiz / "instalacao-inexistente"), \
             patch("requests.sessions.Session.request", side_effect=AssertionError("rede proibida")):
            relatorio = ensaiar()
        self.assertTrue(relatorio["sucesso"])
        for verificacao in ("origem_removida", "bancos_integros", "registros_preservados",
                            "conexao_recuperada", "chave_errada_recusada", "chave_fora_da_copia"):
            self.assertTrue(relatorio["verificacoes"][verificacao], verificacao)
        self.assertNotIn("ficticia-privada", json.dumps(relatorio))
        self.assertNotIn("access_token", json.dumps(relatorio))

    def test_recupera_conta_dono_e_conexao_pelo_codigo_real_do_painel(self):
        from contextlib import ExitStack
        from unittest.mock import patch
        from painel import contas
        from esteira.backup import criar_copia, restaurar_copia

        def ambiente(pasta):
            pilha = ExitStack()
            for nome, valor in (("PASTA_DADOS", pasta / "dados"),
                                ("BANCO", pasta / "dados/plataforma.db"),
                                ("CHAVE", pasta / "dados/.chave_plataforma")):
                pilha.enter_context(patch.object(contas, nome, valor))
            return pilha

        with ambiente(self.origem):
            contas.iniciar()
            pessoa = contas.criar_usuario("ensaio@exemplo.test", "Pessoa fictícia", "senha-ficticia-123")
            contas.atribuir_canal("ensaio", pessoa["id"])
            contas.salvar_conexoes(pessoa["id"], {"OPENAI_API_KEY": "chave-ficticia-privada"})
            chave = contas.CHAVE.read_bytes()
            criar_copia({"dados/plataforma.db": contas.BANCO}, self.copia)
            contas.BANCO.unlink()
            contas.CHAVE.unlink()
        restaurar_copia(self.copia, self.destino)
        with ambiente(self.destino):
            self.assertFalse(contas.CHAVE.exists())
            # A chave é provisionada separadamente apenas para esta conta fictícia.
            contas.CHAVE.write_bytes(chave)
            self.assertEqual(contas.dono_do_canal("ensaio"), pessoa["id"])
            self.assertEqual(contas.usuario(pessoa["id"])["nome"], "Pessoa fictícia")
            self.assertEqual(contas.conexoes_do_usuario(pessoa["id"])["OPENAI_API_KEY"],
                             "chave-ficticia-privada")

    def test_comando_roda_ensaio_e_produz_json_sem_dados_da_instalacao(self):
        import contextlib
        import io
        import runpy

        cli = runpy.run_path(str(Path(__file__).resolve().parents[1] / "esteira.py"))
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            codigo = cli["main"](["backup", "ensaiar", "--json"])
        self.assertEqual(codigo, 0)
        self.assertTrue(json.loads(saida.getvalue())["sucesso"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
