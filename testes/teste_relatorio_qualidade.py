"""B08 — relatório do piloto de qualidade a partir dos registros locais (projetos sintéticos)."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from esteira import relatorio_qualidade as rq, tempo_humano
from esteira.projeto import Projeto
from esteira.revisao_humana import CRITERIOS

OK = {c: "ok" for c in CRITERIOS}


class RelatorioQualidade(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="qualidade_")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def projeto(self, nome, estado, shorts, revisoes, **status):
        pasta = self.base / "canal" / nome
        (pasta / "shorts").mkdir(parents=True)
        p = Projeto(pasta)
        p.salvar_status({"tipo": "cortes", "estado": estado, **status})
        p.salvar("shorts/shorts.json", shorts)
        p.salvar("revisao_humana.json", revisoes)
        return p

    def test_conta_situacoes_criterios_motivos_e_lotes(self):
        a = self.projeto("a", "agendado", [
            {"indice": 1}, {"indice": 2, "editorial": {"pendencias": ["A tradução da legenda ainda não foi concluída."]}},
            {"indice": 3}, {"indice": 4}], {
            "1": [{"versao": "v", "itens": OK, "conferido_em": "t1", "motivo": ""}],
            "2": [{"versao": "v", "itens": {**OK, "audio": "corrigir"}, "motivo": "Áudio estourado no fim",
                   "conferido_em": "t2"}],
            "3": [{"versao": "v", "itens": {**OK, "direitos": "rejeitar"}, "motivo": "Música de terceiros",
                   "conferido_em": "t3"}]},
            versoes_shorts={"1": {"aprovacao_humana": {"versao": "v"}}},
            youtube={"shorts": [{"indice": 1, "id": "x"}]})
        b = self.projeto("b", "descartado", [{"indice": 1}, {"indice": 2}], {
            "1": [{"versao": "v", "itens": OK, "conferido_em": "mesmo", "origem": "lote"}],
            "2": [{"versao": "v", "itens": OK, "conferido_em": "mesmo2"}]})
        c = self.projeto("c", "agendado", [{"indice": 1}, {"indice": 2}], {
            "1": [{"versao": "v", "itens": OK, "conferido_em": "igual"}],
            "2": [{"versao": "v", "itens": OK, "conferido_em": "igual"}]})
        tempo_humano.registrar(a, 1, 300)
        r = rq.gerar("canal", [a, b, c])
        t = r["totais"]
        self.assertEqual((t["shorts"], t["conferidos"], t["corrigir"], t["rejeitados"], t["sem_conferencia"]), (8, 5, 1, 1, 1))
        self.assertEqual((t["aprovados"], t["enviados"], t["descartados"]), (1, 1, 2))
        self.assertEqual((t["conferidos_em_lote"], t["lote_provavel"]), (1, 2))
        self.assertEqual(r["taxas"], {"aceitos": round(5 / 7, 3), "rejeitados": round(1 / 7, 3)})
        self.assertEqual((r["criterios"]["audio"]["corrigir"], r["criterios"]["direitos"]["rejeitar"]), (1, 1))
        self.assertEqual([m["criterios"] for m in r["motivos"]], [["audio"], ["direitos"]])
        self.assertEqual(r["pendencias_editoriais"], {"A tradução da legenda ainda não foi concluída.": 1})
        self.assertEqual((r["minutos_humanos"], r["minutos_por_short_conferido"]), (5.0, 0.7))
        self.assertTrue(any("Validar tudo" in a for a in r["avisos"]))
        self.assertTrue(any("imagem nem som" in a for a in r["avisos"]))

    def test_sem_conferencias_nao_divide_por_zero(self):
        p = self.projeto("a", "pendente_revisao", [{"indice": 1}], {})
        r = rq.gerar("canal", [p])
        self.assertEqual((r["taxas"]["aceitos"], r["minutos_humanos"], r["minutos_por_short_conferido"]), (None, None, None))

    def test_registros_corrompidos_nao_quebram(self):
        p = self.projeto("a", "agendado", [{"indice": 1}, "lixo"], ["nao", "dict"])
        self.assertEqual(rq.gerar("canal", [p])["totais"]["sem_conferencia"], 1)


if __name__ == "__main__":
    unittest.main()
