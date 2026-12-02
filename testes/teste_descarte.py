"""Descarte de uma live: apaga os vídeos, guarda os registros dos envios já feitos e recusa enquanto algo
ainda vai ao ar sozinho (Short agendado, Reel na fila, envio incerto, cancelamento pela metade)."""
import datetime as dt
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao, HistoricoFalso
from esteira import descarte, orquestrador as orq
from esteira.trava_publicacao import ErroPublicacao


def _iso(horas: float) -> str:
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=horas)).isoformat()


class Descarte(AmbientePublicacao):
    def descartar(self, p):
        with patch.object(orq.Canal, "carregar", return_value=self.canal), patch.object(orq, "Historico", HistoricoFalso):
            return orq.descartar(p)

    def com_midia(self, p):
        p.p("fonte").mkdir(exist_ok=True)
        p.p("fonte", "fonte.mp4").write_bytes(b"x" * 5000)
        p.p("fonte", "fonte.mp4.part").write_bytes(b"x" * 10)
        p.p("cortes").mkdir(exist_ok=True)
        p.p("cortes", "hd_1.mp4").write_bytes(b"x" * 300)
        p.p("cortes", "corte_1_palavras.json").write_text("[]", encoding="utf-8")
        p.p("render", "cena").mkdir(parents=True, exist_ok=True)
        p.p("render", "cena", "a.wav").write_bytes(b"x" * 20)
        p.salvar("shorts/shorts.json", [{"indice": 1, "inicio": 100, "duracao": 25}])
        p.salvar("analise/cortes.json", [{"indice": 1, "inicio": 100, "fim": 125}])

    def test_sem_envios_apaga_videos_e_guarda_registros(self):
        p = self.projeto(estado="pendente_revisao")
        self.com_midia(p)
        r = self.descartar(p)
        self.assertEqual(p.estado, "descartado")
        self.assertFalse(r["envios_guardados"])
        self.assertEqual(r["removidos"], 5)  # fonte, .part, hd, wav e o Short pronto
        for apagado in ("fonte/fonte.mp4", "fonte/fonte.mp4.part", "cortes/hd_1.mp4", "shorts/corte_1.mp4"):
            self.assertFalse(p.p(*apagado.split("/")).exists(), apagado)
        self.assertFalse(p.p("render").exists(), "pastas vazias saem junto")
        for guardado in ("status.json", "metadados.json", "shorts/shorts.json", "analise/cortes.json",
                         "cortes/corte_1_palavras.json"):
            self.assertTrue(p.p(*guardado.split("/")).exists(), guardado)

    def test_com_envios_ja_feitos_descarta_e_guarda_os_registros(self):
        p = self.projeto(estado="agendado")
        self.com_midia(p)
        p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "yt1", "publicar_em": _iso(-30)}]})
        p.salvar("instagram_fila.json", [{"indice": 1, "estado": "publicado", "media_id": "ig1"},
                                         {"indice": 2, "estado": "cancelado"}])
        p.salvar("publicacao/intencoes.json", {"short_1": {"estado": "concluido", "indice": 1}})
        self.assertEqual(descarte.pendencias(p), [])
        r = self.descartar(p)
        self.assertTrue(r["envios_guardados"])
        self.assertEqual(p.estado, "descartado")
        self.assertEqual(p.status["youtube"]["shorts"][0]["id"], "yt1")
        self.assertEqual(p.ler("instagram_fila.json")[0]["media_id"], "ig1")
        self.assertEqual(p.ler("publicacao/intencoes.json")["short_1"]["estado"], "concluido")
        self.assertFalse(p.p("fonte", "fonte.mp4").exists())

    def test_envio_parcial_sem_data_pode_ser_descartado(self):
        p = self.projeto(estado="erro_publicacao")
        p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "privado-sem-data"}]})
        self.descartar(p)
        self.assertEqual(p.estado, "descartado")

    def test_short_retirado_por_restricao_nao_segura_o_descarte(self):
        p = self.projeto(estado="agendado")
        p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "yt1", "publicar_em": _iso(48),
                                                "restricao": "bloqueado em algum país"}]})
        self.assertEqual(descarte.pendencias(p), [])

    def test_recusa_enquanto_algo_ainda_vai_ao_ar(self):
        casos = {
            "agendado": lambda p: p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "yt", "publicar_em": _iso(5)}]}),
            "reel": lambda p: p.salvar("instagram_fila.json", [{"indice": 1, "estado": "agendado"}]),
            "incerto": lambda p: p.salvar("publicacao/intencoes.json", {"short_1": {"estado": "resultado_desconhecido"}}),
            "enviando": lambda p: p.salvar("publicacao/intencoes.json", {"short_1": {"estado": "enviando"}}),
            "cancelando": lambda p: p.salvar("cancelamento.json", {"pedido_em": "agora"}),
            "publicando": lambda p: p.definir_estado("publicando"),
        }
        for nome, preparar in casos.items():
            with self.subTest(nome):
                p = self.projeto(nome=nome, estado="erro_publicacao")
                preparar(p)
                estado_antes = p.estado
                with self.assertRaisesRegex(ErroPublicacao, "Ainda não dá para descartar"):
                    self.descartar(p)
                self.assertEqual(p.estado, estado_antes)
                self.assertTrue(p.p("shorts", "corte_1.mp4").exists(), "nada é apagado quando recusa")

    def test_mensagem_diz_quando_sai_o_proximo_agendado(self):
        p = self.projeto(estado="agendado")
        p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "a", "publicar_em": _iso(30)},
                                               {"indice": 2, "id": "b", "publicar_em": _iso(5)}]})
        motivos = descarte.pendencias(p)
        self.assertEqual(len(motivos), 1)
        self.assertIn("2 Short(s) ainda agendado(s)", motivos[0])

    def test_trecho_enviado_por_live_descartada_continua_bloqueando_repeticao(self):
        from esteira.cortes import orquestrador as cortes_orq

        antigo = self.projeto(nome="antigo", estado="agendado")
        antigo.atualizar_status(live={"id": "live1"}, youtube={"shorts": [{"indice": 1, "id": "yt1", "publicar_em": _iso(-1)}]})
        antigo.salvar("shorts/shorts.json", [{"indice": 1, "inicio": 100, "duracao": 25}])
        self.descartar(antigo)
        novo = self.projeto(nome="novo", estado="pendente_revisao")
        novo.atualizar_status(live={"id": "live1"})
        novo.salvar("shorts/shorts.json", [{"indice": 1, "inicio": 101, "duracao": 25}])
        ficam, tirados = cortes_orq.shorts_sem_repeticao(novo, [{"indice": 1}])
        self.assertEqual((ficam, [t["indice"] for t in tirados]), ([], [1]))

    def test_limpeza_nao_segue_links(self):
        p = self.projeto(estado="pendente_revisao")
        fora = self.raiz / "fora"
        fora.mkdir()
        (fora / "importante.mp4").write_bytes(b"nao apagar")
        try:
            (p.pasta / "atalho").symlink_to(fora, target_is_directory=True)
        except OSError:
            self.skipTest("sem permissão para criar links neste sistema")
        descarte.limpar_arquivos(p.pasta)
        self.assertTrue((fora / "importante.mp4").exists())


if __name__ == "__main__":
    unittest.main()
