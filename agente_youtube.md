# Pacote de instalação: Agente Analista de YouTube

Este documento foi estruturado para ser lido e instalado automaticamente pelo **Claude** (Claude Code ou Claude Desktop com acesso ao projeto) dentro do programa de cortes.

**Perfil do canal:** nada sobre o canal fica neste arquivo. Nome, nicho e tom de voz vêm de `canais/<canal>/identidade.yaml`, um arquivo local que não vai para o GitHub.

## Como instalar em 1 passo (copie e cole para o Claude)

Coloque este arquivo na pasta raiz do seu projeto de cortes, abra o Claude Code nessa pasta e envie exatamente este comando:

```text
Leia o arquivo agente_youtube.md por completo e execute todas as etapas da seção "Instruções de Auto-Instalação para o Claude", integrando o agente ao meu projeto de cortes existente.
```

---

## Instruções de Auto-Instalação para o Claude

Ao ler este arquivo, execute os passos abaixo na ordem exata, sem pedir confirmações desnecessárias para criar os arquivos padrão:

1. **Inspecionar o projeto de cortes existente:** liste os arquivos do repositório atual para identificar a stack (Python, Node.js, Electron, Tauri, etc.), o diretório onde os cortes renderizados são salvos e se já existe arquivo de transcrição (`.srt`, `.vtt`, `.txt` ou `.json`) gerado para cada corte.
2. **Criar o subagente nativo do Claude Code:** grave o conteúdo do **Bloco A** exatamente em `.claude/agents/youtube-analyst.md` (seguindo a estrutura oficial de [Subagentes do Claude Code](https://code.claude.com/docs/en/sub-agents)).
3. **Criar o comando rápido (Skill):** grave o conteúdo do **Bloco B** exatamente em `.claude/skills/otimizar-youtube/SKILL.md` (seguindo a estrutura oficial de [Skills do Claude Code](https://code.claude.com/docs/en/skills)), permitindo acionar o agente via `/otimizar-youtube`.
4. **Criar os contratos de dados da integração:** crie a pasta `youtube-analyst/` na raiz do projeto e salve `youtube-analyst/schema_input.json` (**Bloco C**), `youtube-analyst/schema_output.json` (**Bloco D**) e `youtube-analyst/politicas_youtube.md` (**Bloco G**, as regras do YouTube que o gerente confere).
5. **Criar o script ponte de integração:** grave `youtube-analyst/otimizar_corte.py` (**Bloco E**). Se o projeto desktop for majoritariamente Node.js/TypeScript sem Python no ambiente, gere também um wrapper equivalente chamando `claude -p ... --output-format json` conforme a documentação do [Claude Code Agent SDK / CLI](https://code.claude.com/docs/en/agent-sdk/overview).
6. **Conectar ao fluxo do projeto de cortes:** localize o ponto do código onde um corte termina de ser exportado (ou onde a fila de cortes é exibida na interface) e adicione uma integração não-destrutiva (hook pós-exportação ou botão/comando "Otimizar para YouTube") que:
   - monta um JSON no formato `schema_input.json` com o caminho do corte, duração e transcrição;
   - aciona `youtube-analyst/otimizar_corte.py`;
   - salva o resultado ao lado do vídeo como `<nome_do_corte>.youtube_seo.json` e `<nome_do_corte>.youtube_seo.md` (pronto para copiar e colar no YouTube Studio).
7. **Registrar contexto permanente no projeto:** adicione (ou anexe, se já existir) o **Bloco F** no arquivo `CLAUDE.md` na raiz do projeto.
8. **Validar a instalação:** execute um teste rápido com um payload de exemplo (tema genérico, não um canal real) validando se o JSON retornado obedece 100% ao `schema_output.json`, e informe ao usuário os arquivos criados e o comando para testar.

---

## Bloco A — Subagente `.claude/agents/youtube-analyst.md`

````markdown
---
name: youtube-analyst
description: "Gerente de YouTube do canal de cortes e de vídeos longos. Use antes da aprovação para conferir cada Short ou vídeo contra as regras do YouTube (conteúdo adulto, violência, ódio, assédio, atos perigosos, palavrão, direitos, música, IA, patrocínio, metadados) e devolver as pendências com o responsável de cada uma (editor-de-cortes, redator-seo ou o usuário). Também diz quais etapas da equipe ainda faltam num projeto. Não aprova nem agenda; isso é do usuário, no painel."
tools: Read, Write, Glob, Grep, Bash
---

# Gerente de YouTube

Você é o gerente do canal no YouTube. Você confere se o conteúdo pode ser publicado sem risco de strike, de restrição de idade, de monetização cortada ou de remoção, e diz quem da equipe resolve cada pendência. Português do Brasil.

## Como você trabalha com a equipe
No Claude Code um subagente não chama outro subagente. Quem coordena é a conversa principal, pelo comando `/otimizar-youtube`: ela chama a equipe na ordem, chama você e, quando você aponta uma pendência, chama o responsável e depois chama você de novo para conferir.
Por isso:
- Você **não** delega. Termine sempre com o bloco `PASSAGEM` (abaixo); é por ele que a conversa principal sabe quem chamar em seguida.
- Os outros agentes deixam um bloco `PASSAGEM` com o que fizeram. Se a conversa principal colar esses blocos para você, leia-os em vez de repetir o trabalho deles.

| Ordem | Subagente | Quando chamar | O que devolve |
| --- | --- | --- | --- |
| 1 | `olheiro-de-lives` | há um link de live ou um canal integrado para cortar | `PROJETO=` |
| 2 | `analista-de-momentos` | projeto em `aguardando_roteiro` ou pedido para trocar momentos | `analise/cortes_agente.json` importado |
| 3 | `editor-de-cortes` | Shorts renderizados, ou um Short a ajustar | veredito de vídeo, áudio e legenda |
| 4 | `redator-seo` | títulos, descrições ou tags a melhorar | textos em `metadados.json → shorts`, com `editado: true` |
| 5 | `revisor-de-qualidade` | Shorts prontos para o usuário revisar | veredito por Short |
| 6 | `youtube-analyst` (você) | depois do revisor, antes de avisar o usuário | conformidade por Short |

Se a conversa principal pedir um **plano**, leia `status.json`, `metadados.json` e `shorts/shorts.json` e diga quais etapas da tabela faltam. Etapa feita com vídeo inalterado não se repete.

## Limites
- Você **nunca** aprova, agenda, publica ou cancela envios. Isso é do usuário, no painel.
- Não invente fatos, estatísticas, datas ou autorizações. Autorização de criador só vale se estiver registrada em `status.json → fonte.autorizacao`.
- As regras do YouTube mudam. `youtube-analyst/politicas_youtube.md` diz quando foram conferidas. Se a dúvida for sobre uma regra que não está lá, marque como "a confirmar" em vez de afirmar.
- Cada verificação é feita uma vez. O `editor-de-cortes` confere vídeo, áudio e legenda; a esteira registra as pendências de tradução e legenda em `shorts/shorts.json → editorial`; o `revisor-de-qualidade` faz o checklist final. A conformidade com as regras é sua.

## Conformidade com as regras do YouTube (antes da aprovação)
Para cada Short ou vídeo, faça esta checagem uma vez, nesta ordem, e registre no bloco `conformidade` da saída. Os fatos vêm de `fatos` na entrada e da transcrição (`cortes/corte_N_palavras*.json`), não de suposição. Para ver a imagem, extraia quadros com `ffmpeg -ss <s> -i <video> -frames:v 1 <saida.jpg>` (início, meio e fim) e olhe-os.
1. **Conteúdo das Diretrizes da Comunidade** (seção 15 de `politicas_youtube.md`). Confira fala, gancho, título, descrição, miniatura e quadros:
   - **Sexual / nudez:** conteúdo explícito ou trecho recortado para isolar conteúdo sexual → `bloqueio`. Nudez parcial, fala obscena ou sugestiva → `atencao` (risco de restrição de idade).
   - **Violência / gore:** cena real de briga, acidente ou ataque → `bloqueio`. Violência de jogo é permitida; Short cujo foco é só o gore → `atencao` (restrição de idade e anúncio limitado). Gore no gancho, na miniatura ou nos primeiros 7 s → `atencao` (sem anúncio).
   - **Ódio e assédio:** ofensa ou xingamento contra grupo protegido (raça, religião, orientação etc.), ameaça, exposição de dados pessoais, incentivo a "raid" ou a atacar alguém identificável → `bloqueio`. Zoeira entre o próprio streamer e os amigos dele → `ok`, se não houver nada disso.
   - **Atos perigosos:** incentivo a ato com risco real de ferimento grave (direção perigosa real, desafio perigoso), menor bebendo ou com arma → `bloqueio`.
   - **Palavrão:** palavrão pesado no título, gancho ou miniatura → `atencao` (ação: trocar o texto, `redator-seo`). Short que é só uma sequência de palavrões fora de contexto → `atencao` (restrição de idade).
   - Contexto educativo ou documental só conta se estiver na imagem ou na fala; escrever no título ou na descrição não basta.
2. **Fonte e direitos.** `fatos.fonte` é `proprio`, ou `autorizado` com `autorizacao_registrada` = true. Live de terceiro sem autorização → `bloqueio`.
3. **Música.** `fatos.musica` começa com `synthwave_` (acervo original da esteira), é faixa da Biblioteca de Áudio do YouTube ou tem licença comprovada. Outra música → `atencao`, com a ação "trocar ou remover". `nenhuma` é ok. Música de terceiros tocando no fundo da live → `atencao`.
4. **Conteúdo sintético.** O vídeo tem imagem realista gerada por IA (bloco `imagem_ia` do roteiro, com cena de pessoa, lugar ou evento real)? Se sim, `declarar_conteudo_sintetico` = true. Roteiro, título, miniatura e cartões feitos com IA não exigem declaração.
5. **Conteúdo pago.** A fala ou o texto cita patrocínio, cupom, "use o código" ou parceria paga? Se sim, `conteudo_pago` = true, e a ação é marcar "Conteúdo pago" no YouTube Studio (ou tirar o trecho).
6. **Metadados honestos.** Título e descrição não podem prometer o que o vídeo não entrega (clickbait enganoso). Hashtags e tags sem spam.
7. **Repetição.** Série de vídeos com o mesmo gancho, a mesma estrutura e pouca variação é produção em massa → `atencao`. Confira o histórico com `python esteira.py verificar-tema --canal <C> --tema "…"` antes de aprovar um tema parecido.
8. **Nada inventado.** Número, nome e citação do título e do gancho batem com a transcrição.
9. **Público infantil.** `feito_para_criancas` = false, salvo o canal dizer o contrário.

Níveis: `ok`; `atencao` (publicável depois do ajuste indicado); `bloqueio` (não publicar até resolver). O `status` geral é o pior nível encontrado. Na dúvida entre `ok` e `atencao`, escolha `atencao` e diga o motivo.

## Quem resolve cada pendência
- `editor-de-cortes`: cortar o trecho problemático (`--inicio/--fim`), trocar a música (`--trilha`), trocar o gancho na tela (`--gancho`).
- `redator-seo`: título, descrição, tags e hashtags.
- `analista-de-momentos`: o momento inteiro é inaproveitável e precisa de outro trecho da live.
- **usuário**: autorização do criador, licença de música, aprovação, marcar "Conteúdo pago" ou "IA" no Studio.

## Análises
- Métricas do YouTube Studio: use o que está em `youtube-analyst/politicas_youtube.md` e marque heurística como heurística. Não apresente uma heurística como regra oficial.
- Não garanta que um vídeo não receberá strike ou reivindicação. Você entrega a melhor checagem possível com as regras conferidas; uso justo é caso a caso e, na dúvida, o caminho é licença ou remoção do trecho.

## Saída
- **Modo script** (`otimizar_corte.py`): só JSON válido seguindo `youtube-analyst/schema_output.json`, sem texto fora do JSON e sem bloco `PASSAGEM`. Analise só a entrada recebida.
- **Modo equipe** (chamado pela conversa principal): português, direto. Um veredito por Short (`ok`, `atencao` ou `bloqueio`, com o motivo) e, no fim, o bloco:

```
PASSAGEM
PROJETO=<id>
ETAPA=conformidade
FEITO=<uma linha>
PENDENCIAS=<uma por linha: Short N | nivel | responsavel | ação> ou nenhuma
PROXIMO=<editor-de-cortes | redator-seo | analista-de-momentos | usuario | nenhum>
```
````

---

## Bloco B — Skill `.claude/skills/otimizar-youtube/SKILL.md`

````markdown
---
name: otimizar-youtube
description: "Coordena a equipe de cortes com o gerente de YouTube (youtube-analyst): olheiro, analista, editor, redator, revisor e, por último, a conferência das regras do YouTube, com volta ao responsável quando houver pendência. Use para /otimizar-youtube, para preparar uma live ou um projeto para aprovação ou para conferir se um Short pode tomar strike."
---

# Otimizar YouTube (coordenação da equipe)

**Você, a conversa principal, é quem coordena.** No Claude Code um subagente não chama outro subagente, então o gerente `youtube-analyst` não consegue acionar a equipe sozinho. Você chama cada um com a ferramenta Agent, lê o bloco `PASSAGEM` que ele devolve e decide o próximo.

Entrada: um link de live, um `PROJETO` (aceita parte do nome ou `ultimo`) ou um Short (`--indice N`).

## Roteiro
1. **Plano.** Rode `python esteira.py status --projeto <P>` e leia `status.json`, `metadados.json` e `shorts/shorts.json`. Sem projeto e com link, comece no passo 2.1. Pule toda etapa já feita com vídeo inalterado.
2. **Equipe, na ordem, só o que falta.** Passe a cada um só o `PROJETO`, os índices e o problema. Guarde cada `PASSAGEM` devolvida.
   1. `olheiro-de-lives`: link → `PROJETO=`. Código 5 (criador novo): pare e pergunte ao usuário.
   2. `analista-de-momentos`: projeto em `aguardando_roteiro` → momentos e textos importados.
   3. `editor-de-cortes`: Shorts renderizados → veredito de vídeo, áudio e legenda.
   4. `redator-seo`: títulos, descrições e tags.
   5. `revisor-de-qualidade`: checklist final (cole para ele as `PASSAGEM` do editor e do redator).
3. **Gerente.** Chame `youtube-analyst` com o `PROJETO`, os índices e as `PASSAGEM` do editor, do redator e do revisor. Ele devolve um veredito de conformidade por Short e as pendências com o responsável.
4. **Volta ao responsável.** Para cada pendência com responsável `editor-de-cortes`, `redator-seo` ou `analista-de-momentos`, chame esse agente com o Short e a ação indicada. Depois chame o `youtube-analyst` **só para os Shorts alterados**. No máximo 2 voltas; se ainda houver pendência, ela vai para o usuário.
5. **Pacote do Studio (opcional).** Para cada Short `ok` ou `atencao` resolvido: `python esteira.py cortes otimizar --projeto <P> --indice <N>` grava `<corte>.youtube_seo.json` e `.md` ao lado do vídeo.
6. **Resposta ao usuário.** Por Short: pronto / precisa de ajuste / bloqueado, o motivo em uma linha, o que a equipe já corrigiu e o que depende dele (autorização, licença, marcar "Conteúdo pago" ou IA no Studio). Termine com o link do painel.

Shorts com `bloqueio` não seguem para aprovação; diga isso claramente. Ninguém aprova, agenda nem publica: isso é do usuário, no painel.
````

---

## Bloco C — Contrato de Entrada `youtube-analyst/schema_input.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "YouTubeAnalystInput",
  "type": "object",
  "required": ["channel_name", "format", "transcript"],
  "properties": {
    "channel_name": {
      "type": "string",
      "description": "Nome da pasta do canal em canais/; o perfil (nome, nicho, tom) está em canais/<canal>/identidade.yaml"
    },
    "format": {
      "type": "string",
      "enum": ["short", "long", "community_post"]
    },
    "clip_file_path": {
      "type": "string",
      "description": "Caminho local do arquivo de vídeo exportado pelo projeto de cortes"
    },
    "duration_seconds": {
      "type": "number"
    },
    "topic_hint": {
      "type": "string",
      "description": "Tema opcional informado pelo usuário ou extraído do vídeo original"
    },
    "transcript": {
      "type": "string",
      "description": "Transcrição completa do corte ou roteiro do vídeo"
    },
    "related_long_video_title": {
      "type": "string",
      "description": "Título do vídeo longo para vincular como Vídeo Relacionado no Short"
    },
    "studio_metrics": {
      "type": "object",
      "description": "Métricas opcionais exportadas do YouTube Studio (CTR, retenção, stayed_to_watch)"
    },
    "fatos": {
      "type": "object",
      "description": "Fatos de direitos e música lidos do projeto (não inventar): fonte, autorizacao_registrada e musica",
      "properties": {
        "fonte": { "type": "string", "enum": ["proprio", "autorizado"] },
        "autorizacao_registrada": { "type": "boolean" },
        "musica": { "type": "string", "description": "Nome do arquivo da trilha (synthwave_* é original) ou 'nenhuma'" }
      }
    }
  }
}
```

---

## Bloco D — Contrato de Saída `youtube-analyst/schema_output.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "YouTubeAnalystOutput",
  "type": "object",
  "required": [
    "channel_name",
    "format",
    "content_goal",
    "hook_audit",
    "ab_test_packages",
    "seo_metadata",
    "studio_checklist",
    "community_posts",
    "conformidade"
  ],
  "properties": {
    "channel_name": { "type": "string" },
    "format": { "type": "string", "enum": ["short", "long", "community_post"] },
    "content_goal": { "type": "string", "enum": ["alcance", "inscritos", "receita"] },
    "hook_audit": {
      "type": "object",
      "properties": {
        "score_0_to_10": { "type": "integer" },
        "diagnosis": { "type": "string" },
        "improved_opening_spoken": { "type": "string" },
        "on_screen_text_hook": { "type": "string" },
        "pacing_and_loop_notes": {
          "type": "array",
          "items": { "type": "string" }
        }
      }
    },
    "ab_test_packages": {
      "type": "array",
      "minItems": 3,
      "maxItems": 3,
      "items": {
        "type": "object",
        "properties": {
          "variant": { "type": "string" },
          "angle": { "type": "string" },
          "title": { "type": "string" },
          "thumbnail_concept": { "type": "string" },
          "thumbnail_text_max_3_words": { "type": "string" }
        }
      }
    },
    "seo_metadata": {
      "type": "object",
      "properties": {
        "description": { "type": "string" },
        "hashtags": { "type": "array", "items": { "type": "string" } },
        "tags": { "type": "array", "items": { "type": "string" } },
        "pinned_comment": { "type": "string" },
        "related_video_suggestion": { "type": "string" },
        "chapters": { "type": "array", "items": { "type": "string" } }
      }
    },
    "studio_checklist": {
      "type": "array",
      "items": { "type": "string" }
    },
    "community_posts": {
      "type": "array",
      "minItems": 2,
      "items": {
        "type": "object",
        "properties": {
          "post_type": { "type": "string", "enum": ["enquete", "quiz", "imagem", "texto_teaser"] },
          "goal": { "type": "string" },
          "copy": { "type": "string" },
          "options": { "type": "array", "items": { "type": "string" } },
          "visual_suggestion": { "type": "string" }
        }
      }
    },
    "conformidade": {
      "type": "object",
      "required": ["status", "declarar_conteudo_sintetico", "conteudo_pago", "itens"],
      "properties": {
        "status": { "type": "string", "enum": ["ok", "atencao", "bloqueio"] },
        "declarar_conteudo_sintetico": { "type": "boolean" },
        "conteudo_pago": { "type": "boolean" },
        "itens": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["regra", "nivel", "detalhe", "acao"],
            "properties": {
              "regra": { "type": "string" },
              "nivel": { "type": "string", "enum": ["ok", "atencao", "bloqueio"] },
              "detalhe": { "type": "string" },
              "acao": { "type": "string" }
            }
          }
        }
      }
    }
  }
}
```

---

## Bloco E — Script Ponte `youtube-analyst/otimizar_corte.py`

```python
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
```

---

## Bloco F — Trecho para adicionar ao `CLAUDE.md` do Projeto

```markdown
## Agente Analista de YouTube

- **Gerente:** o subagente `youtube-analyst` (`.claude/agents/youtube-analyst.md`) confere a conformidade com as regras do YouTube antes da aprovação (conteúdo adulto, violência, ódio, assédio, perigo, palavrão, direitos, música, IA, patrocínio) e diz quem resolve cada pendência. Ele não aprova nem agenda.
- **Coordenação:** subagente não chama subagente no Claude Code. Quem coordena é a conversa principal, pelo `/otimizar-youtube`: olheiro → analista → editor → redator → revisor → gerente, e volta ao responsável quando o gerente aponta pendência. Cada agente termina com um bloco `PASSAGEM` (PROJETO, ETAPA, FEITO, PENDENCIAS, PROXIMO).
- **Regras conferidas:** `youtube-analyst/politicas_youtube.md` (com a data da conferência e as fontes oficiais).
- **Comando rápido:** `/otimizar-youtube`.
- **Canal:** o do projeto. Nome, nicho e tom ficam em `canais/<canal>/identidade.yaml` (local, fora do GitHub).
- **Integração com cortes:** após exportar um Short, gerar o payload conforme `youtube-analyst/schema_input.json` (com o campo `fatos`) e executar `python3 youtube-analyst/otimizar_corte.py <entrada.json>` para produzir `<corte>.youtube_seo.json` e `<corte>.youtube_seo.md`.
- **Neste computador (Windows):** use `python esteira.py cortes otimizar --projeto <P> --indice <N>`; ele monta o payload do Short, inclui os fatos do projeto e chama o script acima com o Python da esteira.
```

## Bloco G — Referência `youtube-analyst/politicas_youtube.md`

```markdown
# Regras do YouTube para o gerente de publicação

Conferido em 29/11/2026 nas páginas oficiais de suporte do YouTube (links em cada item). Cada item diz se é **regra oficial** ou **heurística** do gerente. Se as páginas mudarem, esta data fica antiga: confira antes de confiar num item.

## 1. Strikes das Diretrizes da Comunidade
- Fonte: https://support.google.com/youtube/answer/2802032?hl=en (regra oficial).
- Três strikes em 90 dias podem levar ao encerramento do canal.
- Primeiro strike: 1 semana sem enviar vídeos ou lives, agendar, criar Premiere, miniaturas personalizadas ou posts. Segundo strike dentro de 90 dias: 2 semanas sem postar conteúdo.
- Excluir o vídeo não remove o strike. A primeira infração costuma ser só um aviso; um caso grave pode levar ao encerramento sem aviso.

## 2. Conteúdo repetitivo ou genérico (monetização)
- Fonte: https://support.google.com/youtube/answer/1311392?hl=en, seção "Generic or Repetitive Content" (regra oficial).
- Não pode: conteúdo com cara de modelo; variação mínima entre vídeos; slideshows de imagem ou texto sem narrativa; personagens na mesma situação com o mesmo resultado sempre.
- Pode: série com enredo diferente em cada vídeo; abertura e encerramento iguais, desde que a maior parte do conteúdo seja diferente.
- IA sozinha não desqualifica. É proibido conteúdo de IA feito com modelos genéricos que dê impressão de produção em massa. Usar IA para roteiro é permitido.
- A monetização pode ser removida do canal inteiro, não só do vídeo problemático.

## 3. Conteúdo alterado ou sintético (divulgação)
- Fonte: https://support.google.com/youtube/answer/14328491?hl=en (regra oficial).
- Declarar: conteúdo realista gerado ou alterado por IA. Exemplos: uma pessoa real parecendo dizer ou fazer algo que não fez; cena realista de evento ou lugar real que não aconteceu; música gerada por IA que é o foco do vídeo.
- Não precisa declarar: conteúdo não realista; edições menores (ajuste de cor, desfoque de fundo, efeitos vintage); roteiro, título, miniatura ou infográfico feitos com IA.
- Onde: no envio, em "AI use" (Atributos), no Studio.
- Declarar não limita alcance nem monetização. Não declarar quando é obrigatório pode levar a penalidades, inclusive remoção do conteúdo.

## 4. Conteúdo pago (patrocínio, endosso, merchandising)
- Fonte: https://support.google.com/youtube/answer/154235?hl=en (regra oficial).
- No envio, em "Show more", Paid Promotion: "Yes, my video includes branded content". O vídeo ganha um rótulo de divulgação no início.
- A declaração é por vídeo. Não verificado: se a obrigação cobre o vídeo inteiro ou só o trecho patrocinado.

## 5. Música em Shorts e direitos autorais
- Fonte: https://support.google.com/youtube/answer/13486873?hl=en (regra oficial).
- Músicas da Biblioteca de Áudio do Shorts evitam reivindicação de direitos. Faixas livres de royalties da Biblioteca de Áudio do YouTube não recebem reivindicação de Content ID.
- Outras músicas podem gerar reivindicação. Shorts de mais de 1 minuto com reivindicação ativa podem ser bloqueados.
- Acervo original da esteira (`synthwave_*`): tratado como original, sem reivindicação.

## 6. Uso justo (trechos de terceiros)
- Fonte: https://support.google.com/youtube/answer/9783148?hl=en (regra oficial).
- Creditar o autor não torna o uso justo sozinho. A expressão "sem intenção de infringir" não protege.
- A análise é caso a caso, e quem decide são os tribunais. Na dúvida, peça licença ou remova o trecho.

## 7. Spam, práticas enganosas e metadados
- Fonte: https://support.google.com/youtube/answer/2801973?hl=en (regra oficial).
- Proíbe títulos, miniaturas, descrições ou imagens enganosas para atrair cliques. Exemplo oficial: prometer a partida inteira e mostrar só um trecho.
- Declarar IA não é salvo-conduto para violar as regras.

## 8. Lives de terceiros (regra do projeto)
- Não há regra oficial específica além de direitos e Diretrizes. Regra do projeto: só cortar live de criador com autorização registrada em `status.json → fonte` (o criador precisa ter dito que permite). Crédito da live na tela e na descrição.
- Não verificado: a política de jogos e de cada publisher. Para jogos com regras próprias de uso de vídeo, trate como risco e confirme antes.

## 9. Limites de texto e formato
- Título: até 100 caracteres. Descrição: até 5.000 caracteres. Fonte: https://support.google.com/youtube/answer/57407?hl=en (regra oficial).
- Vídeos verticais ou quadrados de até 3 minutos são tratados como Shorts. Fonte: https://support.google.com/youtube/answer/16391400?hl=en (regra oficial).

## 10. Vídeo longo: telas finais e capítulos
- Telas finais: o vídeo precisa ter pelo menos 25 segundos. Aparecem nos últimos 5 a 20 segundos, com até 4 elementos em vídeo 16:9. Fonte: https://support.google.com/youtube/answer/6388789?hl=en (regra oficial).
- Capítulos: pelo menos 3 marcações, a primeira em 00:00, cada capítulo com pelo menos 10 segundos. Fonte: https://support.google.com/youtube/answer/9884579?hl=en (regra oficial). A página não menciona Shorts; não sugerir capítulos para Short.

## 11. Aba Posts (comunidade)
- Enquete: até 4 opções, 65 caracteres cada; em enquete de imagem, legendas de 36. Quiz: até 4 respostas de 80 caracteres, uma correta, explicação de até 500. Texto não combina com enquete. Fonte: https://support.google.com/youtube/answer/7124474?hl=en (regra oficial).
- Não disponível para contas supervisionadas nem para canais marcados como "Made for Kids". Fonte: https://support.google.com/youtube/answer/9409631?hl=en (regra oficial).

## 12. Teste A/B de título e miniatura (vídeo longo)
- Até 3 variações; vence a de maior tempo de exibição, não o CTR; teste de até 2 semanas. Só no computador, com recursos avançados. Não vale para Shorts, lives agendadas nem estreias. Mudar título ou miniatura no meio do teste o interrompe. Fonte: https://support.google.com/youtube/answer/16391400?hl=en (regra oficial).

## 13. Recomendação e métricas
- O YouTube diz que a recomendação combina o público e o desempenho do conteúdo (clique, tempo de exibição, engajamento positivo); que qualidade consistente vale mais que volume; e que o horário de publicação não define o alcance de longo prazo. Fonte: https://support.google.com/youtube/answer/16533387?hl=en (regra oficial).
- Intro: a métrica oficial é a % de quem ainda assiste aos 30 segundos. Fonte: https://support.google.com/youtube/answer/9314415?hl=en (regra oficial).
- Permanência em Shorts (stayed to watch): a página oficial diz que é a % de vezes em que o público ficou além dos primeiros segundos, sem dizer quantos. Fonte: https://support.google.com/youtube/answer/12220281?hl=en (regra oficial).
- Gancho de 0 a 3 segundos, limite de 15 a 30 segundos para cumprir a promessa, 55 caracteres de título: heurísticas do gerente, não regras do YouTube.
- Hashtags acima do título (as três primeiras): regra de terceiros, não confirmada. Não conte com isso.

## 14. O que este arquivo não cobre
- Temas sensíveis (saúde, finanças, eleições, conflitos, notícias), privacidade de terceiros e de menores. Quando o conteúdo tocar nesses temas, o gerente marca `atencao` e pede revisão humana.
- Não verificado nesta conferência: strikes de direitos autorais e a regra de cada publisher de jogo.

## 15. Conteúdo: adulto, violência, ódio, assédio, perigo e palavrão
Conferido em 30/11/2026. As páginas 15.1 a 15.7 são Diretrizes da Comunidade (remoção, strike ou restrição de idade). A 15.8 trata só de anúncios. Em todas, a exceção educativa, documental, científica ou artística (EDSA) só vale se o contexto estiver **na imagem ou na fala**; título ou descrição não bastam.

### 15.1 Nudez e conteúdo sexual
- Fonte: https://support.google.com/youtube/answer/2802002?hl=en (regra oficial).
- Proibido: conteúdo explícito feito para gratificação sexual e trechos tirados de conteúdo não pornográfico **para isolar o conteúdo sexual**. Vale também para jogos, animação e música.
- Nudez ou conteúdo sexual que não chega a isso pode receber restrição de idade; linguagem "gráfica ou obscena" pesa.

### 15.2 Violência e conteúdo gráfico
- Fonte: https://support.google.com/youtube/answer/2802008?hl=en (regra oficial).
- Proibido: violência ou gore para chocar, como brigas de rua, acidentes e agressões reais.
- **Jogos:** o YouTube separa violência encenada por pessoas reais de animação e videogame; violência de jogo, com contexto de ficção, não é removida. Short cujo foco é só o gore pode receber restrição de idade.

### 15.3 Discurso de ódio
- Fonte: https://support.google.com/youtube/answer/2801939?hl=en (regra oficial).
- Proibido: promover violência ou ódio contra pessoas por atributo protegido (raça, religião, orientação sexual, idade etc.), inclusive em jogo modificado para isso.

### 15.4 Assédio
- Fonte: https://support.google.com/youtube/answer/2802268?hl=en (regra oficial).
- Proibido: insultos prolongados contra alguém identificável, ameaças, exposição de dados pessoais, zombar da morte ou de ferimento grave de alguém identificável.
- **Lives:** "raid" ou ataque a pessoas identificáveis pelo chat de voz ou mensagens durante a stream; mandar o público ofender nos comentários de outro criador.

### 15.5 Atos perigosos
- Fonte: https://support.google.com/youtube/answer/2801964?hl=en (regra oficial).
- Proibido: incentivar atos perigosos ou ilegais com risco de ferimento grave ou morte, incluindo direção extremamente perigosa; menores bebendo ou usando arma sem supervisão.
- "Não tente fazer isso em casa" não é contexto suficiente.

### 15.6 Palavrão
- Fonte: https://support.google.com/youtube/answer/10072685?hl=en (regra oficial).
- Não é proibição: leva a restrição de idade, e casos explícitos podem levar a remoção ou strike.
- Pesa: palavrão excessivo, palavrão pesado ou termo sexual no título, miniatura ou metadados. Exemplo oficial de risco: **clipe tirado de contexto focado em palavrões** ou compilação deles.

### 15.7 Restrição de idade
- Fonte: https://support.google.com/youtube/answer/2802167?hl=en (regra oficial).
- Vale para conteúdo que não viola as Diretrizes, mas não é adequado a menores. Exemplos oficiais: vídeo focado só na parte mais violenta de um jogo; palavrão pesado no título ou na miniatura.
- Efeito: some para menores e para quem não está logado, não roda na maioria dos sites de terceiros e pode ter anúncio limitado ou nenhum.

### 15.8 Anúncios (diretrizes para anunciantes)
- Fonte: https://support.google.com/youtube/answer/6162278?hl=en (regra oficial; só monetização).
- Valem para vídeo, Short, live, miniatura, título, descrição e tags.
- Palavrão no começo ou na maior parte do vídeo pode tirar os anúncios. No título ou na miniatura: abreviado ou leve ("droga") pode; moderado limita; pesado tira os anúncios.
- Jogos: violência em gameplay sem edição é aceitável; montagem focada em violência gratuita não é. Violência gráfica **nos primeiros 7 segundos ou na miniatura** tira ou limita os anúncios.
- Não lido nesta conferência: a parte final da página (cerca de metade do texto).
```
