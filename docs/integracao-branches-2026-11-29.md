# Integração das branches — 29/11/2026

A integração reúne a main local, integracao/youtube-instagram-atualizada, feat/instagram-reels, contrib/operacoes-lote-aprovacao-20261129, feat/selecionar-contas-publicacao e as branches remotas main, atualizacao-2026-11-27 e complementos-leone dos repositórios original e fork.

As alterações antes sem commit da publicação em várias contas foram preservadas e salvas no commit 1508bab. A outra pasta adicional continha um merge ainda em conflito de complementos-leone; as mesmas contribuições estão incluídas e resolvidas nesta integração. As cópias de trabalho e as branches de origem foram preservadas.

## Decisões nos conflitos

- A conferência humana, a aprovação expressa, a aceitação registrada de avisos editoriais, o relatório de qualidade e o contexto da live foram preservados junto do agente de revisão e da equipe visual.
- Backup, limpeza confirmada, cache de tradução, medição de tempo humano, versões validadas e recuperação de envios sem data continuam disponíveis.
- A publicação em várias contas usa a identidade e a agenda de cada destino, sem copiar mídia ou credenciais. Trocar os destinos retira a aprovação anterior; conteúdo já aprovado e inalterado segue para agendamento sem pedir outra aprovação.
- O agente preserva comandos em várias linhas, agrupa gancho e tempo do mesmo Short, recusa reedições de vários Shorts antes de aplicar qualquer mudança e verifica a versão capturada antes da consulta à IA.
- A recuperação de resultado incerto identifica a conta, mantendo o mesmo ID remoto e sem iniciar outro upload.

## Limites preservados de forma explícita

Para publicações com várias contas, antecipar publicação pelo botão legado **Publicar agora**, antecipar/cancelar em lote e corrigir textos pela rota legada ficam indisponíveis. Essas ações não identificam a conta de destino. O agendamento normal e o cancelamento individual **Cancelar nesta conta** continuam disponíveis. As ações antigas seguem funcionando nos projetos legados.

A validação usa testes locais, dados temporários e serviços simulados. Não verifica conteúdo audiovisual real, autorização real de criadores nem uploads reais. Nenhuma produção foi aprovada, publicada ou reagendada durante a integração.

## Verificação

- 449 testes da suíte unittest passaram na árvore combinada.
- 27 roteiros de navegador passaram, incluindo conferência, aprovação separada, seleção de contas, recuperação por conta, rascunhos e acessibilidade.
- Cortes: 29/29; plataforma: 20/20.
- Sintaxe JavaScript, ausência de marcadores de conflito e verificação de diferenças sem erros.
