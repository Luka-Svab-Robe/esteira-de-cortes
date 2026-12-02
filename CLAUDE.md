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

- **Gerente:** o subagente `youtube-analyst` (`.claude/agents/youtube-analyst.md`) confere a conformidade com as regras do YouTube antes da aprovação (conteúdo adulto, violência, ódio, assédio, perigo, palavrão, direitos, música, IA, patrocínio) e diz quem resolve cada pendência. Ele não aprova nem agenda.
- **Coordenação:** subagente não chama subagente no Claude Code. Quem coordena é a conversa principal, pelo `/otimizar-youtube`: olheiro → analista → editor → redator → revisor → gerente, e volta ao responsável quando o gerente aponta pendência. Cada agente termina com um bloco `PASSAGEM` (PROJETO, ETAPA, FEITO, PENDENCIAS, PROXIMO).
- **Regras conferidas:** `youtube-analyst/politicas_youtube.md` (com a data da conferência e as fontes oficiais).
- **Comando rápido:** `/otimizar-youtube`.
- **Canal:** o do projeto. Nome, nicho e tom ficam em `canais/<canal>/identidade.yaml` (local, fora do GitHub).
- **Integração com cortes:** após exportar um Short, gerar o payload conforme `youtube-analyst/schema_input.json` (com o campo `fatos`) e executar `python3 youtube-analyst/otimizar_corte.py <entrada.json>` para produzir `<corte>.youtube_seo.json` e `<corte>.youtube_seo.md`.
- **Neste computador (Windows):** use `python esteira.py cortes otimizar --projeto <P> --indice <N>`; ele monta o payload do Short, inclui os fatos do projeto e chama o script acima com o Python da esteira.
