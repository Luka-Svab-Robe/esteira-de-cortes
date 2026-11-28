"""Regressões offline de exclusão da publicação e vigilância das restrições."""
from __future__ import annotations

import copy
import datetime as dt
import multiprocessing
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from esteira import automacao, canal as canal_mod, config, projeto as projeto_mod
from esteira.canal import Canal
from esteira.modulos import m6_publicacao as m6, restricoes_youtube
from esteira.projeto import Projeto


class Pedido:
    def __init__(self, resposta):
        self.resposta = resposta

    def execute(self):
        return self.resposta


class YouTubeFalso:
    """Interrompe o primeiro upload no ponto em que a API receberia os bytes."""
    def __init__(self, bloquear=False):
        self.entrou = threading.Event()
        self.liberar = threading.Event()
        if not bloquear:
            self.liberar.set()
        self.envios = []
        self.alteracoes = []
        self.restritos = set()
        self.canal_remoto_id = "canal-falso"

    def channels(self):
        return self

    def videos(self):
        return self

    def list(self, part, **kwargs):
        if part == "id" and kwargs.get("mine"):
            return Pedido({"items": [{"id": self.canal_remoto_id}]})
        if part == "contentDetails":
            return Pedido({"items": []})
        return Pedido({"items": [
            {"id": vid, "status": {"privacyStatus": "private", "embeddable": True},
             "contentDetails": {"regionRestriction": {"blocked": ["BR"]}} if vid in self.restritos else {}}
            for vid in kwargs.get("id", "").split(",") if vid]})

    def insert(self, part, body, media_body):
        self.envios.append(body)
        return self

    def next_chunk(self):
        primeiro = not self.entrou.is_set()
        self.entrou.set()
        if primeiro and not self.liberar.wait(10):
            raise AssertionError("teste não liberou upload falso")
        return None, {"id": f"falso-{len(self.envios)}"}

    def update(self, part, body):
        self.alteracoes.append(body)
        return Pedido({})


class HistoricoFalso:
    """Fronteira de persistência da agenda; os projetos usam JSON real temporário."""
    def __init__(self, *_):
        pass

    def agendamentos_futuros(self):
        return []

    def registrar_agendamento(self, *_):
        pass

    def atualizar(self, *_, **kwargs):
        pass

    def cancelar_agendamentos(self, *_):
        pass

    def cancelar_agendamento_video(self, *_):
        pass

    def reagendar_video(self, *_):
        pass


def _processo_com_trava(pasta, pronto, finalizar):
    from types import SimpleNamespace
    from esteira.trava_publicacao import trava_publicacao

    with trava_publicacao(SimpleNamespace(pasta=Path(pasta))):
        pronto.set()
        finalizar.wait(30)


class AmbientePublicacao(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="publicacao_offline_")
        self.addCleanup(self.tmp.cleanup)
        self.raiz = Path(self.tmp.name)
        pasta = self.raiz / "canais" / "teste"
        pasta.mkdir(parents=True)
        cfg = copy.deepcopy(canal_mod.PADRAO)
        cfg["editorial"]["tipo_canal"] = "cortes"
        self.canal = Canal("teste", pasta, cfg)
        from painel import contas

        for objeto, nome, valor in (
            (config, "carregar_env", lambda *a, **k: None),
            (projeto_mod, "PASTA_PROJETOS", self.raiz / "projetos"),
            (m6, "Historico", HistoricoFalso),
            (restricoes_youtube, "Historico", HistoricoFalso),
            (contas, "BANCO", self.raiz / "dados/plataforma.db"),
            (automacao, "PASTA_AUTOMACAO", self.raiz / "automacao"),
            (automacao, "PASTA_LOGS", self.raiz / "logs"),
        ):
            p = patch.object(objeto, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        self.youtube = YouTubeFalso()
        p = patch.object(m6, "servico", lambda canal: self.youtube)
        p.start()
        self.addCleanup(p.stop)

    def projeto(self, nome="live", estado="aprovado", shorts=1):
        pasta = self.raiz / "projetos" / "teste" / nome
        (pasta / "shorts").mkdir(parents=True)
        projeto = Projeto(pasta)
        projeto.salvar_status({"tipo": "cortes", "estado": estado, "youtube": {}, "alertas": []})
        projeto.salvar("metadados.json", {"shorts": [
            {"indice": i, "titulo": f"Corte {i}", "descricao": "Teste", "tags": [], "selecionado": True,
             "inicio": i * 100, "fim": i * 100 + 25}
            for i in range(1, shorts + 1)]})
        for i in range(1, shorts + 1):
            projeto.p("shorts", f"corte_{i}.mp4").write_bytes(b"video falso")
        from esteira.versoes_publicacao import sincronizar

        sincronizar(projeto, self.canal, aprovar=True)
        return projeto

    def iniciar_upload(self, projeto, direto=False):
        self.youtube = YouTubeFalso(bloquear=True)
        erros = []

        def enviar():
            try:
                (m6.publicar_cortes if direto else m6.publicar)(projeto, self.canal)
            except BaseException as exc:
                erros.append(exc)

        thread = threading.Thread(target=enviar)
        thread.start()

        def encerrar():
            self.youtube.liberar.set()
            thread.join(10)
            self.assertFalse(thread.is_alive(), "upload falso ficou preso")
            self.assertEqual(erros, [])

        self.addCleanup(encerrar)
        self.assertTrue(self.youtube.entrou.wait(10), f"upload não iniciou: {erros}")
        return thread

class SegurancaPublicacao(AmbientePublicacao):
    def test_segundo_envio_mesmo_projeto_e_recusado_sem_duplicar_upload(self):
        projeto = self.projeto()
        thread = self.iniciar_upload(projeto)
        with self.assertRaisesRegex(m6.ErroPublicacao, "ocupad|andamento"):
            m6.publicar(projeto, self.canal)
        self.assertEqual(len(self.youtube.envios), 1)
        self.youtube.liberar.set()
        thread.join(10)
        self.assertEqual(projeto.estado, "agendado")
        self.assertEqual([s["id"] for s in projeto.status["youtube"]["shorts"]], ["falso-1"])

    def test_entry_direto_compartilha_trava_com_outros_projetos_do_canal(self):
        self.iniciar_upload(self.projeto(), direto=True)
        outro = self.projeto("outra-live")
        with self.assertRaisesRegex(m6.ErroPublicacao, "ocupad|andamento"):
            m6.publicar_cortes(outro, self.canal)
        self.assertEqual(outro.estado, "aprovado")
        self.assertEqual(len(self.youtube.envios), 1)

    def test_cancelar_durante_segundo_envio_privatiza_todos_e_nao_inicia_terceiro(self):
        projeto = self.projeto(shorts=3)
        projeto.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "ja-enviado",
                                                     "versao": projeto.status["versoes_shorts"]["1"]["aprovada"],
                                                     "publicar_em": "2099-01-01T12:00:00+00:00"}]})
        thread = self.iniciar_upload(projeto)
        resultado = m6.cancelar_agendamento(projeto, self.canal)
        self.assertTrue(resultado["pendente"])
        self.assertTrue(projeto.ler("cancelamento.json"))
        self.assertEqual(self.youtube.alteracoes, [])
        self.youtube.liberar.set()
        thread.join(10)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(self.youtube.envios), 1)
        self.assertEqual({a["id"] for a in self.youtube.alteracoes}, {"ja-enviado", "falso-1"})
        self.assertTrue(all(a["status"]["privacyStatus"] == "private" and "publishAt" not in a["status"]
                            for a in self.youtube.alteracoes))
        self.assertEqual(projeto.estado, "pendente_revisao")
        self.assertFalse(projeto.status["youtube"])
        self.assertFalse(projeto.ler("cancelamento.json"))

    def test_falha_ao_privatizar_preserva_pedido_e_retomada_nao_envia(self):
        projeto = self.projeto()
        projeto.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "antigo"}]})
        with patch.object(self.youtube, "update", side_effect=RuntimeError("falha simulada")):
            with self.assertRaisesRegex(m6.ErroPublicacao, "falha simulada"):
                m6.cancelar_agendamento(projeto, self.canal)
        self.assertEqual(projeto.estado, "cancelamento_pendente")
        self.assertTrue(projeto.ler("cancelamento.json"))
        reiniciado = Projeto(projeto.pasta)
        m6.publicar(reiniciado, self.canal)
        self.assertEqual(self.youtube.envios, [])
        self.assertEqual(reiniciado.estado, "pendente_revisao")
        self.assertEqual([a["id"] for a in self.youtube.alteracoes], ["antigo"])

    def test_reagendar_durante_envio_recusa_antes_de_alterar_agenda(self):
        projeto = self.projeto(shorts=2)
        projeto.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "ja-enviado",
                                                     "versao": projeto.status["versoes_shorts"]["1"]["aprovada"],
                                                     "publicar_em": "2099-01-01T12:00:00+00:00"}]})
        self.iniciar_upload(projeto)
        antes = projeto.status
        with self.assertRaisesRegex(m6.ErroPublicacao, "ocupad|andamento"):
            m6.reagendar_cortes(self.canal, self.youtube)
        self.assertEqual(projeto.status, antes)
        self.assertEqual(self.youtube.alteracoes, [])

    def test_worker_retoma_cancelamento_apos_reinicio(self):
        projeto = self.projeto(estado="cancelamento_pendente")
        projeto.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "antigo"}]})
        projeto.salvar("cancelamento.json", {"pedido_em": "2026-11-28T06:00:00-03:00"})
        with patch.object(Canal, "carregar", return_value=self.canal), \
             patch.object(automacao.log, "anexar_arquivo"), \
             patch("esteira.cortes.orquestrador.monitorar", return_value=None):
            automacao.executar_worker("teste")
        self.assertEqual(projeto.estado, "pendente_revisao")
        self.assertEqual(self.youtube.envios, [])
        self.assertEqual([a["id"] for a in self.youtube.alteracoes], ["antigo"])

    def test_restricoes_conferidas_mesmo_com_limite_de_revisoes(self):
        agendado = self.projeto("agendado", "agendado")
        agendado.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "bloqueado",
                                                      "publicar_em": "2099-01-01T12:00:00+00:00"}]})
        self.youtube.restritos.add("bloqueado")
        for i in range(3):
            self.projeto(f"pendente-{i}", "pendente_revisao")
        with patch.object(Canal, "carregar", return_value=self.canal), \
             patch.object(automacao.log, "anexar_arquivo"), \
             patch("esteira.cortes.orquestrador.monitorar", side_effect=AssertionError("limite deve impedir produção")):
            resultado = automacao.executar_worker("teste")
        self.assertEqual(resultado, [])
        self.assertIn("restricao", agendado.status["youtube"]["shorts"][0])
        self.assertFalse(agendado.ler("metadados.json")["shorts"][0]["selecionado"])
        self.assertEqual(self.youtube.alteracoes, [{"id": "bloqueado", "status": {
            "embeddable": True, "privacyStatus": "private"}}])

    def test_trava_de_outro_processo_recusa_e_libera_apos_queda(self):
        try:
            from esteira.trava_publicacao import trava_publicacao
        except ImportError:
            self.fail("exclusão entre processos ainda não implementada")

        ctx = multiprocessing.get_context("spawn")
        pronto, finalizar = ctx.Event(), ctx.Event()
        processo = ctx.Process(target=_processo_com_trava, args=(str(self.canal.pasta), pronto, finalizar))
        processo.start()
        try:
            self.assertTrue(pronto.wait(15), "processo filho não adquiriu a trava")
            with self.assertRaisesRegex(m6.ErroPublicacao, "ocupad|andamento"):
                with trava_publicacao(self.canal):
                    self.fail("dois processos adquiriram a mesma trava")
            processo.terminate()
            processo.join(10)
            self.assertFalse(processo.is_alive())
            with trava_publicacao(self.canal):
                with trava_publicacao(self.canal):
                    pass  # reentrância e trava abandonada não bloqueiam retomada
        finally:
            # terminate() pode interromper Event.wait() com o semáforo adquirido
            # no Windows. Não toque nesse Event após a morte do processo.
            if processo.is_alive():
                processo.terminate()
            processo.join(10)
            processo.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
