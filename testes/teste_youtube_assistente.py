"""Assistente YouTube com arquivos, contas e fornecedor inteiramente sintéticos."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from esteira import canal as canal_mod, config
from esteira.modulos import m6_publicacao as m6


def arquivo_google():
    return {"installed": {"client_id": "cliente-sintetico.apps.googleusercontent.com", "client_secret": "segredo-sintetico",
        "project_id": "projeto-sintetico", "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token", "redirect_uris": ["http://localhost"]}}


class AssistenteYouTube(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name)
        self.canais = {}
        for nome in ("ana", "bia"):
            pasta = self.raiz / nome
            pasta.mkdir()
            cfg = copy.deepcopy(canal_mod.PADRAO)
            cfg["editorial"]["tipo_canal"] = "cortes"
            self.canais[nome] = canal_mod.Canal(nome, pasta, cfg)
        for obj, chave, valor in ((config, "carregar_env", lambda: None),
                                  (m6, "caminho_env", lambda *a: self.raiz / "global.json")):
            p = patch.object(obj, chave, valor)
            p.start()
            self.addCleanup(p.stop)

    def api(self):
        from painel import rotas_youtube

        def canal(c):
            if c != "ana":
                raise HTTPException(404, "Canal não encontrado")
            return self.canais[c]
        self.srv = SimpleNamespace(_canal_cortes=canal, _conexoes={}, _trava_conexoes=threading.RLock())
        p = patch.object(rotas_youtube, "_srv", return_value=self.srv)
        p.start()
        self.addCleanup(p.stop)
        app = FastAPI()
        app.include_router(rotas_youtube.router)
        cliente = TestClient(app)
        self.addCleanup(cliente.close)
        return cliente

    def test_arquivo_fica_no_canal_e_status_nao_devolve_segredo(self):
        api = self.api()
        r = api.put("/api/canais/ana/youtube/configuracao", json=arquivo_google())
        self.assertEqual(r.status_code, 200, r.text)
        destino = self.canais["ana"].pasta_credenciais / "client_secret.json"
        self.assertEqual(json.loads(destino.read_text())["installed"]["client_secret"], "segredo-sintetico")
        self.assertEqual(m6.caminho_segredo(self.canais["ana"]), destino)
        self.assertFalse((self.canais["bia"].pasta_credenciais / "client_secret.json").exists())
        status = api.get("/api/canais/ana/youtube/configuracao")
        self.assertTrue(status.json()["configurado"])
        self.assertEqual(status.json()["origem"], "canal")
        for segredo in ("segredo-sintetico", "cliente-sintetico", "client_secret", "client_id"):
            self.assertNotIn(segredo, status.text + r.text)

    def test_arquivo_invalido_destinos_estranhos_e_tipo_web_sao_recusados(self):
        api = self.api()
        for mudar in (lambda d: d.update(web=d.pop("installed")),
                      lambda d: d["installed"].update(auth_uri="https://falso.invalid/autorizacao"),
                      lambda d: d["installed"].update(token_uri="https://falso.invalid/token"),
                      lambda d: d["installed"].update(auth_uri=[]),
                      lambda d: d["installed"].update(redirect_uris=["https://falso.invalid/voltar"]),
                      lambda d: d["installed"].update(client_secret="")):
            dados = arquivo_google()
            mudar(dados)
            r = api.put("/api/canais/ana/youtube/configuracao", json=dados)
            self.assertEqual(r.status_code, 400)
            self.assertNotIn("segredo-sintetico", r.text)
        self.assertEqual(api.put("/api/canais/ana/youtube/configuracao", content=b"{invalido").status_code, 400)
        self.assertEqual(api.put("/api/canais/ana/youtube/configuracao", content=b"x" * 70000).status_code, 413)
        self.assertFalse(self.canais["ana"].pasta_credenciais.exists())

    def test_substituir_exige_decisao_e_recusa_fluxo_em_andamento(self):
        api = self.api()
        url = "/api/canais/ana/youtube/configuracao"
        self.assertEqual(api.put(url, json=arquivo_google()).status_code, 200)
        novo = arquivo_google()
        novo["installed"]["client_secret"] = "novo-segredo-sintetico"
        self.assertEqual(api.put(url, json=novo).status_code, 409)
        self.srv._conexoes["ana"] = {"em_andamento": True}
        self.assertEqual(api.put(url + "?substituir=true", json=novo).status_code, 409)
        self.srv._conexoes.clear()
        self.assertEqual(api.put(url + "?substituir=true", json=novo).status_code, 200)
        salvo = json.loads((self.canais["ana"].pasta_credenciais / "client_secret.json").read_text())
        self.assertEqual(salvo["installed"]["client_secret"], "novo-segredo-sintetico")

    def test_canal_de_outra_pessoa_e_recusado_antes_de_gravar(self):
        api = self.api()
        self.assertEqual(api.put("/api/canais/bia/youtube/configuracao", json=arquivo_google()).status_code, 404)
        self.assertFalse(self.canais["bia"].pasta_credenciais.exists())

    def test_configuracao_global_legada_continua_disponivel(self):
        global_json = self.raiz / "global.json"
        global_json.write_text(json.dumps(arquivo_google()))
        api = self.api()
        r = api.get("/api/canais/ana/youtube/configuracao")
        self.assertEqual(r.json()["origem"], "instalacao")
        self.assertEqual(m6.caminho_segredo(self.canais["ana"]), global_json)

    def test_verificacao_identifica_canal_sem_enviar_nada(self):
        api = self.api()
        canal = self.canais["ana"]
        canal.pasta_credenciais.mkdir()
        canal.caminho_token_youtube.write_text('{"token":"sintetico"}')
        antes = copy.deepcopy(canal.cfg)
        class Pedido:
            def execute(self):
                return {"items": [{"id": "canal-sintetico", "snippet": {"title": "Canal Teste", "customUrl": "@teste"}}]}
        youtube = SimpleNamespace(channels=lambda: SimpleNamespace(list=lambda **k: Pedido()))
        with patch.object(m6, "servico", return_value=youtube), \
             patch.object(m6, "publicar", side_effect=AssertionError("verificar não publica")):
            r = api.post("/api/canais/ana/youtube/verificar")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["perfil"]["id"], "canal-sintetico")
        self.assertTrue(r.json()["verificado"])
        self.assertEqual(canal.cfg, antes)

    def test_erro_do_fornecedor_nao_vaza_e_nao_parece_conectado(self):
        api = self.api()
        self.canais["ana"].pasta_credenciais.mkdir()
        self.canais["ana"].caminho_token_youtube.write_text('{"token":"sintetico"}')
        with patch.object(m6, "servico", side_effect=RuntimeError("client_secret=SEGREDO-PRIVADO")):
            r = api.post("/api/canais/ana/youtube/verificar")
        self.assertEqual(r.status_code, 502)
        self.assertNotIn("SEGREDO-PRIVADO", r.text + str(self.srv._conexoes))
        self.assertFalse(api.get("/api/canais/ana/youtube/configuracao").json()["verificado"])

    def test_oauth_usa_arquivo_do_canal_e_exige_acesso_continuo_e_canal_valido(self):
        from painel import youtube_config

        c = self.canais["ana"]
        youtube_config.guardar(c, arquivo_google())
        cred = SimpleNamespace(token="token-sintetico", refresh_token="refresh-sintetico", granted_scopes=m6.ESCOPOS,
                               to_json=lambda: '{"token":"token-sintetico"}')
        fluxo = SimpleNamespace(run_local_server=lambda **k: cred)
        with patch("google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file", return_value=fluxo) as criar, \
             patch("googleapiclient.discovery.build", return_value=object()), \
             patch.object(m6, "atualizar_perfil", return_value={"id": "canal-falso", "titulo": "Teste"}):
            self.assertEqual(m6.autenticar(c)["id"], "canal-falso")
        self.assertEqual(criar.call_args.args[0], str(c.pasta_credenciais / "client_secret.json"))
        anterior = c.caminho_token_youtube.read_bytes()
        for refresh, escopos, perfil in ((None, m6.ESCOPOS, {"id": "falso"}),
                                          ("refresh", [], {"id": "falso"}), ("refresh", m6.ESCOPOS, {})):
            cred.refresh_token, cred.granted_scopes = refresh, escopos
            with patch("google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file", return_value=fluxo), \
                 patch("googleapiclient.discovery.build", return_value=object()), \
                 patch.object(m6, "atualizar_perfil", return_value=perfil):
                with self.assertRaises(m6.ErroPublicacao):
                    m6.autenticar(c)
            self.assertEqual(c.caminho_token_youtube.read_bytes(), anterior)

    def test_inicio_do_oauth_registra_pendencia_antes_da_thread(self):
        from painel import contas, youtube_config

        with patch.multiple(contas, PASTA_DADOS=self.raiz / "dados", BANCO=self.raiz / "dados/p.db", CHAVE=self.raiz / "dados/.chave"):
            from painel import servidor
        c = self.canais["ana"]
        youtube_config.guardar(c, arquivo_google())
        inicios = []
        class ThreadFalsa:
            def __init__(self, **kwargs):
                pass
            def start(self):
                inicios.append(servidor._conexoes["ana"]["em_andamento"])
        with patch.object(servidor, "_canal_cortes", return_value=c), patch.object(servidor, "_conexoes", {}), \
             patch.object(servidor.threading, "Thread", ThreadFalsa):
            servidor.conectar_youtube("ana")
            servidor.conectar_youtube("ana")
        self.assertEqual(inicios, [True])


if __name__ == "__main__":
    unittest.main(verbosity=2)
