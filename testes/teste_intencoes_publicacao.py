"""Quedas no limite do upload nunca produzem reenvio cego."""
import sys
from pathlib import Path
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao
from esteira.modulos import m6_publicacao as m6
from esteira.projeto import Projeto


class IntencoesPublicacao(AmbientePublicacao):
    def test_queda_apos_aceite_remoto_nao_repete_insert(self):
        p = self.projeto()
        enviar = m6._enviar_video

        def cair(*args, **kwargs):
            enviar(*args, **kwargs)
            raise SystemExit("queda simulada depois do aceite remoto")

        with patch.object(m6, "_enviar_video", side_effect=cair):
            with self.assertRaises(SystemExit):
                m6.publicar(p, self.canal)
        with self.assertRaisesRegex(m6.ErroPublicacao, "incerto|desconhecido|conferir"):
            m6.publicar(Projeto(p.pasta), self.canal)
        self.assertEqual(len(self.youtube.envios), 1)
        self.assertEqual(p.estado, "publicacao_incerta")

    def test_id_duravel_recuperado_sem_reenviar_apos_falha_de_status(self):
        p = self.projeto()
        salvar = p.atualizar_status

        def cair(**campos):
            if (campos.get("youtube") or {}).get("shorts"):
                raise SystemExit("queda antes de registrar o ID no status")
            return salvar(**campos)

        with patch.object(p, "atualizar_status", side_effect=cair):
            with self.assertRaises(SystemExit):
                m6.publicar(p, self.canal)
        m6.publicar(Projeto(p.pasta), self.canal)
        self.assertEqual(len(self.youtube.envios), 1)
        self.assertEqual(p.estado, "agendado")
        self.assertEqual(p.status["youtube"]["shorts"][0]["id"], "falso-1")

    def test_cancelamento_nao_confirma_enquanto_houver_id_desconhecido(self):
        p = self.projeto()
        p.definir_estado("publicando")
        p.salvar("publicacao/intencoes.json", {"short_1": {"estado": "enviando", "tentativa": "sintetica"}})
        with self.assertRaisesRegex(m6.ErroPublicacao, "incerto|desconhecido|conferir"):
            m6.cancelar_agendamento(p, self.canal)
        self.assertTrue(p.ler("cancelamento.json"))
        self.assertNotEqual(p.estado, "pendente_revisao")


if __name__ == "__main__":
    unittest.main(verbosity=2)
