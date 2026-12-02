#!/usr/bin/env python3
"""
Ponte de integração entre o projeto de cortes e o agente youtube-analyst
(Claude Code). O canal vem do campo channel_name da entrada; o perfil fica em
canais/<canal>/identidade.yaml.

Uso:
    python3 youtube-analyst/otimizar_corte.py caminho/para/entrada.json
"""

import json
import subprocess
import sys
from pathlib import Path


def render_markdown_summary(data: dict) -> str:
    lines = [
        f"# Otimização YouTube — {data.get('channel_name', 'canal')}",
        f"**Formato:** {data.get('format')} | **Objetivo:** {data.get('content_goal')}",
        "",
        "## Auditoria do Gancho (0–3s)",
        f"- **Nota:** {data.get('hook_audit', {}).get('score_0_to_10')}/10",
        f"- **Diagnóstico:** {data.get('hook_audit', {}).get('diagnosis')}",
        f"- **Abertura sugerida:** {data.get('hook_audit', {}).get('improved_opening_spoken')}",
        f"- **Texto na tela:** {data.get('hook_audit', {}).get('on_screen_text_hook')}",
        "",
        "## Pacotes para Teste A/B (Título + Thumbnail)",
    ]
    for pkg in data.get("ab_test_packages", []):
        lines.append(
            f"- **[{pkg.get('variant')} — {pkg.get('angle')}]** `{pkg.get('title')}`  \n"
            f"  Thumbnail: {pkg.get('thumbnail_concept')} (Texto: **{pkg.get('thumbnail_text_max_3_words')}**)"
        )

    seo = data.get("seo_metadata", {})
    lines += [
        "",
        "## Descrição e Metadados",
        seo.get("description", ""),
        "",
        f"**Hashtags:** {' '.join(seo.get('hashtags', []))}",
        f"**Tags:** {', '.join(seo.get('tags', []))}",
        f"**Comentário fixado:** {seo.get('pinned_comment', '')}",
        f"**Vídeo relacionado:** {seo.get('related_video_suggestion', '')}",
        "",
        "## Posts para Aba Comunidade",
    ]
    for i, post in enumerate(data.get("community_posts", []), 1):
        opts = " | ".join(post.get("options", []))
        lines.append(f"### Post {i} ({post.get('post_type')} — {post.get('goal')})")
        lines.append(post.get("copy", ""))
        if opts:
            lines.append(f"**Opções:** {opts}")
        if post.get("visual_suggestion"):
            lines.append(f"**Visual:** {post.get('visual_suggestion')}")
        lines.append("")

    lines.append("## Checklist YouTube Studio")
    for item in data.get("studio_checklist", []):
        lines.append(f"- [ ] {item}")

    conf = data.get("conformidade", {})
    lines += [
        "",
        f"## Conformidade com as regras do YouTube: {conf.get('status', 'não avaliada')}",
        f"- **Declarar conteúdo sintético:** {'sim' if conf.get('declarar_conteudo_sintetico') else 'não'}",
        f"- **Conteúdo pago (marcar no Studio):** {'sim' if conf.get('conteudo_pago') else 'não'}",
    ]
    for item in conf.get("itens", []):
        lines.append(f"- [{item.get('nivel')}] {item.get('regra')}: {item.get('detalhe')} → {item.get('acao')}")

    return "\n".join(lines) + "\n"


def main() -> int:
    if len(sys.argv) < 2:
        print("Uso: python3 youtube-analyst/otimizar_corte.py <entrada.json>", file=sys.stderr)
        return 1

    input_path = Path(sys.argv[1]).resolve()
    payload = json.loads(input_path.read_text(encoding="utf-8"))
    schema_path = Path(__file__).parent / "schema_output.json"

    prompt = (
        f"Atue usando as instruções do subagente .claude/agents/youtube-analyst.md "
        f"para o canal {payload.get('channel_name', '')} (perfil em canais/<canal>/identidade.yaml). "
        "Analise o JSON de entrada abaixo, use o campo fatos e a checagem de youtube-analyst/politicas_youtube.md, "
        "e retorne APENAS um JSON válido seguindo exatamente o schema em youtube-analyst/schema_output.json.\n\n"
        f"SCHEMA:\n{schema_path.read_text(encoding='utf-8')}\n\n"
        f"ENTRADA:\n{json.dumps(payload, ensure_ascii=False, indent=2)}"
    )

    cmd = ["claude", "-p", prompt, "--output-format", "json"]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        print(f"Erro ao chamar Claude CLI: {result.stderr}", file=sys.stderr)
        return result.returncode

    wrapper = json.loads(result.stdout)
    raw_text = wrapper.get("result", result.stdout).strip()
    if raw_text.startswith("```"):
        raw_text = raw_text.split("\n", 1)[1].rsplit("```", 1)[0].strip()

    optimized = json.loads(raw_text)

    base_target = Path(payload["clip_file_path"]).with_suffix("") if payload.get("clip_file_path") else input_path.with_suffix("")
    json_out = base_target.parent / f"{base_target.name}.youtube_seo.json"
    md_out = base_target.parent / f"{base_target.name}.youtube_seo.md"

    json_out.write_text(json.dumps(optimized, ensure_ascii=False, indent=2), encoding="utf-8")
    md_out.write_text(render_markdown_summary(optimized), encoding="utf-8")

    print(json.dumps({"json_output": str(json_out), "markdown_output": str(md_out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
