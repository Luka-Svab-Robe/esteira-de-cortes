"""Contexto do proprietário no worker, sem rede nem contas da instalação."""
import copy
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from painel import contas
from esteira import automacao, canal, config, llm, projeto
from esteira.cortes import traducao


class ContextoWorker(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name)
        for modulo, nome, valor in (
            (contas, "PASTA_DADOS", self.raiz / "dados"),
            (contas, "BANCO", self.raiz / "dados/plataforma.db"),
            (contas, "CHAVE", self.raiz / "dados/.chave_plataforma"),
            (config, "carregar_env", lambda *a, **k: None),
            (automacao, "PASTA_LOGS", self.raiz / "logs"),
            (automacao, "PASTA_AUTOMACAO", self.raiz / "automacao"),
            (projeto, "PASTA_PROJETOS", self.raiz / "projetos"),
        ):
            p = patch.object(modulo, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        p = patch.dict(os.environ, {"LLM_PROVEDOR": "openai", "OPENAI_API_KEY": "chave-global-ficticia",
                                  "ANTHROPIC_AUTH_TOKEN": "token-global-ficticio",
                                  "OPENAI_BASE_URL": "https://global.invalid/v1", "OPENAI_MODELO": "modelo-global"})
        p.start()
        self.addCleanup(p.stop)
        self.canais = {}
        self.usuarios = []
        contas.iniciar()
        for nome in ("ana", "bia"):
            u = contas.criar_usuario(f"{nome}@exemplo.test", nome, "senha-ficticia-123")
            self.usuarios.append(u)
            pasta = self.raiz / "canais" / nome
            pasta.mkdir(parents=True)
            cfg = copy.deepcopy(canal.PADRAO)
            cfg["editorial"]["tipo_canal"] = "cortes"
            self.canais[nome] = canal.Canal(nome, pasta, cfg)
            contas.atribuir_canal(nome, u["id"])
        traducao._cache_modelo.clear()
        self.addCleanup(traducao._cache_modelo.clear)

    def rodar(self, nome, produzir):
        with patch.object(canal.Canal, "carregar", side_effect=lambda c: self.canais[c]), \
             patch("esteira.modulos.m6_publicacao.recuperar_canal"), \
             patch("esteira.modulos.restricoes_youtube.conferir", return_value=[]), \
             patch("esteira.cortes.orquestrador.monitorar", side_effect=produzir):
            return automacao.executar_worker(nome)

    def test_worker_usa_conexoes_do_dono_sem_herdar_do_anterior(self):
        for u, nome in zip(self.usuarios, ("ana", "bia")):
            contas.salvar_conexoes(u["id"], {"OPENAI_API_KEY": f"chave-{nome}",
                "OPENAI_BASE_URL": f"https://{nome}.invalid/v1", "OPENAI_MODELO": f"modelo-{nome}"})
        chamadas = []

        def fornecedor(url, *, json, headers, timeout):
            chamadas.append((url, json["model"], headers.get("Authorization")))
            class Resposta:
                status_code = 200
                def json(self):
                    return {"choices": [{"message": {"content": '{"ok": true}'}}]}
            return Resposta()

        def produzir(_):
            cliente = llm.obter_cliente()
            self.assertEqual(cliente.gerar_json("sistema", "pedido", {}), {"ok": True})

        with patch.object(llm.requests, "post", side_effect=fornecedor):
            self.rodar("ana", produzir)
            self.rodar("bia", produzir)
            self.rodar("ana", produzir)  # nova execução resolve o dono de novo
        self.assertEqual(chamadas, [
            ("https://ana.invalid/v1/chat/completions", "modelo-ana", "Bearer chave-ana"),
            ("https://bia.invalid/v1/chat/completions", "modelo-bia", "Bearer chave-bia"),
            ("https://ana.invalid/v1/chat/completions", "modelo-ana", "Bearer chave-ana")])
        self.assertEqual(config.env("OPENAI_API_KEY"), "chave-global-ficticia")

    def test_endpoint_sem_chave_nao_recebe_credencial_global(self):
        contas.salvar_conexoes(self.usuarios[0]["id"], {"OPENAI_BASE_URL": "https://ana.invalid/v1"})
        clientes = []
        self.rodar("ana", lambda _: clientes.append(llm.obter_cliente()))
        self.assertEqual(clientes[0].base_url, "https://ana.invalid/v1")
        self.assertFalse(clientes[0].chave)

    def test_sem_conexao_nao_usa_ia_global_nem_ollama_implicito(self):
        observados = []
        def produzir(_):
            observados.append((llm.obter_cliente(), traducao.disponivel()))
        with patch.object(llm, "modelos_ollama", side_effect=AssertionError("sem conexão cadastrada")):
            self.rodar("bia", produzir)
        self.assertEqual(observados, [(None, None)])
        estado = automacao._estado()["bia"]
        self.assertIn("Conexões", estado["pendencia_contexto"])

    def test_canal_sem_dono_ou_dono_inativo_nao_produz(self):
        with contas._con() as con:
            con.execute("DELETE FROM canais_dono WHERE canal_id = 'ana'")
        for nome in ("ana", "bia"):
            if nome == "bia":
                contas.definir_ativo(self.usuarios[1]["id"], False)
            with self.assertRaisesRegex(RuntimeError, "proprietário|dono|inativ"):
                self.rodar(nome, lambda _: self.fail("não pode produzir"))
            self.assertTrue(automacao._estado()[nome]["pendencia_contexto"])

    def test_cache_ollama_separa_endpoints_e_modelos(self):
        for u, nome in zip(self.usuarios, ("ana", "bia")):
            contas.salvar_conexoes(u["id"], {"OLLAMA_URL": f"http://{nome}.invalid:11434/v1",
                                          "TRADUCAO_MODELO": f"modelo-{nome}:7b"})
        observados = []
        self.rodar("ana", lambda _: observados.append(traducao._modelo_ollama()))
        self.rodar("bia", lambda _: observados.append(traducao._modelo_ollama()))
        self.assertEqual(observados, ["modelo-ana:7b", "modelo-bia:7b"])

    def test_erro_do_job_libera_contexto_e_log(self):
        contas.salvar_conexoes(self.usuarios[0]["id"], {"OPENAI_API_KEY": "chave-ana"})
        with self.assertRaisesRegex(ValueError, "erro deliberado"):
            self.rodar("ana", lambda _: (_ for _ in ()).throw(ValueError("erro deliberado")))
        self.assertEqual(config.env("OPENAI_API_KEY"), "chave-global-ficticia")
        from esteira import log
        self.assertNotIn(str((self.raiz / "logs/worker_ana.log").resolve()), log._arquivos)

    def test_contextos_simultaneos_nao_modificam_os_environ(self):
        barreira = threading.Barrier(2)
        vistos = []
        def trabalho(nome):
            with config.ambiente_execucao({"OPENAI_API_KEY": nome}):
                barreira.wait(timeout=5)
                vistos.append((config.env("OPENAI_API_KEY"), os.environ["OPENAI_API_KEY"]))
        threads = [threading.Thread(target=trabalho, args=(nome,)) for nome in ("ana", "bia")]
        for t in threads:
            t.start()
        for t in threads:
            t.join(6)
            self.assertFalse(t.is_alive())
        self.assertCountEqual(vistos, [("ana", "chave-global-ficticia"), ("bia", "chave-global-ficticia")])

    def test_sdk_anthropic_recebe_so_a_chave_do_contexto(self):
        contas.salvar_conexoes(self.usuarios[0]["id"], {"ANTHROPIC_API_KEY": "anthropic-ficticia-ana"})
        enviados = []
        def resposta(sdk, parametros):
            enviados.append((sdk.api_key, sdk.auth_token, str(sdk.base_url)))
            return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text='{"ok": true}')])
        with patch.object(llm.ClienteLLM, "_anthropic_stream", side_effect=resposta):
            self.rodar("ana", lambda _: llm.obter_cliente().gerar_json("sistema", "pedido", {}))
        self.assertEqual(enviados, [("anthropic-ficticia-ana", None, "https://api.anthropic.com")])

    def test_instalacao_sem_contas_preserva_configuracao_global(self):
        with patch.object(contas, "BANCO", self.raiz / "inexistente.db"):
            vistos = []
            self.rodar("ana", lambda _: vistos.append(llm.obter_cliente().chave))
        self.assertEqual(vistos, ["chave-global-ficticia"])

    def test_copiloto_sem_conexao_nao_envia_fala_a_ia_global(self):
        from painel import copiloto

        with patch.object(llm.requests, "post", side_effect=AssertionError("não deve enviar a fala")), \
             patch.object(llm, "modelos_ollama", side_effect=AssertionError("sem Ollama cadastrado")):
            sugestao = copiloto.sugerir(self.usuarios[1]["id"], "titulo", {"fala": "Uma frase do trecho sintético."})
        self.assertEqual(sugestao["motor"], "regras")
        self.assertTrue(sugestao["sugestoes"])

    def test_copiloto_descobre_modelo_no_ollama_da_conta(self):
        from painel import copiloto

        contas.salvar_conexoes(self.usuarios[0]["id"], {"OLLAMA_URL": "http://ana.invalid:11434/v1"})
        consultas = []
        def modelos(url, **kwargs):
            consultas.append(url)
            return SimpleNamespace(ok=True, json=lambda: {"models": [{"name": "modelo-ana:7b"}]})
        def resposta(url, **kwargs):
            self.assertEqual(url, "http://ana.invalid:11434/api/chat")
            self.assertEqual(kwargs["json"]["model"], "modelo-ana:7b")
            return SimpleNamespace(raise_for_status=lambda: None,
                json=lambda: {"message": {"content": '{"sugestoes": ["Título local"]}'}})
        with patch.object(llm.requests, "get", side_effect=modelos), \
             patch.object(llm.requests, "post", side_effect=resposta):
            sugestoes = copiloto._via_ollama("titulo", {"fala": "Frase sintética"}, self.usuarios[0]["id"])
        self.assertEqual(sugestoes, ["Título local"])
        self.assertEqual(consultas, ["http://ana.invalid:11434/api/tags"])

    def test_cabecalhos_efetivos_do_sdk_nao_herdam_autorizacao_global(self):
        import anthropic
        from anthropic._base_client import httpx2

        contas.salvar_conexoes(self.usuarios[0]["id"], {"ANTHROPIC_API_KEY": "chave-ana-ficticia"})
        enviados = []
        def transporte(request):
            enviados.append(dict(request.headers))
            return httpx2.Response(200, json={"id": "msg_ficticio", "type": "message", "role": "assistant",
                "model": "ficticio", "content": [{"type": "text", "text": '{"ok":true}'}],
                "stop_reason": "end_turn", "usage": {"input_tokens": 1, "output_tokens": 1}})
        fabrica = anthropic.Anthropic
        def cliente(**kwargs):
            return fabrica(**kwargs, http_client=httpx2.Client(transport=httpx2.MockTransport(transporte)))
        def resposta(sdk, parametros):
            return sdk.messages.create(model="ficticio", max_tokens=10, messages=[{"role": "user", "content": "sintético"}],
                                       extra_headers=parametros.get("extra_headers", {}))
        with patch.dict(os.environ, {"ANTHROPIC_CUSTOM_HEADERS": "aUtHoRiZaTiOn: Bearer global-ficticio\nX-Tenant: global-ficticio"}), \
             patch.object(anthropic, "Anthropic", side_effect=cliente), \
             patch.object(llm.ClienteLLM, "_anthropic_stream", side_effect=resposta):
            self.rodar("ana", lambda _: llm.obter_cliente().gerar_json("s", "u", {}))
        self.assertEqual(len(enviados), 1)
        self.assertNotIn("global-ficticio", str(enviados))
        self.assertIn("chave-ana-ficticia", str(enviados))

    def test_gerador_filho_recebe_conexoes_do_job(self):
        from esteira import midia

        contas.salvar_conexoes(self.usuarios[0]["id"], {"OPENAI_API_KEY": "chave-ana"})
        ambientes = []
        def gerador(*args, **kwargs):
            ambientes.append(kwargs.get("env", os.environ))
        with config.ambiente_execucao({"IMAGEM_IA_PROVEDOR": "comando", "IMAGEM_IA_COMANDO": "gerador-ficticio"}), \
             patch.object(midia, "_desativada", return_value=False), \
             patch.object(midia.subprocess, "run", side_effect=gerador):
            self.rodar("ana", lambda _: midia.gerar_imagem_ia("sintético", self.raiz / "imagem"))
        self.assertEqual(ambientes[0]["OPENAI_API_KEY"], "chave-ana")
        self.assertFalse(ambientes[0].get("ANTHROPIC_AUTH_TOKEN"))

    def test_ffmpeg_nao_recebe_chaves_do_dono_ou_globais(self):
        from esteira import ffmpeg

        contas.salvar_conexoes(self.usuarios[0]["id"], {"OPENAI_API_KEY": "chave-ana"})
        ambientes = []
        def processo(*args, **kwargs):
            ambientes.append(kwargs["env"])
            return SimpleNamespace(returncode=0, stderr=b"")
        with patch.object(ffmpeg, "ffmpeg_bin", return_value="ffmpeg-ficticio"), \
             patch.object(ffmpeg.subprocess, "run", side_effect=processo):
            self.rodar("ana", lambda _: ffmpeg.rodar(["-version"]))
        self.assertFalse(ambientes[0].get("OPENAI_API_KEY"))
        self.assertFalse(ambientes[0].get("ANTHROPIC_AUTH_TOKEN"))
        self.assertEqual(ambientes[0]["LLM_PROVEDOR"], "off")


if __name__ == "__main__":
    unittest.main(verbosity=2)
