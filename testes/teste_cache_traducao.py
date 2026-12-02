"""B05 — cache de tradução por Short: reaproveita o que já foi traduzido, nunca guarda falhas."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from esteira import util
from esteira.cortes import edicao, traducao

PALAVRAS = [{"palavra": "hello", "inicio": 0.0, "fim": 0.4}, {"palavra": "world.", "inicio": 0.5, "fim": 0.9}]


class CacheTraducao(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="cache_traducao_")
        self.addCleanup(tmp.cleanup)
        self.arquivo = Path(tmp.name) / "corte_1_traducao_cache.json"
        self.tradutor = "Claude (modelo-a)"
        p = patch.object(traducao, "disponivel", lambda: self.tradutor)
        p.start()
        self.addCleanup(p.stop)
        self.chamadas = 0

    def traduzir(self, resultado=("olá mundo",)):
        def funcao():
            self.chamadas += 1
            return list(resultado) if resultado is not None else None
        return funcao

    def test_mesma_entrada_reaproveita_e_outra_entrada_traduz(self):
        for _ in range(3):
            self.assertEqual(traducao.com_cache(self.arquivo, "textos", ["hi"], "en", "c", self.traduzir()), ["olá mundo"])
        self.assertEqual(self.chamadas, 1)
        traducao.com_cache(self.arquivo, "textos", ["bye"], "en", "c", self.traduzir())
        traducao.com_cache(self.arquivo, "textos", ["hi"], "es", "c", self.traduzir())
        traducao.com_cache(self.arquivo, "legenda", ["hi"], "en", "c", self.traduzir())
        self.assertEqual(self.chamadas, 4)

    def test_trocar_o_tradutor_invalida(self):
        traducao.com_cache(self.arquivo, "textos", ["hi"], "en", "c", self.traduzir())
        self.tradutor = "Ollama local (outro)"
        traducao.com_cache(self.arquivo, "textos", ["hi"], "en", "c", self.traduzir())
        self.assertEqual(self.chamadas, 2)

    def test_falha_nao_fica_guardada(self):
        self.assertIsNone(traducao.com_cache(self.arquivo, "textos", ["hi"], "en", "c", self.traduzir(None)))
        self.assertEqual(traducao.com_cache(self.arquivo, "textos", ["hi"], "en", "c", self.traduzir()), ["olá mundo"])
        self.assertEqual(self.chamadas, 2)

    def test_guarda_so_as_mais_recentes_e_tolera_arquivo_corrompido(self):
        self.arquivo.write_text("[1, 2]", encoding="utf-8")
        for i in range(traducao.MAX_CACHE + 5):
            traducao.com_cache(self.arquivo, "textos", [f"t{i}"], "en", "c", self.traduzir())
        self.assertEqual(len(util.ler_json(self.arquivo)), traducao.MAX_CACHE)
        traducao.com_cache(self.arquivo, "textos", [f"t{traducao.MAX_CACHE + 4}"], "en", "c", self.traduzir())
        self.assertEqual(self.chamadas, traducao.MAX_CACHE + 5, "a mais recente continua guardada")

    def test_reeditar_o_short_nao_traduz_de_novo(self):
        canal = SimpleNamespace(nicho="games")
        corte = {"gancho": "big win", "titulo": "Big win", "descricao": "desc", "automatico": True}
        legenda, textos = [], []

        def palavras_traduzidas(palavras, origem, contexto):
            legenda.append(1)
            return [{"palavra": "olá", "inicio": 0.0, "fim": 0.9}]

        def traduzir(linhas, origem, contexto):
            textos.append(1)
            return [f"pt {x}" for x in linhas]

        with patch.object(traducao, "palavras_traduzidas", palavras_traduzidas), patch.object(traducao, "traduzir", traduzir):
            for _ in range(2):
                _, de, novos, estado = edicao.preparar_editorial(canal, corte, {"traduzir": True}, PALAVRAS, "en", None,
                                                                True, cache_traducao=self.arquivo)
                self.assertEqual((de, estado["traducao_legenda"], estado["traducao_textos"]), ("en", "concluida", "concluida"))
                self.assertEqual(novos["titulo"], "pt Big win")
        self.assertEqual((len(legenda), len(textos)), (1, 1))


if __name__ == "__main__":
    unittest.main()
