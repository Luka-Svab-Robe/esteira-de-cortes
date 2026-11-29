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
from esteira import canal as canal_mod, config, projeto as projeto_mod, util
from esteira.modulos import m6_publicacao as m6


def arquivo_google():
    return {"installed": {"client_id": "cliente-sintetico.apps.googleusercontent.com", "client_secret": "segredo-sintetico",
        "project_id": "projeto-sintetico", "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token", "redirect_uris": ["http://localhost"]}}


def token_google():
    dados = arquivo_google()["installed"]
    return {"token": "token-sintetico", "refresh_token": "refresh-sintetico", "client_id": dados["client_id"],
            "client_secret": dados["client_secret"], "token_uri": dados["token_uri"], "scopes": m6.ESCOPOS}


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
                                  (projeto_mod, "PASTA_PROJETOS", self.raiz / "projetos"),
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
        util.salvar_json(canal.pasta_credenciais / "client_secret.json", arquivo_google())
        util.salvar_json(canal.caminho_token_youtube, token_google())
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
        util.salvar_json(self.canais["ana"].pasta_credenciais / "client_secret.json", arquivo_google())
        util.salvar_json(self.canais["ana"].caminho_token_youtube, token_google())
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

    def test_token_antigo_nao_verifica_cliente_novo_ou_apenas_leitura(self):
        api = self.api()
        c = self.canais["ana"]
        util.salvar_json(c.pasta_credenciais / "client_secret.json", arquivo_google())
        for token in ({**token_google(), "client_id": "outro.apps.googleusercontent.com"},
                      {**token_google(), "scopes": ["https://www.googleapis.com/auth/youtube.readonly"]}):
            util.salvar_json(c.caminho_token_youtube, token)
            with patch.object(m6, "servico", side_effect=AssertionError("não consultar com acesso incompatível")):
                r = api.post("/api/canais/ana/youtube/verificar")
            self.assertEqual(r.status_code, 409, r.text)
            self.assertFalse(api.get("/api/canais/ana/youtube/configuracao").json()["verificado"])

    def preparar_pendente(self):
        from esteira import youtube_conexao

        c = self.canais["ana"]
        util.salvar_json(c.pasta_credenciais / "client_secret.json", arquivo_google())
        util.salvar_json(c.caminho_token_youtube, {**token_google(), "token": "token-antigo"})
        util.salvar_json(c.pasta_credenciais / "canal_youtube.json", {"id": "canal-antigo", "titulo": "Canal anterior"})
        youtube_conexao.guardar_pendente(c, json.dumps(token_google()), {"id": "canal-novo", "titulo": "Canal escolhido", "handle": "@novo"})
        return c

    def test_candidato_persiste_sem_ativar_e_so_confirmacao_correta_promove(self):
        api = self.api()
        c = self.preparar_pendente()
        antes = c.caminho_token_youtube.read_bytes()
        self.srv._conexoes.clear()  # reinício do painel não deve ativar a conta candidata
        situacao = api.get("/api/canais/ana/youtube/configuracao").json()
        self.assertTrue(situacao["pendente"])
        self.assertEqual(situacao["perfil"]["id"], "canal-novo")
        self.assertEqual(situacao["perfil_atual"]["id"], "canal-antigo")
        self.assertEqual(c.caminho_token_youtube.read_bytes(), antes)
        corpo = {"tentativa": situacao["tentativa"], "canal_remoto_id": "canal-novo"}
        errado = api.post("/api/canais/ana/youtube/confirmar", json={**corpo, "tentativa": "outra"})
        self.assertEqual(errado.status_code, 409)
        self.assertEqual(c.caminho_token_youtube.read_bytes(), antes)
        confirmado = api.post("/api/canais/ana/youtube/confirmar", json=corpo)
        self.assertEqual(confirmado.status_code, 200, confirmado.text)
        self.assertEqual(util.ler_json(c.caminho_token_youtube)["esteira_perfil"]["id"], "canal-novo")
        self.assertFalse(api.get("/api/canais/ana/youtube/configuracao").json()["pendente"])

    def test_troca_de_canal_com_envios_existentes_e_recusada(self):
        from esteira.projeto import Projeto

        api = self.api()
        c = self.preparar_pendente()
        antes = c.caminho_token_youtube.read_bytes()
        s = api.get("/api/canais/ana/youtube/configuracao").json()
        with patch.object(Projeto, "listar", return_value=[SimpleNamespace(tem_envios_youtube=lambda: True)]):
            r = api.post("/api/canais/ana/youtube/confirmar", json={"tentativa": s["tentativa"], "canal_remoto_id": "canal-novo"})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(c.caminho_token_youtube.read_bytes(), antes)

    def test_oauth_do_painel_nao_altera_token_nem_perfil_antes_da_confirmacao(self):
        from painel import youtube_config

        c = self.canais["ana"]
        youtube_config.guardar(c, arquivo_google())
        util.salvar_json(c.caminho_token_youtube, {**token_google(), "token": "anterior"})
        util.salvar_json(c.pasta_credenciais / "canal_youtube.json", {"id": "anterior"})
        antes = c.caminho_token_youtube.read_bytes()
        cred = SimpleNamespace(token="novo", refresh_token="refresh", granted_scopes=m6.ESCOPOS,
                               to_json=lambda: json.dumps(token_google()))
        fluxo = SimpleNamespace(run_local_server=lambda **k: cred)
        with patch("google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file", return_value=fluxo), \
             patch("googleapiclient.discovery.build", return_value=object()), \
             patch.object(m6, "atualizar_perfil", return_value={"id": "escolhido"}) as perfil:
            m6.autenticar(c, confirmacao_pendente=True)
        self.assertFalse(perfil.call_args.kwargs["persistir"])
        self.assertEqual(c.caminho_token_youtube.read_bytes(), antes)
        self.assertEqual(util.ler_json(c.pasta_credenciais / "canal_youtube.json")["id"], "anterior")

    def test_pendencia_invalida_apos_troca_de_arquivo_ou_expiracao(self):
        from esteira import youtube_conexao

        api = self.api()
        c = self.preparar_pendente()
        s = api.get("/api/canais/ana/youtube/configuracao").json()
        with patch.object(youtube_conexao.time, "time", return_value=10**12):
            expirado = api.get("/api/canais/ana/youtube/configuracao").json()
            self.assertFalse(expirado["pendente"])
            self.assertFalse(expirado["verificado"])
        novo = arquivo_google()
        novo["installed"]["client_secret"] = "outro-segredo"
        self.assertEqual(api.put("/api/canais/ana/youtube/configuracao?substituir=true", json=novo).status_code, 200)
        self.assertFalse(api.get("/api/canais/ana/youtube/configuracao").json()["pendente"])
        self.assertEqual(api.post("/api/canais/ana/youtube/confirmar", json={"tentativa": s["tentativa"], "canal_remoto_id": "canal-novo"}).status_code, 409)

    def test_confirmacao_repete_e_renovacao_preserva_identidade_mesmo_sem_cache_visual(self):
        from esteira import youtube_conexao

        api = self.api()
        c = self.preparar_pendente()
        s = api.get("/api/canais/ana/youtube/configuracao").json()
        corpo = {"tentativa": s["tentativa"], "canal_remoto_id": "canal-novo"}
        with patch.object(m6, "guardar_perfil", side_effect=OSError("cache indisponível")):
            self.assertEqual(api.post("/api/canais/ana/youtube/confirmar", json=corpo).status_code, 200)
        self.assertEqual(youtube_conexao.perfil_conectado(c)["id"], "canal-novo")
        m6._salvar_token(c.caminho_token_youtube, json.dumps({**token_google(), "token": "renovado"}), preservar_identidade=True)
        self.assertEqual(youtube_conexao.perfil_conectado(c)["id"], "canal-novo")
        self.assertEqual(api.post("/api/canais/ana/youtube/confirmar", json=corpo).status_code, 200)
        self.assertFalse(api.get("/api/canais/ana/youtube/configuracao").json()["pendente"])

    def test_confirmacao_recusa_canal_errado_e_outro_usuario(self):
        api = self.api()
        c = self.preparar_pendente()
        antes = c.caminho_token_youtube.read_bytes()
        s = api.get("/api/canais/ana/youtube/configuracao").json()
        corpo = {"tentativa": s["tentativa"], "canal_remoto_id": "outro-canal"}
        self.assertEqual(api.post("/api/canais/ana/youtube/confirmar", json=corpo).status_code, 409)
        self.assertEqual(api.post("/api/canais/bia/youtube/confirmar", json=corpo).status_code, 404)
        self.assertEqual(c.caminho_token_youtube.read_bytes(), antes)

    def test_perfil_candidato_nao_baixa_foto_nem_escreve_cache(self):
        c = self.canais["ana"]
        pedido = SimpleNamespace(execute=lambda: {"items": [{"id": "novo", "snippet": {
            "title": "Novo", "customUrl": "novo", "thumbnails": {"high": {"url": "https://foto.invalid/foto.jpg"}}}}]})
        yt = SimpleNamespace(channels=lambda: SimpleNamespace(list=lambda **k: pedido))
        with patch("requests.get", side_effect=AssertionError("foto só após confirmar")):
            perfil = m6.atualizar_perfil(c, yt, persistir=False)
        self.assertEqual(perfil["handle"], "@novo")
        self.assertFalse(c.pasta_credenciais.exists())
        self.assertFalse((c.pasta / "assets").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
