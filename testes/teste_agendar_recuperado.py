"""B03 — agendar um envio recuperado sem data, no mesmo vídeo (YouTube e arquivos sintéticos)."""
import copy
import datetime as dt
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao, Pedido, YouTubeFalso
from esteira import agendar_recuperado, revisao_humana
from esteira.modulos import m6_publicacao as m6
from esteira.trava_publicacao import ErroPublicacao


class YouTubeSemData(YouTubeFalso):
    def __init__(self):
        super().__init__()
        self.itens = {"video-1": {"id": "video-1", "snippet": {"channelId": self.canal_remoto_id},
                                  "status": {"privacyStatus": "private", "uploadStatus": "processed", "embeddable": True,
                                             "selfDeclaredMadeForKids": False}}}

    def list(self, part, **kwargs):
        if part == "id":
            return super().list(part, **kwargs)
        if part == "contentDetails":
            return Pedido({"items": []})  # agenda remota vazia
        return Pedido({"items": [copy.deepcopy(self.itens[i]) for i in kwargs.get("id", "").split(",") if i in self.itens]})

    def update(self, part, body):
        self.alteracoes.append((part, copy.deepcopy(body)))
        self.itens[body["id"]]["status"].update(body["status"])
        return Pedido(copy.deepcopy(self.itens[body["id"]]))


class AgendarRecuperado(AmbientePublicacao):
    def setUp(self):
        super().setUp()
        self.youtube = YouTubeSemData()
        self.p = self.projeto(estado="aprovado", shorts=2)
        self.versao = self.p.status["versoes_shorts"]["1"]["aprovada"]
        self.p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "video-1", "versao": self.versao,
                                                     "publicar_em": None}]})
        self.canal.cfg["publicacao"].update(horarios_shorts=["20:00"], dias_semana=["seg", "ter", "qua", "qui", "sex", "sab", "dom"],
                                            fuso_horario="America/Sao_Paulo", antecedencia_min_horas=3)
        self.agora = dt.datetime(2030, 1, 1, 12, tzinfo=dt.timezone.utc)

    def agendar(self):
        return agendar_recuperado.agendar(self.p, self.canal, 1, youtube=self.youtube, agora=self.agora)

    def test_agenda_o_mesmo_video_no_proximo_horario(self):
        r = self.agendar()
        self.assertEqual(self.youtube.envios, [], "nada é reenviado")
        parte, corpo = self.youtube.alteracoes[0]
        self.assertEqual((parte, corpo["id"], corpo["status"]["privacyStatus"]), ("status", "video-1", "private"))
        self.assertEqual(corpo["status"]["publishAt"], "2030-01-01T23:00:00Z")  # 20:00 em São Paulo
        self.assertEqual(self.p.status["youtube"]["shorts"][0]["publicar_em"], r["publicar_em"])
        self.assertEqual(self.p.estado, "aprovado", "a ação não muda o estado do projeto")
        with self.assertRaisesRegex(ErroPublicacao, "já tem data"):
            self.agendar()

    def test_depois_de_agendar_a_publicacao_do_lote_segue_sem_reenviar_o_recuperado(self):
        with self.assertRaisesRegex(ErroPublicacao, "sem data"):
            m6.publicar_cortes(self.p, self.canal)
        self.p.definir_estado("aprovado")
        self.agendar()
        m6.publicar_cortes(self.p, self.canal)
        self.assertEqual(len(self.youtube.envios), 1, "só o Short 2 é enviado")

    def test_exige_versao_aprovada_e_igual_ao_envio(self):
        self.p.atualizar_status(versoes_shorts={**self.p.status["versoes_shorts"], "1": {"editada": self.versao, "aprovada": None}})
        with self.assertRaisesRegex(ErroPublicacao, "Aprove"):
            self.agendar()
        self.p.atualizar_status(versoes_shorts={**self.p.status["versoes_shorts"], "1": {"editada": self.versao, "aprovada": self.versao}},
                                youtube={"shorts": [{"indice": 1, "id": "video-1", "versao": "outra", "publicar_em": None}]})
        with self.assertRaisesRegex(ErroPublicacao, "não corresponde"):
            self.agendar()
        self.assertEqual(self.youtube.alteracoes, [])

    def test_conferencia_humana_pendente_bloqueia(self):
        itens = {c: "ok" for c in revisao_humana.CRITERIOS}
        itens["audio"] = "corrigir"
        self.p.salvar(revisao_humana.ARQUIVO, {"1": [{"versao": self.versao, "itens": itens, "motivo": "x"}]})
        with self.assertRaises(ErroPublicacao):
            self.agendar()
        self.assertEqual(self.youtube.alteracoes, [])

    def test_estado_remoto_inesperado_nao_muda_nada(self):
        casos = (("publico", {"privacyStatus": "public"}), ("com data", {"publishAt": "2031-01-01T00:00:00Z"}),
                 ("recusado", {"uploadStatus": "rejected"}))
        for nome, mudanca in casos:
            with self.subTest(nome):
                self.youtube = YouTubeSemData()
                self.youtube.itens["video-1"]["status"].update(mudanca)
                with self.assertRaises(ErroPublicacao):
                    self.agendar()
                self.assertEqual(self.youtube.alteracoes, [])
        self.youtube = YouTubeSemData()
        self.youtube.itens["video-1"]["snippet"]["channelId"] = "outro"
        with self.assertRaisesRegex(ErroPublicacao, "outro canal"):
            self.agendar()
        self.assertIsNone(self.p.status["youtube"]["shorts"][0]["publicar_em"])

    def test_cancelamento_ou_envio_incerto_bloqueiam(self):
        self.p.salvar("cancelamento.json", {"pedido_em": "x"})
        with self.assertRaises(ErroPublicacao):
            self.agendar()
        self.p.p("cancelamento.json").unlink()
        self.p.salvar("publicacao/intencoes.json", {"short_2": {"estado": "enviando"}})
        with self.assertRaises(ErroPublicacao):
            self.agendar()
        self.assertEqual(self.youtube.alteracoes, [])


if __name__ == "__main__":
    unittest.main()
