# Rodada prioritária de correções

Objetivo: corrigir os bloqueios e riscos mais importantes identificados na avaliação, reunir os ajustes de áudio/erros já feitos e gerar um commit local para novos testes.

Base: docs/relatorio-melhorias.md e docs/backlog-melhorias.md; revisão inicial dd848ef.

Arquitetura: manter CLI, painel, JSON e SQLite. Acrescentar coordenação local e validações, sem reescrita. Trabalhar na instalação atual para preservar ambiente e correções anteriores.

## Restrições

- Nenhuma publicação, aprovação ou consulta à conta real do YouTube nos testes.
- Não ler ou incluir segredos, canais, contas ou projetos no commit.
- Preservar alterações já existentes e arquivos de mídia do usuário.
- Um commit final da rodada; sem push.
- Corridas/resultado incerto de upload não podem ser declarados resolvidos sem testes correspondentes.

## Tarefas

- [ ] Fontes e janelas: regressões para colisão de nome/plataforma e heatmap negativo; IDs estáveis e recorte de intervalos.
- [ ] Publicação: exclusão compartilhada entre processos para publicação/cancelamento; recusar cancelamento concorrente; proteger Shorts com ID ativo contra edição; checar restrições antes do limite de pendências.
- [ ] Windows e instalação: encerrar conexões/logs, impedir sucesso falso do instalador e validar suítes offline.
- [ ] Retomada: não apagar saídas do lote, gravar manifesto por Short, reutilizar resultados compatíveis e trocar vídeo somente após render íntegro.
- [ ] Painel: preservar erro e detalhes, atualizar prévia sem perder textos, expor recuperação de falha de publicação.
- [ ] Verificação: regressões novas, suítes existentes, navegador, revisão independente, diagnóstico, commit e reinício seguro do painel.

## Critérios de aceitação

- Mesmo nome não transfere autorização entre IDs ou plataformas.
- Intervalo fora da janela não pontua nem causa IndexError.
- Publicação e cancelamento não executam simultaneamente no mesmo canal; cancelamento concorrente explica que precisa aguardar.
- Arquivo/metadados enviados não são silenciosamente substituídos por uma versão local.
- Falha no meio do lote preserva os Shorts concluídos e permite retomada.
- Testes temporários encerram sem erros de remoção no Windows.
- Erros permanecem visíveis com foco/rascunho e detalhes abertos.
- Commit contém somente código, testes e documentação selecionada da rodada.

## Pendências deliberadas

Não prometer exatamente um upload após queda entre aceite remoto e persistência local. Sessões duráveis de upload/reconciliação completa, qualidade editorial medida, tradução garantida e importação de arquivo local continuam fora desta rodada.
