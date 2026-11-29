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
