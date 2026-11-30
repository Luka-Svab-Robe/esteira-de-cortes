# Validar todos os vídeos na revisão

Pedido: botão para validar tudo de todos os vídeos na etapa Revisão. Escopo adotado: todos os Shorts da live aberta, que são os vídeos apresentados nessa revisão.

O botão `Validar tudo` registra os seis critérios como conferidos de uma só vez. Não aprova, envia ou agenda. Preserva histórico, responsável e versão. A operação deve conferir todas as versões antes de gravar, sob a guarda do canal. Prévia antiga, edição/publicação ativa ou conjunto diferente recusam o lote inteiro. Rascunhos devem ser salvos ou descartados antes do lote, para não apagar anotações.

Manter visual existente, botão visível no topo, quantidade e escopo claros, retorno de carregamento e erro com foco. Bloquear salvamentos concorrentes no mesmo painel enquanto a ação estiver em andamento. Após sucesso, atualizar os formulários e indicar a quantidade validada.

- [x] Testes de lote com dois Shorts, prévia/conteúdo/conjunto antigos, publicação ativa, propriedade e ausência de publicação/aprovação.
- [x] Operação de lote em `esteira/revisao_humana.py` e rota protegida no painel.
- [x] Botão e atualização dos formulários em `painel/static/js/revisao_humana.js`, integrado em `projetos.js`.
- [x] Navegador em 360/1280 px: salvar todos, erro/retentativa, rascunhos, bloqueio durante envio e leitura sem permissão para editar.
- [x] Regressões, documentação, revisão independente e disponibilização do painel quando não houver operações ativas.

Base: árvore atual, preservando os arquivos do ensaio de backup da tarefa anterior. Nenhuma conta, aprovação, envio ou agenda real nos testes. O pedido autoriza implementar o botão; não autoriza o agente a usá-lo nos dados reais.

## Resultado

Concluído em 29/11/2026: **265 testes unittest** passaram, incluindo cinco novos testes da validação coletiva. O teste novo de navegador passou em 360/1280 px, incluindo resposta atrasada após reabrir a revisão; os roteiros existentes de revisão e rascunhos também passaram. A revisão independente não encontrou achado acionável. Sintaxe JavaScript e `git diff --check` passaram.

O painel foi reiniciado após verificar ausência de produção, edição, envio e autorização YouTube em andamento. A tentativa Instagram persistida não é removida pelo reinício. Saúde, código servido do botão, nova rota (GET recusado com HTTP 405, sem executar mutação) e versão `cortes-v9` do cache foram conferidos em `http://127.0.0.1:8765/`. Nenhum vídeo real foi conferido, aprovado ou enviado. Alterações mantidas na árvore atual, sem commit/push.
