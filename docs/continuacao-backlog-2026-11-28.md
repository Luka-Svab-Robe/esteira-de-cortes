# Continuação do backlog — recuperação e vigia

Referência: [backlog aprovado](backlog-melhorias.md), principalmente B03/B04, e [execução anterior](execucao-backlog.md). Base desta continuação: `200d4cd`, árvore limpa. Execução na árvore solicitada pelo usuário; commits por evolução e testes locais simples.

## Plano desta continuação

1. Oferecer reconciliação assistida de envio incerto: listar pendências locais, consultar ID informado e exigir confirmação da tentativa e do retrato consultado. Validar canal remoto, evitar ID atribuído a outro envio e conservar histórico. Confirmar somente registra o resultado local; não aprova, envia ou altera o vídeo no YouTube. Resultado resolvido volta para revisão, ou mantém cancelamento pendente.
2. Expor vigia independente do painel por comando e agendamento opcional. Pausar produção não pausa a consulta dos agendados. Registrar falhas e conservar a última consulta válida. Testar agendamento com subprocessos substituídos, sem instalar tarefa real.
3. Avançar outras pendências do backlog conforme capacidade, registrando escopo e evidências antes de cada commit.

Próximo incremento escolhido: expor a reconciliação no painel (B03/B07), com lista local, consulta do ID/link, conferência humana explícita e associação. Reutilizar a guarda e a confirmação da primeira entrega; manter os controles e cores existentes. Testar isolamento da rota e fluxo DOM em tela estreita, sem API real. Isso atende à recuperação sem exigir terminal do usuário.

Incremento seguinte B04: adquirir o worker atomicamente usando a coordenação de arquivo existente, em arquivo permanente separado da marca `.worker.lock`. A marca continua indicando trabalho ao inventário de espaço. Não considerar um trabalho morto apenas porque passou de seis horas; queda do processo libera a trava pelo sistema operacional. Cobrir a janela antes da gravação da marca e falha nessa gravação com testes locais.

Incremento B08: checklist humano de contexto, fidelidade, direitos, legibilidade, enquadramento e áudio por Short, vinculado à versão. Registrar conferência não aprova nem publica. Correção, rejeição, checklist incompleto ou versão alterada bloqueiam a aprovação desse Short até nova conferência. Compatibilidade: projetos sem registro conservam o fluxo atual, com aviso de que a checagem técnica não substitui revisão humana. Registrar um checklist retira aprovação anterior. O piloto audiovisual continua dependendo de amostras autorizadas.

## Verificação e limites

- Dados temporários e YouTube falso; nenhum canal, conta, credencial ou agendamento real será alterado nos testes.
- Testes de regressão falham antes da implementação e passam depois. Reexecutar as suítes locais afetadas.
- Conferir falha de consulta, canal incorreto, confirmação antiga, queda durante persistência, cancelamento pendente e concorrência.
- Reconciliação não comprova igualdade audiovisual pela API; exige conferência humana do vídeo e da versão. Não haverá botão para simplesmente apagar uma intenção e tentar novo upload.
- Revisão independente ao final dos incrementos; correções relevantes terão testes próprios.

## Registro

- Preparação: diagnóstico rápido sem falhas obrigatórias. Avisos opcionais de voz, IA, bancos de mídia e conexão YouTube conservados. Nenhuma instalação ou chamada paga.
- Decisão: manter a árvore e a branch atuais, conforme pedido de continuar e commitar o trabalho existente; não criar worktree.
- B03/B04: reconciliação assistida disponível pela entrada pública, com consulta e confirmação separadas. Doze testes sintéticos passam, mais 40 testes existentes de publicação. A regressão de segundo ID no mesmo índice foi reproduzida e corrigida. Ajuda do comando e `git diff --check` passaram. Procedimento em [reconciliacao-envios.md](reconciliacao-envios.md). A evidência não inclui conta real nem comparação audiovisual automática.
- B04: [vigia independente do painel](vigia-agendados.md) com ciclo por canal, retorno de falha, saída JSON separada dos logs e agendamento opcional de dez minutos. Configuração separada da produção, janela oculta no Windows e remoção do LaunchAgent ao pausar. Nove testes novos passam; suíte conjunta de 169 testes passou em 18,4 s. Agendadores simulados nos três sistemas; nenhuma tarefa real instalada. Ativação automática ao publicar e ensaio em outras plataformas permanecem fora desta entrega.
- B03/B07: formulário de recuperação na etapa Publicar, também durante cancelamento pendente. Link ou ID, canal do projeto, confirmação explícita do conteúdo, descarte da consulta ao trocar campos, mensagem de erro com foco e recuperação sem terminal. Rotas respeitam acesso ao projeto e não devolvem mensagens privadas do fornecedor. Quinze testes de reconciliação/API passaram; suíte conjunta 172/172, plataforma 19/19 e três roteiros DOM (recuperação, erros e rascunhos) passaram. Recuperação foi conferida em 360 e 1280 px e JavaScript passou na sintaxe. A primeira execução direta da plataforma esbarrou na codificação cp1252 do console; a execução completa com `-X utf8` passou sem exceção final.
- B04: aquisição atômica do worker, com trava do sistema operacional separada da marca de inventário. Foram reproduzidos dois workers entrando antes da gravação da marca e um trabalho vivo sendo considerado expirado após oito horas. Ambos foram corrigidos. Três testes novos passam, incluindo queda de processo e falha ao gravar a marca; suíte conjunta 175/175 em 19,2 s. Idade e PID não liberam mais um trabalho ainda vivo. A marca antiga de processo morto é substituída após adquirir a trava; processos antigos, iniciados com código anterior à mudança, devem terminar antes da atualização.
- B06: corrigida a causa da execução direta falhar ao imprimir símbolos em console cp1252. As duas suítes originais preparam o console, e a conexão SQLite aberta diretamente no teste de cifra é encerrada explicitamente, inclusive em erro. Execução direta sem `-X utf8`: plataforma 19/19 e cortes 28/28, ambas com retorno zero e sem exceção de limpeza. Não foi preciso instalar dependências nem forçar coleta de lixo.
- B08: [conferência humana por Short](revisao-humana.md), com seis critérios, motivo, responsável e histórico por versão. Correção, rejeição, checklist incompleto e revisão antiga bloqueiam aprovação/envio; registrar uma conferência não aprova. Legados sem checklist conservam o fluxo com aviso. Sete testes novos passam e a suíte conjunta passou 182/182. O roteiro DOM em 360 px cobre rascunho entre etapas, anotação durante resposta suspensa, salvamento e ausência de publicação; a liberação indevida de um segundo pedido durante digitação foi reproduzida e corrigida. O piloto e a inspeção audiovisual real continuam pendentes.
