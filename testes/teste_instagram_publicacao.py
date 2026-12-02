"""Fila do Instagram inteiramente local, com Meta e credenciais sintéticas."""
import copy
import datetime as dt
import sys
from pathlib import Path
from unittest.mock import patch
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao, HistoricoFalso
from esteira import orquestrador, versoes_publicacao as versoes
from esteira.trava_publicacao import ErroPublicacao


class MetaFalsa:
    def __init__(self):
        self.criados = []
        self.envios = []
        self.publicacoes = []
        self.estado = "FINISHED"
        self.perder_resposta = False

    def criar_container(self, perfil_id, legenda):
        ident = str(900 + len(self.criados))
        self.criados.append((ident, perfil_id, legenda))
        return {"id": ident, "uri": f"https://rupload.facebook.com/ig-api-upload/v27.0/{ident}"}

    def enviar_arquivo(self, container_id, uri, arquivo):
        self.envios.append((container_id, Path(arquivo).read_bytes()))

    def status_container(self, container_id):
        return {"status_code": "PUBLISHED" if container_id in self.publicacoes else self.estado}

    def publicar_container(self, perfil_id, container_id):
        self.publicacoes.append(container_id)
        if self.perder_resposta:
            raise TimeoutError("resposta perdida")
        return {"id": "700" + container_id}

    def midia(self, media_id):
        return {"id": media_id, "permalink": f"https://www.instagram.com/reel/{media_id}/"}

    def limite(self, perfil_id):
        return {"quota_usage": 1, "quota_total": 100}


class InstagramPublicacao(AmbientePublicacao):
    def setUp(self):
        super().setUp()
        from esteira import instagram_publicacao as ig, instagram_conexao as conexao
        self.ig = ig
        self.canal.cfg["instagram"] = {"horarios": ["20:00"], "dias": ["seg", "ter", "qua", "qui", "sex", "sab", "dom"],
                                        "fuso": "America/Sao_Paulo"}
        self.perfil = {"id": "123", "username": "cortes_teste", "nome": "Cortes de teste"}
        self.meta = MetaFalsa()
        self.agora = dt.datetime(2030, 1, 1, 18, 0, tzinfo=dt.timezone.utc)
        for obj, chave, valor in (
            (conexao, "perfil_conectado", lambda c: copy.deepcopy(self.perfil)),
            (conexao, "credenciais", lambda c: {"access_token": "token-falso", "app_id": "10", "app_secret": "segredo-falso",
                                               "perfil": copy.deepcopy(self.perfil), "expires_at": 9999999999}),
            (ig, "_cliente", lambda c: self.meta),
        ):
            p = patch.object(obj, chave, valor)
            p.start()
            self.addCleanup(p.stop)

    def preparar(self, nome="live", destinos=None):
        p = self.projeto(nome=nome)
        meta = p.ler("metadados.json")
        meta["shorts"][0].update(destinos=destinos or ["instagram"], instagram_legenda="Olha esse momento!\n\nLive de Teste")
        p.salvar("metadados.json", meta)
        p.atualizar_status(live={"id": nome, "url": f"https://twitch.tv/videos/{nome}"})
        versoes.sincronizar(p, self.canal, aprovar=True)
        return p

    def test_destino_legado_continua_youtube_e_hash_nao_muda(self):
        from esteira.destinos_publicacao import destinos
        p = self.projeto()
        antes = versoes.descrever(p, self.canal)
        meta = p.ler("metadados.json")
        self.assertEqual(destinos(meta["shorts"][0]), ["youtube"])
        meta["shorts"][0]["destinos"] = ["youtube"]
        p.salvar("metadados.json", meta)
        self.assertEqual(antes, versoes.descrever(p, self.canal))

    def test_agendar_nao_faz_upload_e_reserva_horario(self):
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        fila = p.ler("instagram_fila.json")
        self.assertEqual(fila[0]["estado"], "agendado")
        self.assertEqual(fila[0]["publicar_em"], "2030-01-01T23:00:00+00:00")
        self.assertEqual(fila[0]["perfil_id"], "123")
        self.assertEqual(self.meta.criados, [])
        outro = self.preparar("outra")
        self.ig.agendar(outro, self.canal, agora=self.agora)
        self.assertEqual(outro.ler("instagram_fila.json")[0]["publicar_em"], "2030-01-02T23:00:00+00:00")

    def test_publicar_agora_antecipa_so_o_reel_escolhido_sem_duplicar(self):
        p = self.preparar()
        outro = self.preparar("outra")
        self.ig.agendar(p, self.canal, agora=self.agora)
        self.ig.agendar(outro, self.canal, agora=self.agora)
        antes = outro.ler("instagram_fila.json")
        resposta = self.ig.publicar_agora(p, self.canal, 1, agora=self.agora)
        self.assertEqual(resposta["estado"], "publicado")
        self.assertEqual(p.ler("instagram_fila.json")[0]["publicar_em"], self.agora.isoformat())
        self.assertEqual(outro.ler("instagram_fila.json"), antes)
        self.ig.publicar_agora(p, self.canal, 1, agora=self.agora)
        self.assertEqual(len(self.meta.publicacoes), 1)
        self.assertEqual(len(self.meta.envios), 1)

    def test_publicar_agora_processamento_pendente_usa_mesmo_container(self):
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        self.meta.estado = "IN_PROGRESS"
        self.assertEqual(self.ig.publicar_agora(p, self.canal, 1, agora=self.agora)["estado"], "processando")
        self.meta.estado = "FINISHED"
        self.ig.executar_fila(self.canal, agora=self.agora + dt.timedelta(minutes=1))
        self.assertEqual(p.ler("instagram_fila.json")[0]["estado"], "publicado")
        self.assertEqual(len(self.meta.criados), 1)
        self.assertEqual(len(self.meta.envios), 1)

    def test_publicar_agora_recusa_cancelado_bloqueado_ou_incerto(self):
        for estado in ("cancelado", "bloqueado", "incerto", "publicando", "erro"):
            p = self.preparar(estado)
            self.ig.agendar(p, self.canal, agora=self.agora)
            fila = p.ler("instagram_fila.json")
            fila[0]["estado"] = estado
            p.salvar("instagram_fila.json", fila)
            with self.assertRaises(ErroPublicacao):
                self.ig.publicar_agora(p, self.canal, 1, agora=self.agora)
        self.assertEqual(self.meta.publicacoes, [])

    def test_publicar_agora_valida_aprovacao_antes_de_adiantar(self):
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        antes = p.ler("instagram_fila.json")
        p.definir_estado("pendente_revisao")
        with self.assertRaises(ErroPublicacao):
            self.ig.publicar_agora(p, self.canal, 1, agora=self.agora)
        self.assertEqual(p.ler("instagram_fila.json"), antes)
        self.assertEqual(self.meta.publicacoes, [])

    def test_sem_aprovacao_ou_texto_alterado_nao_agenda(self):
        for indice, mudar in enumerate((lambda p: p.definir_estado("pendente_revisao"),
                      lambda p: p.salvar("metadados.json", {"shorts": [{"indice": 1, "selecionado": True,
                         "destinos": ["instagram"], "titulo": "mudou", "instagram_legenda": "diferente"}]}))):
            p = self.preparar(f"live-{indice}")
            mudar(p)
            with self.assertRaises(ErroPublicacao):
                self.ig.agendar(p, self.canal, agora=self.agora)
            self.assertFalse(p.ler("instagram_fila.json", []))

    def test_mudar_perfil_invalida_versao_aprovada(self):
        p = self.preparar()
        self.perfil["id"] = "456"
        with self.assertRaises(ErroPublicacao):
            self.ig.agendar(p, self.canal, agora=self.agora)

    def test_publica_uma_vez_e_guarda_link(self):
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        quando = self.agora.replace(hour=23)
        self.ig.executar_fila(self.canal, agora=quando)
        self.ig.executar_fila(self.canal, agora=quando)
        item = p.ler("instagram_fila.json")[0]
        self.assertEqual(item["estado"], "publicado")
        self.assertEqual(item["media_id"], "700900")
        self.assertEqual(item["url"], "https://www.instagram.com/reel/700900/")
        self.assertEqual(len(self.meta.publicacoes), 1)

    def test_resposta_perdida_nao_repete_publicacao(self):
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        self.meta.perder_resposta = True
        quando = self.agora.replace(hour=23)
        self.ig.executar_fila(self.canal, agora=quando)
        self.ig.executar_fila(self.canal, agora=quando + dt.timedelta(minutes=1))
        item = p.ler("instagram_fila.json")[0]
        self.assertIn(item["estado"], ("publicado", "publicado_sem_link", "incerto"))
        self.assertEqual(self.meta.publicacoes, ["900"])
        self.assertEqual(len(self.meta.criados), 1)

    def test_processamento_pendente_retoma_container_sem_novo_upload(self):
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        self.meta.estado = "IN_PROGRESS"
        quando = self.agora.replace(hour=23)
        self.ig.executar_fila(self.canal, agora=quando)
        self.assertEqual(p.ler("instagram_fila.json")[0]["estado"], "processando")
        self.meta.estado = "FINISHED"
        self.ig.executar_fila(self.canal, agora=quando + dt.timedelta(minutes=1))
        self.assertEqual(p.ler("instagram_fila.json")[0]["estado"], "publicado")
        self.assertEqual(len(self.meta.envios), 1)

    def test_cancelar_antes_envio_nao_publica(self):
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        self.ig.cancelar(p, self.canal, 1)
        self.ig.executar_fila(self.canal, agora=self.agora.replace(hour=23))
        self.assertEqual(p.ler("instagram_fila.json")[0]["estado"], "cancelado")
        self.assertEqual(self.meta.publicacoes, [])

    def test_fila_modificada_apos_aprovar_nao_publica(self):
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        meta = p.ler("metadados.json")
        meta["shorts"][0]["instagram_legenda"] = "Texto trocado"
        p.salvar("metadados.json", meta)
        self.ig.executar_fila(self.canal, agora=self.agora.replace(hour=23))
        self.assertEqual(self.meta.publicacoes, [])
        self.assertEqual(p.ler("instagram_fila.json")[0]["estado"], "bloqueado")

    def test_nao_repete_mesmo_trecho_em_outro_lote(self):
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        outro = self.preparar("rodada2")
        outro.atualizar_status(live=p.status["live"])
        with self.assertRaisesRegex(ErroPublicacao, "repete|trecho|duplicad"):
            self.ig.agendar(outro, self.canal, agora=self.agora)

    def test_apos_pc_desligado_reagenda_sem_publicar_tudo(self):
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        self.ig.executar_fila(self.canal, agora=self.agora + dt.timedelta(days=3))
        item = p.ler("instagram_fila.json")[0]
        self.assertEqual(item["estado"], "agendado")
        self.assertGreater(dt.datetime.fromisoformat(item["publicar_em"]), self.agora + dt.timedelta(days=3))
        self.assertEqual(self.meta.publicacoes, [])

    def test_legenda_longa_e_destino_invalido_sao_recusados(self):
        from esteira.destinos_publicacao import destinos
        with self.assertRaises((ValueError, ErroPublicacao)):
            destinos({"destinos": ["rede-inexistente"]})
        with self.assertRaises(ErroPublicacao):
            self.ig.legenda({"instagram_legenda": "x" * 2201}, self.canal)

    def test_destino_so_instagram_nao_chama_youtube(self):
        from esteira.modulos import m6_publicacao as m6
        p = self.preparar()
        with patch.object(m6, "servico", side_effect=AssertionError("não deve consultar YouTube")):
            m6.publicar(p, self.canal)
        self.assertEqual(p.estado, "agendado")
        self.assertEqual(len(p.ler("instagram_fila.json")), 1)

    def test_cancelamento_geral_tambem_cancela_fila_instagram(self):
        from esteira.modulos import m6_publicacao as m6
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        m6.cancelar_agendamento(p, self.canal)
        self.assertEqual(p.ler("instagram_fila.json")[0]["estado"], "cancelado")
        self.assertEqual(p.estado, "pendente_revisao")

    def test_fila_corrompida_nao_permite_duplicar_publicacao(self):
        p = self.preparar()
        p.p("instagram_fila.json").write_text("{incompleto", encoding="utf-8")
        with self.assertRaises(ErroPublicacao):
            self.ig.agendar(p, self.canal, agora=self.agora)
        self.assertEqual(self.meta.publicacoes, [])

    def test_falha_na_conexao_preserva_estado_incerto_e_impede_cancelar(self):
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        fila = p.ler("instagram_fila.json")
        fila[0].update(estado="publicando", container_id="900")
        p.salvar("instagram_fila.json", fila)
        with patch.object(self.ig, "_cliente", side_effect=ErroPublicacao("Reconecte")):
            self.ig.executar_fila(self.canal, agora=self.agora.replace(hour=23))
        self.assertEqual(p.ler("instagram_fila.json")[0]["estado"], "incerto")
        with self.assertRaises(ErroPublicacao):
            self.ig.cancelar(p, self.canal, 1)

    def test_previa_muda_quando_perfil_instagram_muda_em_outra_janela(self):
        p = self.preparar()
        with patch.object(orquestrador.Canal, "carregar", return_value=self.canal):
            antes = versoes.versao_previa(p)
            self.perfil["id"] = "456"
            self.assertNotEqual(antes, versoes.versao_previa(p))

    def test_credito_da_fonte_sempre_entra_na_legenda_final(self):
        p = self.preparar()
        p.atualizar_status(fonte={"tipo": "autorizado", "nome": "Criador teste", "url": "https://twitch.tv/criador", "plataforma": "twitch"})
        short = p.ler("metadados.json")["shorts"][0]
        short["instagram_legenda"] = "Minha legenda curta"
        texto = self.ig.legenda(short, self.canal, projeto=p)
        self.assertIn("Live de Criador teste", texto)
        self.assertIn("twitch.tv/criador", texto)

    def test_upload_interrompido_retoma_mesmo_container(self):
        from esteira.modulos.instagram_api import ErroInstagram
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        with patch.object(self.meta, "enviar_arquivo", side_effect=ErroInstagram("rede", recuperavel=True)):
            self.ig.executar_fila(self.canal, agora=self.agora.replace(hour=23))
        self.assertEqual(p.ler("instagram_fila.json")[0]["estado"], "enviando")
        self.ig.executar_fila(self.canal, agora=self.agora.replace(hour=23, minute=1))
        self.assertEqual(p.ler("instagram_fila.json")[0]["estado"], "publicado")
        self.assertEqual(len(self.meta.criados), 1)

    def test_tempo_real_da_live_considera_trecho_baixado_e_resultado_da_edicao(self):
        p = self.preparar()
        meta = p.ler("metadados.json")
        meta["shorts"][0].pop("fim")
        p.salvar("metadados.json", meta)
        p.salvar("shorts/shorts.json", [{"indice": 1, "inicio": 100, "duracao": 25}])
        p.atualizar_status(arquivo_inicio=1800)
        versoes.sincronizar(p, self.canal, aprovar=True)
        self.ig.agendar(p, self.canal, agora=self.agora)
        item = p.ler("instagram_fila.json")[0]
        self.assertEqual((item["inicio"], item["fim"]), (1900, 1925))

    def test_reedicao_conserva_destinos_e_legenda_instagram(self):
        from esteira.cortes.orquestrador import _meta_short
        velho = {"destinos": ["instagram"], "instagram_legenda": "Texto aprovado pelo autor"}
        novo = _meta_short({"indice": 1, "inicio": 10, "titulo": "Título novo"}, velho, "", {}, self.canal, {})
        self.assertEqual(novo.get("destinos"), ["instagram"])
        self.assertEqual(novo.get("instagram_legenda"), "Texto aprovado pelo autor")

    def test_cancelamento_instagram_incerto_nao_impede_tornar_youtube_privado(self):
        from esteira.modulos import m6_publicacao as m6
        p = self.preparar(destinos=["youtube", "instagram"])
        self.ig.agendar(p, self.canal, agora=self.agora)
        fila = p.ler("instagram_fila.json")
        fila[0].update(estado="incerto", container_id="900")
        p.salvar("instagram_fila.json", fila)
        p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "yt-conhecido", "versao": fila[0]["versao"]}]})
        with self.assertRaises(ErroPublicacao):
            m6.cancelar_agendamento(p, self.canal)
        self.assertTrue(any(a["id"] == "yt-conhecido" and a["status"]["privacyStatus"] == "private"
                            for a in self.youtube.alteracoes))
        self.assertEqual(p.ler("instagram_fila.json")[0]["estado"], "incerto")
        self.assertTrue(p.ler("cancelamento.json"))

    def test_retomar_bloqueado_revalida_aprovacao_e_nao_muda_a_conta(self):
        p = self.preparar()
        self.ig.agendar(p, self.canal, agora=self.agora)
        fila = p.ler("instagram_fila.json")
        fila[0].update(estado="bloqueado", erro="Reconecte")
        p.salvar("instagram_fila.json", fila)
        self.ig.retomar(p, self.canal, 1, agora=self.agora)
        self.assertEqual(p.ler("instagram_fila.json")[0]["estado"], "agendado")
        fila[0]["estado"] = "bloqueado"
        p.salvar("instagram_fila.json", fila)
        self.perfil["id"] = "456"
        with self.assertRaises(ErroPublicacao):
            self.ig.retomar(p, self.canal, 1, agora=self.agora)

    def test_adiar_por_quota_nao_ocupa_horario_de_outro_reel(self):
        p = self.preparar()
        outro = self.preparar("outra-live")
        self.ig.agendar(p, self.canal, agora=self.agora)
        self.ig.agendar(outro, self.canal, agora=self.agora)
        with patch.object(self.meta, "limite", return_value={"quota_usage": 100, "quota_total": 100}):
            self.ig.executar_fila(self.canal, agora=self.agora.replace(hour=23))
        self.assertEqual(p.ler("instagram_fila.json")[0]["publicar_em"], "2030-01-03T23:00:00+00:00")
        self.assertEqual(outro.ler("instagram_fila.json")[0]["publicar_em"], "2030-01-02T23:00:00+00:00")

    def test_previa_muda_quando_padroes_da_legenda_final_mudam(self):
        p = self.preparar()
        with patch.object(orquestrador.Canal, "carregar", return_value=self.canal):
            antes = versoes.versao_previa(p)
            self.canal.cfg.setdefault("cortes", {})["hashtags_fixas"] = ["novahashtag"]
            self.assertNotEqual(antes, versoes.versao_previa(p))


if __name__ == "__main__":
    unittest.main(verbosity=2)
