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
