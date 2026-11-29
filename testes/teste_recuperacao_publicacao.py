"""Reconciliação local de intenção/status/agenda e reservas da live."""
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao
from esteira.modulos import m6_publicacao as m6, restricoes_youtube as r
from esteira.cortes import orquestrador as cortes
from esteira.historico import Historico


class RecuperacaoPublicacao(AmbientePublicacao):
    def preparar_intencao(self, estado="concluido"):
        p = self.projeto("interrompido", estado="publicando")
        p.atualizar_status(live={"id": "live-1"})
        p.salvar("shorts/shorts.json", [{"indice": 1, "inicio": 100, "duracao": 25}])
        p.salvar("publicacao/intencoes.json", {"short_1": {
            "estado": estado, "id": "duravel" if estado == "concluido" else None,
            "tipo": "short", "indice": 1, "versao": p.status["versoes_shorts"]["1"]["aprovada"],
            "publicar_em": "2099-01-01T12:00:00+00:00"}})
        return p

    def test_vigia_e_antirrepeticao_enxergam_id_gravado_antes_do_status(self):
        p = self.preparar_intencao()
        self.assertEqual([s["id"] for _, s in r._a_conferir(self.canal)], ["duravel"])
        outro = self.projeto("outra-rodada")
        outro.atualizar_status(live={"id": "live-1"})
        self.assertEqual(cortes._ja_enviados_da_live(outro), [{"inicio": 100.0, "fim": 125.0}])

    def test_intencao_incerta_reserva_o_canal_antes_de_outro_lote(self):
        self.preparar_intencao("enviando")
        outro = self.projeto("outro-lote")
        with self.assertRaisesRegex(m6.ErroPublicacao, "incerto|desconhecido|pendente"):
            m6.publicar(outro, self.canal)
        self.assertEqual(self.youtube.envios, [])

    def test_recuperacao_restabelece_data_original_sem_duplicar_agenda(self):
        p = self.preparar_intencao()
        with patch.object(m6, "Historico", Historico):
            m6.recuperar_canal(self.canal)
            m6.recuperar_canal(self.canal)
        self.assertEqual(p.status["youtube"]["shorts"][0]["id"], "duravel")
        agenda = Historico(self.canal.caminho_db).agendamentos_futuros()
        self.assertEqual(len(agenda), 1)
        self.assertEqual(agenda[0]["youtube_id"], "duravel")
        self.assertEqual(agenda[0]["quando"].year, 2099)
        self.assertEqual(p.estado, "erro_publicacao")

    def test_exclusao_automatica_de_repetido_pede_revisao_dos_restantes(self):
        self.preparar_intencao()
        p = self.projeto("novo", shorts=2)
        p.atualizar_status(live={"id": "live-1"})
        p.salvar("shorts/shorts.json", [{"indice": i, "inicio": i * 100, "duracao": 25} for i in (1, 2)])
        with self.assertRaisesRegex(m6.ErroPublicacao, "revis|aprova"):
            m6.publicar(p, self.canal)
        self.assertEqual(p.estado, "pendente_revisao")
        self.assertFalse(p.ler("metadados.json")["shorts"][0]["selecionado"])
        self.assertEqual(self.youtube.envios, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
