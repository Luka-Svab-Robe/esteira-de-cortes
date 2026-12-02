"""B08: conferência posterior de Shorts que já foram ao YouTube (dados temporários, sem YouTube real)."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException
from esteira import relatorio_qualidade as rq, revisao_posterior as rp
from esteira.projeto import Projeto
from esteira.revisao_humana import CRITERIOS
from esteira.trava_publicacao import ErroPublicacao

OK = {c: "ok" for c in CRITERIOS}


class RevisaoPosterior(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="posterior_")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.canal = SimpleNamespace(id="canal", pasta=self.base / "canais" / "canal")
        self.canal.pasta.mkdir(parents=True)
        self.p = self.projeto()

    def projeto(self, nome="live"):
        pasta = self.base / "projetos" / "canal" / nome
        (pasta / "shorts").mkdir(parents=True)
        p = Projeto(pasta)
        p.salvar_status({"tipo": "cortes", "estado": "agendado", "canal": "canal",
                         "versoes_shorts": {"1": {"versao": "v1", "aprovacao_humana": {"versao": "v1"}}},
                         "youtube": {"shorts": [
                             {"indice": 1, "id": "yt1", "versao": "v1", "publicar_em": "2099-01-01T12:00:00+00:00"},
                             {"indice": 2, "id": "yt2", "versao": "v2", "restricao": "você tirou da agenda"}]}})
        p.salvar("shorts/shorts.json", [{"indice": 1}, {"indice": 2}, {"indice": 3}])
        p.salvar("revisao_humana.json", {
            "1": [{"versao": "v1", "itens": OK, "conferido_em": "2026-11-30T10:00:00-03:00", "origem": "lote"}],
            "2": [{"versao": "v2", "itens": OK, "conferido_em": "2026-11-30T10:00:00-03:00", "origem": "lote"}]})
        return p

    def registrar(self, indice=1, itens=None, motivo=""):
        return rp.registrar(self.p, self.canal, indice, itens or OK, motivo, revisor="u1")

    def test_registra_sem_mudar_aprovacao_estado_nem_agenda(self):
        antes = self.p.status
        r = self.registrar()
        self.assertEqual((r["estado"], r["id_youtube"], r["versao"], r["origem"]), ("conferido", "yt1", "v1", "posterior"))
        depois = self.p.status
        for chave in ("estado", "versoes_shorts", "youtube"):
            self.assertEqual(depois[chave], antes[chave])
        self.assertEqual(self.p.ler("revisao_humana.json")["1"][-1]["origem"], "lote")  # registro da aprovação intacto
        self.assertNotIn("sugestao", r)

    def test_problema_em_short_no_ar_sugere_retirar_e_retirado_nao(self):
        r = self.registrar(1, {**OK, "audio": "corrigir"}, "Áudio estourado")
        self.assertEqual(r["estado"], "corrigir")
        self.assertIn("Tirar da agenda", r["sugestao"])
        r2 = self.registrar(2, {**OK, "direitos": "rejeitar"}, "Música de terceiros")
        self.assertEqual(r2["estado"], "rejeitado")
        self.assertNotIn("sugestao", r2)

    def test_validacoes(self):
        with self.assertRaisesRegex(ErroPublicacao, "ainda não foi ao YouTube"):
            self.registrar(3)
        with self.assertRaisesRegex(ValueError, "seis critérios"):
            rp.registrar(self.p, self.canal, 1, {"audio": "ok"}, "")
        with self.assertRaisesRegex(ValueError, "motivo"):
            self.registrar(1, {**OK, "audio": "corrigir"}, "  ")
        with self.assertRaisesRegex(ErroPublicacao, "não pertence"):
            rp.registrar(self.p, SimpleNamespace(id="outro", pasta=self.canal.pasta), 1, OK, "")

    def test_desatualizada_quando_o_envio_muda(self):
        self.registrar()
        status = self.p.status
        status["youtube"]["shorts"][0]["id"] = "yt-novo"
        self.p.atualizar_status(youtube=status["youtube"])
        self.assertEqual(rp.situacao(self.p, 1)["estado"], "desatualizada")
        self.assertIsNone(rp.situacao(self.p, 2))

    def test_relatorio_troca_o_lote_pela_conferencia_posterior(self):
        antes = rq.gerar("canal", [self.p])["totais"]
        self.assertEqual((antes["conferidos_em_lote"], antes["conferencias_posteriores"]), (2, 0))
        self.registrar(1)
        self.registrar(2, {**OK, "enquadramento": "corrigir"}, "Rosto cortado")
        r = rq.gerar("canal", [self.p])
        t = r["totais"]
        self.assertEqual((t["conferidos_em_lote"], t["conferencias_posteriores"], t["conferidos"], t["corrigir"]),
                         (0, 2, 1, 1))
        self.assertEqual(r["motivos"][0]["criterios"], ["enquadramento"])
        self.assertTrue(any("conferência posterior" in a for a in r["avisos"]))

    def test_rota_registra_e_traduz_erros(self):
        from painel import rotas_agenda

        srv = SimpleNamespace(_projeto=lambda c, p: self.p, _canal_cortes=lambda c: self.canal)
        with patch.object(rotas_agenda, "_srv", return_value=srv):
            r = rotas_agenda.conferencia_posterior("canal", "live", 1, {"itens": OK, "motivo": ""})
            self.assertEqual(r["estado"], "conferido")
            with self.assertRaises(HTTPException) as erro:
                rotas_agenda.conferencia_posterior("canal", "live", 3, {"itens": OK})
            self.assertEqual(erro.exception.status_code, 409)
            with self.assertRaises(HTTPException) as erro:
                rotas_agenda.conferencia_posterior("canal", "live", 1, {"itens": {"audio": "ok"}})
            self.assertEqual(erro.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
