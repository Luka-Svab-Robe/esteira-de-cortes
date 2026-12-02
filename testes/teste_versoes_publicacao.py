"""Aprovação de uma versão concreta, com YouTube falso e mídia sintética."""
import sys
from pathlib import Path
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao, HistoricoFalso
from esteira import orquestrador as orq
from esteira.modulos import m6_publicacao as m6


class VersoesPublicacao(AmbientePublicacao):
    def aprovar(self, projeto):
        with patch.object(orq.Canal, "carregar", return_value=self.canal), \
             patch.object(orq, "Historico", HistoricoFalso):
            return orq.aprovar(projeto, publicar=False)

    def test_aprovacao_antiga_sem_versao_exige_nova_revisao(self):
        p = self.projeto()
        p.atualizar_status(versoes_shorts={})
        with self.assertRaisesRegex(m6.ErroPublicacao, "aprova|revis"):
            m6.publicar_cortes(p, self.canal)
        self.assertEqual(self.youtube.envios, [])

    def test_trocar_bytes_depois_da_aprovacao_nao_envia(self):
        p = self.projeto()
        self.aprovar(p)
        p.p("shorts", "corte_1.mp4").write_bytes(b"outra versao")
        with self.assertRaisesRegex(m6.ErroPublicacao, "versão|revis"):
            m6.publicar(p, self.canal)
        self.assertEqual(self.youtube.envios, [])

    def test_editar_texto_ou_selecao_invalida_aprovacao(self):
        for campo, valor in (("titulo", "Novo título"), ("selecionado", False)):
            with self.subTest(campo=campo):
                p = self.projeto(nome=campo)
                self.aprovar(p)
                with patch.object(orq.Canal, "carregar", return_value=self.canal):
                    orq.salvar_edicoes(p, {"shorts": [{"indice": 1, campo: valor}]})
                self.assertEqual(p.estado, "pendente_revisao")
                self.assertIsNone(p.status["versoes_shorts"]["1"]["aprovada"])

    def test_id_enviado_esta_vinculado_a_versao_aprovada(self):
        p = self.projeto()
        self.aprovar(p)
        m6.publicar(p, self.canal)
        versao = p.status["versoes_shorts"]["1"]
        remoto = p.status["youtube"]["shorts"][0]
        self.assertEqual(remoto["versao"], versao["aprovada"])
        self.assertEqual(versao["editada"], versao["aprovada"])

    def test_envio_parcial_nao_permite_editar_textos_sem_cancelar(self):
        p = self.projeto(estado="erro_publicacao")
        p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "antigo"}]})
        antes = p.ler("metadados.json")
        with patch.object(orq.Canal, "carregar", return_value=self.canal):
            with self.assertRaisesRegex((ValueError, m6.ErroPublicacao), "cancele|cancelamento"):
                orq.salvar_edicoes(p, {"shorts": [{"indice": 1, "titulo": "Substituído"}]})
        self.assertEqual(p.ler("metadados.json"), antes)

    def test_retomada_do_painel_nao_concede_nova_aprovacao(self):
        from painel import contas

        with patch.object(contas, "iniciar"):
            from painel import servidor

        p = self.projeto()
        with patch.object(orq, "aprovar", side_effect=AssertionError("retomada não é aprovação")), \
             patch.object(servidor.Canal, "carregar", return_value=self.canal), \
             patch.object(m6, "publicar") as publicar:
            servidor._publicar(p)
        publicar.assert_called_once_with(p, self.canal)

    def test_nao_aprova_short_sem_arquivo(self):
        p = self.projeto()
        p.p("shorts", "corte_1.mp4").unlink()
        with self.assertRaisesRegex(m6.ErroPublicacao, "arquivo|vídeo"):
            self.aprovar(p)

    def test_nao_aprova_video_preservado_de_edicao_anterior(self):
        p = self.projeto()
        p.salvar("shorts/shorts.json", [{"indice": 1, "versao_anterior": True}])
        with self.assertRaisesRegex(m6.ErroPublicacao, "anterior|edição"):
            self.aprovar(p)

    def test_traducao_pendente_bloqueia_aprovacao(self):
        p = self.projeto()
        p.salvar("shorts/shorts.json", [{"indice": 1, "editorial": {"pendencias": ["Tradução pendente"]}}])
        with self.assertRaisesRegex(m6.ErroPublicacao, "Tradução pendente"):
            self.aprovar(p)

    def test_simulacao_com_cancelamento_nao_chama_youtube(self):
        p = self.projeto()
        p.salvar("cancelamento.json", {"pedido_em": "teste"})
        antes = p.status
        m6.publicar_cortes(p, self.canal, simular=True)
        self.assertEqual(p.status, antes)
        self.assertTrue(p.ler("cancelamento.json"))
        self.assertEqual(self.youtube.alteracoes, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
