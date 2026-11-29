"""Cancelamento em lote só pode retirar vídeos ainda agendados no YouTube."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastapi import FastAPI
from fastapi.testclient import TestClient
from teste_seguranca_publicacao import AmbientePublicacao
from teste_publicar_agora import YouTubeAgenda


class CancelarAgendados(AmbientePublicacao):
    def setUp(self):
        super().setUp()
        from painel import rotas_agenda
        self.rotas = rotas_agenda
        self.youtube = YouTubeAgenda()
        self.p = self.projeto(estado="agendado")
        self.p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "video-1", "publicar_em": "2099-01-01T20:00:00Z"}]})
        app = FastAPI()
        app.include_router(self.rotas.router)
        self.api = TestClient(app)
        self.addCleanup(self.api.close)
        srv = SimpleNamespace(_projeto=lambda c, p: self.p, _canal_cortes=lambda c: self.canal)
        p = patch.object(self.rotas, "_srv", return_value=srv)
        p.start()
        self.addCleanup(p.stop)

    def test_lote_nao_privatiza_video_publicado_apos_snapshot(self):
        self.youtube.itens["video-1"]["status"]["privacyStatus"] = "public"
        resposta = self.api.post("/api/agenda/teste/live/1/retirar", json={"somente_agendado": True})
        self.assertEqual(resposta.status_code, 409, resposta.text)
        self.assertEqual(self.youtube.alteracoes, [])
        self.assertFalse(self.p.status["youtube"]["shorts"][0].get("restricao"))

    def test_lote_recusa_sem_data_data_passada_ou_data_sem_fuso(self):
        for data in (None, "2020-01-01T20:00:00Z", "2099-01-01T20:00:00", "invalida"):
            self.youtube.itens["video-1"]["status"]["publishAt"] = data
            resposta = self.api.post("/api/agenda/teste/live/1/retirar", json={"somente_agendado": True})
            self.assertEqual(resposta.status_code, 409, resposta.text)
        self.assertEqual(self.youtube.alteracoes, [])

    def test_lote_privatiza_somente_video_ainda_agendado(self):
        resposta = self.api.post("/api/agenda/teste/live/1/retirar", json={"somente_agendado": True})
        self.assertEqual(resposta.status_code, 200, resposta.text)
        self.assertEqual(len(self.youtube.alteracoes), 1)
        self.assertEqual(self.youtube.alteracoes[0]["status"]["privacyStatus"], "private")
        self.assertNotIn("publishAt", self.youtube.alteracoes[0]["status"])

    def test_retirada_individual_de_publicado_continua_disponivel(self):
        self.youtube.itens["video-1"]["status"]["privacyStatus"] = "public"
        resposta = self.api.post("/api/agenda/teste/live/1/retirar", json={})
        self.assertEqual(resposta.status_code, 200, resposta.text)
        self.assertEqual(self.youtube.alteracoes[0]["status"]["privacyStatus"], "private")


if __name__ == "__main__":
    unittest.main(verbosity=2)
