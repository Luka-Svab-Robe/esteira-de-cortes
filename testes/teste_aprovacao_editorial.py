"""Aprovação explícita da revisão aceita avisos só para o conteúdo exibido."""
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao, HistoricoFalso
from esteira import orquestrador, revisao_humana, versoes_publicacao as v
from esteira import automacao
from esteira.modulos import m6_publicacao as m6, restricoes_youtube
from esteira.projeto import Projeto
from esteira.trava_publicacao import ErroPublicacao
from painel import rotas_etapas
from fastapi import HTTPException


class AprovacaoEditorial(AmbientePublicacao):
    def setUp(self):
        super().setUp()
        self.p = self.projeto(estado="pendente_revisao")
        self.p.salvar("shorts/shorts.json", [{"indice": 1, "duracao": 30,
            "editorial": {"pendencias": ["A tradução da legenda ainda não foi concluída."]}}])
        v.sincronizar(self.p, self.canal)
        for obj, nome, valor in ((orquestrador.Canal, "carregar", lambda _: self.canal),
                                  (orquestrador, "Historico", HistoricoFalso)):
            contexto = patch.object(obj, nome, valor)
            contexto.start()
            self.addCleanup(contexto.stop)

    def aprovar(self, **alteracoes):
        return revisao_humana.aprovar(self.p, self.canal, versao_previa=v.versao_previa(self.p),
            versoes_conteudo=v.descrever(self.p, self.canal), revisor=42, **alteracoes)

    def test_botao_aprova_avisos_da_versao_sem_iniciar_envio_e_persiste(self):
        self.aprovar()
        nova = Projeto(self.p.pasta)
        self.assertEqual(nova.estado, "aprovado")
        versoes = v.validar(nova, self.canal)
        registro = nova.status["versoes_shorts"]["1"]
        self.assertEqual(registro["aprovada"], versoes["1"])
        self.assertEqual(registro["aprovacao_humana"]["revisor"], 42)
        self.assertEqual(registro["aprovacao_humana"]["avisos_editoriais"],
                         ["A tradução da legenda ainda não foi concluída."])
        self.assertEqual(self.youtube.envios, [])

    def test_conferencia_antiga_e_aprovacao_automatica_nao_aceitam_avisos(self):
        revisao_humana.validar_todos(self.p, self.canal, versao_previa=v.versao_previa(self.p),
                                    versoes_conteudo=v.descrever(self.p, self.canal))
        with self.assertRaisesRegex(ErroPublicacao, "editoria"):
            orquestrador.aprovar(self.p, publicar=False)
        self.assertEqual(self.p.estado, "pendente_revisao")
        self.assertIsNone(self.p.status["versoes_shorts"]["1"]["aprovada"])

    def test_erro_de_envio_nao_perde_aprovacao_e_nova_edicao_invalida(self):
        self.aprovar()
        self.p.definir_estado("erro_publicacao", "Falha de conexão")
        antes = self.p.status["versoes_shorts"]["1"]["aprovacao_humana"]
        v.sincronizar(self.p, self.canal)
        self.assertEqual(self.p.status["versoes_shorts"]["1"]["aprovacao_humana"], antes)
        v.validar(self.p, self.canal)
        self.p.p("shorts/corte_1.mp4").write_bytes(b"outra edicao")
        with self.assertRaisesRegex(ErroPublicacao, "mudou"):
            v.validar(self.p, self.canal)
        self.assertEqual(self.p.estado, "pendente_revisao")
        self.assertFalse(self.p.status["versoes_shorts"]["1"].get("aprovacao_humana"))

    def test_texto_destino_e_legenda_novos_precisam_de_nova_aprovacao(self):
        for campo in ("titulo", "destinos", "legenda"):
            with self.subTest(campo=campo):
                self.p = self.projeto(campo, estado="pendente_revisao")
                self.aprovar()
                if campo == "legenda":
                    v.solicitar_reedicao(self.p, 1)
                else:
                    meta = self.p.ler("metadados.json")
                    meta["shorts"][0][campo] = "Novo título" if campo == "titulo" else []
                    # Destino vazio é rejeitado pela própria validação do contrato.
                    self.p.salvar("metadados.json", meta)
                with self.assertRaises((ErroPublicacao, ValueError)):
                    v.validar(self.p, self.canal)

    def test_previa_antiga_ocupacao_e_permissao_de_acesso_nao_aprovam(self):
        srv = SimpleNamespace(_projeto=lambda *a: self.p, _canal_cortes=lambda *a: self.canal, _envios={})
        corpo = {"versao_previa": v.versao_previa(self.p), "versoes_conteudo": v.descrever(self.p, self.canal)}
        with patch.object(rotas_etapas, "_srv", return_value=srv):
            with patch.object(rotas_etapas, "_ocupado", return_value=True), self.assertRaises(HTTPException):
                rotas_etapas.aprovar_revisao("teste", "live", corpo)
            with self.assertRaises(HTTPException):
                rotas_etapas.aprovar_revisao("teste", "live", {**corpo, "versao_previa": "antiga"})
            srv._projeto = lambda *a: (_ for _ in ()).throw(HTTPException(404))
            with self.assertRaises(HTTPException):
                rotas_etapas.aprovar_revisao("outro", "live", corpo)
        self.assertIsNone(self.p.status["versoes_shorts"]["1"]["aprovada"])

    def test_avisos_nao_ignoram_arquivo_ausente_rejeicao_direitos_e_versao_antiga(self):
        for problema in ("arquivo", "direitos", "edicao", "fonte"):
            with self.subTest(problema=problema):
                self.p = self.projeto(problema, estado="pendente_revisao")
                if problema == "arquivo":
                    self.p.p("shorts/corte_1.mp4").unlink()
                elif problema == "direitos":
                    revisao_humana.registrar(self.p, self.canal, 1,
                        {c: "rejeitar" if c == "direitos" else "ok" for c in revisao_humana.CRITERIOS},
                        "Música de terceiros", versao_previa=v.versao_previa(self.p),
                        versao_conteudo=v.descrever(self.p, self.canal)["1"])
                elif problema == "fonte":
                    self.p.atualizar_status(fonte={"tipo": "nao_autorizado"})
                else:
                    v.solicitar_reedicao(self.p, 1)
                with self.assertRaises(ErroPublicacao):
                    self.aprovar()

    def test_relatorio_persiste_aprovado_e_trata_editorial_como_aviso(self):
        self.aprovar()
        self.p.definir_estado("erro_publicacao", "Falha sintética")
        srv = SimpleNamespace(_envios={}, _resumo_cortes=lambda p: {"shorts": [{"indice": 1,
            "video": "/falso.mp4", "titulo": "Corte 1", "duracao": 30,
            "editorial": self.p.ler("shorts/shorts.json")[0]["editorial"]}]})
        with patch.object(rotas_etapas, "_srv", return_value=srv):
            dados = rotas_etapas._montar_revisao(Projeto(self.p.pasta), self.canal, srv)
        self.assertTrue(dados["aprovado"])
        self.assertTrue(dados["shorts"][0]["aprovado"])
        self.assertEqual(dados["nivel"], "aviso")
        self.p.p("shorts/corte_1.mp4").write_bytes(b"alterado")
        with patch.object(rotas_etapas, "_srv", return_value=srv):
            dados = rotas_etapas._montar_revisao(Projeto(self.p.pasta), self.canal, srv)
        self.assertFalse(dados["aprovado"])

    def test_aprovar_na_revisao_nao_entra_na_retomada_automatica(self):
        self.aprovar()
        with patch.object(automacao.Canal, "carregar", return_value=self.canal), \
             patch.object(automacao.log, "anexar_arquivo"), \
             patch("esteira.vigia.ciclo_instagram"), patch.object(m6, "recuperar_canal"), \
             patch.object(m6, "publicar") as publicar, patch.object(restricoes_youtube, "conferir"), \
             patch("esteira.cortes.orquestrador.monitorar", return_value=None):
            automacao._executar_worker(self.canal.id)
        publicar.assert_not_called()
        self.assertTrue(self.p.status.get("aguardando_agendamento_manual"))
        self.assertEqual(self.p.estado, "aprovado")

    def test_publicacao_explicita_libera_a_retomada_sem_aprovar_novamente(self):
        from painel import contas
        with patch.object(contas, "iniciar"):
            from painel import servidor
        self.aprovar()
        with patch.object(servidor.threading, "Thread") as thread:
            servidor._iniciar_publicacao(self.p)
        thread.return_value.start.assert_called_once()
        self.assertFalse(self.p.status.get("aguardando_agendamento_manual"))

    def test_agendar_com_versao_alterada_nao_libera_retomada_automatica(self):
        from painel import contas
        with patch.object(contas, "iniciar"):
            from painel import servidor
        self.aprovar()
        self.p.p("shorts/corte_1.mp4").write_bytes(b"outra versao")
        with patch.object(servidor.threading, "Thread") as thread:
            with self.assertRaises(HTTPException) as erro:
                servidor._iniciar_publicacao(self.p)
        self.assertEqual(erro.exception.status_code, 409)
        thread.assert_not_called()
        self.assertTrue(self.p.status.get("aguardando_agendamento_manual"))

    def test_envio_falso_aceita_editorial_aprovado_e_preserva_a_versao(self):
        self.aprovar()
        m6.publicar_cortes(self.p, self.canal)
        self.assertEqual(len(self.youtube.envios), 1)
        self.assertEqual(self.p.status["youtube"]["shorts"][0]["versao"],
                         self.p.status["versoes_shorts"]["1"]["aprovada"])

    def test_botao_aprovar_e_agendar_existente_aceita_avisos_expressamente(self):
        from painel import contas
        with patch.object(contas, "iniciar"):
            from painel import servidor
        with patch.object(servidor, "_projeto", return_value=self.p), \
             patch.object(servidor, "_iniciar_publicacao") as iniciar:
            resultado = servidor.aprovar("teste", "live", {"versao_previa": v.versao_previa(self.p)})
        self.assertTrue(resultado["publicando"])
        iniciar.assert_called_once_with(self.p)
        self.assertTrue(self.p.status["versoes_shorts"]["1"]["aprovacao_humana"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
