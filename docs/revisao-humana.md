# Conferência humana dos Shorts

Na etapa **Revisão**, cada Short tem um player e seis critérios: contexto, fidelidade da fala e do gancho, permissão e música, legenda, enquadramento e áudio. A checagem automática continua cuidando dos requisitos técnicos; ela não declara que o conteúdo está correto ou autorizado.

Para cada critério, escolha **Ainda não conferi**, **Conferido**, **Precisa corrigir** ou **Rejeitar**. Descreva o motivo quando pedir correção ou rejeição. **Salvar conferência** registra o veredito e retira a aprovação anterior do projeto; não aprova, envia ou agenda. Assista ao começo, meio e fim, confira nomes e sincronismo, e compare o gancho com a fala original.

Para conferir o lote de uma vez, use **Validar tudo**, no topo da etapa Revisão. Ele marca os seis critérios de **todos os vídeos da live aberta** como conferidos e salva o conjunto, com responsável e versão. O botão não aprova nem publica. As conferências anteriores permanecem no histórico. Se houver rascunhos, salve ou descarte as anotações antes de usar o botão. Durante o salvamento, os formulários ficam bloqueados; se qualquer vídeo ou texto mudou desde a prévia, o lote inteiro é recusado e você deve reabrir a revisão.

Para dar a decisão final sobre os Shorts selecionados, use **Aprovar**, na própria Revisão. O botão passa a **Aprovado** e conserva essa indicação após recarregar a página ou ocorrer um erro no envio. Essa ação aceita os avisos editoriais de texto, tradução e legenda da versão exibida, com responsável e data; os avisos continuam visíveis para consulta. Não inicia o envio nem autoriza o worker a fazê-lo: depois use **Publicar → Agendar**. A live aprovada continua no Painel até iniciar a publicação. O botão existente **Aprovar e agendar**, em Publicar, também registra essa decisão expressa e inicia o agendamento.

Mudança no vídeo, texto, legenda, seleção ou destino exige nova aprovação. Direitos rejeitados na conferência, fonte não autorizada, arquivo ausente, edição pendente, versão antiga, restrições das plataformas e proteção contra envios duplicados continuam bloqueando a operação. Conferências já salvas e **Validar tudo** não ganham esse aceite editorial retroativamente; a automação também não aceita os avisos por conta própria.

Após registrar um checklist, um Short selecionado só pode ser aprovado quando todos os critérios estiverem conferidos na mesma versão. Mudança de vídeo ou texto exige nova conferência; o histórico anterior permanece em `revisao_humana.json`, com responsável, data, versão e motivo. Um Short desmarcado não impede aprovar os demais. A ausência de checklist em projetos anteriores conserva o fluxo existente, mas aparece como aviso; esta compatibilidade não comprova que houve revisão humana.

O formulário recebe o player, título, descrição e identificação do conteúdo do mesmo relatório. Ao salvar, o servidor confere essa identificação imutável por Short, incluindo os textos finais com hashtags e convite do canal. Uma alteração nesses padrões não recebe a conferência dada à versão anterior. A atualização de outro formulário também não transfere uma conferência para conteúdo diferente.

O rascunho da conferência é separado por conta/projeto/Short, nesta aba do navegador. Trocar etapa conserva os valores. Um rascunho de outra versão fica separado e precisa ser descartado antes de preencher a nova conferência. Resposta de salvamento não apaga anotação escrita depois do envio. Durante uma edição ou publicação ativa, o formulário fica indisponível; é preciso aguardar a edição ou concluir o cancelamento antes de alterar o veredito.

Esta entrega não substitui revisão bilíngue quando necessária, não comprova direitos pela API e não conclui o piloto audiovisual do B08. O piloto continua dependendo de trechos autorizados e avaliação humana real.

## Conferência posterior (piloto B08, 02/12/2026)

A conferência acima fica bloqueada quando o projeto já tem envios no YouTube, porque ela libera a aprovação. Para o piloto de qualidade conferir Shorts que já foram ao YouTube (agendados, publicados ou retirados, inclusive os que passaram pelo "Validar tudo"), a aba **Agendados** tem, em cada Short, **"Conferir este Short (piloto)"**: player, os mesmos seis critérios e o motivo obrigatório para correção ou rejeição.

- Fica em `revisao_posterior.json`, ligada ao ID do YouTube e à versão enviada. Se o envio mudar (outro ID), a conferência aparece como "Conferir de novo".
- Não muda aprovação, estado do projeto, agenda nem vídeo. Problema num Short que ainda está no YouTube mostra a sugestão de usar "Tirar da agenda", que continua sendo uma ação da pessoa.
- Rota `PUT /api/agenda/{canal}/{pasta}/{indice}/conferencia-posterior`, com a mesma guarda de canal das outras ações da agenda.
- O relatório `qualidade --canal C` usa a conferência posterior quando ela é a mais recente: o Short deixa de contar como "Validar tudo" e passa a contar como conferido Short a Short (`conferencias_posteriores`). O tempo gasto nela entra no tempo humano da live.

Verificação: seis testes unittest (sem mudar aprovação/estado/agenda, sugestão só para Short ainda no YouTube, validações, conferência desatualizada quando o ID muda, relatório trocando o lote pela posterior, rota com 400/409) e o roteiro Chromium `teste_interface_conferencia_posterior.py` (publicado e retirado, rascunho preservado na atualização periódica, erro com foco, sugestão de retirar, PUT com o cabeçalho do painel, auditoria de acessibilidade em 360/1280 px).
