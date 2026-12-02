"""Conferência humana de IDs perdidos: só consultas remotas e dados temporários."""
import copy
import importlib
import io
import json
import runpy
from pathlib import Path
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao, Pedido
from esteira import intencoes_publicacao as intencoes
from esteira.modulos import m6_publicacao as m6


class ReconciliacaoAssistida(AmbientePublicacao):
    def setUp(self):
        super().setUp()
        self.r = importlib.import_module("esteira.reconciliacao_publicacao")
        self.p = self.projeto(estado="publicacao_incerta")
        self.registro = {"estado": "resultado_desconhecido", "tentativa": "tentativa-ficticia",
                         "tipo": "short", "indice": 1, "canal_remoto_id": "canal-falso",
                         "versao": self.p.status["versoes_shorts"]["1"]["aprovada"],
                         "publicar_em": "2099-01-01T12:00:00Z"}
        self.p.salvar(intencoes.ARQUIVO, {"short_1": self.registro})
        self.item = {"id": "id-ficticio", "snippet": {"channelId": "canal-falso", "title": "Corte 1"},
                     "status": {"privacyStatus": "private", "publishAt": "2099-01-02T12:00:00Z",
                                "uploadStatus": "processed"}}
        listar = self.youtube.list

        def resposta(part, **kwargs):
            if part == "snippet,status":
                return Pedido({"items": [copy.deepcopy(self.item)] if self.item else []})
            return listar(part, **kwargs)

        p = patch.object(self.youtube, "list", side_effect=resposta)
        p.start()
        self.addCleanup(p.stop)

    def conferir(self, confirmacao=None):
        return self.r.conferir(self.p, self.canal, "short_1", "id-ficticio", confirmacao=confirmacao)

    def test_consulta_mostra_versao_e_agenda_real_sem_alterar_arquivos(self):
        antes = {f: f.read_bytes() for f in self.p.pasta.rglob("*.json")}
        resultado = self.conferir()
        self.assertFalse(resultado["confirmado"])
        self.assertEqual(resultado["remoto"]["publicar_em"], self.item["status"]["publishAt"])
        self.assertEqual(resultado["versao"], self.registro["versao"])
        self.assertTrue(resultado["confirmacao"])
        self.assertEqual(antes, {f: f.read_bytes() for f in self.p.pasta.rglob("*.json")})

    def test_confirmar_conserva_id_e_historico_sem_aprovar_ou_alterar_youtube(self):
        previa = self.conferir()
        resultado = self.conferir(previa["confirmacao"])
        self.assertTrue(resultado["confirmado"])
        registro = self.p.ler(intencoes.ARQUIVO)["short_1"]
        self.assertEqual(registro["id"], "id-ficticio")
        self.assertEqual(registro["tentativa"], "tentativa-ficticia")
        self.assertEqual(registro["publicar_em_planejado"], self.registro["publicar_em"])
        self.assertEqual(registro["publicar_em"], self.item["status"]["publishAt"])
        self.assertEqual(self.p.status["youtube"]["shorts"][0]["id"], "id-ficticio")
        self.assertEqual(self.p.estado, "pendente_revisao")
        self.assertIsNone(self.p.status["versoes_shorts"]["1"]["aprovada"])
        self.assertEqual(self.youtube.envios, [])
        self.assertEqual(self.youtube.alteracoes, [])
        self.conferir(previa["confirmacao"])
        self.assertEqual(len(self.p.status["youtube"]["shorts"]), 1)

    def test_recusa_canal_alterado_video_alheio_e_id_ausente(self):
        for variacao in ("conectado", "alheio", "ausente", "incompleto"):
            with self.subTest(variacao=variacao):
                original = copy.deepcopy(self.item)
                self.youtube.canal_remoto_id = "outro" if variacao == "conectado" else "canal-falso"
                if variacao == "alheio":
                    self.item["snippet"]["channelId"] = "outro"
                elif variacao == "ausente":
                    self.item = None
                elif variacao == "incompleto":
                    self.item.pop("status")
                with self.assertRaises(m6.ErroPublicacao):
                    self.conferir()
                self.assertEqual(self.p.ler(intencoes.ARQUIVO)["short_1"], self.registro)
                self.item = original

    def test_confirmacao_antiga_nao_aplica_em_outra_agenda_versao_ou_tentativa(self):
        for variacao in ("agenda", "versao", "tentativa", "cancelamento"):
            with self.subTest(variacao=variacao):
                previa = self.conferir()
                if variacao == "agenda":
                    self.item["status"]["publishAt"] = "2099-01-03T12:00:00Z"
                elif variacao == "versao":
                    self.p.p("shorts/corte_1.mp4").write_bytes(b"video novo")
                elif variacao == "tentativa":
                    self.registro["tentativa"] = "outra-tentativa"
                    self.p.salvar(intencoes.ARQUIVO, {"short_1": self.registro})
                else:
                    self.p.salvar("cancelamento.json", {"pedido_em": "agora"})
                with self.assertRaisesRegex(m6.ErroPublicacao, "mudou|nova|confer"):
                    self.conferir(previa["confirmacao"])
                self.assertNotIn("id", self.p.ler(intencoes.ARQUIVO)["short_1"])

    def test_id_ja_associado_a_outro_projeto_e_recusado(self):
        outro = self.projeto("outro")
        outro.atualizar_status(youtube={"shorts": [{"id": "id-ficticio", "indice": 1}]})
        with self.assertRaisesRegex(m6.ErroPublicacao, "associado|outro"):
            self.conferir()

    def test_indice_com_outro_id_nao_ganha_segundo_vinculo(self):
        self.p.atualizar_status(youtube={"shorts": [{"id": "outro-id", "indice": 1}]})
        with self.assertRaisesRegex(m6.ErroPublicacao, "outro|associado"):
            self.conferir()

    def test_sem_agenda_nao_recria_data_planejada(self):
        self.item["status"].pop("publishAt")
        previa = self.conferir()
        self.conferir(previa["confirmacao"])
        self.assertIsNone(self.p.status["youtube"]["shorts"][0]["publicar_em"])

    def test_cancelamento_permanece_pendente_depois_de_descobrir_id(self):
        self.p.salvar("cancelamento.json", {"pedido_em": "agora"})
        previa = self.conferir()
        self.conferir(previa["confirmacao"])
        self.assertEqual(self.p.estado, "cancelamento_pendente")
        self.assertTrue(self.p.ler("cancelamento.json"))
        self.assertEqual(self.youtube.alteracoes, [])
        m6.cancelar_agendamento(self.p, self.canal)
        self.assertEqual(self.p.estado, "pendente_revisao")
        self.assertEqual([a["id"] for a in self.youtube.alteracoes], ["id-ficticio"])

    def test_outro_envio_desconhecido_continua_bloqueando_canal(self):
        self.p.salvar(intencoes.ARQUIVO, {"short_1": self.registro,
                                          "short_2": {**self.registro, "indice": 2}})
        previa = self.conferir()
        self.conferir(previa["confirmacao"])
        self.assertEqual(self.p.estado, "publicacao_incerta")
        with self.assertRaises(intencoes.ResultadoIncerto):
            intencoes.verificar_canal(self.canal)

    def test_queda_apos_id_duravel_exige_revisao_ao_recuperar(self):
        previa = self.conferir()
        atualizar = self.p.atualizar_status

        def cair(**campos):
            if campos.get("youtube"):
                raise OSError("queda sintética antes do status")
            return atualizar(**campos)

        with patch.object(self.p, "atualizar_status", side_effect=cair):
            with self.assertRaises(OSError):
                self.conferir(previa["confirmacao"])
        self.conferir(previa["confirmacao"])
        self.assertEqual(self.p.estado, "pendente_revisao")
        m6.recuperar_canal(self.canal)
        self.assertEqual(self.p.status["youtube"]["shorts"][0]["id"], "id-ficticio")
        self.assertEqual(self.p.estado, "pendente_revisao")
        with self.assertRaises(m6.ErroPublicacao):
            m6.publicar(self.p, self.canal)
        self.assertEqual(self.youtube.envios, [])

    def test_reaprovacao_explicita_apos_reconciliar_retoma_sem_reenviar_id(self):
        from esteira import orquestrador as orq
        from teste_seguranca_publicacao import HistoricoFalso

        previa = self.conferir()
        self.conferir(previa["confirmacao"])
        with patch.object(orq.Canal, "carregar", return_value=self.canal), \
             patch.object(orq, "Historico", HistoricoFalso):
            orq.aprovar(self.p, publicar=False)
        self.assertEqual(self.p.estado, "aprovado")
        m6.publicar(self.p, self.canal)
        self.assertEqual(self.youtube.envios, [])
        self.assertEqual(self.p.status["youtube"]["shorts"][0]["id"], "id-ficticio")

    def test_reaprovacao_recusa_versao_diferente_do_id_reconciliado(self):
        from esteira import orquestrador as orq

        previa = self.conferir()
        self.conferir(previa["confirmacao"])
        self.p.p("shorts/corte_1.mp4").write_bytes(b"outra versao")
        with patch.object(orq.Canal, "carregar", return_value=self.canal):
            with self.assertRaisesRegex(m6.ErroPublicacao, "cancel|versão"):
                orq.aprovar(self.p, publicar=False)

    def test_sem_data_depois_de_reaprovar_nao_envia_nem_declara_agendado(self):
        from esteira import orquestrador as orq
        from teste_seguranca_publicacao import HistoricoFalso
        self.item["status"].pop("publishAt")
        previa = self.conferir()
        self.conferir(previa["confirmacao"])
        with patch.object(orq.Canal, "carregar", return_value=self.canal), patch.object(orq, "Historico", HistoricoFalso):
            orq.aprovar(self.p, publicar=False)
        with self.assertRaisesRegex(m6.ErroPublicacao, "data|agenda"):
            m6.publicar(self.p, self.canal)
        self.assertEqual(self.p.estado, "pendente_revisao")
        self.assertEqual(self.youtube.envios, [])
        self.assertEqual(self.youtube.alteracoes, [])

    def test_falha_ao_gravar_id_mantem_reconciliacao_acessivel(self):
        previa = self.conferir()
        salvar = self.p.salvar
        def falhar(nome, dados):
            if nome == intencoes.ARQUIVO:
                raise OSError("falha sintética antes do ID durável")
            return salvar(nome, dados)
        with patch.object(self.p, "salvar", side_effect=falhar):
            with self.assertRaises(OSError):
                self.conferir(previa["confirmacao"])
        m6.recuperar_canal(self.canal)
        self.assertEqual(self.p.estado, "publicacao_incerta")
        self.assertEqual(len(self.r.pendencias(self.p)), 1)

    def test_recuperar_estado_incerto_com_id_reconciliado_duravel_volta_para_revisao(self):
        previa = self.conferir()
        self.conferir(previa["confirmacao"])
        self.p.atualizar_status(estado="publicacao_incerta", youtube={})
        m6.recuperar_canal(self.canal)
        self.assertEqual(self.p.estado, "pendente_revisao")
        self.assertEqual(self.p.status["youtube"]["shorts"][0]["id"], "id-ficticio")

    def test_duas_contas_locais_nao_associam_o_mesmo_id_concorrentemente(self):
        import shutil
        import threading
        from concurrent.futures import ThreadPoolExecutor
        from esteira.canal import Canal
        from esteira.projeto import Projeto

        pasta = self.raiz / "canais/segundo"
        pasta.mkdir(parents=True)
        canal2 = Canal("segundo", pasta, copy.deepcopy(self.canal.cfg))
        p2 = Projeto(self.raiz / "projetos/segundo/live")
        shutil.copytree(self.p.pasta, p2.pasta)
        previa1 = self.conferir()
        previa2 = self.r.conferir(p2, canal2, "short_1", "id-ficticio")
        barreira, local = threading.Barrier(2), threading.local()
        original = self.r._sem_outro_vinculo
        def sincronizar(*args):
            original(*args)
            if not getattr(local, "passou", False):
                local.passou = True
                barreira.wait(timeout=10)
        def confirmar(p, c, previa):
            try:
                self.r.conferir(p, c, "short_1", "id-ficticio", confirmacao=previa["confirmacao"])
                return True
            except m6.ErroPublicacao:
                return False
        with patch.object(self.r, "_sem_outro_vinculo", side_effect=sincronizar), ThreadPoolExecutor(2) as pool:
            futuros = [pool.submit(confirmar, self.p, self.canal, previa1), pool.submit(confirmar, p2, canal2, previa2)]
            resultados = [f.result(timeout=15) for f in futuros]
        self.assertEqual(sum(resultados), 1, "mesmo ID foi atribuído a dois projetos")

    def test_listagem_local_nao_usa_servico_nem_expoe_campos_arbitrarios(self):
        self.p.salvar(intencoes.ARQUIVO, {"short_1": {**self.registro, "segredo": "nao-exibir"}})
        with patch.object(m6, "servico", side_effect=AssertionError("listagem é local")):
            lista = self.r.pendencias(self.p)
        self.assertEqual(lista[0]["envio"], "short_1")
        self.assertNotIn("nao-exibir", str(lista))

    def test_comando_lista_consulta_e_confirma_com_dados_temporarios(self):
        with patch.dict("os.environ", {"ESTEIRA_SEM_VENV": "1"}):
            cli = runpy.run_path(str(Path(__file__).resolve().parents[1] / "esteira.py"))
        from esteira.canal import Canal
        from esteira import log

        self.addCleanup(log._limpar_arquivos)
        with patch.object(Canal, "carregar", return_value=self.canal):
            def executar(*argumentos):
                saida = io.StringIO()
                with redirect_stdout(saida):
                    codigo = cli["main"](["youtube", "reconciliar", "--canal", self.canal.id,
                                          "--projeto", self.p.id, "--json", *argumentos])
                self.assertEqual(codigo, 0, saida.getvalue())
                return json.loads(saida.getvalue())

            with patch.object(m6, "servico", side_effect=AssertionError("listagem é local")):
                lista = executar()
            self.assertEqual(lista[0]["envio"], "short_1")
            previa = executar("--envio", "short_1", "--video-id", "id-ficticio")
            resultado = executar("--envio", "short_1", "--video-id", "id-ficticio",
                                 "--confirmar", previa["confirmacao"])
            self.assertTrue(resultado["confirmado"])
            self.assertEqual(self.youtube.envios, [])

    def api(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from types import SimpleNamespace
        from painel import rotas_reconciliacao

        srv = SimpleNamespace(_projeto=lambda *a: self.p, _canal_cortes=lambda *a: self.canal)
        p = patch.object(rotas_reconciliacao, "_srv", return_value=srv)
        p.start()
        self.addCleanup(p.stop)
        app = FastAPI()
        app.include_router(rotas_reconciliacao.router)
        self.api_srv = srv
        return TestClient(app), rotas_reconciliacao

    def test_api_exige_conferencia_humana_para_associar(self):
        api, _ = self.api()
        url = f"/api/projetos/{self.p.id}/reconciliacao"
        self.assertEqual(api.get(url).json()[0]["envio"], "short_1")
        pedido = {"envio": "short_1", "video_id": "id-ficticio"}
        previa = api.post(url, json=pedido)
        self.assertEqual(previa.status_code, 200)
        pedido["confirmacao"] = previa.json()["confirmacao"]
        self.assertEqual(api.post(url, json=pedido).status_code, 400)
        self.assertNotIn("id", self.p.ler(intencoes.ARQUIVO)["short_1"])
        resultado = api.post(url, json={**pedido, "conteudo_conferido": True})
        self.assertEqual(resultado.status_code, 200)
        self.assertTrue(resultado.json()["confirmado"])
        self.assertEqual(self.p.estado, "pendente_revisao")

    def test_api_nao_consulta_projeto_de_outro_dono_e_nao_expoe_erro_remoto(self):
        from fastapi import HTTPException

        api, _ = self.api()
        url = f"/api/projetos/{self.p.id}/reconciliacao"
        with patch.object(self.api_srv, "_projeto", side_effect=HTTPException(404, "Projeto não encontrado")), \
             patch.object(m6, "servico", side_effect=AssertionError("sem acesso ao projeto")):
            self.assertEqual(api.get(url).status_code, 404)
            self.assertEqual(api.post(url, json={"envio": "short_1", "video_id": "id-ficticio"}).status_code, 404)
        with patch.object(m6, "servico", side_effect=RuntimeError("token-ficticio-privado")):
            resultado = api.post(url, json={"envio": "short_1", "video_id": "id-ficticio"})
        self.assertEqual(resultado.status_code, 502)
        self.assertNotIn("token-ficticio-privado", resultado.text)

    def test_api_recusa_confirmacao_antiga_sem_mudar_estado(self):
        api, _ = self.api()
        url = f"/api/projetos/{self.p.id}/reconciliacao"
        pedido = {"envio": "short_1", "video_id": "id-ficticio"}
        previa = api.post(url, json=pedido).json()
        self.item["snippet"]["title"] = "Título alterado no YouTube"
        resultado = api.post(url, json={**pedido, "confirmacao": previa["confirmacao"], "conteudo_conferido": True})
        self.assertEqual(resultado.status_code, 409)
        self.assertEqual(self.p.estado, "publicacao_incerta")


if __name__ == "__main__":
    unittest.main(verbosity=2)
