"""Custo parcial com tarifas fictícias e todas as tentativas, inclusive as falhas."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from esteira.projeto import Projeto


class Custos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Projeto(Path(self.tmp.name) / "canal/live")
        self.n = 0
        self.precos = {"moeda": "BRL", "processamento_hora": 2, "humano_hora": 30,
                       "modelos": {"openai/ficticio": {"entrada_milhao": 1, "saida_milhao": 2}}}

    def registrar(self, **dados):
        self.n += 1
        self.p.salvar(f"metricas/{self.n:032x}.json", {"versao": 1, "estado": "concluida", **dados})

    def calcular(self, **kwargs):
        from esteira.custos import calcular
        return calcular([self.p], self.precos, **kwargs)

    def test_inclui_tentativas_malsucedidas_sem_dobrar_cortes_aninhados(self):
        self.registrar(tipo="etapa", etapa="edicao", estado="falhou", duracao_segundos=3600)
        self.registrar(tipo="etapa", etapa="edicao", duracao_segundos=3600)
        self.registrar(tipo="corte", etapa="renderizar", duracao_segundos=1800)
        self.registrar(tipo="llm", provedor="openai", modelo="ficticio",
                       uso={"entrada_tokens": 1000000, "saida_tokens": 500000})
        r = self.calcular(aprovados=2, minutos_humanos=30)
        self.assertEqual(r["custos"], {"processamento": 4, "humano": 15, "ia": 2, "rede": None})
        self.assertTrue(any("Bytes de rede sem medição" in p for p in r["pendencias"]))
        self.assertEqual(r["subtotal_conhecido"], 21)
        self.assertEqual(r["por_aprovado_subtotal"], 10.5)
        self.assertEqual(r["aprovados_informados"], 2)
        self.assertTrue(r["parcial"])

    def test_lote_sem_aprovados_e_sem_medicao_nao_parece_gratis(self):
        r = self.calcular(aprovados=0)
        self.assertIsNone(r["por_aprovado_subtotal"])
        self.assertIn("sem aprovados", " ".join(r["pendencias"]).lower())
        self.assertTrue(any("medições" in x for x in r["pendencias"]))
        self.assertIsNone(r["custos"]["humano"])

    def test_uso_ausente_e_tentativa_incompleta_sao_pendencias(self):
        self.registrar(tipo="etapa", etapa="analise", estado="iniciada")
        self.registrar(tipo="llm", provedor="openai", modelo="ficticio", estado="falhou")
        r = self.calcular(aprovados=1, minutos_humanos=0)
        self.assertTrue(any("incompleta" in x for x in r["pendencias"]))
        self.assertTrue(any("uso" in x.lower() for x in r["pendencias"]))
        self.assertIsNone(r["custos"]["ia"])

    def test_custo_desconhecido_nao_vira_zero_por_contador_de_cache_vazio(self):
        self.registrar(tipo="etapa", etapa="analise", estado="iniciada")
        self.registrar(tipo="llm", provedor="openai", modelo="sem-tarifa",
                       uso={"entrada_tokens": 100, "saida_tokens": 10, "cache_leitura_tokens": 0})
        r = self.calcular(aprovados=1)
        self.assertIsNone(r["custos"]["processamento"])
        self.assertIsNone(r["custos"]["ia"])
        self.assertIsNone(r["subtotal_conhecido"])
        self.assertIsNone(r["por_aprovado_subtotal"])

    def test_cache_exige_tarifa_propria_e_modelo_sem_preco_nao_e_zero(self):
        self.registrar(tipo="llm", provedor="anthropic", modelo="ficticio",
                       uso={"entrada_tokens": 10, "saida_tokens": 5, "cache_leitura_tokens": 100})
        r = self.calcular(aprovados=1, minutos_humanos=0)
        self.assertIsNone(r["custos"]["ia"])
        self.assertTrue(any("anthropic/ficticio" in x for x in r["pendencias"]))
        self.precos["modelos"]["anthropic/ficticio"] = {"entrada_milhao": 1, "saida_milhao": 2}
        r = self.calcular(aprovados=1, minutos_humanos=0)
        self.assertTrue(any("cache_leitura" in x for x in r["pendencias"]))

    def test_valores_invalidos_sao_recusados(self):
        for argumentos in ({"aprovados": -1}, {"aprovados": True}, {"aprovados": 1, "minutos_humanos": float("nan")}):
            with self.assertRaises(ValueError):
                self.calcular(**argumentos)
        for valor in (-1, float("inf"), True, "uma tarifa"):
            self.precos["processamento_hora"] = valor
            with self.assertRaises(ValueError):
                self.calcular(aprovados=1)

    def test_agrega_descartados_sem_contar_projeto_duas_vezes(self):
        from esteira.custos import calcular

        outro = Projeto(Path(self.tmp.name) / "canal/descartado")
        outro.salvar_status({"estado": "descartado"})
        outro.salvar("metricas/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.json", {
            "versao": 1, "tipo": "etapa", "etapa": "edicao", "estado": "falhou", "duracao_segundos": 3600})
        self.registrar(tipo="etapa", etapa="edicao", duracao_segundos=3600)
        r = calcular([self.p, outro, self.p], self.precos, aprovados=1, minutos_humanos=0)
        self.assertEqual(r["custos"]["processamento"], 4)
        self.assertEqual(len(r["projetos"]), 2)

    def test_comando_informa_subtotal_sem_alterar_aprovacao(self):
        import contextlib
        import io
        import json
        import runpy
        from unittest.mock import patch
        from esteira import util

        self.p.salvar_status({"estado": "pendente_revisao"})
        self.registrar(tipo="etapa", etapa="edicao", duracao_segundos=3600)
        arquivo_precos = Path(self.tmp.name) / "precos.json"
        util.salvar_json(arquivo_precos, self.precos)
        cli = runpy.run_path(str(Path(__file__).resolve().parents[1] / "esteira.py"))
        saida = io.StringIO()
        with patch.object(Projeto, "localizar", return_value=self.p), contextlib.redirect_stdout(saida):
            codigo = cli["main"](["custos", "--projeto", "sintetico", "--precos", str(arquivo_precos),
                                  "--aprovados", "2", "--minutos-humanos", "0", "--json"])
        self.assertEqual(codigo, 0)
        self.assertEqual(json.loads(saida.getvalue())["por_aprovado_subtotal"], 1)
        self.assertEqual(self.p.estado, "pendente_revisao")


if __name__ == "__main__":
    unittest.main(verbosity=2)
