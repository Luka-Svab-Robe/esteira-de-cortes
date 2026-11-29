"""B10 — tempo humano ativo medido no painel e usado no custo, com projetos sintéticos."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_DADOS = tempfile.TemporaryDirectory(prefix="tempo_humano_dados_")
os.environ.setdefault("PLATAFORMA_DADOS", _DADOS.name)

from esteira import custos, metricas, tempo_humano as th
from esteira.projeto import Projeto

PRECOS = {"moeda": "BRL", "processamento_hora": 1, "humano_hora": 60, "modelos": {}}


class TempoHumano(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="tempo_humano_")
        self.addCleanup(tmp.cleanup)
        self.projetos = []
        for nome in ("live-a", "live-b"):
            pasta = Path(tmp.name) / "canal" / nome
            pasta.mkdir(parents=True)
            p = Projeto(pasta)
            p.salvar_status({"tipo": "cortes", "estado": "pendente_revisao"})
            self.projetos.append(p)
        self.p = self.projetos[0]

    def test_soma_por_pessoa_e_dia_sem_conteudo(self):
        self.assertIsNone(th.minutos(self.p))
        th.registrar(self.p, 1, 30)
        th.registrar(self.p, 1, 45.5)
        th.registrar(self.p, 2, 60)
        self.assertEqual(th.minutos(self.p), round(135.5 / 60, 2))
        dados = self.p.ler(th.ARQUIVO)
        self.assertEqual(set(dados["por_usuario"]), {"1", "2"})
        self.assertEqual(set(dados["por_usuario"]["1"]), {"segundos", "dias"})

    def test_valores_invalidos_sao_recusados(self):
        for valor in (0, -5, 301, float("nan"), float("inf"), "30", None, True):
            with self.subTest(valor), self.assertRaises(ValueError):
                th.registrar(self.p, 1, valor)
        self.assertIsNone(th.minutos(self.p))

    def test_arquivo_corrompido_recomeca_sem_quebrar(self):
        self.p.salvar(th.ARQUIVO, ["lixo"])
        self.assertIsNone(th.minutos(self.p))
        th.registrar(self.p, 1, 60)
        self.assertEqual(th.minutos(self.p), 1.0)

    def test_metricas_e_custos_usam_o_tempo_medido(self):
        th.registrar(self.p, 1, 300)
        th.registrar(self.p, 1, 300)  # 10 minutos
        self.assertEqual(metricas.resumir(self.p)["minutos_humanos"], 10.0)
        r = custos.calcular(self.projetos, PRECOS, aprovados=2)
        self.assertEqual((r["minutos_humanos_medidos"], r["custos"]["humano"]), (10.0, 10.0))
        self.assertTrue(any("fora dele" in x for x in r["pendencias"]))
        self.assertTrue(any("live-b: sem tempo humano medido" in x for x in r["pendencias"]))
        informado = custos.calcular(self.projetos, PRECOS, aprovados=2, minutos_humanos=30)
        self.assertEqual((informado["minutos_humanos_medidos"], informado["custos"]["humano"]), (None, 30.0))

    def test_sem_medicao_continua_pendente(self):
        r = custos.calcular(self.projetos, PRECOS, aprovados=1)
        self.assertIsNone(r["custos"]["humano"])
        self.assertTrue(any("Tempo humano ativo" in x for x in r["pendencias"]))

    def test_rota_registra_e_recusa_valor_invalido(self):
        from fastapi import HTTPException

        from painel import servidor, sessao
        sessao._tentativas.clear()
        token = sessao.USUARIO.set({"id": 7, "papel": "usuario"})
        self.addCleanup(sessao.USUARIO.reset, token)
        with patch.object(servidor, "_projeto", return_value=self.p):
            self.assertEqual(servidor.tempo_humano("canal", "live-a", {"segundos": 42})["segundos"], 42.0)
            with self.assertRaises(HTTPException) as erro:
                servidor.tempo_humano("canal", "live-a", {"segundos": 9999})
        self.assertEqual(erro.exception.status_code, 400)
        self.assertEqual(set(self.p.ler(th.ARQUIVO)["por_usuario"]), {"7"})


if __name__ == "__main__":
    unittest.main()
