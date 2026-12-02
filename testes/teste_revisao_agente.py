#!/usr/bin/env python3
"""Testes offline do agente de revisão (painel/rotas_revisao.py).

Uso:  python testes/teste_revisao_agente.py
Não toca em dados/, canais/ nem projetos/: usa estados falsos e pastas temporárias, sem IA e sem internet.
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("ESTEIRA_SEM_VENV", "1")
_TMP = tempfile.TemporaryDirectory(prefix="revisao_agente_teste_")
os.environ["PLATAFORMA_DADOS"] = str(Path(_TMP.name) / "dados")  # antes de importar painel.*

from fastapi import HTTPException  # noqa: E402

from esteira import orquestrador  # noqa: E402
from painel import rotas_revisao as rr  # noqa: E402


class ProjetoFalso:
    """Guarda os arquivos do projeto em memória (mesma interface usada pela rota)."""

    def __init__(self, estado: str = "pendente_revisao"):
        self.id = "canal_teste/2026-11-28_cortes"
        self.estado = estado
        self.arquivos: dict = {}
        self.eventos: list[str] = []

    def ler(self, relativo, padrao=None):
        return self.arquivos.get(relativo, padrao)

    def salvar(self, relativo, dados):
        self.arquivos[relativo] = dados

    def evento(self, mensagem):
        self.eventos.append(mensagem)

    def tem_envios_youtube(self):
        return False


def _canal_falso():
    pasta = Path(tempfile.mkdtemp(prefix="canal_", dir=_TMP.name))
    return SimpleNamespace(pasta=pasta, id="canal_teste")


class Interpretacao(unittest.TestCase):
    def test_comandos_diretos_viram_acoes(self):
        mensagem = ("short 2 titulo: Novo título\n"
                    "short 3 gancho: NÃO ACREDITO\n"
                    "short 1 tempo inicio +2 fim -1.5\n"
                    "short 4 tags: cortes, live\n"
                    "qualquer coisa")
        acoes, ignoradas = rr.interpretar_comandos(mensagem)
        self.assertEqual(acoes, [
            {"tipo": "texto", "indice": 2, "campo": "titulo", "valor": "Novo título"},
            {"tipo": "gancho", "indice": 3, "valor": "NÃO ACREDITO"},
            {"tipo": "tempo", "indice": 1, "inicio": 2.0, "fim": -1.5},
            {"tipo": "texto", "indice": 4, "campo": "tags", "valor": "cortes, live"},
        ])
        self.assertEqual(ignoradas, ["qualquer coisa"])

    def test_descricao_sem_acento_tambem_vale(self):
        acoes, _ = rr.interpretar_comandos("short 1 descricao: Texto curto")
        self.assertEqual(acoes[0]["campo"], "descricao")


class Validacao(unittest.TestCase):
    def test_recusa_o_que_nao_pode_passar(self):
        acoes = [
            {"tipo": "texto", "indice": 9, "campo": "titulo", "valor": "x"},            # Short inexistente
            {"tipo": "gancho", "indice": 1, "valor": "x" * (rr.GANCHO_MAX + 1)},          # gancho longo
            {"tipo": "tempo", "indice": 1, "inicio": float("nan"), "fim": 0},            # NaN não é número
            {"tipo": "tempo", "indice": 1, "inicio": 20, "fim": 0},                       # acima de ±15 s
            {"tipo": "apagar", "indice": 1},                                              # ação desconhecida
            {"tipo": "texto", "indice": 1, "campo": "publicar", "valor": "sim"},          # campo que não existe
            {"tipo": "texto", "indice": 1, "campo": "titulo", "valor": ""},               # valor vazio
        ]
        validas, recusadas = rr._validar(acoes, {1, 2})
        self.assertEqual(validas, [])
        self.assertEqual(len(recusadas), len(acoes), recusadas)

    def test_aceita_tags_como_lista_e_limita_tamanho(self):
        validas, recusadas = rr._validar(
            [{"tipo": "texto", "indice": 2, "campo": "tags", "valor": " Cortes, LIVE ,, "},
             {"tipo": "tempo", "indice": 2, "inicio": 1, "fim": -1}], {1, 2})
        self.assertEqual(recusadas, [])
        self.assertEqual(validas[0]["valor"], ["cortes", "live"])
        self.assertEqual(validas[1]["inicio"], 1.0)

    def test_nao_aceita_acoes_que_nao_sao_lista(self):
        validas, recusadas = rr._validar({"tipo": "texto"}, {1})
        self.assertEqual((validas, len(recusadas)), ([], 1))


class Mensagens(unittest.TestCase):
    def setUp(self):
        self.p = ProjetoFalso()
        self.canal = _canal_falso()
        self.srv = SimpleNamespace(_projeto=lambda c, p: self.p, _canal_cortes=lambda c: self.canal,
                                   _refazer_short=mock.Mock(return_value={"ok": True, "envio": "render-1"}))
        self.patches = [
            mock.patch.object(rr, "_srv", return_value=self.srv),
            mock.patch.object(rr, "_contexto", return_value=(self.p, [
                {"indice": 1, "gancho": "ola", "titulo": "Antigo", "descricao": "", "tags": [], "duracao_s": 30, "fala": "x"},
                {"indice": 2, "gancho": "oi", "titulo": "Outro", "descricao": "", "tags": [], "duracao_s": 40, "fala": "y"}])),
            mock.patch.object(rr, "versao_previa", return_value="v1"),
            mock.patch.object(rr.copiloto, "_cliente_do_usuario", return_value=None),  # sem IA conectada
            mock.patch.object(rr.sessao, "usuario_atual", return_value={"id": 1, "papel": "admin"}),
            mock.patch.object(rr.sessao, "registrar_tentativa", return_value=None),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_sem_ia_o_agente_propoe_mas_nao_aplica(self):
        with mock.patch.object(orquestrador, "salvar_edicoes") as salvar:
            r = rr.enviar_mensagem("canal_teste", "pasta", {"mensagem": "short 2 titulo: Novo título"})
            salvar.assert_not_called()
        agente = [m for m in r["mensagens"] if m["papel"] == "agente"][-1]
        self.assertEqual([a["estado"] for a in agente["acoes"]], ["pendente"])
        self.assertEqual(agente["versao_previa"], "v1")
        self.assertFalse(agente["ia"])
        self.assertNotIn("metadados.json", self.p.arquivos)  # nada do projeto foi tocado

    def test_aplicar_grava_textos_so_depois_do_clique(self):
        r = rr.enviar_mensagem("canal_teste", "pasta", {"mensagem": "short 2 titulo: Novo título"})
        mid = [m for m in r["mensagens"] if m["papel"] == "agente"][-1]["id"]
        srv = SimpleNamespace(_projeto=lambda c, p: self.p, _canal_cortes=lambda c: self.canal,
                              _refazer_short=mock.Mock(side_effect=AssertionError("texto não refaz o vídeo")))
        with mock.patch.object(rr, "_srv", return_value=srv), mock.patch.object(rr, "_ocupado", return_value=False), \
                mock.patch.object(rr, "tem_publicacao_ativa", return_value=False), \
                mock.patch.object(orquestrador, "salvar_edicoes") as salvar:
            r2 = rr.aplicar_alteracoes("canal_teste", "pasta", mid)
        salvar.assert_called_once_with(self.p, {"shorts": [{"indice": 2, "titulo": "Novo título"}]})
        agente = [m for m in r2["mensagens"] if m["papel"] == "agente"][-1]
        self.assertEqual(agente["acoes"][0]["estado"], "aplicada")
        self.assertEqual(r2["mensagens"][-1]["papel"], "sistema")
        self.assertTrue(self.p.eventos)

    def test_refazer_recusa_se_a_previa_mudou(self):
        r = rr.enviar_mensagem("canal_teste", "pasta", {"mensagem": "short 1 gancho: NÃO ACREDITO"})
        mid = [m for m in r["mensagens"] if m["papel"] == "agente"][-1]["id"]
        srv = SimpleNamespace(_projeto=lambda c, p: self.p, _canal_cortes=lambda c: self.canal,
                              _refazer_short=mock.Mock())
        with mock.patch.object(rr, "_srv", return_value=srv), mock.patch.object(rr, "_ocupado", return_value=False), \
                mock.patch.object(rr, "tem_publicacao_ativa", return_value=False), \
                mock.patch.object(rr, "versao_previa", return_value="v2"):  # mudou depois da proposta
            with self.assertRaises(HTTPException) as ctx:
                rr.aplicar_alteracoes("canal_teste", "pasta", mid)
        self.assertEqual(ctx.exception.status_code, 409)
        srv._refazer_short.assert_not_called()

    def test_projeto_com_envio_ativo_nao_aceita_aplicacao(self):
        r = rr.enviar_mensagem("canal_teste", "pasta", {"mensagem": "short 1 titulo: Outro"})
        mid = [m for m in r["mensagens"] if m["papel"] == "agente"][-1]["id"]
        srv = SimpleNamespace(_projeto=lambda c, p: self.p, _canal_cortes=lambda c: self.canal)
        with mock.patch.object(rr, "_srv", return_value=srv), mock.patch.object(rr, "_ocupado", return_value=False), \
                mock.patch.object(rr, "tem_publicacao_ativa", return_value=True), \
                mock.patch.object(orquestrador, "salvar_edicoes") as salvar:
            with self.assertRaises(HTTPException) as ctx:
                rr.aplicar_alteracoes("canal_teste", "pasta", mid)
        self.assertEqual(ctx.exception.status_code, 409)
        salvar.assert_not_called()

    def test_descartar_marca_como_descartada(self):
        r = rr.enviar_mensagem("canal_teste", "pasta", {"mensagem": "short 1 titulo: Outro"})
        mid = [m for m in r["mensagens"] if m["papel"] == "agente"][-1]["id"]
        srv = SimpleNamespace(_projeto=lambda c, p: self.p)
        with mock.patch.object(rr, "_srv", return_value=srv):
            r2 = rr.descartar_alteracoes("canal_teste", "pasta", mid)
        agente = [m for m in r2["mensagens"] if m["papel"] == "agente"][-1]
        self.assertEqual([a["estado"] for a in agente["acoes"]], ["descartada"])

    def test_mensagem_vazia_e_recusada(self):
        with self.assertRaises(HTTPException) as ctx:
            rr.enviar_mensagem("canal_teste", "pasta", {"mensagem": "   "})
        self.assertEqual(ctx.exception.status_code, 400)

    def test_mensagem_preserva_comandos_em_linhas_separadas(self):
        r = rr.enviar_mensagem("canal_teste", "pasta", {
            "mensagem": "short 1 titulo: Primeiro\nshort 2 titulo: Segundo"})
        agente = r["mensagens"][-1]
        self.assertEqual([(a["indice"], a["valor"]) for a in agente["acoes"]],
                         [(1, "Primeiro"), (2, "Segundo")])

    def test_gancho_e_tempo_do_mesmo_short_iniciam_uma_reedicao(self):
        r = rr.enviar_mensagem("canal_teste", "pasta", {
            "mensagem": "short 1 gancho: NOVO GANCHO; short 1 tempo inicio +2 fim -1"})
        with mock.patch.object(rr, "_ocupado", return_value=False), \
                mock.patch.object(rr, "tem_publicacao_ativa", return_value=False):
            resultado = rr.aplicar_alteracoes("canal_teste", "pasta", r["mensagens"][-1]["id"])
        self.srv._refazer_short.assert_called_once_with(self.p, "canal_teste", 1,
            {"gancho": "NOVO GANCHO", "ajuste_inicio": 2.0, "ajuste_fim": -1.0})
        self.assertEqual([a["estado"] for a in resultado["mensagens"][-2]["acoes"]], ["aplicada", "aplicada"])

    def test_reeditar_varios_shorts_recusa_sem_aplicar_textos_ou_perder_acoes(self):
        r = rr.enviar_mensagem("canal_teste", "pasta", {"mensagem":
            "short 1 titulo: Novo; short 1 gancho: UM; short 2 gancho: DOIS"})
        mid = r["mensagens"][-1]["id"]
        with mock.patch.object(rr, "_ocupado", return_value=False), \
                mock.patch.object(rr, "tem_publicacao_ativa", return_value=False), \
                mock.patch.object(orquestrador, "salvar_edicoes") as salvar:
            with self.assertRaises(HTTPException) as ctx:
                rr.aplicar_alteracoes("canal_teste", "pasta", mid)
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertIn("um Short", ctx.exception.detail["mensagem"])
        salvar.assert_not_called()
        self.srv._refazer_short.assert_not_called()
        self.assertEqual([a["estado"] for a in rr._conversa(self.p)[-1]["acoes"]], ["pendente"] * 3)

    def test_texto_recusa_proposta_de_versao_anterior(self):
        r = rr.enviar_mensagem("canal_teste", "pasta", {"mensagem": "short 1 titulo: Novo"})
        with mock.patch.object(rr, "_ocupado", return_value=False), \
                mock.patch.object(rr, "tem_publicacao_ativa", return_value=False), \
                mock.patch.object(rr, "versao_previa", return_value="v2"), \
                mock.patch.object(orquestrador, "salvar_edicoes") as salvar:
            with self.assertRaises(HTTPException) as ctx:
                rr.aplicar_alteracoes("canal_teste", "pasta", r["mensagens"][-1]["id"])
        self.assertEqual(ctx.exception.status_code, 409)
        salvar.assert_not_called()

    def test_proposta_guarda_versao_do_contexto_antes_da_ia(self):
        versao = ["v1"]

        def responder(*args, **kwargs):
            versao[0] = "v2"  # outra aba editou o projeto enquanto a IA respondia
            return {"resposta": "Proponho outro título", "acoes": [
                {"tipo": "texto", "indice": 1, "campo": "titulo", "valor": "Novo"}]}

        cliente = SimpleNamespace(gerar_json=responder)
        with mock.patch.object(rr, "versao_previa", side_effect=lambda p: versao[0]), \
                mock.patch.object(rr.copiloto, "_cliente_do_usuario", return_value=cliente):
            r = rr.enviar_mensagem("canal_teste", "pasta", {"mensagem": "Melhore o título"})
        self.assertEqual(r["mensagens"][-1]["versao_previa"], "v1")

    def test_analise_de_contexto_antigo_volta_desatualizada(self):
        versao = ["v1"]

        def responder(*args, **kwargs):
            versao[0] = "v2"
            return {"shorts": [{"indice": 1, "nivel": "ok", "problemas": []}]}

        cliente = SimpleNamespace(gerar_json=responder)
        with mock.patch.object(rr, "versao_previa", side_effect=lambda p: versao[0]), \
                mock.patch.object(rr, "_montar_revisao", return_value={"versao_previa": "v1"}), \
                mock.patch.object(rr.copiloto, "_cliente_do_usuario", return_value=cliente):
            r = rr.revisar_automaticamente("canal_teste", "pasta")
            guardada = rr.ver_analise("canal_teste", "pasta")
        self.assertEqual(r["versao_previa"], "v1")
        self.assertTrue(r["desatualizada"])
        self.assertEqual(guardada["versao_previa"], "v1")
        self.assertTrue(guardada["desatualizada"])


class Descricao(unittest.TestCase):
    def test_descricao_das_acoes_deixa_claro_o_que_acontece(self):
        self.assertIn("renderizado de novo", rr.descrever({"tipo": "gancho", "indice": 1, "valor": "x"}))
        self.assertIn("título do Short 2", rr.descrever({"tipo": "texto", "indice": 2, "campo": "titulo", "valor": "t"}))
        self.assertIn("+2 s", rr.descrever({"tipo": "tempo", "indice": 1, "inicio": 2, "fim": -1}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
