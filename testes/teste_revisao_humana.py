"""Veredito humano fica vinculado à versão e nunca concede aprovação."""
import importlib
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao
from esteira import versoes_publicacao as v
from esteira.trava_publicacao import ErroPublicacao


class RevisaoHumana(AmbientePublicacao):
    def setUp(self):
        super().setUp()
        self.r = importlib.import_module("esteira.revisao_humana")
        self.p = self.projeto()
        self.itens = {c: "ok" for c in self.r.CRITERIOS}

    def registrar(self, itens=None, motivo="", referencia=None, conteudo=None):
        return self.r.registrar(self.p, self.canal, 1, itens if itens is not None else self.itens, motivo,
                                versao_previa=referencia or v.versao_previa(self.p),
                                versao_conteudo=conteudo or v.descrever(self.p, self.canal)["1"], revisor=42)

    def test_registrar_conferencia_nao_aprova_e_sobrevive_a_nova_instancia(self):
        self.registrar()
        self.assertEqual(self.p.estado, "pendente_revisao")
        self.assertIsNone(self.p.status["versoes_shorts"]["1"]["aprovada"])
        from esteira.projeto import Projeto
        dados = self.r.situacao(Projeto(self.p.pasta), 1, v.descrever(self.p, self.canal)["1"])
        self.assertEqual(dados["estado"], "conferido")
        self.assertEqual(dados["revisor"], 42)
        v.sincronizar(self.p, self.canal, aprovar=True)
        self.assertEqual(self.youtube.envios, [])

    def test_correcao_rejeicao_e_pendente_bloqueiam_aprovacao(self):
        for situacao in ("corrigir", "rejeitar", "pendente"):
            with self.subTest(situacao=situacao):
                self.registrar({**self.itens, "fidelidade": situacao}, "O gancho contradiz a fala.")
                with self.assertRaisesRegex(ErroPublicacao, "humana|confer|revis"):
                    v.sincronizar(self.p, self.canal, aprovar=True)

    def test_versao_nova_nao_apaga_rejeicao_nem_herda_conferencia(self):
        self.registrar({**self.itens, "direitos": "rejeitar"}, "Há música de terceiro.")
        self.p.p("shorts/corte_1.mp4").write_bytes(b"versao corrigida")
        with self.assertRaisesRegex(ErroPublicacao, "versão|confer|revis"):
            v.sincronizar(self.p, self.canal, aprovar=True)
        self.assertEqual(self.r.situacao(self.p, 1, v.descrever(self.p, self.canal)["1"])["estado"], "desatualizada")
        self.registrar()
        v.sincronizar(self.p, self.canal, aprovar=True)

    def test_previa_antiga_e_falta_de_motivo_nao_gravam_nem_invalidam_aprovacao(self):
        anterior = v.versao_previa(self.p)
        self.p.p("shorts/corte_1.mp4").write_bytes(b"novo")
        for parametros in ({"referencia": anterior}, {"itens": {**self.itens, "audio": "corrigir"}}):
            with self.assertRaises((ErroPublicacao, ValueError)):
                self.registrar(**parametros)
            self.assertIsNone(self.p.ler("revisao_humana.json"))
        self.assertIsNotNone(self.p.status["versoes_shorts"]["1"]["aprovada"])

    def test_checklist_de_short_desmarcado_nao_bloqueia_os_demais(self):
        self.registrar({**self.itens, "contexto": "rejeitar"}, "Trecho sem contexto.")
        meta = self.p.ler("metadados.json")
        meta["shorts"][0]["selecionado"] = False
        self.p.salvar("metadados.json", meta)
        v.sincronizar(self.p, self.canal, aprovar=True)

    def test_envio_ativo_nao_permite_trocar_revisao_e_legado_conserva_aviso(self):
        self.assertEqual(self.r.situacao(self.p, 1, v.descrever(self.p, self.canal)["1"])["estado"], "nao_registrada")
        self.p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "enviado"}]})
        with self.assertRaisesRegex(ErroPublicacao, "cancel|ativa"):
            self.registrar()
        self.assertIsNone(self.p.ler("revisao_humana.json"))

    def test_rota_salva_versao_e_recusa_previa_antiga(self):
        from painel import rotas_etapas
        from fastapi import HTTPException

        srv = SimpleNamespace(_projeto=lambda *a: self.p, _canal_cortes=lambda *a: self.canal, _envios={})
        corpo = {"itens": self.itens, "motivo": "", "versao_previa": v.versao_previa(self.p),
                 "versao_conteudo": v.descrever(self.p, self.canal)["1"]}
        with patch.object(rotas_etapas, "_srv", return_value=srv):
            resultado = rotas_etapas.salvar_revisao_humana("teste", "live", 1, corpo)
            self.assertEqual(resultado["revisao"]["estado"], "conferido")
            self.assertEqual(resultado["versao_previa"], v.versao_previa(self.p))
            with self.assertRaises(HTTPException) as erro:
                rotas_etapas.salvar_revisao_humana("teste", "live", 1, corpo)
        self.assertEqual(erro.exception.status_code, 409)

    def test_configuracao_de_canal_alterada_nao_ganha_conferencia_antiga(self):
        conteudo = v.descrever(self.p, self.canal)["1"]
        self.canal.cfg.setdefault("cortes", {})["hashtags_fixas"] = ["outra"]
        with self.assertRaisesRegex(ErroPublicacao, "versão|conteúdo"):
            self.registrar(conteudo=conteudo)
        self.assertIsNone(self.p.ler("revisao_humana.json"))

    def test_relatorio_devolve_video_da_mesma_versao_para_conferencia(self):
        from painel import rotas_etapas
        srv = SimpleNamespace(_projeto=lambda *a: self.p, _envios={}, _resumo_cortes=lambda p: {
            "shorts": [{"indice": 1, "video": "/video-atual.mp4?v=2", "titulo": "Título atual", "duracao": 30}]})
        with patch.object(rotas_etapas, "_srv", return_value=srv), \
             patch.object(rotas_etapas.Canal, "carregar", return_value=self.canal):
            dados = rotas_etapas.revisao_automatica("teste", "live")
        self.assertEqual(dados["shorts"][0]["video"], "/video-atual.mp4?v=2")
        self.assertEqual(dados["shorts"][0]["versao"], v.descrever(self.p, self.canal)["1"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
