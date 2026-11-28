"""A aba APIs da main convive com as configurações por canal do assistente."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from esteira import util
from esteira.canal import Canal, PADRAO
from esteira.modulos import m6_publicacao as youtube
from painel import contas, rotas_apis, sessao
from teste_youtube_assistente import arquivo_google, token_google


class IntegracaoApis(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pasta = Path(self.tmp.name)
        self.global_json = self.pasta / "global.json"
        cfg = copy.deepcopy(PADRAO)
        cfg["editorial"]["tipo_canal"] = "cortes"
        self.canal = Canal("ana", self.pasta / "ana", cfg)
        self.canal.pasta.mkdir()
        def segredo(canal=None):
            privado = canal.pasta_credenciais / "client_secret.json" if canal else self.global_json
            return privado if privado.is_file() else self.global_json
        for obj, nome, valor in ((youtube, "caminho_segredo", segredo),
                                 (contas, "canais_do_usuario", lambda u: ["ana"]),
                                 (rotas_apis.Canal, "carregar", lambda c: self.canal)):
            p = patch.object(obj, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        contexto = sessao.USUARIO.set({"id": 7, "papel": "usuario"})
        self.addCleanup(sessao.USUARIO.reset, contexto)

    def test_canal_configurado_pelo_assistente_fica_pronto_sem_app_global(self):
        util.salvar_json(self.canal.pasta_credenciais / "client_secret.json", arquivo_google())
        util.salvar_json(self.canal.caminho_token_youtube, token_google())
        resposta = rotas_apis.ver_apis_youtube()
        self.assertFalse(resposta["app"]["configurado"])
        self.assertTrue(resposta["pronto"])
        self.assertTrue(resposta["canais"][0]["app_configurado"])
        self.assertEqual(resposta["canais"][0]["origem_app"], "canal")
        self.assertNotIn("segredo-sintetico", json.dumps(resposta))

    def test_app_global_continua_valendo_para_canais_sem_configuracao_propria(self):
        util.salvar_json(self.global_json, arquivo_google())
        util.salvar_json(self.canal.caminho_token_youtube, token_google())
        resposta = rotas_apis.ver_apis_youtube()
        self.assertTrue(resposta["pronto"])
        self.assertEqual(resposta["canais"][0]["origem_app"], "instalacao")

    def test_app_global_em_formato_inesperado_nao_derruba_aba(self):
        util.salvar_json(self.global_json, {"installed": ["inválido"]})
        resposta = rotas_apis.ver_apis_youtube()
        self.assertFalse(resposta["pronto"])
        self.assertFalse(resposta["app"]["configurado"])
        self.assertTrue(resposta["app"]["erro"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
