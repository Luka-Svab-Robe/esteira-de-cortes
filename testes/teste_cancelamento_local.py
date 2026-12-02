"""Refazer live já publicada: sincroniza com o YouTube só lendo e cancela agendamentos só na esteira."""
import datetime as dt
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException
from esteira import cancelamento_local as cl, sincronizar_youtube as sy
from esteira.guarda_edicao import tem_publicacao_ativa
from esteira.projeto import Projeto
from esteira.trava_publicacao import ErroPublicacao

FUTURO = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3)).isoformat()
PASSADO = "2026-11-28T20:00:00+00:00"


class YouTubeSoLeitura:
    """Responde videos.list; qualquer escrita (update, insert, delete) falha o teste."""
    def __init__(self, estados, falhar=False):
        self.estados, self.falhar, self.consultas = estados, falhar, []

    def videos(self):
        return self

    def list(self, part, id):
        if self.falhar:
            raise OSError("sem rede")
        self.consultas.append(id)
        itens = [{"id": i, "status": self.estados[i]} for i in id.split(",") if i in self.estados]
        return SimpleNamespace(execute=lambda: {"items": itens})

    def __getattr__(self, nome):
        raise AssertionError(f"escrita no YouTube não permitida: {nome}")


class HistoricoFalso:
    chamadas = []

    def __init__(self, *_):
        pass

    def cancelar_agendamentos(self, projeto):
        HistoricoFalso.chamadas.append(("projeto", projeto))

    def cancelar_agendamento_video(self, vid):
        HistoricoFalso.chamadas.append(("video", vid))

    def atualizar(self, projeto, **kw):
        HistoricoFalso.chamadas.append(("estado", kw.get("estado")))


class CancelamentoLocal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="refazer_")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.canal = SimpleNamespace(id="canal", pasta=self.base / "canais" / "canal", caminho_db=self.base / "h.db")
        self.canal.pasta.mkdir(parents=True)
        p = patch("esteira.historico.Historico", HistoricoFalso)
        p.start()
        self.addCleanup(p.stop)
        HistoricoFalso.chamadas = []
        pasta = self.base / "projetos" / "canal" / "easter"
        (pasta / "shorts").mkdir(parents=True)
        self.p = Projeto(pasta)
        self.p.salvar_status({"tipo": "cortes", "estado": "erro", "canal": "canal",
                              "versoes_shorts": {"1": {"versao": "v1", "aprovada": {"versao": "v1"}}},
                              "youtube": {"shorts": [
                                  {"indice": 1, "id": "a", "publicar_em": PASSADO, "restricao": "você tirou da agenda"},
                                  {"indice": 2, "id": "b", "publicar_em": FUTURO},
                                  {"indice": 3, "id": "c", "publicar_em": FUTURO},
                                  {"indice": 4, "id": "d", "publicar_em": FUTURO}]}})
        self.p.salvar("publicacao/intencoes.json", {"short_1": {"estado": "concluido", "id": "a", "indice": 1}})
        self.p.salvar("instagram_fila.json", [{"indice": 1, "estado": "agendado"}, {"indice": 2, "estado": "publicado"}])
        self.p.salvar("cancelamento.json", {"pedido_em": "x"})
        self.yt = YouTubeSoLeitura({"a": {"privacyStatus": "public"},
                                    "b": {"privacyStatus": "private"},
                                    "c": {"privacyStatus": "private", "publishAt": "2099-01-01T12:00:00Z"}})

    def test_sincroniza_o_registro_com_o_youtube_sem_escrever_la(self):
        mudancas = sy.sincronizar_projeto(self.p, self.canal, self.yt)
        shorts = {s["indice"]: s for s in self.p.status["youtube"]["shorts"]}
        self.assertNotIn("restricao", shorts[1])  # retirado na esteira, público no YouTube
        self.assertEqual((shorts[1]["youtube_real"]["estado"], shorts[1]["restricao_anterior"]), ("publico", "você tirou da agenda"))
        self.assertIn("privado", shorts[2]["restricao"])
        self.assertEqual(shorts[3]["publicar_em"], "2099-01-01T12:00:00Z")
        self.assertIn("não foi encontrado", shorts[4]["restricao"])
        self.assertEqual({m["indice"]: m["agora"] for m in mudancas}, {1: "publico", 2: "privado", 3: "agendado", 4: "nao_encontrado"})
        self.assertIn(("video", "b"), HistoricoFalso.chamadas)
        self.assertEqual(self.yt.consultas, ["a,b,c,d"])
        self.assertTrue(any("Registro local sincronizado" in a.get("mensagem", "") for a in self.p.status["alertas"]))

    def test_preparar_mostra_alertas_e_cancelar_so_mexe_na_esteira(self):
        r = cl.preparar(self.p, self.canal, self.yt)
        self.assertTrue(r["consulta_ok"])
        self.assertEqual(r["contagem"]["publico"], 1)
        textos = " ".join(a["texto"] for a in r["alertas"])
        for trecho in ("PÚBLICOS", "AGENDADOS", "Instagram", "cancelamento anterior", "volta para revisão"):
            self.assertIn(trecho, textos)
        with self.assertRaisesRegex(ErroPublicacao, "mudou"):
            cl.cancelar(self.p, self.canal, "outro-codigo")
        resultado = cl.cancelar(self.p, self.canal, r["codigo"], revisor="u1")
        self.assertEqual((resultado["cancelados"], resultado["estado"]), (4, "pendente_revisao"))
        st = self.p.status
        self.assertEqual(st["youtube"], {})
        self.assertTrue(st["youtube_cancelado"]["local"] and st["youtube_cancelado"]["sem_alterar_plataformas"])
        self.assertEqual([s["id"] for s in st["youtube_cancelado"]["shorts"]], ["a", "b", "c", "d"])
        self.assertEqual(len(st["youtube_cancelado"]["instagram_fila"]), 2)
        self.assertIsNone(st["versoes_shorts"]["1"]["aprovada"])
        self.assertEqual(self.p.ler("publicacao/intencoes.json"), {})
        self.assertEqual(self.p.ler("instagram_fila.json"), [])
        self.assertFalse(self.p.p("cancelamento.json").exists())
        self.assertIn(("projeto", self.p.id), HistoricoFalso.chamadas)
        self.assertFalse(tem_publicacao_ativa(self.p))

    def test_youtube_fora_do_ar_avisa_e_ainda_permite_seguir(self):
        r = cl.preparar(self.p, self.canal, YouTubeSoLeitura({}, falhar=True))
        self.assertFalse(r["consulta_ok"])
        self.assertIn("Não consegui conferir o YouTube", r["alertas"][0]["texto"])
        self.assertEqual(cl.cancelar(self.p, self.canal, r["codigo"])["estado"], "pendente_revisao")

    def test_recusa_envio_em_andamento_ou_incerto(self):
        self.p.salvar("publicacao/intencoes.json", {"short_1": {"estado": "resultado_desconhecido", "indice": 1}})
        with self.assertRaisesRegex(ErroPublicacao, "incerto"):
            cl.preparar(self.p, self.canal, self.yt)
        self.p.salvar("publicacao/intencoes.json", {})
        self.p.definir_estado("publicando")
        with self.assertRaisesRegex(ErroPublicacao, "andamento"):
            cl.preparar(self.p, self.canal, self.yt)

    def test_rotas(self):
        from painel import rotas_etapas

        srv = SimpleNamespace(_projeto=lambda c, p: self.p, _canal_cortes=lambda c: self.canal)
        with patch.object(rotas_etapas, "_srv", return_value=srv), patch.object(rotas_etapas, "_ocupado", return_value=False), \
             patch("esteira.modulos.m6_publicacao.servico", return_value=self.yt):
            r = rotas_etapas.preparar_refazer("canal", "easter")
            with self.assertRaises(HTTPException) as erro:
                rotas_etapas.cancelar_local_para_refazer("canal", "easter", {"codigo": "velho"})
            self.assertEqual(erro.exception.status_code, 409)
            self.assertEqual(rotas_etapas.cancelar_local_para_refazer("canal", "easter", {"codigo": r["codigo"]})["cancelados"], 4)
        with patch.object(rotas_etapas, "_srv", return_value=srv), patch.object(rotas_etapas, "_ocupado", return_value=True):
            with self.assertRaises(HTTPException):
                rotas_etapas.preparar_refazer("canal", "easter")


if __name__ == "__main__":
    unittest.main()
