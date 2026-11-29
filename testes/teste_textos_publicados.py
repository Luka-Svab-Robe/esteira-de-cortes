"""B03 — corrigir textos de um Short agendado mantendo o ID (YouTube e arquivos sintéticos)."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao, Pedido, YouTubeFalso
from esteira import revisao_humana, textos_publicados, versoes_publicacao as v
from esteira.modulos import m6_publicacao as m6
from esteira.trava_publicacao import ErroPublicacao


class YouTubeTextos(YouTubeFalso):
    def __init__(self):
        super().__init__()
        self.falhar = False
        self.itens = {f"video-{n}": {"id": f"video-{n}",
            "snippet": {"channelId": self.canal_remoto_id, "title": f"Corte {n}"},
            "status": {"privacyStatus": "private", "publishAt": "2099-01-01T20:00:00Z"}} for n in (1, 2)}

    def list(self, part, **kwargs):
        if part == "id":
            return super().list(part, **kwargs)
        return Pedido({"items": [copy.deepcopy(self.itens[i]) for i in kwargs.get("id", "").split(",") if i in self.itens]})

    def update(self, part, body):
        if self.falhar:
            raise RuntimeError("HttpError 500 com dado privado")
        self.alteracoes.append((part, copy.deepcopy(body)))
        self.itens[body["id"]]["snippet"].update(body["snippet"])
        return Pedido(copy.deepcopy(self.itens[body["id"]]))


class CorrigirTextos(AmbientePublicacao):
    def setUp(self):
        super().setUp()
        self.youtube = YouTubeTextos()
        self.p = self.projeto(estado="agendado", shorts=2)
        self.p.atualizar_status(youtube={"shorts": [
            {"indice": n, "id": f"video-{n}", "publicar_em": "2099-01-01T20:00:00+00:00",
             "versao": self.p.status["versoes_shorts"][str(n)]["aprovada"]} for n in (1, 2)]})

    def corrigir(self, indice=1, titulo="Título corrigido", descricao="Nova descrição", tags=("a", "b"), **extra):
        return textos_publicados.atualizar(self.p, self.canal, indice, titulo, descricao, list(tags),
                                           versao_previa=extra.pop("versao_previa", None) or v.versao_previa(self.p),
                                           revisor="editor", youtube=self.youtube, **extra)

    def test_atualiza_so_o_snippet_do_mesmo_id_e_mantem_agenda(self):
        outro = copy.deepcopy(self.p.status["youtube"]["shorts"][1])
        r = self.corrigir()
        self.assertTrue(r["alterado"])
        self.assertEqual(self.youtube.envios, [], "nenhum novo upload")
        self.assertEqual(len(self.youtube.alteracoes), 1)
        parte, corpo = self.youtube.alteracoes[0]
        self.assertEqual((parte, corpo["id"]), ("snippet", "video-1"))
        self.assertNotIn("status", corpo)
        self.assertTrue(corpo["snippet"]["title"].startswith("Título corrigido"))
        self.assertEqual(self.youtube.itens["video-1"]["status"]["publishAt"], "2099-01-01T20:00:00Z")
        shorts = self.p.status["youtube"]["shorts"]
        self.assertEqual(shorts[1], outro)
        self.assertEqual(shorts[0]["id"], "video-1")
        self.assertEqual(shorts[0]["publicar_em"], "2099-01-01T20:00:00+00:00")
        self.assertNotEqual(shorts[0]["versao"], shorts[0]["versao_enviada"])
        self.assertEqual(self.p.estado, "agendado")
        meta = self.p.ler("metadados.json")
        self.assertEqual(meta["shorts"][0]["titulo"], "Título corrigido")
        v.validar(self.p, self.canal)  # nova versão aprovada e compatível com o ID existente
        self.assertEqual(self.p.status["versoes_shorts"]["1"]["aprovacao_humana"]["origem"], "atualizacao_textos")

    def test_mesmos_textos_nao_chamam_o_youtube(self):
        r = self.corrigir(titulo="Corte 1", descricao="Teste", tags=())
        self.assertFalse(r["alterado"])
        self.assertEqual(self.youtube.alteracoes, [])

    def test_falha_remota_nao_muda_nada_local(self):
        antes = (copy.deepcopy(self.p.status), self.p.ler("metadados.json"))
        self.youtube.falhar = True
        with self.assertRaises(RuntimeError):
            self.corrigir()
        self.assertEqual(self.p.ler("metadados.json"), antes[1])
        self.assertEqual(self.p.status["youtube"], antes[0]["youtube"])
        self.assertEqual(self.p.status["versoes_shorts"], antes[0]["versoes_shorts"])
        self.youtube.falhar = False
        self.assertTrue(self.corrigir()["alterado"])  # repetir é seguro

    def test_recusas_sem_chamar_o_youtube(self):
        casos = []
        casos.append(("prévia", lambda: self.corrigir(versao_previa="antiga")))
        casos.append(("título", lambda: self.corrigir(titulo="  ")))
        casos.append(("indice", lambda: self.corrigir(indice=7)))
        for nome, acao in casos:
            with self.subTest(nome), self.assertRaises((ErroPublicacao, ValueError)):
                acao()
        self.p.salvar("cancelamento.json", {"pedido_em": "x"})
        with self.assertRaises(ErroPublicacao):
            self.corrigir()
        self.p.p("cancelamento.json").unlink()
        self.p.definir_estado("pendente_revisao")
        with self.assertRaises(ErroPublicacao):
            self.corrigir()
        self.p.definir_estado("agendado")
        meta = self.p.ler("metadados.json")
        meta["shorts"][0]["destinos"] = ["youtube", "instagram"]
        self.p.salvar("metadados.json", meta)
        with self.assertRaisesRegex(ErroPublicacao, "Instagram"):
            self.corrigir(versao_previa="qualquer")  # recusa antes de ler a prévia/perfil do Instagram
        self.assertEqual(self.youtube.alteracoes, [])

    def test_arquivo_trocado_localmente_nao_aproveita_o_id(self):
        self.p.p("shorts", "corte_1.mp4").write_bytes(b"outro video")
        with self.assertRaises(ErroPublicacao):
            self.corrigir()
        self.assertEqual(self.youtube.alteracoes, [])

    def test_versao_divergente_recusa_sem_mudar_o_estado(self):
        self.canal.cfg.setdefault("cortes", {})["hashtags_fixas"] = ["#nova"]  # muda os textos finais de todos
        antes = copy.deepcopy(self.p.status)
        with self.assertRaises(ErroPublicacao):
            self.corrigir()
        self.assertEqual(self.p.estado, "agendado")
        self.assertEqual(self.p.status["versoes_shorts"], antes["versoes_shorts"])
        self.assertEqual(self.youtube.alteracoes, [])

    def test_video_de_outro_canal_ou_ausente(self):
        self.youtube.itens["video-1"]["snippet"]["channelId"] = "outro"
        with self.assertRaisesRegex(ErroPublicacao, "outro canal"):
            self.corrigir()
        del self.youtube.itens["video-1"]
        with self.assertRaisesRegex(ErroPublicacao, "Não achei"):
            self.corrigir()
        self.assertEqual(self.youtube.alteracoes, [])

    def test_conferencia_completa_e_herdada_com_vinculo(self):
        anterior = self.p.status["versoes_shorts"]["1"]["aprovada"]
        itens = {c: "ok" for c in revisao_humana.CRITERIOS}
        self.p.salvar(revisao_humana.ARQUIVO, {"1": [{"versao": anterior, "itens": itens, "motivo": "",
                                                       "revisor": "r1", "conferido_em": "2030-01-01"}]})
        r = self.corrigir()
        self.assertTrue(r["conferencia_herdada"])
        historico = self.p.ler(revisao_humana.ARQUIVO)["1"]
        self.assertEqual(len(historico), 2)
        self.assertEqual(historico[-1]["herdada_de"], anterior)
        self.assertEqual(historico[-1]["origem"], "atualizacao_textos")
        v.validar(self.p, self.canal)

    def test_conferencia_incompleta_nao_e_herdada(self):
        anterior = self.p.status["versoes_shorts"]["1"]["aprovada"]
        itens = {c: "ok" for c in revisao_humana.CRITERIOS}
        itens["audio"] = "pendente"
        self.p.salvar(revisao_humana.ARQUIVO, {"1": [{"versao": anterior, "itens": itens, "motivo": "",
                                                       "revisor": "r1", "conferido_em": "2030-01-01"}]})
        with self.assertRaises(ErroPublicacao):  # a versão enviada já não estava conferida
            self.corrigir()
        self.assertEqual(self.youtube.alteracoes, [])

    def test_reenvio_do_lote_nao_reenvia_o_corrigido(self):
        self.corrigir()
        self.youtube.envios.clear()
        m6.publicar_cortes(self.p, self.canal)
        self.assertEqual(self.youtube.envios, [])

    def test_rota_traduz_erros_sem_vazar_mensagem_do_fornecedor(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from fastapi import HTTPException
        from painel import rotas_agenda
        srv = SimpleNamespace(_projeto=lambda c, pasta: self.p, _canal_cortes=lambda c: self.canal)
        with patch.object(rotas_agenda, "_srv", return_value=srv), patch.object(m6, "servico", lambda c: self.youtube):
            corpo = {"titulo": "Novo", "descricao": "", "tags": "não é lista", "versao_previa": v.versao_previa(self.p)}
            with self.assertRaises(HTTPException) as erro:
                rotas_agenda.corrigir_textos("teste", "live", 1, corpo)
            self.assertEqual(erro.exception.status_code, 400)
            self.youtube.falhar = True
            with self.assertRaises(HTTPException) as erro:
                rotas_agenda.corrigir_textos("teste", "live", 1, {**corpo, "tags": []})
            self.assertEqual(erro.exception.status_code, 502)
            self.assertNotIn("privado", str(erro.exception.detail))
            self.youtube.falhar = False
            self.assertTrue(rotas_agenda.corrigir_textos("teste", "live", 1, {**corpo, "tags": []})["alterado"])

    def test_agenda_marca_corrigivel_so_o_short_elegivel(self):
        import datetime as dt
        from types import SimpleNamespace
        from unittest.mock import patch

        from painel import rotas_agenda
        srv = SimpleNamespace(_url=lambda p, arquivo: "")
        agora = dt.datetime(2030, 1, 1, tzinfo=dt.timezone.utc)
        with patch.object(rotas_agenda, "_srv", return_value=srv):
            enviados, _ = rotas_agenda._shorts_do_projeto(self.p, agora)
            self.assertTrue(all(e.get("corrigivel") for e in enviados))
            self.assertEqual(enviados[0]["versao_previa"], v.versao_previa(self.p))
            self.assertEqual((enviados[0]["descricao"], enviados[0]["tags"]), ("Teste", []))
            self.p.salvar("cancelamento.json", {"pedido_em": "x"})
            enviados, _ = rotas_agenda._shorts_do_projeto(self.p, agora)
            self.assertFalse(any(e.get("corrigivel") for e in enviados))


if __name__ == "__main__":
    unittest.main()
