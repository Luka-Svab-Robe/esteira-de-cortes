"""B04: a vigia com o painel fechado liga sozinha ao agendar e desliga sem agendados.

Nenhum agendador do sistema nem YouTube real é acionado: o agendador é substituído.
"""
from pathlib import Path
import sys
from unittest.mock import Mock, patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao
from esteira import automacao, util, vigia
from esteira.modulos import m6_publicacao as m6


class VigiaAutomatica(AmbientePublicacao):
    def setUp(self):
        super().setUp()
        for objeto, nome, valor in ((automacao, "RAIZ", self.raiz),
                                    (automacao.platform, "system", lambda: "Windows"),
                                    (vigia.Canal, "carregar", lambda *_: self.canal)):
            p = patch.object(objeto, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        self.agendador = Mock(return_value=Mock(returncode=0))
        p = patch.object(automacao.subprocess, "run", self.agendador)
        p.start()
        self.addCleanup(p.stop)

    def registro(self):
        return util.ler_json(self.canal.pasta / "vigia_agendamento.json", {}) or {}

    def tarefas(self, acao):
        return [c.args[0] for c in self.agendador.call_args_list if c.args and acao in c.args[0]]

    def test_publicar_continua_exclusivo_por_canal(self):
        # Regressão: o gancho da vigia não pode tirar a trava de `publicar` (vídeos longos dependem dela).
        import threading
        from esteira.trava_publicacao import trava_publicacao

        self.assertTrue(hasattr(m6.publicar, "__wrapped__"))
        self.assertFalse(hasattr(m6._com_vigia, "__wrapped__"))
        segurando, soltar = threading.Event(), threading.Event()

        def outra_operacao():
            with trava_publicacao(self.canal):
                segurando.set()
                soltar.wait(10)

        t = threading.Thread(target=outra_operacao)
        t.start()
        self.addCleanup(t.join, 10)
        self.addCleanup(soltar.set)
        self.assertTrue(segurando.wait(10))
        with self.assertRaisesRegex(Exception, "ocupad|andamento"):
            m6.publicar(self.projeto(), self.canal)
        self.assertEqual(self.youtube.envios, [])

    def test_publicar_liga_a_vigia_sozinha(self):
        projeto = self.projeto()
        m6.publicar(projeto, self.canal)
        self.assertEqual(projeto.estado, "agendado")
        dados = self.registro()
        self.assertTrue(dados["ativo"])
        self.assertEqual(dados["origem"], "automatica")
        self.assertEqual(dados["nome_agendamento"], "vigia@teste")
        self.assertEqual(len(self.tarefas("/Create")), 1)

    def test_simulacao_nao_liga(self):
        m6.publicar(self.projeto(), self.canal, simular=True)
        self.assertEqual(self.registro(), {})
        self.agendador.assert_not_called()

    def test_ja_ligada_nao_reinstala(self):
        vigia.ativar(self.canal.id)
        self.agendador.reset_mock()
        m6.publicar(self.projeto(), self.canal)
        self.agendador.assert_not_called()
        self.assertEqual(self.registro()["origem"], "pessoa")

    def test_desligada_pela_pessoa_nao_volta_sozinha(self):
        vigia.ativar(self.canal.id)
        vigia.pausar(self.canal.id)
        self.assertTrue(self.registro()["desligada_pela_pessoa"])
        self.agendador.reset_mock()
        m6.publicar(self.projeto(), self.canal)
        self.assertFalse(self.registro()["ativo"])
        self.assertEqual(self.tarefas("/Create"), [])
        vigia.ativar(self.canal.id)  # ligar à mão desfaz a recusa
        self.assertFalse(self.registro()["desligada_pela_pessoa"])

    def test_canal_pode_desativar_a_ligacao_automatica(self):
        self.canal.cfg["vigia"] = {"automatica": False}
        m6.publicar(self.projeto(), self.canal)
        self.assertEqual(self.registro(), {})

    def test_canal_de_outra_pasta_nao_instala_tarefa(self):
        with patch.object(automacao, "RAIZ", self.raiz / "outra"):
            m6.publicar(self.projeto(), self.canal)
        self.assertEqual(self.registro(), {})
        self.agendador.assert_not_called()

    def test_falha_do_agendador_nao_derruba_a_publicacao(self):
        self.agendador.side_effect = OSError("agendador indisponível")
        projeto = self.projeto()
        m6.publicar(projeto, self.canal)
        self.assertEqual(projeto.estado, "agendado")
        self.assertEqual(len(self.youtube.envios), 1)
        self.assertFalse(self.registro().get("ativo"))

    def test_desliga_sozinha_sem_agendados_so_se_foi_automatica(self):
        projeto = self.projeto()
        m6.publicar(projeto, self.canal)
        self.assertTrue(self.registro()["ativo"])
        # O Short agendado já passou: não há mais nada para vigiar.
        status = projeto.status["youtube"]
        status["shorts"][0]["publicar_em"] = "2000-01-01T12:00:00+00:00"
        projeto.atualizar_status(youtube=status)
        self.assertEqual(vigia.ciclo(self.canal.id)[0]["estado"], "sem_agendados")
        dados = self.registro()
        self.assertFalse(dados["ativo"])
        self.assertFalse(dados["desligada_pela_pessoa"])  # volta a ligar no próximo lote
        self.assertEqual(len(self.tarefas("/Delete")), 1)
        m6.publicar(self.projeto(nome="live2"), self.canal)
        self.assertTrue(self.registro()["ativo"])

    def test_desligar_o_automatico_tambem_impede_desligar_sozinha(self):
        m6.publicar(self.projeto(), self.canal)
        with patch.dict("os.environ", {"ESTEIRA_VIGIA_AUTOMATICA": "0"}):
            vigia.ciclo(self.canal.id)  # sem agendados futuros? ainda há: força o caminho sem agendados
            vigia._desligar_sem_agendados(self.canal)
        self.assertTrue(self.registro()["ativo"])
        self.assertEqual(self.tarefas("/Delete"), [])

    def test_ciclo_liga_para_agendados_de_antes(self):
        with patch.dict("os.environ", {"ESTEIRA_VIGIA_AUTOMATICA": "0"}):
            m6.publicar(self.projeto(), self.canal)
        self.assertEqual(self.registro(), {})
        self.assertEqual(vigia.ciclo(self.canal.id)[0]["estado"], "ok")
        self.assertEqual(self.registro()["origem"], "automatica")

    def test_ligada_pela_pessoa_nao_desliga_sozinha(self):
        vigia.ativar(self.canal.id)
        self.assertEqual(vigia.ciclo(self.canal.id)[0]["estado"], "sem_agendados")
        self.assertTrue(self.registro()["ativo"])
        self.assertEqual(self.tarefas("/Delete"), [])


if __name__ == "__main__":
    unittest.main()
