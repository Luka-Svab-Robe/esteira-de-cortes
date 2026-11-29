"""Otimização para YouTube de um Short (agente youtube-analyst).

Monta o JSON de entrada com o vídeo, a duração e a fala do Short, roda youtube-analyst/otimizar_corte.py
(que chama o Claude Code em modo não interativo) e deixa, ao lado do MP4, <corte>.youtube_seo.json e
<corte>.youtube_seo.md para copiar no YouTube Studio. Não altera os textos do projeto e não publica nada."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from ..projeto import Projeto

RAIZ = Path(__file__).resolve().parents[2]
PASTA_AGENTE = RAIZ / "youtube-analyst"
TEMPO_LIMITE_S = 900


class ErroOtimizacao(Exception):
    """Falha que o operador pode corrigir: Short sem vídeo, sem fala, Claude Code ausente ou saída inválida."""


def _corte(projeto: Projeto, indice: int) -> dict:
    return next((c for c in projeto.ler("analise/cortes.json", []) or [] if int(c.get("indice", -1)) == indice), {})


def _metadado(projeto: Projeto, indice: int) -> dict:
    lista = (projeto.ler("metadados.json", {}) or {}).get("shorts", []) or []
    return next((s for s in lista if int(s.get("indice", -1)) == indice), {})


def _juntar(palavras: list) -> str:
    return " ".join(str(x.get("palavra", "") if isinstance(x, dict) else x).strip() for x in palavras).strip()


def _fala(projeto: Projeto, indice: int, corte: dict) -> str:
    """Fala do Short: palavras já traduzidas para o português, depois o texto do corte, depois as palavras originais."""
    traduzidas = _juntar(projeto.ler(f"cortes/corte_{indice}_palavras_pt.json", []) or [])
    if traduzidas:
        return traduzidas
    if corte.get("texto"):
        return str(corte["texto"]).strip()
    return _juntar(projeto.ler(f"cortes/corte_{indice}_palavras.json", []) or [])


def _fatos(projeto: Projeto, indice: int) -> dict:
    """Fatos de direitos e música que o gerente confere na política: vêm do projeto, não da IA."""
    fonte = (getattr(projeto, "status", None) or {}).get("fonte") or {}
    trilha = next((s.get("trilha") for s in (projeto.ler("shorts/shorts.json", []) or [])
                   if int(s.get("indice", -1)) == indice), None)
    return {"fonte": fonte.get("tipo") or "proprio", "autorizacao_registrada": bool(fonte.get("autorizacao")),
            "musica": trilha or "nenhuma"}


def montar_entrada(projeto: Projeto, indice: int) -> dict:
    """O payload que o schema_input.json descreve, para um Short já renderizado."""
    video = projeto.p("shorts", f"corte_{indice}.mp4")
    if not video.exists():
        raise ErroOtimizacao(f"O Short {indice} ainda não tem vídeo pronto (shorts/corte_{indice}.mp4). Renderize-o antes.")
    corte = _corte(projeto, indice)
    meta = _metadado(projeto, indice)
    fala = _fala(projeto, indice, corte)
    if not fala:
        raise ErroOtimizacao(f"O Short {indice} não tem fala transcrita para analisar.")
    canal = projeto.id.split("/")[0]  # pasta do canal em canais/; o perfil (nome, nicho, tom) fica lá, fora do GitHub
    entrada = {"channel_name": canal, "format": "short", "clip_file_path": str(video), "transcript": fala}
    if "inicio" in corte and "fim" in corte:
        entrada["duration_seconds"] = round(float(corte["fim"]) - float(corte["inicio"]), 2)
    titulo = meta.get("titulo") or corte.get("titulo")
    if titulo:
        entrada["topic_hint"] = str(titulo)
    entrada["fatos"] = _fatos(projeto, indice)
    return entrada


def otimizar(projeto: Projeto, indice: int) -> dict:
    """Roda o agente para um Short e devolve os caminhos dos dois arquivos gerados."""
    entrada = montar_entrada(projeto, indice)
    if shutil.which("claude") is None:
        raise ErroOtimizacao("O comando `claude` (Claude Code) não está no PATH. Abra o terminal com o Claude Code instalado e tente de novo.")
    arquivo_entrada = projeto.p("shorts", f"corte_{indice}.youtube_entrada.json")
    arquivo_entrada.write_text(json.dumps(entrada, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, str(PASTA_AGENTE / "otimizar_corte.py"), str(arquivo_entrada)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
                           timeout=TEMPO_LIMITE_S, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    except subprocess.TimeoutExpired as erro:
        raise ErroOtimizacao(f"O agente passou de {TEMPO_LIMITE_S // 60} min sem responder. Tente de novo.") from erro
    if r.returncode != 0:
        detalhe = (r.stderr or r.stdout or "").strip().splitlines()[-3:]
        raise ErroOtimizacao("A otimização não terminou: " + " | ".join(detalhe))
    try:
        saida = json.loads((r.stdout or "").strip().splitlines()[-1])
        return {"json": saida["json_output"], "md": saida["markdown_output"]}
    except (ValueError, IndexError, KeyError) as erro:
        raise ErroOtimizacao("O script não devolveu os caminhos dos arquivos gerados.") from erro
