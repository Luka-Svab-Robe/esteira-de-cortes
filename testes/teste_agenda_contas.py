"""Agenda de contas: origens distintas e rotas legadas sem destino ambíguo."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi import HTTPException
from painel import rotas_agenda, rotas_instagram_agenda


class AgendaContas(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.canal = SimpleNamespace(id="destino", pasta=Path(self.tmp.name), publicacao={"horarios_shorts": ["20:00"]})
        self.srv = SimpleNamespace(_canal_cortes=Mock(return_value=self.canal), _url=lambda *args: "/video")

    def vista(self):
        meta = {"shorts": [{"indice": 1, "titulo": "Corte", "selecionado": True, "destinos": ["youtube"]}]}
        return SimpleNamespace(id="origem/live", canal_id="destino", estado="agendado",
            conta={"chave": "yt-destino", "plataforma": "youtube", "nome": "Conta destino", "conta_id": "222", "canal_id": "destino"},
            origem=SimpleNamespace(canal_id="origem"),
            status={"youtube": {"shorts": [{"indice": 1, "id": "envio222", "publicar_em": "2099-01-01T20:00:00+00:00"}]}},
            ler=lambda nome, padrao=None: meta if nome == "metadados.json" else [])

    def test_agenda_da_conta_inclui_envio_de_live_de_outro_canal(self):
        from esteira import contas_publicacao as cp
        with patch.object(rotas_agenda, "_srv", return_value=self.srv), \
             patch.object(cp, "projetos_do_canal", return_value=[self.vista()]) as listar, \
             patch.object(rotas_agenda.Projeto, "listar", return_value=[]), \
             patch("esteira.modulos.restricoes_youtube.situacao", return_value={}), \
             patch("esteira.instagram_publicacao.agenda", return_value=[]):
            dados = rotas_agenda.ver_agenda("destino")
        self.assertEqual(len(dados["agendados"]), 1)
        item = dados["agendados"][0]
        self.assertEqual(item["projeto"], "origem/live")
        self.assertEqual(item["destino"], "yt-destino")
        self.assertEqual(item["conta_nome"], "Conta destino")
        self.assertEqual(item["canal_origem"], "origem")
        self.assertNotIn("corrigivel", item, "A correção legada não identifica a conta de destino")
        listar.assert_called_once_with("destino", "youtube")

    def test_rota_legada_nao_cancela_ou_retoma_conta_ambigua(self):
        from esteira import contas_publicacao as cp
        self.srv._projeto = Mock(return_value=SimpleNamespace(status={}, ler=lambda *args: []))
        for modulo, funcao, args in ((rotas_agenda, rotas_agenda.publicar_agora, ("origem", "live", 1)),
                                      (rotas_instagram_agenda, rotas_instagram_agenda.publicar_agora, ("origem", "live", 1)),
                                      (rotas_agenda, rotas_agenda.retirar, ("origem", "live", 1)),
                                      (rotas_instagram_agenda, rotas_instagram_agenda.cancelar, ("origem", "live", 1)),
                                      (rotas_instagram_agenda, rotas_instagram_agenda.retomar, ("origem", "live", 1))):
            with patch.object(modulo, "_srv", return_value=self.srv), \
                 patch.object(cp, "configurado", return_value=True), \
                 self.assertRaises(HTTPException) as exc:
                funcao(*args)
            self.assertEqual(exc.exception.status_code, 409)
            self.assertIn("conta", str(exc.exception.detail))


if __name__ == "__main__":
    unittest.main()
