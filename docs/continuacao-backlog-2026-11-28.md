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
- B03: corrigida a integração da reconciliação com a aprovação explícita. A guarda anterior exigia aprovação já existente para aprovar novamente um lote com ID, impedindo a saída da revisão após descobrir o resultado perdido. Agora a aprovação humana verifica a compatibilidade de todos os IDs duráveis com as versões atuais; a publicação continua exigindo aprovação. Duas regressões reproduzidas e corrigidas: retomar a mesma versão sem upload extra e recusar outra versão com o ID antigo. Dezessete testes de reconciliação passam.

## Revisão independente e correções

A revisão independente de `200d4cd..3ff3b25` encontrou seis problemas importantes. Todos tiveram reprodução antes da correção nesta rodada:

1. Mesmo ID confirmado simultaneamente por dois canais locais: a gravação e a checagem final agora usam guarda compartilhada entre canais.
2. Checklist atribuído a conteúdo não visto: o formulário mantém a identificação imutável do conteúdo por Short, e o servidor a compara com os bytes e textos finais. Relatório, player e prévia são montados sob a guarda do canal; o formulário usa vídeo e textos desse relatório. Alterar hashtags/convite do canal exige nova conferência.
3. ID sem data quebrava o fim do envio: a retomada conserva revisão com mensagem explícita antes de qualquer novo upload, sem inventar data ou marcar publicação concluída.
4. Nome de vigia coincidia com worker de outro canal: o agendamento usa `vigia@C`, fora do domínio dos IDs de canais. Regressão nos três agendadores simulados comprova que o worker `vigia-teste` permanece intacto ao ativar a vigia de `teste`. Registros antigos ambíguos são recusados para conferência, sem remoção automática.
5. Falha ao salvar ID ocultava a recuperação: o estado continua incerto até a gravação durável. Retomada local e repetição da confirmação com ID já salvo completam a transição para revisão sem novo envio.
6. Resposta de formulário desmontado apagava novo rascunho: o retorno faz somente a limpeza condicional dos valores enviados e não volta a gravar controles antigos; o cenário de troca de etapa com resposta suspensa e nova anotação foi reproduzido e corrigido.

Não houve nova revisão por subagente após os ajustes; a verificação das correções usa as regressões e a suíte conjunta. A revisão excluiu instalação real nos três sistemas, comparação audiovisual com amostras autorizadas, piloto bilíngue e restauração de backup, pois dependem de etapas próprias ainda abertas. Nenhum desses limites equivale a uma validação concluída.

Verificação final após as correções: **192/192 testes unittest** em 18,5 s; **cortes 28/28** e **plataforma 19/19**, com execução direta no Windows; **nove roteiros de navegador** (automação, erros, legenda, momentos, textos, vídeo, YouTube, reconciliação e revisão humana); sintaxe dos JavaScripts e `git diff --check` sem erros. Reconciliação cobriu 360 e 1280 px; checklist humano foi exercitado em 360 px. Dados e fornecedores dos testes são sintéticos; nenhum agendamento real, canal, conta, vídeo, segredo ou serviço pago foi alterado. Trabalho mantido na branch `main`, conforme pedido de continuar a árvore e commitar cada evolução.

## Próxima retomada

Continuar B10 com ensaio isolado de backup/restauração e política de chave de cifra, sem copiar segredos reais; B06 com instalação limpa e atualização/reversão; B01 com reconfirmação assistida dos cadastros antigos ambíguos; B08 com piloto audiovisual autorizado. A vigia independente é opcional e ainda não é ativada automaticamente ao publicar. Atualização remota de textos mantendo o ID e aplicação de nova agenda a um envio encontrado sem data continuam fora da entrega atual. As caixas da auditoria original permanecem preservadas.

## Continuação — 29/11/2026: ensaio de recuperação B10

Retomada na branch `integracao/youtube-instagram-atualizada`, base `ea3aa0e`, árvore inicialmente limpa e diagnóstico rápido sem falhas obrigatórias. O [plano](superpowers/plans/2026-11-29-ensaio-recuperacao.md) detalha o incremento já previsto: [ensaio isolado de recuperação](recuperacao-dados.md), com cópia de SQLite pela API de backup, manifesto de integridade, restauração em pasta nova e chave separada. O comando `python esteira.py backup ensaiar` trabalha exclusivamente com dados fictícios e remove os temporários depois. Não é um backup operacional da instalação ativa.

As demais pendências da próxima retomada permanecem abertas; esta entrega não conclui o B10 integral, não ensaia OAuth real nem restaura uma estação completa.

Verificação: **260/260 testes unittest**, **cortes 29/29** e **plataforma 20/20**. Os 16 testes específicos de backup passaram sem casos ignorados, incluindo WAL aberto, recuperação pelo código de contas, nomes 8.3, fluxos NTFS e junção real. A revisão independente identificou três problemas de exclusão de segredos e compatibilidade; regressões reproduziram os casos antes das correções e a rechecagem do revisor confirmou todos resolvidos, sem achado importante residual neste escopo. CLI em texto/JSON, compilação dos módulos e `git diff --check` passaram. Não houve mudança de conta, mídia, credencial, aprovação, envio ou agenda real; trabalho permanece na árvore atual, sem commit ou push nesta retomada.

## Continuação — 29/11/2026 (tarde): fontes, textos no mesmo ID, limpeza, vigia, backup e acessibilidade

Base `1706bb5`, branch `integracao/youtube-instagram-atualizada`, diagnóstico rápido sem falhas obrigatórias. Commits por evolução, cada um com testes simples e a suíte unittest completa passando; detalhes em [execução do backlog](execucao-backlog.md) e [recuperação de dados](recuperacao-dados.md).

- **B01:** `fontes verificar` e `fontes reconfirmar` (consulta → código → confirmação; autorização preservada) e "Conferir identidade" na aba Canais. Na instalação real, só a leitura: uma fonte em atenção (nomes antigos no cadastro), não reconfirmada.
- **B03:** correção de título/descrição/tags de Short agendado no mesmo ID (`videos.update` só com `snippet`), na aba Agendados e em `youtube corrigir-textos`. A revisão própria encontrou dois problemas, ambos corrigidos com regressão: o botão estava numa tela onde projetos agendados não aparecem, e a validação devolvia o projeto agendado à revisão quando a versão divergia.
- **B10:** limpeza confirmada dos intermediários (`espaco --limpar <código>` e aba Conta → Espaço em disco); backup operacional dos registros (`backup criar | conferir | restaurar` e aba Conta → Backup). Na instalação real: prévia de 37,9 GB sem candidatos; cópia de 42 registros conferida e removida.
- **B04:** aviso e alternância da vigia com o painel fechado na aba Agendados.
- **B07:** auditoria automática de nome acessível, teclado e alvo de 24 px em Canais, Textos, Agendados e Conta; rótulos de caixas de seleção ampliados.

Verificação final: suíte unittest completa e os 21 roteiros de navegador passando. Nenhum envio, aprovação, agendamento, tarefa do sistema, fonte ou arquivo real foi alterado. O painel em execução ainda usa o código anterior até ser reiniciado.

Próxima retomada: reiniciar o painel quando não houver trabalho em andamento; B06 (instalação limpa e atualização/reversão), B08 (piloto audiovisual autorizado), restauração de estação completa e renovação de OAuth; testar com leitor de tela real (a auditoria automática já cobre todas as abas e os assistentes de conexão).

## Continuação — 29/11/2026 (noite): instalação, custo, cache, qualidade e envio sem data

- **B06:** `versoes registrar | conferir | atualizar --confirmar | reverter` e `instalar.py --versoes-validadas`; conjunto validado deste ambiente registrado (95 pacotes, Windows, Python 3.13). Nenhuma atualização real executada.
- **B10:** tempo humano ativo medido no Painel (só segundos por conta e dia) e usado em `custos` quando não informado.
- **B05:** cache de tradução por Short ao refazer o vídeo; falhas nunca ficam guardadas.
- **B08:** `qualidade --canal C` (relatório do piloto) e "Validar tudo" marcado como lote; link de contexto na live em cada Short da Revisão. Na instalação real, as 30 conferências existentes vieram do "Validar tudo" e 10 Shorts têm tradução pendente por falta de tradutor.
- **B03:** "Agendar este envio" para ID recuperado sem data, no mesmo vídeo.
- **B07:** auditoria de acessibilidade também nos assistentes de conexão; campos de arquivo ampliados.

Próxima retomada: reiniciar o painel (ainda no código anterior); instalação limpa e ensaio real de atualização/reversão; piloto com amostras autorizadas e conferência Short a Short; configurar um tradutor; teste com leitor de tela; bytes de rede continuam sem medição.
