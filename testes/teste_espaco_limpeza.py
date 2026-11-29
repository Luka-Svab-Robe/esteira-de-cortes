"""B10 — limpeza confirmada de intermediários, só com arquivos pequenos e sintéticos."""
import datetime as dt
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from esteira import espaco
from esteira.trava_publicacao import trava_publicacao


class LimpezaConfirmada(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="espaco_limpeza_")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.raiz = self.base / "projetos"
        (self.base / "canais" / "canal").mkdir(parents=True)
        self.pasta = self.raiz / "canal" / "live"
        self.agora = dt.datetime(2026, 11, 28, tzinfo=dt.timezone.utc)
        self.gravar("status.json", b'{"estado":"agendado"}')
        self.gravar("publicacao/intencoes.json", b"{}")
        self.gravar("fonte/live.mp4", b"f" * 100)
        self.gravar("shorts/corte_1.mp4", b"s" * 50)
        self.gravar("cortes/corte_1_palavras.json", b"{}")
        self.gravar("cortes/hd_1.mp4", b"h" * 30)
        self.gravar("render/temporario.mp4", b"r" * 20)

    def gravar(self, relativo, conteudo, dias=40):
        arquivo = self.pasta / relativo
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_bytes(conteudo)
        antigo = (self.agora - dt.timedelta(days=dias)).timestamp()
        os.utime(arquivo, (antigo, antigo))
        return arquivo

    def codigo(self):
        return espaco.codigo_limpeza(espaco.inventariar(self.raiz, agora=self.agora))

    def limpar(self, codigo=None):
        return espaco.limpar(self.raiz, None, 30, self.codigo() if codigo is None else codigo, agora=self.agora)

    def restantes(self):
        return {p.relative_to(self.pasta).as_posix() for p in self.pasta.rglob("*") if p.is_file()}

    def test_apaga_so_intermediarios_da_previa(self):
        r = self.limpar()
        self.assertEqual((r["removidos"], r["bytes_removidos"], r["preservados"]), (2, 50, 0))
        self.assertEqual(self.restantes(), {"status.json", "publicacao/intencoes.json", "fonte/live.mp4",
                                            "shorts/corte_1.mp4", "cortes/corte_1_palavras.json"})
        self.assertEqual(self.codigo(), "", "depois de limpar não sobra candidato")
        self.assertEqual(self.limpar(codigo="qualquer")["removidos"], 0)

    def test_codigo_errado_ou_lista_mudou_nao_apaga(self):
        codigo = self.codigo()
        with self.assertRaisesRegex(ValueError, "mudou"):
            self.limpar(codigo="errado")
        self.gravar("render/outro.mp4", b"o" * 5)
        with self.assertRaisesRegex(ValueError, "mudou"):
            self.limpar(codigo=codigo)
        self.assertIn("render/temporario.mp4", self.restantes())

    def test_projeto_voltou_a_ter_trabalho_preserva(self):
        from unittest.mock import patch

        codigo = self.codigo()
        original = espaco._protecao
        chamadas = []

        def reaberto(pasta, raiz):  # a prévia vê o projeto livre; na hora de apagar, ele voltou para revisão
            chamadas.append(pasta)
            if len(chamadas) > 1:
                (pasta / "status.json").write_text('{"estado":"pendente_revisao"}', encoding="utf-8")
            return original(pasta, raiz)

        with patch.object(espaco, "_protecao", reaberto):
            r = espaco.limpar(self.raiz, None, 30, codigo, agora=self.agora)
        self.assertEqual((r["removidos"], r["preservados"]), (0, 2))
        self.assertIn("render/temporario.mp4", self.restantes())

    def test_arquivo_alterado_depois_da_previa_fica(self):
        from unittest.mock import patch

        codigo = self.codigo()
        original = espaco._ainda_candidato

        def alterado(pasta, relativo, tamanho, limite):
            if relativo == "render/temporario.mp4":
                (pasta / relativo).write_bytes(b"novo conteudo maior")
            return original(pasta, relativo, tamanho, limite)

        with patch.object(espaco, "_ainda_candidato", alterado):
            r = espaco.limpar(self.raiz, None, 30, codigo, agora=self.agora)
        self.assertEqual((r["removidos"], r["preservados"]), (1, 1))
        self.assertIn("render/temporario.mp4", self.restantes())

    def test_canal_ocupado_nao_apaga(self):
        codigo = self.codigo()
        pronto, liberar = threading.Event(), threading.Event()

        def segurar():
            with trava_publicacao(type("C", (), {"pasta": self.base / "canais" / "canal"})()):
                pronto.set()
                liberar.wait(5)

        t = threading.Thread(target=segurar)
        t.start()
        pronto.wait(5)
        try:
            r = espaco.limpar(self.raiz, None, 30, codigo, agora=self.agora)
        finally:
            liberar.set()
            t.join(5)
        self.assertEqual((r["removidos"], r["preservados"]), (0, 2))
        self.assertTrue(any("ocupado" in a for a in r["avisos"]))

    def test_projeto_em_revisao_nunca_tem_candidatos(self):
        (self.pasta / "status.json").write_text('{"estado":"pendente_revisao"}', encoding="utf-8")
        self.assertEqual(self.codigo(), "")
        self.assertEqual(self.limpar(codigo="")["removidos"], 0)
        self.assertIn("render/temporario.mp4", self.restantes())


if __name__ == "__main__":
    unittest.main()
