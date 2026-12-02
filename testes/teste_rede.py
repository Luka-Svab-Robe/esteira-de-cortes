"""B10: bytes de rede medidos por tentativa, sem endereços, nomes de arquivo ou conteúdo."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from esteira import config, metricas
from esteira.custos import calcular
from esteira.projeto import Projeto


class Rede(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Projeto(Path(self.tmp.name) / "canal/live")
        p = patch.object(config, "carregar_env", lambda: None)
        p.start()
        self.addCleanup(p.stop)

    def registros(self):
        return [json.loads(a.read_text(encoding="utf-8")) for a in self.p.p("metricas").glob("*.json")]

    def test_soma_na_medicao_em_curso_e_resumo(self):
        with metricas.medir(self.p, "download"):
            metricas.registrar_rede(baixados=1000, metodo="contado", origem="download_hls")
            metricas.registrar_rede(baixados=500, metodo="contado", origem="download_hls")
        r = metricas.resumir(self.p)["rede_bytes"]
        self.assertEqual((r["baixados_bytes"], r["enviados_bytes"], r["aproximado"], r["sem_medicao"]),
                         (1500, 0, False, 0))
        registro = self.registros()[0]
        self.assertEqual(registro["rede"]["metodos"], {"download_hls:contado": 2})

    def test_fora_de_etapa_grava_registro_proprio_sem_nome_de_arquivo(self):
        arquivo = Path(self.tmp.name) / "corte_segredo_1.mp4"
        arquivo.write_bytes(b"x" * 2048)
        metricas.registrar_arquivo(self.p, arquivo, enviado=True, origem="envio_youtube")
        (registro,) = self.registros()
        self.assertEqual(registro["tipo"], "rede")
        self.assertEqual(registro["rede"]["enviados_bytes"], 2048)
        self.assertNotIn("segredo", json.dumps(registro))
        self.assertTrue(metricas.resumir(self.p)["rede_bytes"]["aproximado"])

    def test_arquivo_ausente_e_trecho_recodificado_viram_lacuna(self):
        with metricas.medir(self.p, "edicao"):
            metricas.registrar_arquivo(None, Path(self.tmp.name) / "nao_existe.mp4", enviado=False, origem="x")
            metricas.registrar_rede(metodo="sem_medicao", origem="download_trecho")
        resumo = metricas.resumir(self.p)
        self.assertEqual(resumo["rede_bytes"]["sem_medicao"], 2)
        self.assertTrue(any("sem contagem" in a for a in resumo["avisos"]))

    def test_valores_invalidos_sao_ignorados(self):
        with metricas.medir(self.p, "download"):
            metricas.registrar_rede(baixados=-1)
            metricas.registrar_rede(baixados=1.5)
            metricas.registrar_rede(baixados=True)
        self.assertIsNone(metricas.resumir(self.p)["rede_bytes"])
        with self.assertRaises(ValueError):
            metricas.registrar_rede(baixados=1, metodo="chute")

    def test_projeto_antigo_avisa_que_rede_nao_foi_medida(self):
        with metricas.medir(self.p, "analise"):
            pass
        resumo = metricas.resumir(self.p)
        self.assertIsNone(resumo["rede_bytes"])
        self.assertTrue(any("Bytes de rede sem medição" in a for a in resumo["avisos"]))

    def test_hls_conta_os_bytes_recebidos_mesmo_quando_falha(self):
        from esteira.cortes import hls

        pedacos = {"https://cdn/a.ts": b"a" * 300, "https://cdn/b.ts": b"b" * 200}
        sessao = SimpleNamespace(get=lambda url, timeout: SimpleNamespace(
            ok=True, status_code=200, content=pedacos[url]))
        playlist = "#EXTM3U\n#EXTINF:10,\na.ts\n#EXTINF:10,\nb.ts\n"
        formatos = [{"protocol": "m3u8_native", "height": 480, "url": "https://cdn/lista.m3u8", "vcodec": "avc1"}]
        with patch.object(hls, "escolher_formato", return_value=formatos[0]), \
             patch.object(hls, "_sessao", return_value=sessao), \
             patch.object(hls, "_media_playlist", return_value=(playlist, "https://cdn/lista.m3u8")), \
             patch.object(hls.ffmpeg, "rodar", side_effect=RuntimeError("ffmpeg falhou")), \
             metricas.medir(self.p, "download"):
            with self.assertRaises(RuntimeError):
                hls.baixar(formatos, Path(self.tmp.name) / "fonte", 0, 20, 480, "trecho")
        rede = metricas.resumir(self.p)["rede_bytes"]
        self.assertEqual(rede["baixados_bytes"], 500 + len(playlist.encode()))
        self.assertFalse(rede["aproximado"])

    def test_custo_de_rede_com_tarifa_e_pendencia_sem_tarifa(self):
        with metricas.medir(self.p, "download"):
            metricas.registrar_rede(baixados=2 * 10 ** 9, metodo="contado", origem="download_hls")
        metricas.registrar_rede(self.p, enviados=10 ** 9, metodo="contado", origem="envio_youtube")
        com = calcular([self.p], {"moeda": "BRL", "rede_gb": 0.5}, aprovados=1)
        self.assertAlmostEqual(com["custos"]["rede"], 1.5)
        self.assertEqual(com["rede_bytes_medidos"]["baixados_bytes"], 2 * 10 ** 9)
        sem = calcular([self.p], {"moeda": "BRL"}, aprovados=1)
        self.assertIsNone(sem["custos"]["rede"])
        self.assertTrue(any("rede_gb" in p for p in sem["pendencias"]))


class RedeNaPublicacao(unittest.TestCase):
    def test_envio_ao_youtube_registra_tamanho_do_arquivo(self):
        from teste_seguranca_publicacao import AmbientePublicacao
        from esteira.modulos import m6_publicacao as m6

        class Caso(AmbientePublicacao):
            def runTest(self):
                projeto = self.projeto()
                with patch.dict("os.environ", {"ESTEIRA_VIGIA_AUTOMATICA": "0"}):
                    m6.publicar(projeto, self.canal)
                rede = metricas.resumir(projeto)["rede_bytes"]
                self.assertEqual(rede["enviados_bytes"], len(b"video falso"))
                self.assertTrue(rede["aproximado"])

        resultado = unittest.TestResult()
        Caso().run(resultado)
        self.assertEqual(resultado.errors + resultado.failures, [])


if __name__ == "__main__":
    unittest.main()
