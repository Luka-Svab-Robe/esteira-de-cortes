"""Inventário somente de leitura sobre arquivos pequenos e sintéticos."""
import datetime as dt
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from esteira import util


class RelatorioEspaco(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name) / "projetos"
        self.pasta = self.raiz / "canal/live"
        self.agora = dt.datetime(2026, 11, 28, tzinfo=dt.timezone.utc)
        self.gravar("status.json", b'{"estado":"agendado"}')
        self.gravar("fonte/live.mp4", b"f" * 100)
        self.gravar("shorts/corte_1.mp4", b"s" * 50)
        self.gravar("cortes/hd_1.mp4", b"h" * 30)
        self.gravar("render/temporario.mp4", b"r" * 20)
        self.gravar("publicacao/intencoes.json", b'{}')

    def gravar(self, relativo, conteudo):
        arquivo = self.pasta / relativo
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_bytes(conteudo)
        antigo = (self.agora - dt.timedelta(days=40)).timestamp()
        os.utime(arquivo, (antigo, antigo))
        return arquivo

    def relatorio(self, **kwargs):
        from esteira.espaco import inventariar
        return inventariar(self.raiz, agora=self.agora, **kwargs)

    def test_soma_categorias_e_candidatos_sem_modificar_arquivos(self):
        antes = {p.relative_to(self.raiz).as_posix(): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
                 for p in self.raiz.rglob("*") if p.is_file()}
        r = self.relatorio()
        p = r["projetos"][0]
        self.assertEqual(p["por_categoria"]["fontes"]["bytes"], 100)
        self.assertEqual(p["por_categoria"]["saidas"]["bytes"], 50)
        self.assertEqual(p["por_categoria"]["intermediarios"]["bytes"], 50)
        self.assertEqual(p["candidatos_bytes"], 50)
        self.assertEqual({f["caminho"] for f in p["candidatos"]}, {"cortes/hd_1.mp4", "render/temporario.mp4"})
        depois = {p.relative_to(self.raiz).as_posix(): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
                  for p in self.raiz.rglob("*") if p.is_file()}
        self.assertEqual(antes, depois)

    def test_trabalho_ativo_cancelamento_e_reedicao_protegem_cache(self):
        for status, intencoes, cancelamento in (
            ({"estado": "em_producao"}, {}, False),
            ({"estado": "agendado"}, {"short_1": {"estado": "enviando"}}, False),
            ({"estado": "agendado"}, {"short_1": {"estado": "resultado_desconhecido"}}, False),
            ({"estado": "agendado"}, {}, True),
            ({"estado": "agendado", "edicoes_pendentes": {"1": {"solicitada_em": "agora"}}}, {}, False),
        ):
            util.salvar_json(self.pasta / "status.json", status)
            util.salvar_json(self.pasta / "publicacao/intencoes.json", intencoes)
            if cancelamento:
                util.salvar_json(self.pasta / "cancelamento.json", {"pedido_em": "agora"})
            else:
                (self.pasta / "cancelamento.json").unlink(missing_ok=True)
            r = self.relatorio()["projetos"][0]
            self.assertEqual(r["candidatos_bytes"], 0, status)
            self.assertTrue(r["protecao"])

    def test_retencao_e_canais_sao_respeitados(self):
        arquivo = self.pasta / "render/temporario.mp4"
        os.utime(arquivo, (self.agora.timestamp(), self.agora.timestamp()))
        self.assertEqual(self.relatorio(dias=30)["projetos"][0]["candidatos_bytes"], 30)
        self.assertEqual(self.relatorio(dias=60)["projetos"][0]["candidatos_bytes"], 0)
        self.assertEqual(self.relatorio(canal_id="outro")["projetos"], [])
        with self.assertRaises(ValueError):
            self.relatorio(canal_id="../fora")
        with self.assertRaises(ValueError):
            self.relatorio(dias=-1)

    def test_nao_abre_segredos_e_nao_atravessa_links(self):
        self.gravar("credenciais/token.json", b"SEGREDO-NAO-EXIBIR")
        self.gravar(".env", b"SEGREDO-NAO-EXIBIR")
        fora = Path(self.tmp.name) / "fora.mp4"
        fora.write_bytes(b"x" * 1000)
        try:
            (self.pasta / "render/link.mp4").symlink_to(fora)
        except OSError:
            pass  # Windows pode não permitir symlink; caso não alegado como executado
        r = self.relatorio()
        import json
        texto = json.dumps(r)
        self.assertNotIn("SEGREDO", texto)
        self.assertNotIn("token.json", texto)
        self.assertLess(r["total_bytes"], 1000)

    def test_hardlinks_nao_sao_contados_como_disco_adicional(self):
        destino = self.pasta / "render/segunda_copia.mp4"
        try:
            os.link(self.pasta / "fonte/live.mp4", destino)
        except OSError:
            self.skipTest("sistema de arquivos sem hardlinks")
        r = self.relatorio()
        self.assertEqual(r["total_bytes"] - r["bytes_unicos"], 100)
        item = next(x for x in r["projetos"][0]["candidatos"] if x["caminho"] == "render/segunda_copia.mp4")
        self.assertTrue(item["compartilhado"])

    def test_estado_corrompido_preserva_arquivos_e_informa_pendencia(self):
        self.gravar("status.json", b"{incompleto")
        r = self.relatorio()["projetos"][0]
        self.assertEqual(r["candidatos_bytes"], 0)
        self.assertTrue(r["avisos"])

    def test_worker_marcado_no_canal_protege_intermediarios(self):
        marca = self.raiz.parent / "canais/canal/.worker.lock"
        marca.parent.mkdir(parents=True)
        marca.write_text("123-ficticio")
        self.assertEqual(self.relatorio()["projetos"][0]["candidatos_bytes"], 0)

    def test_comando_json_usa_raiz_configurada_sem_gravar_relatorio(self):
        import contextlib
        import io
        import json
        import runpy
        from unittest.mock import patch
        from esteira import config

        cli = runpy.run_path(str(Path(__file__).resolve().parents[1] / "esteira.py"))
        saida = io.StringIO()
        with patch.object(config, "PASTA_PROJETOS", self.raiz), contextlib.redirect_stdout(saida):
            codigo = cli["main"](["espaco", "--canal", "canal", "--json"])
        self.assertEqual(codigo, 0)
        self.assertEqual(json.loads(saida.getvalue())["projetos"][0]["projeto"], "canal/live")


if __name__ == "__main__":
    unittest.main(verbosity=2)
