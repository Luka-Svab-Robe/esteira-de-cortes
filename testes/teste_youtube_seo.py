#!/usr/bin/env python3
"""Testes offline da otimização para YouTube de um Short (esteira/cortes/youtube_seo.py e youtube-analyst/).

Uso:  python testes/teste_youtube_seo.py
Não chama o Claude Code: o comando `claude` é substituído por uma resposta fixa e as pastas são temporárias.
Não toca em dados/, canais/ nem projetos/.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("ESTEIRA_SEM_VENV", "1")
_TMP = tempfile.TemporaryDirectory(prefix="youtube_seo_teste_")
os.environ["PLATAFORMA_DADOS"] = str(Path(_TMP.name) / "dados")  # antes de importar esteira.*

from esteira.cortes import youtube_seo  # noqa: E402

AGENTE = RAIZ / "youtube-analyst"
SCHEMA = json.loads((AGENTE / "schema_output.json").read_text(encoding="utf-8"))
RESPOSTA = {
    "channel_name": "canal_teste", "format": "short", "content_goal": "alcance",
    "hook_audit": {"score_0_to_10": 7, "diagnosis": "A promessa aparece, mas só depois de uma pausa.",
                   "improved_opening_spoken": "Este vídeo esconde um detalhe que ninguém viu.",
                   "on_screen_text_hook": "ISSO MUDA TUDO", "pacing_and_loop_notes": ["Corte a pausa inicial."]},
    "ab_test_packages": [
        {"variant": "A", "angle": "Curiosidade", "title": "O detalhe escondido no vídeo",
         "thumbnail_concept": "Rosto surpreso ao lado da tela do trailer", "thumbnail_text_max_3_words": "NINGUÉM VIU"},
        {"variant": "B", "angle": "Opinião", "title": "Esse vídeo é mais esperto do que parece",
         "thumbnail_concept": "Close com a tela em pausa", "thumbnail_text_max_3_words": "ISSO É GENIAL"},
        {"variant": "C", "angle": "Revelação", "title": "O que o vídeo entregou sem avisar",
         "thumbnail_concept": "Seta apontando para um canto da cena", "thumbnail_text_max_3_words": "OLHA ISSO"},
    ],
    "seo_metadata": {"description": "Um detalhe que passou batido.", "hashtags": ["#exemplo"],
                     "tags": ["exemplo", "teste"], "pinned_comment": "Você tinha percebido isso?",
                     "related_video_suggestion": "Análise completa do trailer", "chapters": ["0:00 Abertura"]},
    "studio_checklist": ["Vídeo relacionado definido", "Legendas revisadas"],
    "community_posts": [
        {"post_type": "enquete", "goal": "alcance", "copy": "Qual detalhe do trailer mais chamou atenção?",
         "options": ["O cenário", "A trilha"], "visual_suggestion": "Frame do trailer com o detalhe em destaque"},
        {"post_type": "imagem", "goal": "clique", "copy": "Olha o que passou batido no trailer.",
         "options": [], "visual_suggestion": "Comparação de dois frames"},
    ],
    "conformidade": {
        "status": "atencao", "declarar_conteudo_sintetico": False, "conteudo_pago": False,
        "itens": [{"regra": "Música fora do acervo", "nivel": "atencao",
                   "detalhe": "A trilha não é do acervo original.", "acao": "Trocar pela faixa do acervo ou confirmar a licença."}],
    },
}


def _valida(valor, esquema, caminho="$"):
    """Checagem das palavras-chave de schema_output.json: type, enum, required, properties, items, min/maxItems."""
    tipos = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool}
    if "type" in esquema:
        if not isinstance(valor, tipos[esquema["type"]]) or (esquema["type"] in ("integer", "number") and isinstance(valor, bool)):
            return [f"{caminho}: esperado {esquema['type']}"]
    erros = []
    if "enum" in esquema and valor not in esquema["enum"]:
        erros.append(f"{caminho}: valor fora do enum")
    if isinstance(valor, dict):
        erros += [f"{caminho}: falta {c}" for c in esquema.get("required", []) if c not in valor]
        for chave, sub in esquema.get("properties", {}).items():
            if chave in valor:
                erros += _valida(valor[chave], sub, f"{caminho}.{chave}")
    if isinstance(valor, list):
        if "minItems" in esquema and len(valor) < esquema["minItems"]:
            erros.append(f"{caminho}: menos de {esquema['minItems']} itens")
        if "maxItems" in esquema and len(valor) > esquema["maxItems"]:
            erros.append(f"{caminho}: mais de {esquema['maxItems']} itens")
        for i, item in enumerate(valor):
            erros += _valida(item, esquema.get("items", {}), f"{caminho}[{i}]")
    return erros


class ProjetoFalso:
    """Mesma interface usada pelo módulo: p(...) para caminhos e ler(...) para arquivos do projeto."""

    def __init__(self, pasta: Path, arquivos: dict, status: dict | None = None):
        self.pasta = pasta
        self.id = "canal_teste/2026-11-28_cortes"
        self.arquivos = arquivos
        self.status = status or {}

    def p(self, *partes):
        return self.pasta.joinpath(*partes)

    def ler(self, relativo, padrao=None):
        return self.arquivos.get(relativo, padrao)


def _pasta_com_short(arquivos: dict, indice: int = 2, com_video: bool = True) -> tuple[Path, ProjetoFalso]:
    pasta = Path(tempfile.mkdtemp(prefix="projeto_", dir=_TMP.name))
    (pasta / "shorts").mkdir()
    (pasta / "cortes").mkdir()
    if com_video:
        (pasta / "shorts" / f"corte_{indice}.mp4").write_bytes(b"video de teste")
    return pasta, ProjetoFalso(pasta, arquivos)


class Entrada(unittest.TestCase):
    def test_monta_o_payload_do_short(self):
        arquivos = {
            "analise/cortes.json": [{"indice": 2, "inicio": 100.0, "fim": 130.5, "texto": "texto antigo", "titulo": "Corte bom"}],
            "metadados.json": {"shorts": [{"indice": 2, "titulo": "Título do Short"}]},
            "cortes/corte_2_palavras_pt.json": [{"palavra": "Olha"}, {"palavra": "isso"}],
        }
        pasta, projeto = _pasta_com_short(arquivos)
        entrada = youtube_seo.montar_entrada(projeto, 2)
        self.assertEqual(entrada["channel_name"], "canal_teste")  # pasta do canal, tirada do id do projeto
        self.assertEqual(entrada["format"], "short")
        self.assertEqual(entrada["clip_file_path"], str(pasta / "shorts" / "corte_2.mp4"))
        self.assertEqual(entrada["transcript"], "Olha isso")  # palavras já traduzidas têm prioridade
        self.assertEqual(entrada["duration_seconds"], 30.5)
        self.assertEqual(entrada["topic_hint"], "Título do Short")

    def test_fatos_de_direitos_vem_do_projeto(self):
        arquivos = {"analise/cortes.json": [{"indice": 2, "inicio": 0, "fim": 20, "texto": "fala"}],
                    "shorts/shorts.json": [{"indice": 2, "trilha": "musica_de_terceiros.mp3"}]}
        pasta, _ = _pasta_com_short(arquivos)
        projeto = ProjetoFalso(pasta, arquivos, status={"fonte": {"tipo": "autorizado", "autorizacao": "Permitiu no chat"}})
        self.assertEqual(youtube_seo.montar_entrada(projeto, 2)["fatos"],
                         {"fonte": "autorizado", "autorizacao_registrada": True, "musica": "musica_de_terceiros.mp3"})

    def test_sem_palavras_traduzidas_usa_o_texto_do_corte(self):
        arquivos = {"analise/cortes.json": [{"indice": 2, "inicio": 0, "fim": 20, "texto": "texto do corte"}]}
        _, projeto = _pasta_com_short(arquivos)
        self.assertEqual(youtube_seo.montar_entrada(projeto, 2)["transcript"], "texto do corte")

    def test_recusa_short_sem_video(self):
        _, projeto = _pasta_com_short({"analise/cortes.json": [{"indice": 2, "texto": "x"}]}, com_video=False)
        with self.assertRaises(youtube_seo.ErroOtimizacao) as ctx:
            youtube_seo.montar_entrada(projeto, 2)
        self.assertIn("corte_2.mp4", str(ctx.exception))

    def test_recusa_short_sem_fala(self):
        _, projeto = _pasta_com_short({})
        with self.assertRaises(youtube_seo.ErroOtimizacao) as ctx:
            youtube_seo.montar_entrada(projeto, 2)
        self.assertIn("fala", str(ctx.exception))


class Agente(unittest.TestCase):
    def setUp(self):
        self.pasta, self.projeto = _pasta_com_short({"analise/cortes.json": [{"indice": 2, "inicio": 0, "fim": 25, "texto": "fala de teste"}]})
        self.entrada = youtube_seo.montar_entrada(self.projeto, 2)
        self.arquivo_entrada = self.pasta / "shorts" / "corte_2.youtube_entrada.json"
        self.arquivo_entrada.write_text(json.dumps(self.entrada, ensure_ascii=False), encoding="utf-8")

    def test_script_ponte_grava_json_e_markdown_ao_lado_do_video(self):
        import importlib.util as iu
        spec = iu.spec_from_file_location("otimizar_corte", AGENTE / "otimizar_corte.py")
        modulo = iu.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        resposta = subprocess.CompletedProcess([], 0, stdout=json.dumps({"result": json.dumps(RESPOSTA, ensure_ascii=False)}), stderr="")
        with mock.patch.object(modulo.subprocess, "run", return_value=resposta), \
                mock.patch.object(sys, "argv", ["otimizar_corte.py", str(self.arquivo_entrada)]), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(modulo.main(), 0)
        dados = json.loads((self.pasta / "shorts" / "corte_2.youtube_seo.json").read_text(encoding="utf-8"))
        self.assertEqual(_valida(dados, SCHEMA), [])
        markdown = (self.pasta / "shorts" / "corte_2.youtube_seo.md").read_text(encoding="utf-8")
        self.assertIn("O detalhe escondido no vídeo", markdown)
        self.assertIn("- [ ] Vídeo relacionado definido", markdown)
        self.assertIn("## Conformidade com as regras do YouTube: atencao", markdown)
        self.assertIn("Música fora do acervo", markdown)

    def test_contrato_recusa_saida_fora_do_schema(self):
        self.assertEqual(_valida(RESPOSTA, SCHEMA), [])
        formato_errado = {**RESPOSTA, "format": "video"}
        self.assertTrue(_valida(formato_errado, SCHEMA))
        dois_pacotes = {**RESPOSTA, "ab_test_packages": RESPOSTA["ab_test_packages"][:2]}
        self.assertTrue(any("menos de 3" in e for e in _valida(dois_pacotes, SCHEMA)))
        sem_checklist = {k: v for k, v in RESPOSTA.items() if k != "studio_checklist"}
        self.assertTrue(any("falta studio_checklist" in e for e in _valida(sem_checklist, SCHEMA)))
        sem_conformidade = {k: v for k, v in RESPOSTA.items() if k != "conformidade"}
        self.assertTrue(any("falta conformidade" in e for e in _valida(sem_conformidade, SCHEMA)))
        conformidade_sem_bool = {**RESPOSTA, "conformidade": {**RESPOSTA["conformidade"], "conteudo_pago": "sim"}}
        self.assertTrue(_valida(conformidade_sem_bool, SCHEMA))

    def test_otimizar_chama_o_script_com_o_python_da_esteira(self):
        saida = json.dumps({"json_output": "a.json", "markdown_output": "a.md"})
        with mock.patch.object(youtube_seo.shutil, "which", return_value="C:/claude.exe"), \
                mock.patch.object(youtube_seo.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=saida + "\n", stderr="")) as run:
            resultado = youtube_seo.otimizar(self.projeto, 2)
        self.assertEqual(resultado, {"json": "a.json", "md": "a.md"})
        argv = run.call_args.args[0]
        self.assertEqual(argv[0], sys.executable)
        self.assertTrue(argv[1].endswith("otimizar_corte.py"))
        self.assertEqual(argv[2], str(self.arquivo_entrada))

    def test_sem_claude_no_path_avisa_antes_de_rodar(self):
        with mock.patch.object(youtube_seo.shutil, "which", return_value=None), \
                mock.patch.object(youtube_seo.subprocess, "run") as run:
            with self.assertRaises(youtube_seo.ErroOtimizacao) as ctx:
                youtube_seo.otimizar(self.projeto, 2)
        self.assertIn("claude", str(ctx.exception))
        run.assert_not_called()

    def test_erro_do_script_chega_ao_operador(self):
        falha = subprocess.CompletedProcess([], 1, stdout="", stderr="Erro ao chamar Claude CLI: limite excedido")
        with mock.patch.object(youtube_seo.shutil, "which", return_value="C:/claude.exe"), \
                mock.patch.object(youtube_seo.subprocess, "run", return_value=falha):
            with self.assertRaises(youtube_seo.ErroOtimizacao) as ctx:
                youtube_seo.otimizar(self.projeto, 2)
        self.assertIn("limite excedido", str(ctx.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
