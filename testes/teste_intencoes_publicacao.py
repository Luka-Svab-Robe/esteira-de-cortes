"""Quedas no limite do upload nunca produzem reenvio cego."""
import sys
from pathlib import Path
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao, Pedido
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

    def test_id_ausente_no_canal_nao_confirma_cancelamento(self):
        p = self.projeto()
        p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "na-conta-anterior"}]})
        with patch.object(self.youtube, "list", return_value=Pedido({"items": []})):
            with self.assertRaisesRegex(m6.ErroPublicacao, "canal|encontrad|confirm"):
                m6.cancelar_agendamento(p, self.canal)
        self.assertTrue(p.ler("cancelamento.json"))
        self.assertTrue(p.status["youtube"]["shorts"])

    def test_erro_404_da_sessao_nao_vira_permissao_de_novo_upload(self):
        from googleapiclient.errors import HttpError
        from httplib2 import Response

        p = self.projeto()
        erro = HttpError(Response({"status": "404"}), b'{"error":{"errors":[{"reason":"notFound"}]}}')
        with patch.object(self.youtube, "next_chunk", side_effect=erro):
            with self.assertRaisesRegex(m6.ErroPublicacao, "desconhecido|incerto"):
                m6.publicar(p, self.canal)
        with self.assertRaises(m6.ErroPublicacao):
            m6.publicar(p, self.canal)
        self.assertEqual(len(self.youtube.envios), 1)

    def test_troca_de_canal_conectado_nao_cancela_ids_da_conta_anterior(self):
        p = self.projeto()
        m6.publicar(p, self.canal)
        self.youtube.canal_remoto_id = "outro-canal"
        with self.assertRaisesRegex(m6.ErroPublicacao, "canal original|canal conectado"):
            m6.cancelar_agendamento(p, self.canal)
        self.assertTrue(p.ler("cancelamento.json"))
        self.assertEqual(self.youtube.alteracoes, [])

    def test_falha_ao_limpar_intencoes_nao_remove_pedido_nem_restaura_agenda(self):
        p = self.projeto()
        m6.publicar(p, self.canal)
        salvar = p.salvar

        def falhar(nome, dados):
            if nome == "publicacao/intencoes.json" and dados == {}:
                raise OSError("falha sintética de disco")
            return salvar(nome, dados)

        with patch.object(p, "salvar", side_effect=falhar):
            with self.assertRaises(m6.ErroPublicacao):
                m6.cancelar_agendamento(p, self.canal)
        self.assertTrue(p.ler("cancelamento.json"))
        m6.recuperar_canal(self.canal)
        self.assertEqual(p.status["youtube"], {})

    def test_cancelamento_com_id_ausente_privatiza_os_demais(self):
        p = self.projeto()
        p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "ausente"}, {"indice": 2, "id": "conhecido"}]})
        with patch.object(self.youtube, "list", return_value=Pedido({"items": [
            {"id": "conhecido", "status": {"privacyStatus": "private", "publishAt": "2099-01-01T12:00:00Z"}}]})):
            with self.assertRaises(m6.ErroPublicacao):
                m6.cancelar_agendamento(p, self.canal)
        self.assertEqual([a["id"] for a in self.youtube.alteracoes], ["conhecido"])
        self.assertTrue(p.ler("cancelamento.json"))

    def test_cota_recusada_antes_de_abrir_sessao_permite_retomada(self):
        from googleapiclient.errors import ResumableUploadError
        from httplib2 import Response

        p = self.projeto()
        erro = ResumableUploadError(Response({"status": "403"}),
            b'{"error":{"errors":[{"reason":"quotaExceeded"}]}}')
        with patch.object(self.youtube, "next_chunk", side_effect=erro):
            with self.assertRaises(m6.ErroPublicacao):
                m6.publicar(p, self.canal)
        self.assertEqual(p.ler("publicacao/intencoes.json")["short_1"]["estado"], "recusado")
        m6.publicar(p, self.canal)
        self.assertEqual(p.estado, "agendado")


if __name__ == "__main__":
    unittest.main(verbosity=2)
