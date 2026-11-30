"""Antecipação de um Short já enviado, com YouTube e arquivos sintéticos."""
import copy
import datetime as dt
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao, Pedido, YouTubeFalso
from esteira.modulos import m6_publicacao as m6


class YouTubeAgenda(YouTubeFalso):
    def __init__(self):
        super().__init__()
        self.itens = {f"video-{n}": {"id": f"video-{n}", "snippet": {"channelId": self.canal_remoto_id},
            "status": {"privacyStatus": "private", "uploadStatus": "processed", "embeddable": True,
                       "selfDeclaredMadeForKids": False, "publishAt": "2099-01-01T20:00:00Z"},
            "contentDetails": {}} for n in (1, 2)}

    def list(self, part, **kwargs):
        if part == "id":
            return super().list(part, **kwargs)
        return Pedido({"items": [copy.deepcopy(self.itens[v]) for v in kwargs.get("id", "").split(",") if v in self.itens]})

    def update(self, part, body):
        self.alteracoes.append(copy.deepcopy(body))
        self.itens[body["id"]]["status"].update(body["status"])
        if "publishAt" not in body["status"]:
            self.itens[body["id"]]["status"].pop("publishAt", None)
        return Pedido(copy.deepcopy(self.itens[body["id"]]))


class PublicarAgora(AmbientePublicacao):
    def setUp(self):
        super().setUp()
        self.youtube = YouTubeAgenda()
        self.p = self.projeto(estado="agendado", shorts=2)
        self.p.atualizar_status(youtube={"shorts": [
            {"indice": n, "id": f"video-{n}", "publicar_em": "2099-01-01T20:00:00+00:00",
             "versao": self.p.status["versoes_shorts"][str(n)]["aprovada"]} for n in (1, 2)]})
        self.agora = dt.datetime(2030, 1, 1, 18, tzinfo=dt.timezone.utc)

    def test_publica_so_o_escolhido_sem_reenviar_nem_mudar_outros(self):
        outro = copy.deepcopy(self.p.status["youtube"]["shorts"][1])
        resposta = m6.publicar_short_agora(self.p, self.canal, 1, agora=self.agora)
        self.assertTrue(resposta["ok"])
        self.assertEqual(self.youtube.envios, [])
        self.assertEqual(self.youtube.alteracoes, [{"id": "video-1", "status": {
            "privacyStatus": "public", "embeddable": True, "selfDeclaredMadeForKids": False}}])
        shorts = self.p.status["youtube"]["shorts"]
        self.assertEqual(shorts[0]["publicar_em"], "2030-01-01T18:00:00+00:00")
        self.assertEqual(shorts[1], outro)
        m6.publicar_short_agora(self.p, self.canal, 1, agora=self.agora)
        self.assertEqual(len(self.youtube.alteracoes), 1)

    def test_restricao_recusa_publicacao_e_privatiza_so_o_escolhido(self):
        self.youtube.itens["video-1"]["contentDetails"] = {"regionRestriction": {"blocked": ["BR"]}}
        with self.assertRaisesRegex(m6.ErroPublicacao, "restri|bloquead"):
            m6.publicar_short_agora(self.p, self.canal, 1, agora=self.agora)
        self.assertTrue(self.p.status["youtube"]["shorts"][0]["restricao"])
        self.assertTrue(all(i["id"] == "video-1" and i["status"]["privacyStatus"] == "private"
                            for i in self.youtube.alteracoes))

    def test_cancelamento_ou_falta_de_aprovacao_nao_publica(self):
        self.p.salvar("cancelamento.json", {"pedido_em": "teste"})
        with self.assertRaises(m6.ErroPublicacao):
            m6.publicar_short_agora(self.p, self.canal, 1)
        self.p.p("cancelamento.json").unlink()
        self.p.definir_estado("pendente_revisao")
        with self.assertRaises(m6.ErroPublicacao):
            m6.publicar_short_agora(self.p, self.canal, 1)
        self.assertEqual(self.youtube.alteracoes, [])

    def test_video_ausente_ou_de_outro_canal_nao_publica(self):
        for item in (None, {"id": "video-1", "snippet": {"channelId": "outro"}, "status": {}, "contentDetails": {}}):
            if item is None:
                self.youtube.itens.pop("video-1", None)
            else:
                self.youtube.itens["video-1"] = item
            with self.assertRaises(m6.ErroPublicacao):
                m6.publicar_short_agora(self.p, self.canal, 1)
        self.assertEqual(self.youtube.alteracoes, [])

    def test_confirmacao_remota_ausente_nao_declara_publicado(self):
        antes = self.p.status
        with patch.object(self.youtube, "update", return_value=Pedido({})):
            with self.assertRaises(m6.ErroPublicacao):
                m6.publicar_short_agora(self.p, self.canal, 1)
        depois = self.p.status
        self.assertTrue(depois["youtube"]["shorts"][0].pop("antecipacao_pendente"))
        depois.pop("atualizado_em", None)
        antes.pop("atualizado_em", None)
        self.assertEqual(depois, antes)

    def test_rota_antecipa_o_indice_da_url(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from painel import rotas_agenda

        app = FastAPI()
        app.include_router(rotas_agenda.router)
        srv = SimpleNamespace(_projeto=lambda canal, pasta: self.p, _canal_cortes=lambda canal: self.canal)
        with patch.object(rotas_agenda, "_srv", return_value=srv), TestClient(app) as api:
            resposta = api.post("/api/agenda/teste/live/2/publicar-agora")
        self.assertEqual(resposta.status_code, 200, resposta.text)
        self.assertEqual([i["id"] for i in self.youtube.alteracoes], ["video-2"])
        self.assertEqual(self.youtube.envios, [])

    def test_rotas_das_duas_plataformas_recusam_canal_ou_projeto_alheio(self):
        from fastapi import FastAPI, HTTPException
        from fastapi.testclient import TestClient
        from painel import rotas_agenda, rotas_instagram_agenda

        def projeto(canal, pasta):
            if canal != "teste" or pasta != "live":
                raise HTTPException(404, "Projeto não encontrado")
            return self.p

        app = FastAPI()
        app.include_router(rotas_agenda.router)
        app.include_router(rotas_instagram_agenda.router)
        srv = SimpleNamespace(_projeto=projeto, _canal_cortes=lambda canal: self.canal)
        with patch.object(rotas_agenda, "_srv", return_value=srv), \
             patch.object(rotas_instagram_agenda, "_srv", return_value=srv), TestClient(app) as api:
            for prefixo, sufixo in (("/api/agenda", ""), ("/api/projetos", "/instagram")):
                for ref in ("outro/live", "teste/alheio"):
                    resposta = api.post(f"{prefixo}/{ref}{sufixo}/1/publicar-agora")
                    self.assertEqual(resposta.status_code, 404, resposta.text)
        self.assertEqual(self.youtube.alteracoes, [])

    def test_video_ainda_processando_nao_vira_publico(self):
        self.youtube.itens["video-1"]["status"]["uploadStatus"] = "uploaded"
        with self.assertRaisesRegex(m6.ErroPublicacao, "processando"):
            m6.publicar_short_agora(self.p, self.canal, 1)
        self.assertEqual(self.youtube.alteracoes, [])

    def test_confirmacao_perdida_reconcilia_mesmo_id_sem_nova_mutacao(self):
        atualizar = self.youtube.update

        def perder_resposta(part, body):
            atualizar(part, body)
            raise TimeoutError("resposta perdida")

        with patch.object(self.youtube, "update", side_effect=perder_resposta):
            with self.assertRaises(TimeoutError):
                m6.publicar_short_agora(self.p, self.canal, 1, agora=self.agora)
        m6.publicar_short_agora(self.p, self.canal, 1, agora=self.agora)
        self.assertEqual(len(self.youtube.alteracoes), 1)
        self.assertEqual(self.p.status["youtube"]["shorts"][0]["publicar_em"], self.agora.isoformat())

    def test_timeout_na_antecipacao_impede_reagendamento_do_item_incerto(self):
        atualizar = self.youtube.update

        def perder_resposta(part, body):
            atualizar(part, body)
            raise TimeoutError("resposta perdida")

        with patch.object(self.youtube, "update", side_effect=perder_resposta):
            with self.assertRaises(TimeoutError):
                m6.publicar_short_agora(self.p, self.canal, 1, agora=self.agora)
        m6.reagendar_cortes(self.canal, self.youtube)
        self.assertEqual(self.youtube.itens["video-1"]["status"]["privacyStatus"], "public")
        self.assertTrue(self.p.status["youtube"]["shorts"][0].get("antecipacao_pendente"))

    def test_agendamento_retirado_no_youtube_studio_nao_e_publicado(self):
        self.youtube.itens["video-1"]["status"].pop("publishAt")
        with self.assertRaisesRegex(m6.ErroPublicacao, "agendad|retirad"):
            m6.publicar_short_agora(self.p, self.canal, 1)
        self.assertEqual(self.youtube.alteracoes, [])

    def test_falha_ao_salvar_confirmacao_mantem_protecao_contra_reagendamento(self):
        salvar = self.p.atualizar_status

        def falhar_resultado(**campos):
            if any(s.get("publicado_em") for s in (campos.get("youtube") or {}).get("shorts", [])):
                raise OSError("disco temporariamente indisponível")
            return salvar(**campos)

        with patch.object(self.p, "atualizar_status", side_effect=falhar_resultado):
            with self.assertRaises(OSError):
                m6.publicar_short_agora(self.p, self.canal, 1, agora=self.agora)
        m6.reagendar_cortes(self.canal, self.youtube)
        self.assertEqual(self.youtube.itens["video-1"]["status"]["privacyStatus"], "public")
        self.assertTrue(self.p.status["youtube"]["shorts"][0]["antecipacao_pendente"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
