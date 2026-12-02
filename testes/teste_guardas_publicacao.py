"""Guardas comuns dos caminhos de edição, descarte e revisão obsoleta."""
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao, HistoricoFalso, Pedido
from esteira import orquestrador as orq, versoes_publicacao as versoes
from esteira.modulos import m6_publicacao as m6
from painel import rotas_legenda, rotas_agenda, rotas_etapas
from fastapi import HTTPException


class GuardasPublicacao(AmbientePublicacao):
    def test_descarte_recusa_resultado_incerto_e_agendamento_futuro(self):
        # envio parcial já feito (sem data) pode ser descartado: veja teste_descarte.py
        for caso in ("incerto", "agendado"):
            p = self.projeto(nome=caso, estado="erro_publicacao")
            if caso == "incerto":
                p.salvar("publicacao/intencoes.json", {"short_1": {"estado": "enviando"}})
            else:
                p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "antigo", "publicar_em": "2999-01-01T00:00:00+00:00"}]})
            with patch.object(orq.Canal, "carregar", return_value=self.canal), patch.object(orq, "Historico", HistoricoFalso):
                with self.assertRaisesRegex(m6.ErroPublicacao, "Ainda não dá para descartar"):
                    orq.descartar(p)
            self.assertEqual(p.estado, "erro_publicacao")

    def test_edicao_de_legenda_recusa_envio_parcial_antes_de_gravar(self):
        p = self.projeto(estado="erro_publicacao")
        p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "antigo"}]})
        p.salvar("shorts/shorts.json", [{"indice": 1, "duracao": 30}])
        p.salvar("analise/cortes.json", [{"indice": 1, "inicio": 0, "fim": 30}])
        srv = SimpleNamespace(_projeto=lambda *a: p, _canal_cortes=lambda *a: self.canal, _envios={},
                              _url=lambda *a: None, _iniciar_processo=lambda *a, **k: {"id": "falso"})
        with patch.object(rotas_legenda, "_srv", return_value=srv):
            self.assertFalse(rotas_legenda.ver_legenda("teste", "live", 1)["editavel"])
            with self.assertRaises(HTTPException) as erro:
                rotas_legenda.salvar_legenda("teste", "live", 1, {"automatica": True})
        self.assertEqual(erro.exception.status_code, 409)
        self.assertNotIn("legenda_editada", p.ler("analise/cortes.json")[0])

    def test_aprovacao_de_previa_obsoleta_e_recusada(self):
        p = self.projeto(estado="pendente_revisao")
        versao = versoes.versao_previa(p)
        meta = p.ler("metadados.json")
        meta["shorts"][0]["titulo"] = "Texto alterado em outra aba"
        p.salvar("metadados.json", meta)
        with patch.object(orq.Canal, "carregar", return_value=self.canal), patch.object(orq, "Historico", HistoricoFalso):
            with self.assertRaisesRegex(m6.ErroPublicacao, "prévia|atualiz"):
                orq.aprovar(p, publicar=False, versao_previa=versao)
        self.assertEqual(p.estado, "pendente_revisao")

    def test_retirada_individual_recusa_operacao_concorrente(self):
        p = self.projeto("agendado", estado="agendado")
        p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "antigo"}]})
        self.iniciar_upload(self.projeto("em-envio"))
        srv = SimpleNamespace(_projeto=lambda *a: p, _canal_cortes=lambda *a: self.canal)
        with patch.object(rotas_agenda, "_srv", return_value=srv):
            with self.assertRaises(HTTPException) as erro:
                rotas_agenda.retirar("teste", "agendado", 1)
        self.assertEqual(erro.exception.status_code, 409)
        self.assertEqual(self.youtube.alteracoes, [])

    def test_retirada_individual_nao_confirma_id_ausente(self):
        p = self.projeto(estado="agendado")
        p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "antigo"}]})
        srv = SimpleNamespace(_projeto=lambda *a: p, _canal_cortes=lambda *a: self.canal)
        with patch.object(rotas_agenda, "_srv", return_value=srv), \
             patch.object(self.youtube, "list", return_value=Pedido({"items": []})):
            with self.assertRaises(HTTPException):
                rotas_agenda.retirar("teste", "agendado", 1)
        self.assertNotIn("restricao", p.status["youtube"]["shorts"][0])

    def test_aprovacao_recusa_legenda_aguardando_subprocesso(self):
        p = self.projeto(estado="pendente_revisao")
        p.salvar("shorts/shorts.json", [{"indice": 1, "duracao": 30}])
        p.salvar("analise/cortes.json", [{"indice": 1, "inicio": 0, "fim": 30}])
        srv = SimpleNamespace(_projeto=lambda *a: p, _canal_cortes=lambda *a: self.canal, _envios={},
                              _url=lambda *a: None, _iniciar_processo=lambda *a, **k: {"id": "falso"})
        with patch.object(rotas_legenda, "_srv", return_value=srv):
            rotas_legenda.salvar_legenda("teste", "live", 1, {"automatica": True})
        with patch.object(orq.Canal, "carregar", return_value=self.canal), patch.object(orq, "Historico", HistoricoFalso):
            with self.assertRaisesRegex(m6.ErroPublicacao, "edição|anterior|pendente"):
                orq.aprovar(p, publicar=False)

    def test_legenda_obsoleta_e_recusada_antes_de_gravar(self):
        p = self.projeto(estado="pendente_revisao")
        p.salvar("shorts/shorts.json", [{"indice": 1, "duracao": 30}])
        p.salvar("analise/cortes.json", [{"indice": 1, "inicio": 0, "fim": 30}])
        antiga = versoes.versao_previa(p)
        p.salvar("analise/cortes.json", [{"indice": 1, "inicio": 100, "fim": 130}])
        srv = SimpleNamespace(_projeto=lambda *a: p, _canal_cortes=lambda *a: self.canal, _envios={})
        with patch.object(rotas_legenda, "_srv", return_value=srv):
            with self.assertRaises(HTTPException) as erro:
                rotas_legenda.salvar_legenda("teste", "live", 1, {
                    "versao_previa": antiga, "frases": [{"inicio": 1, "fim": 2, "texto": "antigo"}]})
        self.assertEqual(erro.exception.status_code, 409)
        self.assertFalse(p.p("cortes/corte_1_legenda_editada.json").exists())
        self.assertFalse(p.status.get("edicoes_pendentes"))

    def test_momentos_obsoletos_ou_com_envio_ativo_nao_sao_gravados(self):
        p = self.projeto(estado="pendente_revisao")
        p.salvar("analise/cortes.json", [{"indice": 1, "inicio": 0, "fim": 30}])
        antiga = versoes.versao_previa(p)
        atuais = [{"indice": 1, "inicio": 100, "fim": 130}]
        p.salvar("analise/cortes.json", atuais)
        srv = SimpleNamespace(_projeto=lambda *a: p, _canal_cortes=lambda *a: self.canal, _envios={})
        with patch.object(rotas_etapas, "_srv", return_value=srv):
            with self.assertRaises(HTTPException) as erro:
                rotas_etapas.salvar_momentos("teste", "live", {"versao_previa": antiga, "cortes": []})
            self.assertEqual(erro.exception.status_code, 409)
            p.atualizar_status(estado="erro", youtube={"shorts": [{"indice": 1, "id": "ja-enviado"}]})
            with self.assertRaises(HTTPException) as erro:
                rotas_etapas.salvar_momentos("teste", "live", {"cortes": []})
            self.assertEqual(erro.exception.status_code, 409)
        self.assertEqual(p.ler("analise/cortes.json"), atuais)


if __name__ == "__main__":
    unittest.main(verbosity=2)
