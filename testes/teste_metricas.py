"""Medições locais preservam tentativas sem guardar prompts, chaves ou erros privados."""
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from esteira import config, llm
from esteira.projeto import Projeto


class Medicoes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Projeto(Path(self.tmp.name) / "canal/live")
        p = patch.object(config, "carregar_env", lambda: None)
        p.start()
        self.addCleanup(p.stop)

    def registros(self):
        return [json.loads(p.read_text(encoding="utf-8")) for p in self.p.p("metricas").glob("*.json")]

    def test_falha_e_retomada_conservam_duracao_e_tentativas(self):
        from esteira import metricas

        with patch.object(metricas.time, "perf_counter", side_effect=[0, 2.5, 3, 4]):
            with self.assertRaisesRegex(ValueError, "conteudo privado"):
                with metricas.medir(self.p, "edicao"):
                    self.assertEqual(self.registros()[0]["estado"], "iniciada")
                    raise ValueError("conteudo privado")
            with metricas.medir(self.p, "edicao"):
                pass
        registros = sorted(self.registros(), key=lambda r: r["duracao_segundos"], reverse=True)
        self.assertEqual([(r["estado"], r["duracao_segundos"]) for r in registros], [("falhou", 2.5), ("concluida", 1)])
        self.assertNotIn("conteudo privado", json.dumps(registros))
        self.assertEqual(registros[0]["erro_tipo"], "ValueError")

    def test_chamadas_simultaneas_nao_perdem_registros(self):
        from esteira import metricas

        barreira = threading.Barrier(2)
        erros = []
        def trabalho():
            try:
                with metricas.medir(self.p, "edicao"):
                    barreira.wait(timeout=5)
            except BaseException as exc:
                erros.append(exc)
        threads = [threading.Thread(target=trabalho) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(6)
            self.assertFalse(t.is_alive())
        self.assertEqual(erros, [])
        self.assertEqual(len(self.registros()), 2)
        self.assertEqual({r["estado"] for r in self.registros()}, {"concluida"})

    def test_uso_retornado_pelo_llm_sem_prompt_ou_credencial(self):
        from esteira import metricas

        resposta = {"choices": [{"message": {"content": '{"ok": true}'}}],
                    "usage": {"prompt_tokens": 120, "completion_tokens": 30}}
        with metricas.medir(self.p, "analise"), \
             patch.object(llm.requests, "post", return_value=SimpleNamespace(status_code=200, json=lambda: resposta)):
            cliente = llm.ClienteLLM("openai", "modelo-sintetico", "https://falso.invalid", "chave-privada")
            self.assertEqual(cliente.gerar_json("PROMPT PRIVADO", "FALA PRIVADA", {}), {"ok": True})
        r = next(r for r in self.registros() if r["tipo"] == "llm")
        self.assertEqual(r["uso"], {"entrada_tokens": 120, "saida_tokens": 30})
        self.assertEqual((r["provedor"], r["modelo"]), ("openai", "modelo-sintetico"))
        texto = json.dumps(self.registros())
        for segredo in ("chave-privada", "PROMPT PRIVADO", "FALA PRIVADA", "https://falso.invalid"):
            self.assertNotIn(segredo, texto)

    def test_tokens_de_cache_nao_sao_cobrados_duas_vezes(self):
        from esteira import metricas

        resposta = {"choices": [{"message": {"content": '{"ok": true}'}}], "usage": {
            "prompt_tokens": 120, "completion_tokens": 30, "prompt_tokens_details": {"cached_tokens": 20}}}
        with metricas.medir(self.p, "analise"), \
             patch.object(llm.requests, "post", return_value=SimpleNamespace(status_code=200, json=lambda: resposta)):
            llm.ClienteLLM("openai", "ficticio", "https://falso.invalid").gerar_json("s", "u", {})
        uso = next(r["uso"] for r in self.registros() if r["tipo"] == "llm")
        self.assertEqual(uso, {"entrada_tokens": 100, "saida_tokens": 30, "cache_leitura_tokens": 20})

    def test_falha_na_finalizacao_nao_mascara_erro_da_etapa(self):
        from esteira import metricas, util

        salvar = util.salvar_json
        def falhar_no_fim(caminho, dados):
            if dados.get("estado") == "falhou":
                raise OSError("disco indisponivel")
            return salvar(caminho, dados)
        with patch.object(util, "salvar_json", side_effect=falhar_no_fim):
            with self.assertRaisesRegex(ValueError, "falha da etapa"):
                with metricas.medir(self.p, "edicao"):
                    raise ValueError("falha da etapa")
        self.assertEqual(self.registros()[0]["estado"], "iniciada")

    def test_resumo_nao_dobra_tempo_de_operacoes_aninhadas(self):
        from esteira import metricas

        with patch.object(metricas.time, "perf_counter", side_effect=[0, 1, 3, 5]):
            with metricas.medir(self.p, "edicao"):
                with metricas.medir(self.p, "renderizar", "corte") as r:
                    r["reaproveitado"] = True
        resumo = metricas.resumir(self.p)
        self.assertEqual(resumo["etapas"]["edicao"]["segundos"], 5)
        self.assertEqual(resumo["cortes"]["reaproveitados"], 1)
        self.assertIsNone(resumo["minutos_humanos"])
        with metricas.medir(self.p, "analise"):
            self.assertEqual(metricas.resumir(self.p)["etapas"]["analise"]["incompletas"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
