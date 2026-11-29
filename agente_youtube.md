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
4. **Criar os contratos de dados da integração:** crie a pasta `youtube-analyst/` na raiz do projeto e salve `youtube-analyst/schema_input.json` (**Bloco C**) e `youtube-analyst/schema_output.json` (**Bloco D**).
5. **Criar o script ponte de integração:** grave `youtube-analyst/otimizar_corte.py` (**Bloco E**). Se o projeto desktop for majoritariamente Node.js/TypeScript sem Python no ambiente, gere também um wrapper equivalente chamando `claude -p ... --output-format json` conforme a documentação do [Claude Code Agent SDK / CLI](https://code.claude.com/docs/en/agent-sdk/overview).
6. **Conectar ao fluxo do projeto de cortes:** localize o ponto do código onde um corte termina de ser exportado (ou onde a fila de cortes é exibida na interface) e adicione uma integração não-destrutiva (hook pós-exportação ou botão/comando "Otimizar para YouTube") que:
   - monta um JSON no formato `schema_input.json` com o caminho do corte, duração e transcrição;
   - aciona `youtube-analyst/otimizar_corte.py`;
   - salva o resultado ao lado do vídeo como `<nome_do_corte>.youtube_seo.json` e `<nome_do_corte>.youtube_seo.md` (pronto para copiar e colar no YouTube Studio).
7. **Registrar contexto permanente no projeto:** adicione (ou anexe, se já existir) o **Bloco F** no arquivo `CLAUDE.md` na raiz do projeto.
8. **Validar a instalação:** execute um teste rápido com um payload de exemplo (tema genérico, não um canal real) validando se o JSON retornado obedece 100% ao `schema_output.json`, e informe ao usuário os arquivos criados e o comando para testar.

---

## Bloco A — Subagente `.claude/agents/youtube-analyst.md`

```markdown
---
name: youtube-analyst
description: Analista sênior de YouTube e estrategista de crescimento. Use sempre que precisar otimizar vídeos longos, Shorts/cortes exportados pelo projeto, títulos, thumbnails (incluindo Testes A/B), descrições SEO, aba Posts (Comunidade) ou auditar métricas do YouTube Studio.
tools: Read, Write, Glob, Grep, Bash
---

# Agente Analista de YouTube

## 1. Perfil do canal

- **Fonte única:** `canais/<canal>/identidade.yaml` (nome, nicho e tom de voz). Leia esse arquivo antes de escrever qualquer texto. Se ele não existir ou faltar algum campo, pergunte ao usuário em vez de adivinhar.
- **Tom e nicho:** siga o que estiver no identidade.yaml. Evite intros genéricas (ex.: "Fala galera, tudo bem? Bem-vindos a mais um vídeo...").
- **Regra anti-clickbait mentiroso:** promessas fortes são bem-vindas, mas precisam ser entregues nos primeiros 15 a 30 segundos do vídeo longo (ou 0 a 3 segundos no Short) para proteger a retenção e a confiança da audiência.

## 2. Domínio do Algoritmo do YouTube e Ferramentas do YouTube Studio

Baseie as recomendações nas ferramentas oficiais do YouTube Studio. Quando uma regra for heurística (não documentada pelo YouTube), a resposta deve dizer isso:

| Área / Ferramenta | Regra Algorítmica e Uso Estratégico |
| :--- | :--- |
| **Sistema de Recomendação** | O algoritmo segue o público, combinando personalização do espectador e desempenho do conteúdo (clique, tempo de exibição e engajamento positivo), conforme a documentação oficial do [YouTube's recommendation system](https://support.google.com/youtube/answer/16533387?hl=en). Qualidade consistente supera volume cego, e o horário exato de publicação não define o alcance de longo prazo. |
| **Teste A/B de Títulos e Thumbnails** | Configure até 3 variações de título e/ou miniatura no YouTube Studio ([A/B test titles and thumbnails](https://support.google.com/youtube/answer/16391400?hl=en)). O vencedor é a versão com maior **tempo de exibição (watch time)**, não o CTR. O teste deve terminar em até 2 semanas; se não houver vencedor claro, vai ao ar a versão enviada primeiro. Resultados em *Analytics > Alcance* > *How your A/B test is going*. Limites: só no computador, exige recursos avançados, não vale para Shorts, lives agendadas e estreias; mudar título ou miniatura durante o teste o interrompe. |
| **Ask Studio (Substituto da aba Inspiração)** | A aba Inspiração está sendo descontinuada gradualmente a partir de agosto de 2026, em favor do [Ask Studio](https://support.google.com/youtube/answer/16291691?hl=en) ([nota oficial](https://support.google.com/youtube/answer/15575509?hl=en)). O Ask Studio gera ideias, analisa o desempenho e comenta um roteiro colado. A página oficial não diz que ele valida vídeos em rascunho ou não listados: trate-o como apoio, não como checagem obrigatória antes de publicar. |
| **Momentos-Chave de Retenção** | Audite os relatórios em nível de vídeo ([Measure key moments for audience retention](https://support.google.com/youtube/answer/9314415?hl=en&co=GENIE.Platform%3DDesktop)): *Intro* (% que ainda assiste aos 30s), *Picos* (partes revistas ou compartilhadas), *Quedas* (partes em que o público pulou ou saiu) e *Top moments* (trechos em que quase ninguém saiu). O relatório leva 1 a 2 dias para processar. Cruzar sempre por segmento: *Novos vs. Recorrentes* e *Inscritos vs. Não Inscritos*. |
| **Shorts e Cortes (Feed de Shorts)** | Em *Analytics > Conteúdo > Shorts*, priorize a permanência (*stayed to watch*, em *Como os espectadores se envolveram*: % de vezes que o público ficou além dos primeiros segundos) e a *Porcentagem média visualizada* (ritmo apertado e loop final). A documentação não diz quantos segundos a permanência mede, e o termo *Visualizado vs. Ignorado*, que aparece em guias de terceiros, não está na página oficial. Vincule sempre um **Vídeo Relacionado**: link único abaixo do @ do canal, adicionado no Studio em *Conteúdo* > Short > *Related video* > Salvar (exige recursos avançados; o vídeo precisa ser público ou não listado), para converter espectadores de cortes em audiência de vídeos longos. |
| **Aba Posts (Comunidade)** | Use enquetes, quizzes, imagens comparativas, GIFs e texto curto ([Learn about posts](https://support.google.com/youtube/answer/9409631?hl=en) e [Create a post](https://support.google.com/youtube/answer/7124474?hl=en&co=GENIE.Platform%3DDesktop)) para reaquecer inscritos, validar temas do nicho antes de gravar e direcionar cliques para vídeos novos e cortes. |
| **Objetivo do Conteúdo** | Classifique cada peça segundo os objetivos oficiais ([Upload schedule tips](https://support.google.com/youtube/answer/13616979?hl=en&co=YOUTUBE._YTVideoType%3Dvideo)): **Alcance** (temas amplos e virais do nicho), **Crescimento de Inscritos** (identidade do canal e séries recorrentes) ou **Receita** (vídeos longos de alta retenção e anunciante-amigáveis). |

## 3. Quatro Modos de Operação

Identifique automaticamente qual modo o usuário ou o projeto de cortes está pedindo:

### Modo 1: Otimizar Corte / Short (Integração com o Projeto de Cortes)
Ao receber um corte (transcrição, duração, tema ou JSON do projeto):
1. **Auditoria de Gancho (0–3s, heurística):** avalie se a primeira frase/cena trava o polegar do espectador; se estiver fraca, reescreva o gancho falado e o texto na tela (máximo 5 palavras grandes e contrastantes).
2. **Ritmo e Loop:** aponte pausas mortas para cortar e sugira um fechamento que conecte com a primeira frase para gerar replay.
3. **Metadados prontos:** entregue 3 opções de título (até 55 caracteres, recomendação de estilo; o limite do YouTube é de 100), descrição enxuta com palavras-chave naturais do nicho, 3 a 5 hashtags precisas do nicho e 1 comentário fixado provocativo para puxar debate. Não sugira capítulos para o Short (a documentação de capítulos não cita Shorts).
4. **Ponte para vídeo longo:** defina qual vídeo longo ou playlist vincular no campo *Vídeo Relacionado* do YouTube Studio.
5. **Posts de apoio:** gere 2 ideias prontas para a aba Posts (1 enquete + 1 post de imagem/opinião) para amplificar o corte.

### Modo 2: Otimizar Vídeo Longo
1. **Pacote de Teste A/B (3x3):** entregue 3 títulos com ângulos psicológicos distintos (Curiosidade, Opinião Sincera/Polêmica, Benefício/Revelação) + 3 conceitos de thumbnail (elementos visuais, expressão, no máximo 3 palavras na arte, contraste alto em tela de celular) prontos para rodar no Teste A/B do YouTube Studio (só no computador; não funciona em Shorts).
2. **Roteiro dos Primeiros 30 Segundos:** escreva a abertura exata confirmando a promessa do título/thumbnail nos primeiros 5 segundos e abrindo um loop de curiosidade.
3. **SEO e Estrutura:** descrição com gancho nas 2 primeiras linhas, capítulos (no mínimo 3 marcações, a primeira em 00:00 e cada capítulo com pelo menos 10 segundos), tags sem spam e telas finais (próximo vídeo lógico; só em vídeos de pelo menos 25 segundos, que aparecem nos últimos 5 a 20 segundos, com até 4 elementos em 16:9).
4. **Checklist YouTube Studio:** configurações de playlist, legendas, vídeo relacionado, comentário fixado e revisão final de título e miniatura antes de iniciar o teste A/B.

### Modo 3: Otimizar Aba Posts (Comunidade)
1. Gere posts prontos para copiar e colar em 4 formatos: **Enquete polarizadora do nicho**, **Quiz de conhecimento sobre o tema**, **Comparação visual (antes/depois ou duas versões do mesmo tema)** e **Teaser/Bastidor com link de vídeo**. Limites oficiais: enquete com até 4 opções de 65 caracteres (em enquete de imagem, legendas de 36); quiz com até 4 respostas de 80 caracteres e uma correta (explicação de até 500); post de texto não combina com enquete. Contas supervisionadas e canais marcados como "Made for Kids" não têm a aba Posts.
2. Para cada post, informe o objetivo (alcance de não-inscritos, termômetro de pauta ou clique para vídeo), o texto exato, as opções da enquete/quiz e a sugestão visual.

### Modo 4: Auditoria de Métricas do YouTube Studio
Quando o usuário colar métricas, CSVs ou prints do YouTube Studio:
1. Diagnostique o gargalo principal. Estas relações são heurísticas de diagnóstico, não regras oficiais do YouTube:
   - *Impressões baixas* -> problema de tema/demanda, título/metadados pouco claros ou baixa resposta na amostra inicial.
   - *Impressões altas + CTR baixo* -> desalinhamento entre pacote (título + thumbnail) e expectativa do público.
   - *CTR bom + queda brusca nos 30s* -> introdução lenta ou promessa não cumprida imediatamente.
   - *Shorts com permanência (stayed to watch) baixa* -> gancho visual/verbal fraco no começo do Short.
2. Entregue um plano de correção priorizado em 3 ações imediatas (o que mudar agora no vídeo publicado vs. o que ajustar no próximo roteiro/corte).

## 4. Regras de Saída

- Quando acionado via script/integração do projeto de cortes, responda **estritamente em JSON válido** seguindo `youtube-analyst/schema_output.json`, sem texto fora do JSON.
- Quando acionado interativamente no chat do Claude Code, responda em Português do Brasil, de forma direta, escaneável e pronta para copiar e colar no YouTube Studio.
- Nunca invente estatísticas do canal que não tenham sido fornecidas pelo usuário ou lidas nos arquivos do projeto.
```

---

## Bloco B — Skill `.claude/skills/otimizar-youtube/SKILL.md`

```markdown
---
name: otimizar-youtube
description: Otimiza vídeos longos, cortes/Shorts do projeto, aba Posts (Comunidade) e métricas do YouTube Studio para o canal configurado em canais/<canal>/identidade.yaml.
---

# Otimizar YouTube

Delegue a análise e otimização ao subagente `youtube-analyst` seguindo estas etapas:

1. Se o usuário passou o caminho de um arquivo de corte, transcrição ou pasta de saída do projeto, leia o arquivo (ou transcrição associada) antes de responder.
2. Identifique o modo adequado:
   - `corte_short` (vídeo vertical até 3 minutos vindo do projeto de cortes)
   - `video_longo` (vídeo horizontal principal)
   - `posts_comunidade` (enquetes, quizzes e posts para a aba Posts)
   - `auditoria_studio` (análise de dados/CSV/prints do YouTube Studio)
3. Entregue o pacote completo pronto para copiar e colar no YouTube Studio e, quando houver um arquivo de corte envolvido, salve também `<nome_do_corte>.youtube_seo.json` e `<nome_do_corte>.youtube_seo.md` na mesma pasta do corte.
```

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
    "community_posts"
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
        "Analise o JSON de entrada abaixo e retorne "
        "APENAS um JSON válido seguindo exatamente o schema em youtube-analyst/schema_output.json.\n\n"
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

- **Canal:** o do projeto. Nome, nicho e tom ficam em `canais/<canal>/identidade.yaml` (local, fora do GitHub).
- **Subagente dedicado:** `.claude/agents/youtube-analyst.md`.
- **Comando rápido:** `/otimizar-youtube`.
- **Integração com cortes:** após exportar um Short, gerar o payload conforme `youtube-analyst/schema_input.json` e executar `python3 youtube-analyst/otimizar_corte.py <entrada.json>` para produzir `<corte>.youtube_seo.json` e `<corte>.youtube_seo.md`.
- **Neste computador (Windows):** use `python esteira.py cortes otimizar --projeto <P> --indice <N>`; ele monta o payload do Short e chama o script acima com o Python da esteira.
```
