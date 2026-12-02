#!/usr/bin/env python3
"""Conformidade no envio e na revisão: confer?ncia humana e avisos de direitos, música e conteúdo sintético.

Uso:  python testes/teste_conformidade_publicacao.py
Não publica nada, não chama o YouTube e não toca em dados/, canais/ nem projetos/.
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("ESTEIRA_SEM_VENV", "1")
_TMP = tempfile.TemporaryDirectory(prefix="conformidade_teste_")
os.environ["PLATAFORMA_DADOS"] = str(Path(_TMP.name) / "dados")  # antes de importar esteira.* e painel.*

from esteira.modulos import m6_publicacao as m6  # noqa: E402
from painel import rotas_etapas  # noqa: E402

SHORT = {"indice": 1, "video": "corte_1.mp4", "duracao": 30, "gancho": "Gancho curto", "trilha": "synthwave_01.mp3"}
TEXTO = {"titulo": "Título do Short", "descricao": "Descrição curta"}


def _itens(s: dict, **extra) -> list[dict]:
    return rotas_etapas._checar_short(s, TEXTO, "", {"duracao_min": 20}, **extra)["itens"]


class _ProjetoFalso:
    def __init__(self, roteiro: dict | None = None):
        self.dados = {"roteiro.json": roteiro} if roteiro is not None else {}

    def ler(self, nome, padrao=None):
        return self.dados.get(nome, padrao)


class Revisao(unittest.TestCase):
    def test_live_de_terceiro_sem_autorizacao_bloqueia_o_short(self):
        resultado = rotas_etapas._checar_short(SHORT, TEXTO, "Criador X", {"duracao_min": 20}, sem_autorizacao=True)
        self.assertEqual(resultado["nivel"], "erro")
        self.assertTrue(any("sem autorização registrada" in i["texto"] for i in resultado["itens"]))

    def test_live_autorizada_nao_gera_bloqueio(self):
        resultado = rotas_etapas._checar_short(SHORT, TEXTO, "Criador X", {"duracao_min": 20}, sem_autorizacao=False)
        self.assertFalse(any("sem autorização" in i["texto"] for i in resultado["itens"]))

    def test_musica_fora_do_acervo_pede_licenca(self):
        itens = _itens({**SHORT, "trilha": "musica_de_outro.mp3"})
        self.assertTrue(any(i["nivel"] == "aviso" and "fora do acervo original" in i["texto"] for i in itens))

    def test_acervo_original_nao_gera_aviso_de_musica(self):
        itens = _itens(SHORT)
        self.assertFalse(any("acervo" in i["texto"] or "Sem música" in i["texto"] for i in itens))

    def test_sem_musica_avisa_sem_virar_erro(self):
        itens = _itens({**SHORT, "trilha": "nenhuma"})
        self.assertTrue(any(i["texto"] == "Sem música de fundo." and i["nivel"] == "aviso" for i in itens))
        self.assertFalse(any("fora do acervo" in i["texto"] for i in itens))

    def test_conferencia_e_aprovacao_continuam_separadas(self):
        self.assertTrue(callable(rotas_etapas.salvar_revisao_humana))
        self.assertTrue(callable(rotas_etapas.aprovar_revisao))
        self.assertIsNot(rotas_etapas.salvar_revisao_humana, rotas_etapas.aprovar_revisao)


class ConteudoSintetico(unittest.TestCase):
    def test_imagem_realista_de_ia_declara_o_conteudo_sintetico(self):
        projeto = _ProjetoFalso({"blocos": [{"modo_visual": "video_banco"}, {"modo_visual": "imagem_ia"}]})
        self.assertTrue(m6._sintetico(projeto, {"declarar_conteudo_sintetico": True}))

    def test_cartoes_e_videos_reais_nao_declaram(self):
        projeto = _ProjetoFalso({"blocos": [{"modo_visual": "cartao_animado"}, {"modo_visual": "video_banco"}]})
        self.assertFalse(m6._sintetico(projeto, {"declarar_conteudo_sintetico": True}))

    def test_cortes_sem_roteiro_nao_declaram(self):
        self.assertFalse(m6._sintetico(_ProjetoFalso(), {"declarar_conteudo_sintetico": True}))

    def test_configuracao_desligada_vence(self):
        projeto = _ProjetoFalso({"blocos": [{"modo_visual": "imagem_ia"}]})
        self.assertFalse(m6._sintetico(projeto, {"declarar_conteudo_sintetico": False}))

    def test_corpo_so_leva_a_flag_quando_verdadeira(self):
        quando = dt.datetime(2026, 12, 1, 12, 0, tzinfo=dt.timezone.utc)
        sem = m6._corpo("T", "D", [], 24, quando, {"declarar_conteudo_sintetico": False})
        com = m6._corpo("T", "D", [], 24, quando, {"declarar_conteudo_sintetico": True})
        self.assertNotIn("containsSyntheticMedia", sem["status"])
        self.assertTrue(com["status"]["containsSyntheticMedia"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
