"""Vigilância independente de novas produções, sem rede."""
import sys
from pathlib import Path
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao
from esteira import util
from esteira.modulos import restricoes_youtube as r, m6_publicacao as m6
from teste_seguranca_publicacao import Pedido


class Vigia(AmbientePublicacao):
    def agendar(self):
        p = self.projeto(estado="agendado")
        p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "falso-1",
                                              "publicar_em": "2099-01-01T12:00:00+00:00"}]})
        return p

    def test_falha_preserva_ultima_consulta_valida(self):
        self.agendar()
        r.conferir(self.canal, self.youtube)
        antes = util.ler_json(self.canal.pasta / "vigilancia.json")
        self.assertTrue(antes["ultima_valida_em"])
        with patch.object(self.youtube, "list", side_effect=RuntimeError("falha de teste")):
            with self.assertRaises(RuntimeError):
                r.conferir(self.canal, self.youtube)
        depois = util.ler_json(self.canal.pasta / "vigilancia.json")
        self.assertEqual(depois["ultima_valida_em"], antes["ultima_valida_em"])
        self.assertEqual(depois["estado"], "erro")

    def test_falha_de_consulta_obrigatoria_impede_novo_upload(self):
        self.agendar()
        p = self.projeto("novo")
        with patch.object(r, "conferir", side_effect=RuntimeError("offline")):
            with self.assertRaisesRegex(m6.ErroPublicacao, "consulta|conferir|restri"):
                m6.publicar(p, self.canal)
        self.assertEqual(self.youtube.envios, [])

    def test_ciclo_independe_da_automacao_e_nao_produz(self):
        from esteira import vigia

        self.agendar()
        with patch.object(vigia.Canal, "listar", return_value=[self.canal.id]), \
             patch.object(vigia.Canal, "carregar", return_value=self.canal), \
             patch("esteira.cortes.orquestrador.monitorar", side_effect=AssertionError("vigia não produz")), \
             patch.object(r, "conferir", return_value=[]) as conferir:
            vigia.ciclo()
        conferir.assert_called_once_with(self.canal)

    def test_id_ausente_nao_impede_retirar_outro_com_restricao(self):
        p = self.agendar()
        p.atualizar_status(youtube={"shorts": [
            {"indice": 1, "id": "ausente"}, {"indice": 2, "id": "bloqueado"}]})
        self.youtube.restritos.add("bloqueado")
        listar = self.youtube.list

        def sem_ausente(part, **kwargs):
            resposta = listar(part, **kwargs).execute()
            return Pedido({"items": [i for i in resposta["items"] if i["id"] != "ausente"]})

        with patch.object(self.youtube, "list", side_effect=sem_ausente):
            with self.assertRaises(ValueError):
                r.conferir(self.canal, self.youtube)
        self.assertEqual([a["id"] for a in self.youtube.alteracoes], ["bloqueado"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
