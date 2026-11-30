"""Regressões offline de autorização de fontes e sinais da janela de análise."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from esteira.cortes import analise, fontes


class FontesIdentidade(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="fontes_identidade_")
        self.addCleanup(self.tmp.cleanup)
        self.canal = SimpleNamespace(pasta=Path(self.tmp.name))

    def cadastrar(self, plataforma="kick", identificador="123", login="criador", nome="Mesmo Nome"):
        host = {"kick": "kick.com", "twitch": "twitch.tv", "youtube": "youtube.com"}[plataforma]
        caminho = f"channel/{identificador}" if plataforma == "youtube" else login
        url = f"https://{host}/{caminho}"
        info = {"channel_id": identificador, "uploader_id": login, "channel": nome,
                "uploader": nome, "channel_url": url, "webpage_url": url}
        return fontes.adicionar(self.canal, url, "autorizado", autorizacao="Autorização de teste", info=info)

    def test_nome_igual_nao_autoriza_outro_id(self):
        self.cadastrar()
        outro = {"channel_id": "999", "uploader_id": "outro", "channel": "Mesmo Nome",
                 "uploader": "Mesmo Nome", "webpage_url": "https://kick.com/outro/videos/abc"}
        self.assertIsNone(fontes.localizar(self.canal, outro))

    def test_id_igual_em_outra_plataforma_nao_autoriza(self):
        self.cadastrar()
        self.assertIsNone(fontes.localizar(self.canal, {
            "channel_id": "123", "channel": "Mesmo Nome", "webpage_url": "https://twitch.tv/videos/1"}))

    def test_cadastro_preserva_fontes_homonimas_e_plataformas_distintas(self):
        self.cadastrar()
        self.cadastrar(identificador="456", login="outro")
        self.cadastrar(plataforma="twitch", identificador="123", login="terceiro")
        self.assertEqual(len(fontes.carregar(self.canal)), 3)

    def test_id_forte_autoriza_apos_mudanca_de_nome_e_login(self):
        self.cadastrar()
        atual = {"channel_id": "123", "uploader_id": "novo_login", "channel": "Novo nome",
                 "webpage_url": "https://kick.com/novo_login/videos/abc"}
        self.assertIsNotNone(fontes.localizar(self.canal, atual))

    def test_ids_conflitantes_nao_autorizam_pela_mesma_url(self):
        self.cadastrar()
        self.assertIsNone(fontes.localizar(self.canal, {
            "channel_id": "999", "channel_url": "https://kick.com/criador",
            "webpage_url": "https://kick.com/criador/videos/abc"}))

    def test_legado_aceita_id_forte_sem_usar_nome(self):
        fontes.salvar(self.canal, [fontes.Fonte("Mesmo Nome", "https://kick.com/criador", "kick",
                                              ids=["123", "mesmo nome"])])
        self.assertIsNotNone(fontes.localizar(self.canal, {
            "channel_id": "123", "webpage_url": "https://kick.com/novo/videos/1"}))
        self.assertIsNone(fontes.localizar(self.canal, {
            "uploader_id": "mesmo nome", "webpage_url": "https://kick.com/outro/videos/2"}))

    def test_legado_aceita_url_canonica_da_mesma_plataforma(self):
        fontes.salvar(self.canal, [fontes.Fonte("Nome", "https://www.twitch.tv/criador/", "twitch",
                                              ids=["criador", "nome"])])
        self.assertIsNotNone(fontes.localizar(self.canal, {
            "uploader_id": "criador", "webpage_url": "https://twitch.tv/videos/123"}))
        self.assertIsNone(fontes.localizar(self.canal, {
            "uploader_id": "criador", "webpage_url": "https://kick.com/criador/videos/123"}))

    def test_nome_sem_identidade_nao_cadastra(self):
        with self.assertRaisesRegex(ValueError, "identificar|identidade|identificador"):
            fontes.adicionar(self.canal, "https://kick.com/criador", "proprio", info={"channel": "Criador"})
        self.assertEqual(fontes.carregar(self.canal), [])

    def test_sem_plataforma_nao_autoriza(self):
        self.cadastrar()
        self.assertIsNone(fontes.localizar(self.canal, {"channel_id": "123"}))

    def test_metadados_de_outra_plataforma_nao_cadastram(self):
        with self.assertRaises(ValueError):
            fontes.adicionar(self.canal, "https://kick.com/criador", "proprio", info={
                "channel_id": "123", "channel_url": "https://twitch.tv/criador"})

    def test_id_youtube_diferencia_maiusculas(self):
        self.cadastrar(plataforma="youtube", identificador="UCAbc", login="@nome")
        self.assertIsNone(fontes.localizar(self.canal, {
            "channel_id": "UCabc", "webpage_url": "https://youtube.com/watch?v=abc"}))

    def test_recadastro_do_mesmo_id_atualiza_apenas_a_fonte_correta(self):
        self.cadastrar()
        self.cadastrar(identificador="456", login="outro")
        self.cadastrar(login="novo_login", nome="Novo nome")
        cadastradas = fontes.carregar(self.canal)
        self.assertEqual(len(cadastradas), 2)
        self.assertEqual({f.url for f in cadastradas}, {"https://kick.com/outro", "https://kick.com/novo_login"})

    def test_clip_nao_herda_autorizacao_do_curador(self):
        fontes.salvar(self.canal, [fontes.Fonte("Curador", "https://twitch.tv/curador", "twitch", ids=["curador"])])
        self.assertIsNone(fontes.localizar(self.canal, {
            "channel_id": "123", "uploader_id": "456", "uploader_url": "https://twitch.tv/curador",
            "channel_url": "https://twitch.tv/streamer", "webpage_url": "https://clips.twitch.tv/ClipAbc"}))

    def test_url_do_youtube_identifica_id_legado_sem_channel_id(self):
        fontes.salvar(self.canal, [fontes.Fonte("Canal", "https://youtube.com/@canal", "youtube", ids=["UCAbc"])])
        self.assertIsNotNone(fontes.localizar(self.canal, {
            "channel_url": "https://youtube.com/channel/UCAbc", "webpage_url": "https://youtu.be/abc"}))

    def test_ids_youtube_contraditorios_nao_autorizam_nem_substituem_cadastro(self):
        self.cadastrar(plataforma="youtube", identificador="UCAbc")
        info = {"channel_id": "UCOutro", "channel_url": "https://youtube.com/channel/UCAbc",
                "webpage_url": "https://youtube.com/watch?v=abc"}
        self.assertIsNone(fontes.localizar(self.canal, info))
        with self.assertRaises(ValueError):
            fontes.adicionar(self.canal, "https://youtube.com/channel/UCOutro", "proprio", info=info)
        self.assertEqual(len(fontes.carregar(self.canal)), 1)

    def test_cadastro_legado_com_ids_contraditorios_exige_reconfirmacao(self):
        fontes.salvar(self.canal, [fontes.Fonte(
            "Canal", "https://youtube.com/channel/UCAbc", "youtube",
            ids=["UCOutro"], autorizacao="Declaração antiga preservada")])
        self.assertIsNone(fontes.localizar(self.canal, {
            "channel_id": "UCAbc", "webpage_url": "https://youtube.com/watch?v=abc"}))
        self.assertEqual(fontes.carregar(self.canal)[0].autorizacao, "Declaração antiga preservada")

    def test_fontes_duplicadas_ambiguas_nao_escolhem_primeira_autorizacao(self):
        fontes.salvar(self.canal, [
            fontes.Fonte("Próprio", "https://kick.com/antigo", "kick", tipo="proprio", ids=["123"]),
            fontes.Fonte("Terceiro", "https://kick.com/novo", "kick", ids=["123"]),
        ])
        self.assertIsNone(fontes.localizar(self.canal, {
            "channel_id": "123", "webpage_url": "https://kick.com/novo/videos/1"}))

    def test_url_legada_com_id_contraditorio_tambem_exige_reconfirmacao(self):
        fontes.salvar(self.canal, [fontes.Fonte("Canal", "https://youtube.com/@canal", "youtube",
                                              ids=["UCUm", "https://youtube.com/channel/UCDois"])])
        self.assertIsNone(fontes.localizar(self.canal, {
            "channel_id": "UCUm", "webpage_url": "https://youtube.com/watch?v=abc"}))


class JanelasHeatmap(unittest.TestCase):
    def test_colecao_invalida_e_valores_fora_do_dominio_sao_ignorados(self):
        for mapa in (7, "erro", {"start_time": 0}, [{"start_time": 1, "end_time": 3, "value": 1e200}],
                     [{"start_time": 1, "end_time": 3, "value": -1}]):
            with self.subTest(mapa=mapa):
                self.assertEqual(analise.montar_sinais(10, [], mapa, []), {"combinado": [0.0] * 10, "disponiveis": []})
    def test_trecho_deslocado_uma_vez_com_intervalos_invalidos(self):
        mapa = [None, {}, {"start_time": "inválido", "end_time": 3604, "value": 1},
                {"start_time": 10, "end_time": 20, "value": 1},
                {"start_time": 3599.5, "end_time": 3602.2, "value": 1}]
        sinais = analise.montar_sinais(10, [], mapa, [], deslocamento=3600)
        self.assertEqual([i for i, valor in enumerate(sinais["combinado"]) if valor > 0], [0, 1, 2])

    def test_duracao_nula_nao_cria_pontuacao(self):
        sinais = analise.montar_sinais(0, [], [{"start_time": -1, "end_time": 2, "value": 1}], [])
        self.assertEqual(sinais, {"combinado": [], "disponiveis": []})

    def test_intervalos_fora_da_janela_nao_pontuam(self):
        for inicio, fim in [(-3600, -3500), (-5, 0), (-0.5, -0.1), (10, 20), (20, 30), (5, 2), (3, 3)]:
            with self.subTest(inicio=inicio, fim=fim):
                sinais = analise.montar_sinais(10, [], [{"start_time": inicio, "end_time": fim, "value": 1}], [])
                self.assertEqual(sinais["combinado"], [0.0] * 10)

    def test_intervalos_parciais_e_fracionarios_so_afetam_segundos_intersectados(self):
        for inicio, fim, positivos in [(-5, 2, [0, 1]), (8, 20, [8, 9]), (1.5, 3.2, [1, 2, 3]), (2, 4, [2, 3])]:
            with self.subTest(inicio=inicio, fim=fim):
                sinais = analise.montar_sinais(10, [], [{"start_time": inicio, "end_time": fim, "value": 1}], [])
                self.assertEqual([i for i, valor in enumerate(sinais["combinado"]) if valor > 0], positivos)

    def test_intervalos_invalidos_sao_ignorados_sem_contaminar_sinais_validos(self):
        valido = {"start_time": 2, "end_time": 4, "value": 1}
        invalidos = [None, {}, {"start_time": "ruim", "end_time": 4, "value": 1},
                     {"start_time": 0, "end_time": None, "value": 1},
                     {"start_time": 0, "end_time": float("inf"), "value": 1},
                     {"start_time": float("nan"), "end_time": 5, "value": 1},
                     {"start_time": 0, "end_time": 5, "value": float("nan")},
                     {"start_time": 0, "end_time": 5, "value": "ruim"}]
        referencia = analise.montar_sinais(10, [], [valido], [])
        self.assertEqual(analise.montar_sinais(10, [], invalidos + [valido], []), referencia)

    def test_heatmap_inteiramente_descartado_nao_reduz_peso_da_energia(self):
        energia = [-40.0] * 5 + [-10.0] * 5
        referencia = analise.montar_sinais(10, [], [], energia)
        self.assertEqual(analise.montar_sinais(10, [], [{"start_time": -5, "end_time": 0, "value": 1}], energia),
                         referencia)


if __name__ == "__main__":
    unittest.main()
