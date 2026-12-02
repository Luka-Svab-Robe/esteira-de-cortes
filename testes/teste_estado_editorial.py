"""Pendências editoriais precisam sobreviver à edição e impedir aprovação."""
import sys
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from esteira.cortes import edicao, orquestrador as orq
from esteira.projeto import Projeto


class EstadoEditorial(unittest.TestCase):
    def preparar(self, palavras, traducao=None, tradutor_texto=None, filtro=True):
        canal = SimpleNamespace(nicho="jogos")
        corte = {"indice": 1, "gancho": "Original hook", "titulo": "Original title", "descricao": "", "automatico": True}
        with patch.object(edicao.traducao, "palavras_traduzidas", return_value=traducao), \
             patch.object(edicao.traducao, "traduzir", return_value=tradutor_texto):
            return edicao.preparar_editorial(canal, corte, {"traduzir": True}, palavras, "en", None, filtro)

    def test_falha_de_traducao_vira_pendencia(self):
        _, _, _, estado = self.preparar([{"palavra": "hello", "inicio": 0, "fim": 1}])
        self.assertEqual(estado["traducao_legenda"], "pendente")
        self.assertEqual(estado["traducao_textos"], "pendente")
        self.assertTrue(estado["pendencias"])

    def test_ausencia_de_palavras_ou_filtro_nunca_declara_legenda_aplicada(self):
        for palavras, filtro in (([], True), ([{"palavra": "oi"}], False)):
            with self.subTest(palavras=palavras, filtro=filtro):
                _, _, _, estado = self.preparar(palavras, filtro=filtro)
                self.assertFalse(estado["legenda_aplicada"])
                self.assertTrue(estado["pendencias"])

    def test_sucesso_da_traducao_nao_deixa_pendencias(self):
        palavras = [{"palavra": "hello", "inicio": 0, "fim": 1}]
        pt = [{"palavra": "olá", "inicio": 0, "fim": 1}]
        legenda, de, textos, estado = self.preparar(palavras, pt, ["Gancho", "Título"])
        self.assertEqual(legenda, pt)
        self.assertEqual(de, "en")
        self.assertEqual(textos["titulo"], "Título")
        self.assertEqual(estado["pendencias"], [])

    def test_texto_nao_traduzido_permanece_automatico_para_repetir(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Projeto(Path(tmp))
            cortes = [{"indice": 1, "gancho": "Original", "automatico": True}]
            orq._fixar_textos(p, cortes, [{"indice": 1, "gancho": "Parcial", "editorial": {
                "traducao_textos": "pendente", "pendencias": ["Tradução pendente"]}}])
            self.assertTrue(cortes[0]["automatico"])
            self.assertEqual(cortes[0]["gancho"], "Original")


if __name__ == "__main__":
    unittest.main(verbosity=2)
