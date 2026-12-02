#!/usr/bin/env python3
"""Testes offline da equipe de agentes do Claude Code (.claude/agents e .claude/skills).

Uso:  python testes/teste_agentes.py
Confere o que faz o Claude Code descartar um agente em silêncio (cabeçalho YAML inválido) e a regra de
coordenação: subagente não chama subagente, então a equipe é coordenada pela conversa principal
(/otimizar-youtube) e cada agente devolve um bloco PASSAGEM.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
AGENTES = RAIZ / ".claude" / "agents"
SKILLS = RAIZ / ".claude" / "skills"
EQUIPE = ["olheiro-de-lives", "analista-de-momentos", "editor-de-cortes", "redator-seo",
          "revisor-de-qualidade", "youtube-analyst"]


def _cabecalho(arquivo: Path) -> tuple[dict, str]:
    texto = arquivo.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert texto.startswith("---\n"), f"{arquivo.name}: falta o cabeçalho ---"
    fim = texto.index("\n---\n", 4)
    return yaml.safe_load(texto[4:fim]), texto[fim + 5:]


class Cabecalhos(unittest.TestCase):
    def test_todo_agente_e_skill_tem_yaml_valido_com_nome_e_descricao(self):
        arquivos = sorted(AGENTES.glob("*.md")) + sorted(SKILLS.glob("*/SKILL.md"))
        self.assertTrue(arquivos)
        for arquivo in arquivos:
            with self.subTest(arquivo=arquivo.relative_to(RAIZ).as_posix()):
                try:
                    dados, _ = _cabecalho(arquivo)
                except yaml.YAMLError as erro:  # ex.: "agenda: isso" sem aspas na descrição
                    self.fail(f"YAML inválido (o Claude Code ignora este arquivo): {erro}")
                self.assertIsInstance(dados, dict)
                self.assertTrue(str(dados.get("name", "")).strip())
                self.assertTrue(str(dados.get("description", "")).strip())

    def test_nome_do_agente_e_o_nome_do_arquivo(self):
        for arquivo in AGENTES.glob("*.md"):
            with self.subTest(arquivo=arquivo.name):
                self.assertEqual(_cabecalho(arquivo)[0]["name"], arquivo.stem)


class Coordenacao(unittest.TestCase):
    def test_equipe_completa(self):
        self.assertEqual(sorted(EQUIPE), sorted(a.stem for a in AGENTES.glob("*.md")))

    def test_subagente_nao_tenta_chamar_outro(self):
        for nome in EQUIPE:
            with self.subTest(agente=nome):
                dados, _ = _cabecalho(AGENTES / f"{nome}.md")
                ferramentas = [f.strip() for f in str(dados.get("tools", "")).split(",")]
                self.assertNotIn("Agent", ferramentas)
                self.assertNotIn("Task", ferramentas)

    def test_cada_agente_devolve_passagem(self):
        for nome in EQUIPE:
            with self.subTest(agente=nome):
                _, corpo = _cabecalho(AGENTES / f"{nome}.md")
                for campo in ("PASSAGEM", "PROJETO=", "ETAPA=", "PENDENCIAS=", "PROXIMO="):
                    self.assertIn(campo, corpo)

    def test_skill_coordena_a_equipe_inteira_e_termina_no_gerente(self):
        _, corpo = _cabecalho(SKILLS / "otimizar-youtube" / "SKILL.md")
        for nome in EQUIPE:
            self.assertIn(f"`{nome}`", corpo)
        self.assertLess(corpo.index("`revisor-de-qualidade`: checklist"), corpo.index("**Gerente.**"))
        self.assertIn("Volta ao responsável", corpo)

    def test_gerente_confere_conteudo_adulto_e_violencia(self):
        _, corpo = _cabecalho(AGENTES / "youtube-analyst.md")
        for termo in ("Sexual", "Violência", "Ódio", "Atos perigosos", "Palavrão"):
            self.assertIn(termo, corpo)
        regras = (RAIZ / "youtube-analyst" / "politicas_youtube.md").read_text(encoding="utf-8")
        self.assertIn("## 15. Conteúdo", regras)

    def test_pacote_de_instalacao_igual_aos_arquivos(self):
        pacote = (RAIZ / "agente_youtube.md").read_text(encoding="utf-8").replace("\r\n", "\n")
        for arquivo in (AGENTES / "youtube-analyst.md", SKILLS / "otimizar-youtube" / "SKILL.md",
                        RAIZ / "youtube-analyst" / "politicas_youtube.md"):
            with self.subTest(arquivo=arquivo.name):
                self.assertIn(arquivo.read_text(encoding="utf-8").replace("\r\n", "\n").strip(), pacote)


if __name__ == "__main__":
    sys.exit(0 if unittest.main(verbosity=2, exit=False).result.wasSuccessful() else 1)
