---
name: otimizar-youtube
description: Gerente de YouTube: prepara, confere a conformidade e coordena a equipe de cortes para um Short ou vídeo longo do canal configurado em canais/<canal>/identidade.yaml. Use para /otimizar-youtube.
---

# Otimizar YouTube

Delegue ao subagente `youtube-analyst` (o gerente), passando o `PROJETO=` ou o arquivo de corte. Ele:

1. Lê `status.json`, `metadados.json` e `shorts/shorts.json` e decide quais etapas da equipe ainda faltam. Não repete etapas já feitas.
2. Chama, com a ferramenta Agent, só os subagentes necessários, na ordem olheiro → analista → editor → redator → revisor.
3. Faz a checagem de conformidade com `youtube-analyst/politicas_youtube.md` e grava `<nome_do_corte>.youtube_seo.json` e `<nome_do_corte>.youtube_seo.md` ao lado do vídeo, quando há corte envolvido.
4. Entrega o pacote pronto para copiar no YouTube Studio e a lista de pendências, com o responsável por cada uma.

Não aprova, não agenda e não publica. Isso é do usuário, no painel.
