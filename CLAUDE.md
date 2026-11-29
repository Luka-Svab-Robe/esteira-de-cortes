# Esteira Canal Dark — instruções para o Claude Code

Este projeto é operado por você a partir de pedidos em linguagem natural do usuário.
O manual completo (cenários, comandos, regras e solução de problemas) está em AGENTS.md:

@AGENTS.md

Lembretes rápidos:
- Responda sempre em português do Brasil; o usuário não digita comandos — você executa.
- Comece cada sessão com `python esteira.py diagnostico --rapido`.
- Sem chave de LLM no `.env`, produza com `--modo-agente` e escreva você mesmo o roteiro.
- Nunca aprove/publique sem o usuário pedir explicitamente ou aprovar no painel.

## Agente Analista de YouTube

- **Canal:** o do projeto. Nome, nicho e tom ficam em `canais/<canal>/identidade.yaml` (local, fora do GitHub).
- **Subagente dedicado:** `.claude/agents/youtube-analyst.md`.
- **Comando rápido:** `/otimizar-youtube`.
- **Integração com cortes:** após exportar um Short, gerar o payload conforme `youtube-analyst/schema_input.json` e executar `python3 youtube-analyst/otimizar_corte.py <entrada.json>` para produzir `<corte>.youtube_seo.json` e `<corte>.youtube_seo.md`.
- **Neste computador (Windows):** use `python esteira.py cortes otimizar --projeto <P> --indice <N>`; ele monta o payload do Short e chama o script acima com o Python da esteira.
