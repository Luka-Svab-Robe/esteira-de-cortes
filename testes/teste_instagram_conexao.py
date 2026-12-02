"""Conexão Instagram inteiramente sintética; nenhuma credencial ou conta real."""
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from esteira import instagram_conexao as conexao
from esteira.modulos.instagram_api import Meta, ErroInstagram, PERMISSOES


class Conexao(unittest.TestCase):
    def test_mesmo_perfil_nao_pode_criar_duas_agendas_em_canais_diferentes(self):
        self.configurar(self.outro)
        from esteira import util
        util.salvar_json(self.outro.pasta_credenciais / "instagram_conexao.json", {
            "ativo": {"perfil": {"id": "101", "username": "cortes"}, "access_token": "OUTRO_PRIVADO"}})
        self.retorno()
        estado = conexao.situacao(self.canal)
        with self.assertRaises(ErroInstagram):
            conexao.confirmar(self.canal, estado["tentativa"], "101")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        pasta = Path(self.tmp.name) / "sintetico"
        pasta.mkdir()
        self.canal = SimpleNamespace(id="sintetico", pasta=pasta, pasta_credenciais=pasta / "credenciais", cfg={})
        self.outro = SimpleNamespace(id="outro", pasta=Path(self.tmp.name) / "outro",
                                     pasta_credenciais=Path(self.tmp.name) / "outro" / "credenciais", cfg={})
        self.outro.pasta.mkdir()
        self.projetos = patch("esteira.projeto.Projeto.listar", return_value=[]).start()
        self.addCleanup(patch.stopall)
        self.meta = patch.object(conexao, "Meta").start().return_value
        self.meta.inspecionar_token.return_value = self.debug()
        self.meta.trocar_token.return_value = {"access_token": "LONGO_PRIVADO", "expires_in": 5000000}
        self.meta.listar_perfis.return_value = [
            {"id": "101", "username": "cortes", "nome": "Cortes", "page_id": "201",
             "access_token": "PAGINA_PRIVADA"},
            {"id": "102", "username": "outro", "nome": "Outro", "page_id": "202",
             "access_token": "OUTRA_PRIVADA"}]
        self.meta.perfil.return_value = {"id": "101", "username": "cortes", "name": "Cortes"}

    def debug(self, **dados):
        return {"is_valid": True, "app_id": "123", "type": "USER", "user_id": "789",
                "scopes": list(PERMISSOES), "expires_at": int(time.time()) + 5000000, **dados}

    def configurar(self, canal=None, **dados):
        return conexao.configurar(canal or self.canal, {"app_id": "123", "app_secret": "SEGREDO_PRIVADO", **dados})

    def retorno(self, canal=None):
        canal = canal or self.canal
        self.configurar(canal)
        inicio = conexao.iniciar(canal)
        state = parse_qs(urlparse(inicio["url"]).query)["state"][0]
        url = conexao.REDIRECT_URI + "#access_token=CURTO_PRIVADO&state=" + state
        return inicio, url, conexao.receber_retorno(canal, url)

    def conectar(self):
        inicio, _, _ = self.retorno()
        conexao.confirmar(self.canal, inicio["tentativa"], "101")
        return inicio

    def assertSeguro(self, dados):
        texto = json.dumps(dados)
        for segredo in ("SEGREDO_PRIVADO", "CURTO_PRIVADO", "LONGO_PRIVADO", "PAGINA_PRIVADA", "OUTRA_PRIVADA"):
            self.assertNotIn(segredo, texto)

    def test_configuracao_isolada_e_resposta_sem_segredos(self):
        self.assertSeguro(self.configurar())
        self.assertTrue(conexao.situacao(self.canal)["configurado"])
        self.assertFalse(conexao.situacao(self.outro)["configurado"])
        self.assertTrue(self.canal.pasta_credenciais.is_dir())

    def test_chave_recusada_ao_salvar_nao_substitui_configuracao(self):
        self.configurar()
        antes = conexao._arquivo(self.canal).read_bytes()
        self.meta.verificar_aplicativo.side_effect = ErroInstagram("A Meta recusou as credenciais do aplicativo.")
        with self.assertRaisesRegex(ErroInstagram, "credenciais do aplicativo"):
            self.configurar(app_secret="OUTRO_SEGREDO")
        self.assertEqual(conexao._arquivo(self.canal).read_bytes(), antes)

    def test_salvar_confere_aplicativo_mesmo_mantendo_chave_anterior(self):
        self.configurar()
        self.meta.verificar_aplicativo.reset_mock()
        conexao.configurar(self.canal, {"app_id": "123"})
        self.meta.verificar_aplicativo.assert_called_once()
        self.meta.inspecionar_token.assert_not_called()

    def test_erro_inesperado_ao_conferir_chave_nao_vaza_credenciais(self):
        self.meta.verificar_aplicativo.side_effect = RuntimeError("SEGREDO_PRIVADO")
        with self.assertRaises(ErroInstagram) as exc:
            self.configurar()
        self.assertSeguro(str(exc.exception))
        self.assertFalse(conexao._arquivo(self.canal).exists())

    def test_token_do_explorer_so_ativa_com_confirmacao_e_nao_vaza(self):
        self.configurar()
        estado = conexao.receber_token(self.canal, "CURTO_PRIVADO")
        self.assertFalse(estado["conectado"])
        self.assertTrue(estado["pendente"])
        self.assertSeguro(estado)
        self.assertNotIn("CURTO_PRIVADO", conexao._arquivo(self.canal).read_text())
        conexao.confirmar(self.canal, estado["tentativa"], "101")
        self.assertTrue(conexao.situacao(self.canal)["conectado"])
        self.meta.publicar_container.assert_not_called()

    def test_token_direto_valida_aplicativo_tipo_permissoes_e_prazo(self):
        self.configurar()
        for dados in ({"app_id": "999"}, {"type": "PAGE"}, {"scopes": []}, {"expires_at": 1}):
            with self.subTest(dados=dados):
                self.meta.inspecionar_token.return_value = self.debug(**dados)
                with self.assertRaises(ErroInstagram) as erro:
                    conexao.receber_token(self.canal, "CURTO_PRIVADO")
                self.assertNotIn("CURTO_PRIVADO", str(erro.exception))
                self.assertFalse(conexao.situacao(self.canal)["pendente"])
        self.meta.listar_perfis.assert_not_called()

    def test_token_direto_rejeita_url_valor_invalido_e_falta_de_configuracao(self):
        with self.assertRaises(ErroInstagram):
            conexao.receber_token(self.canal, "CURTO_PRIVADO")
        self.configurar()
        for token in (None, "", "https://facebook.com/#access_token=X", "X\nY", "X" * 16385):
            with self.subTest(token=type(token)), self.assertRaises(ErroInstagram):
                conexao.receber_token(self.canal, token)
        self.meta.inspecionar_token.assert_not_called()

    def test_token_curto_e_trocado_e_revalidado(self):
        self.configurar()
        self.meta.inspecionar_token.side_effect = [
            self.debug(expires_at=time.time() + 3600), self.debug()]
        estado = conexao.receber_token(self.canal, "CURTO_PRIVADO")
        self.assertTrue(estado["pendente"])
        self.meta.trocar_token.assert_called_once()
        self.assertEqual(self.meta.inspecionar_token.call_count, 2)

    def test_diagnostico_identifica_emissor_tipo_e_permissoes_sem_expor_token(self):
        self.configurar()
        for dados, texto in (({"app_id": "999"}, "outro aplicativo"),
                             ({"type": "PAGE"}, "token de usuário"),
                             ({"scopes": ["pages_show_list", "pages_read_engagement"]}, "instagram_content_publish")):
            with self.subTest(dados=dados):
                self.meta.inspecionar_token.return_value = self.debug(**dados)
                with self.assertRaisesRegex(ErroInstagram, texto) as exc:
                    conexao.receber_token(self.canal, "CURTO_PRIVADO")
                self.assertSeguro(str(exc.exception))
                self.assertEqual(conexao.situacao(self.canal)["erro"], str(exc.exception))

    def test_diagnostico_identifica_etapa_da_falha_e_preserva_ativo(self):
        self.conectar()
        self.meta.inspecionar_token.return_value = self.debug(expires_at=time.time() + 3600)
        self.meta.trocar_token.side_effect = ErroInstagram("A Meta não respondeu agora.", recuperavel=True)
        with self.assertRaisesRegex(ErroInstagram, "Troca do token") as exc:
            conexao.receber_token(self.canal, "CURTO_PRIVADO")
        self.assertTrue(exc.exception.recuperavel)
        self.assertTrue(conexao.situacao(self.canal)["conectado"])
        self.assertSeguro(conexao.situacao(self.canal))
        self.meta.trocar_token.side_effect = RuntimeError("CURTO_PRIVADO SEGREDO_PRIVADO")
        with self.assertRaises(ErroInstagram) as exc:
            conexao.receber_token(self.canal, "CURTO_PRIVADO")
        self.assertSeguro(str(exc.exception))

    def test_oauth_desktop_fixo_tentativa_aleatoria_e_sem_publicacao(self):
        self.configurar()
        primeiro = conexao.iniciar(self.canal)
        segundo = conexao.iniciar(self.canal)
        self.assertNotEqual(primeiro["tentativa"], segundo["tentativa"])
        u = urlparse(segundo["url"])
        self.assertEqual(u.netloc, "www.facebook.com")
        q = parse_qs(u.query)
        self.assertEqual(q["redirect_uri"], [conexao.REDIRECT_URI])
        self.assertEqual(q["response_type"], ["token"])
        self.assertGreaterEqual(len(q["state"][0]), 32)
        self.meta.criar_container.assert_not_called()
        self.meta.publicar_container.assert_not_called()

    def test_receber_retorno_so_ativa_apos_confirmar_id_e_tentativa(self):
        inicio, _, candidato = self.retorno()
        self.assertFalse(conexao.situacao(self.canal)["conectado"])
        self.assertSeguro(candidato)
        self.assertEqual(len(candidato["perfis"]), 2)
        with self.assertRaises(ErroInstagram):
            conexao.confirmar(self.canal, "outra", "101")
        with self.assertRaises(ErroInstagram):
            conexao.confirmar(self.canal, inicio["tentativa"], "999")
        p = conexao.confirmar(self.canal, inicio["tentativa"], "101")
        self.assertEqual(p["id"], "101")
        self.assertEqual(conexao.confirmar(self.canal, inicio["tentativa"], "101"), p)
        with self.assertRaises(ErroInstagram):
            conexao.confirmar(self.canal, inicio["tentativa"], "102")
        self.assertEqual(conexao.perfil_conectado(self.canal), p)
        self.assertSeguro(conexao.situacao(self.canal))
        privado = conexao.credenciais(self.canal)
        self.assertEqual(privado["access_token"], "PAGINA_PRIVADA")
        self.assertEqual(privado["app_id"], "123")
        self.assertEqual(privado["app_secret"], "SEGREDO_PRIVADO")

    def test_origem_fragmento_state_e_repeticao_sao_validados(self):
        self.configurar()
        inicio = conexao.iniciar(self.canal)
        state = parse_qs(urlparse(inicio["url"]).query)["state"][0]
        for url in ("https://malicioso.test/#access_token=X&state=" + state,
                    conexao.REDIRECT_URI + "?access_token=X&state=" + state,
                    conexao.REDIRECT_URI + "#access_token=X&state=errado",
                    conexao.REDIRECT_URI + "#access_token=X&state=" + state + "&state=" + state,
                    conexao.REDIRECT_URI.replace("www.facebook.com", "www.facebook.com:443") + "#access_token=X&state=" + state):
            with self.subTest(url=url), self.assertRaises(ErroInstagram):
                conexao.receber_retorno(self.canal, url)
        self.meta.inspecionar_token.assert_not_called()
        url = conexao.REDIRECT_URI + "#access_token=CURTO_PRIVADO&state=" + state
        conexao.receber_retorno(self.canal, url)
        with self.assertRaises(ErroInstagram):
            conexao.receber_retorno(self.canal, url)

    def test_token_invalido_emissor_expiracao_tipo_e_permissoes_recusados(self):
        for dados in ({"is_valid": False}, {"app_id": "999"}, {"expires_at": 1},
                      {"data_access_expires_at": 1}, {"scopes": ["instagram_basic"]},
                      {"type": "PAGE"}, {"expires_at": None}):
            with self.subTest(dados=dados):
                self.meta.inspecionar_token.return_value = self.debug(**dados)
                with self.assertRaises(ErroInstagram) as exc:
                    self.retorno()
                self.assertSeguro(str(exc.exception))
                self.assertFalse(conexao.situacao(self.canal)["conectado"])

    def test_state_e_candidato_expiram(self):
        self.configurar()
        inicio = conexao.iniciar(self.canal)
        state = parse_qs(urlparse(inicio["url"]).query)["state"][0]
        futuro = time.time() + 4000
        with patch.object(conexao.time, "time", return_value=futuro), self.assertRaises(ErroInstagram):
            conexao.receber_retorno(self.canal, conexao.REDIRECT_URI + "#access_token=X&state=" + state)
        inicio, _, _ = self.retorno()
        with patch.object(conexao.time, "time", return_value=futuro):
            self.assertFalse(conexao.situacao(self.canal)["pendente"])
            with self.assertRaises(ErroInstagram):
                conexao.confirmar(self.canal, inicio["tentativa"], "101")

    def test_token_curto_e_trocado_e_inspecionado_de_novo(self):
        self.meta.inspecionar_token.side_effect = [self.debug(expires_at=time.time() + 3600), self.debug()]
        self.retorno()
        self.meta.trocar_token.assert_called_once()
        self.assertGreaterEqual(self.meta.inspecionar_token.call_count, 2)

    def test_configuracao_alterada_invalida_conexao_e_pendencias(self):
        inicio = self.conectar()
        self.configurar(app_id="456")
        self.assertFalse(conexao.situacao(self.canal)["conectado"])
        with self.assertRaises(ErroInstagram):
            conexao.confirmar(self.canal, inicio["tentativa"], "101")

    def test_configuracao_nunca_aceita_endpoint_arbitrario(self):
        for dados in ({"redirect_uri": "https://malicioso.test"}, {"api_url": "https://malicioso.test"},
                      {"app_id": "../me"}, {"horarios": ["25:00"]}, {"dias": []}, {"fuso": "inexistente"}):
            with self.subTest(dados=dados), self.assertRaises(ErroInstagram):
                self.configurar(**dados)

    def test_agenda_persistida_na_identidade_sem_tocar_youtube(self):
        identidade = self.canal.pasta / "identidade.yaml"
        identidade.write_text("publicacao:\n  horarios_shorts: ['12:00']\n", encoding="utf-8")
        self.configurar(horarios=["20:30"], dias=["seg", "sex"], fuso="America/Sao_Paulo")
        self.assertEqual(self.canal.cfg["instagram"]["horarios"], ["20:30"])
        self.assertIn("12:00", identidade.read_text(encoding="utf-8"))
        self.assertIn("instagram:", identidade.read_text(encoding="utf-8"))

    def test_verificacao_falha_fecha_acesso_e_resposta_nao_expoe_excecao(self):
        self.conectar()
        self.meta.inspecionar_token.side_effect = RuntimeError("SEGREDO_PRIVADO CURTO_PRIVADO")
        with self.assertRaises(ErroInstagram) as exc:
            conexao.verificar(self.canal)
        self.assertSeguro(str(exc.exception))
        self.assertFalse(conexao.situacao(self.canal)["verificado"])

    def test_troca_de_destino_com_fila_ativa_e_recusada(self):
        self.conectar()
        self.projetos.return_value = [SimpleNamespace(ler=lambda *args: {"itens": [{"estado": "agendado"}]})]
        inicio = conexao.iniciar(self.canal)
        state = parse_qs(urlparse(inicio["url"]).query)["state"][0]
        conexao.receber_retorno(self.canal, conexao.REDIRECT_URI + "#access_token=X&state=" + state)
        with self.assertRaisesRegex(ErroInstagram, "fila|destino"):
            conexao.confirmar(self.canal, inicio["tentativa"], "102")
        with self.assertRaises(ErroInstagram):
            self.configurar(app_id="456")
        self.assertEqual(conexao.perfil_conectado(self.canal)["id"], "101")


class Adaptador(unittest.TestCase):
    def setUp(self):
        self.http = Mock()
        self.meta = Meta("TOKEN_SINTETICO", "123", "SEGREDO_SINTETICO", session=self.http)

    def responder(self, dados, status=200):
        resposta = Mock(status_code=status)
        resposta.json.return_value = dados
        self.http.request.return_value = resposta
        return resposta

    def test_verificar_aplicativo_usa_client_credentials_sem_token_usuario(self):
        self.responder({"access_token": "APP_TOKEN_PRIVADO", "token_type": "bearer"})
        self.meta.verificar_aplicativo()
        args, kw = self.http.request.call_args
        self.assertEqual(args, ("GET", "https://graph.facebook.com/v27.0/oauth/access_token"))
        self.assertEqual(kw["params"], {"client_id": "123", "client_secret": "SEGREDO_SINTETICO", "grant_type": "client_credentials"})
        self.assertNotIn("Authorization", kw["headers"])
        self.assertFalse(kw["allow_redirects"])

    def test_validacao_chave_rejeita_corpo_incompleto_e_recusa_da_meta(self):
        for dados, status in (({}, 200), ({"access_token": 123}, 200),
                              ({"error": {"code": 190, "message": "SEGREDO_SINTETICO"}}, 401)):
            self.responder(dados, status)
            with self.assertRaises(ErroInstagram) as exc:
                self.meta.verificar_aplicativo()
            self.assertNotIn("SINTETICO", str(exc.exception))

    def test_criar_reel_resumivel_sem_url_publica_e_sem_publicar(self):
        self.responder({"id": "301"})
        resultado = self.meta.criar_container("101", "Uma legenda")
        self.assertEqual(resultado, {"id": "301", "uri": "https://rupload.facebook.com/ig-api-upload/v27.0/301"})
        _, url = self.http.request.call_args.args
        self.assertEqual(url, "https://graph.facebook.com/v27.0/101/media")
        kw = self.http.request.call_args.kwargs
        self.assertEqual(kw["data"]["upload_type"], "resumable")
        self.assertEqual(kw["data"]["media_type"], "REELS")
        self.assertFalse(kw["allow_redirects"])
        self.assertTrue(kw["timeout"])

    def test_upload_valida_host_caminho_e_id_antes_de_abrir_arquivo(self):
        for uri in ("https://malicioso.test/301", "https://rupload.facebook.com.evil/301",
                    "http://rupload.facebook.com/ig-api-upload/v27.0/301",
                    "https://rupload.facebook.com/ig-api-upload/v27.0/999",
                    "https://rupload.facebook.com/ig-api-upload/v27.0/301?token=X"):
            with self.subTest(uri=uri), self.assertRaises(ErroInstagram):
                self.meta.enviar_arquivo("301", uri, Path("inexistente.mp4"))
        self.http.request.assert_not_called()

    def test_upload_retoma_por_offset_com_arquivo_em_fluxo(self):
        self.responder({"success": True})
        observado = {}
        def envio(*args, **kw):
            observado.update(kw)
            observado["bytes"] = kw["data"].read()
            return self.http.request.return_value
        self.http.request.side_effect = envio
        with tempfile.TemporaryDirectory() as tmp:
            arquivo = Path(tmp) / "video.mp4"
            arquivo.write_bytes(b"0123456789")
            with patch.object(self.meta, "status_container", return_value={"status_code": "IN_PROGRESS", "video_status": {"uploading_phase": {"bytes_transferred": 4}}}):
                self.meta.enviar_arquivo("301", "https://rupload.facebook.com/ig-api-upload/v27.0/301", arquivo)
        self.assertEqual(observado["bytes"], b"456789")
        self.assertEqual(observado["headers"]["offset"], "4")
        self.assertEqual(observado["headers"]["file_size"], "10")
        self.assertFalse(observado["allow_redirects"])

    def test_erros_nao_carregam_corpo_remoto_token_ou_excecao_http(self):
        self.responder({"error": {"message": "TOKEN_SINTETICO SEGREDO_SINTETICO"}}, 400)
        with self.assertRaises(ErroInstagram) as exc:
            self.meta.limite("101")
        self.assertNotIn("SINTETICO", str(exc.exception))
        self.http.request.side_effect = RuntimeError("TOKEN_SINTETICO")
        with self.assertRaises(ErroInstagram) as exc:
            self.meta.midia("401")
        self.assertNotIn("SINTETICO", str(exc.exception))

    def test_erro_meta_informa_so_codigos_numericos_e_orientacao_segura(self):
        for status in (200, 400):
            self.responder({"error": {"code": 190, "error_subcode": 463,
                                      "message": "TOKEN_SINTETICO SEGREDO_SINTETICO"}}, status)
            with self.assertRaisesRegex(ErroInstagram, "190.*463") as exc:
                self.meta.inspecionar_token()
            self.assertNotIn("SINTETICO", str(exc.exception))
        self.responder({"error": {"code": "TOKEN_SINTETICO", "error_subcode": "SEGREDO_SINTETICO"}}, 400)
        with self.assertRaises(ErroInstagram) as exc:
            self.meta.inspecionar_token()
        self.assertNotIn("SINTETICO", str(exc.exception))

    def test_debug_recusado_identifica_autorizacao_do_aplicativo_e_nao_culpa_token_usuario(self):
        self.responder({"error": {"code": 190, "message": "SEGREDO_SINTETICO"}}, 401)
        with self.assertRaises(ErroInstagram) as exc:
            self.meta.inspecionar_token()
        self.assertIn("autorização do aplicativo", str(exc.exception))
        self.assertIn("ID e o segredo", str(exc.exception))
        self.assertNotIn("gere um novo token de usuário", str(exc.exception))
        self.assertNotIn("SINTETICO", str(exc.exception))
        # Recusa do token de usuário numa consulta comum mantém orientação própria.
        with self.assertRaises(ErroInstagram) as exc:
            self.meta.perfil("101")
        self.assertIn("gere um novo token de usuário", str(exc.exception))

    def test_listagem_distingue_pagina_ausente_instagram_ausente_e_acesso_insuficiente(self):
        for dados, texto in (([], "nenhuma Página"),
                             ([{"id": "201", "tasks": ["MANAGE"], "access_token": "PAGINA"}], "Instagram profissional vinculado"),
                             ([{"id": "201", "tasks": ["ANALYZE"], "access_token": "PAGINA",
                                "instagram_business_account": {"id": "101"}}], "publicar")):
            with self.subTest(texto=texto):
                self.responder({"data": dados})
                with self.assertRaisesRegex(ErroInstagram, texto):
                    self.meta.listar_perfis()
    def test_limite_normalizado_sem_limite_inventado(self):
        self.responder({"data": [{"quota_usage": 9, "config": {"quota_total": 100, "quota_duration": 86400}}]})
        self.assertEqual(self.meta.limite("101"), {"quota_usage": 9, "quota_total": 100, "quota_duration": 86400})
        self.responder({"data": [{"quota_usage": 9}]})
        with self.assertRaises(ErroInstagram):
            self.meta.limite("101")

    def test_listagem_pagina_apenas_perfis_profissionais_e_sem_seguir_next_remoto(self):
        self.responder({"data": [{"id": "201", "access_token": "PAGINA", "tasks": ["CREATE_CONTENT"],
                                  "instagram_business_account": {"id": "101", "username": "cortes", "name": "Cortes"}},
                                 {"id": "202", "name": "Sem Instagram"}],
                        "paging": {"next": "https://malicioso.test/?access_token=TOKEN_SINTETICO", "cursors": {"after": "ABC"}}})
        resposta_final = Mock(status_code=200)
        resposta_final.json.return_value = {"data": []}
        self.http.request.side_effect = [self.http.request.return_value, resposta_final]
        perfis = self.meta.listar_perfis()
        self.assertEqual(len(perfis), 1)
        self.assertEqual(perfis[0]["id"], "101")
        for call in self.http.request.call_args_list:
            self.assertEqual(urlparse(call.args[1]).netloc, "graph.facebook.com")


class Rotas(unittest.TestCase):
    def setUp(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from painel import rotas_instagram
        self.rotas = rotas_instagram
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.canal = SimpleNamespace(id="meu", pasta=Path(self.tmp.name))
        self.srv = SimpleNamespace(_canal_cortes=Mock(return_value=self.canal))
        self.p = patch.object(rotas_instagram, "_srv", return_value=self.srv)
        self.p.start()
        self.addCleanup(self.p.stop)
        app = FastAPI()
        app.include_router(rotas_instagram.router)
        self.client = TestClient(app)

    def test_todas_rotas_verificam_proprietario_antes_de_credenciais(self):
        from fastapi import HTTPException
        self.srv._canal_cortes.side_effect = HTTPException(404)
        for metodo, caminho in (("get", "configuracao"), ("put", "configuracao"), ("post", "conectar"),
                                 ("post", "retorno"), ("post", "token"), ("post", "confirmar"), ("post", "verificar")):
            with self.subTest(caminho=caminho):
                resposta = getattr(self.client, metodo)("/api/canais/alheio/instagram/" + caminho)
                self.assertEqual(resposta.status_code, 404)

    def test_token_privado_tem_limite_e_nao_vaza_no_erro(self):
        for dados in ({"token": ["PRIVADO"]}, {"token": "X" * 16385}, {"url": "PRIVADO"}):
            resposta = self.client.post("/api/canais/meu/instagram/token", json=dados)
            self.assertEqual(resposta.status_code, 400)
            self.assertNotIn("PRIVADO", resposta.text)
        with patch.object(self.rotas.instagram_conexao, "receber_token", side_effect=RuntimeError("PRIVADO")):
            resposta = self.client.post("/api/canais/meu/instagram/token", json={"token": "PRIVADO"})
            self.assertEqual(resposta.status_code, 502)
            self.assertNotIn("PRIVADO", resposta.text)
        resposta = self.client.post("/api/canais/meu/instagram/token", json={"token": "X" * 21000})
        self.assertEqual(resposta.status_code, 413)

    def test_url_e_credenciais_nunca_aparecem_nas_respostas_de_erro(self):
        segredo = "SEGREDO_INFORMADO"
        with patch.object(self.rotas.instagram_conexao, "configurar", side_effect=RuntimeError(segredo)):
            resposta = self.client.put("/api/canais/meu/instagram/configuracao", json={"app_id": "123", "app_secret": segredo})
            self.assertGreaterEqual(resposta.status_code, 400)
            self.assertNotIn(segredo, resposta.text)
        resposta = self.client.post("/api/canais/meu/instagram/retorno", json={"url": [segredo]})
        self.assertEqual(resposta.status_code, 400)
        self.assertNotIn(segredo, resposta.text)


if __name__ == "__main__":
    unittest.main()
