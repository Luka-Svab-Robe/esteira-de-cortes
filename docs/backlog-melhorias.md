# Backlog prioritário da Esteira de Cortes

**Data:** 27/11/2026. **Base:** revisão `dd848ef` e [relatório de avaliação](relatorio-melhorias.md). Este arquivo especifica trabalho futuro; nenhuma tarefa foi implementada nesta auditoria. Achados F01–F16 e propostas M01–M09 remetem ao relatório.

**Execução iniciada em 28/11/2026:** [registro de avanços e limitações](execucao-backlog.md). O texto e as caixas da auditoria abaixo são a referência original; o registro diferencia entregas parciais de tarefas concluídas.

## Regras para execução futura

- Usar dados temporários, fontes sintéticas e substitutos locais dos fornecedores nos testes de regressão. Nenhum teste deve publicar, aprovar conteúdo real, alterar canais reais ou consumir API paga.
- Preservar dados e compatibilidade: identidade ambígua deve pedir confirmação; nunca transformar coincidência de nome em autorização.
- Tratar aprovação como decisão sobre uma versão dos arquivos/textos. Edição posterior exige invalidar a aprovação afetada.
- Entregar primeiro os casos reproduzíveis e as garantias de publicação. Refatoração ampla, novo fornecedor e infraestrutura distribuída não são pré-requisitos.
- Esforços são relativos: pequeno, médio e grande; não representam dias contratados. As caixas abaixo permanecem abertas.

## Ordem e dependências

| Ordem | Tarefa | Prioridade | Proposta | Esforço | Dependência |
|---|---|---|---|---|---|
| 1 | B01 — Identificar fonte autorizada por identidade estável | P0 | M01 | Médio, incluindo compatibilidade | Nenhuma |
| 2 | B02 — Recortar mapa de repetição à janela válida | P0 | M01 | Pequeno | Nenhuma |
| 3 | B03 — Vincular versão, envio e cancelamento | P0 | M02 | Grande, por etapas | Definir contrato de estados/versões |
| 4 | B04 — Serializar e reconciliar publicação e vigia | P0 | M02 | Grande, por etapas | Contrato de B03; testes podem começar em paralelo |
| 5 | B05 — Preservar e retomar resultados por Short | P1 | M03 | Médio | Identidade de entradas e versão do artefato |
| 6 | B06 — Corrigir encerramento e conclusão de instalação | P0 na conclusão falsa; P1 no restante | M04 | Médio | Ambiente Windows isolado; sem conta real |
| 7 | B07 — Recuperar erros e preservar edição na interface | P1 | M05 | Médio | B03 para estados; B05 para resultados |
| 8 | B08 — Persistir pendências e validar qualidade editorial | P1 | M06 | Médio | Amostras autorizadas; editor responsável |
| 9 | B09 — Carregar contexto do dono no worker | P1, antes de ampliar equipe | M07 | Médio | Propriedade dos canais e conexões sintéticas |
| 10 | B10 — Medir custo/capacidade e ensaiar recuperação | P1 | M07 | Médio, em entregas pequenas | B05/B09 para dados confiáveis |

## B01 — Identidade estável da fonte autorizada

- [ ] **Contexto:** F01, confirmado por prova sintética. `identificadores()` mistura IDs, URLs e nomes livres; `localizar()` aceita qualquer interseção sem separar plataforma. Um segundo criador pode receber autorização/crédito do primeiro. Referências: [fontes.py:93](../esteira/cortes/fontes.py#L93), [fontes.py:108](../esteira/cortes/fontes.py#L108), [orquestrador.py:94](../esteira/cortes/orquestrador.py#L94).
- [ ] **Escopo:** definir chave canônica por plataforma e ID estável; usar nome/handle como apresentação ou informação auxiliar validada. Alterar busca e deduplicação de cadastros. Detectar fontes antigas ambíguas e apresentar pendência, preservando sua declaração de autorização sem conceder correspondência por nome.
- [ ] **Fora do escopo:** comprovar juridicamente a autorização, mudar contas reais ou autorizar automaticamente cadastros antigos.
- [ ] **Dependências/riscos:** identificar qual campo é estável em cada provedor; reservar caminho de reconfirmação quando o downloader não o retornar. Evitar bloquear silenciosamente fontes antes válidas.
- [ ] **Critérios de aceitação:** duas fontes de mesmo nome e IDs diferentes não coincidem nem se substituem; mesmo login em Twitch/Kick/YouTube não transfere autorização; mudança de nome com ID estável mantém a fonte; somente nome não concede permissão; fonte do tipo próprio nunca retira crédito de criador diferente.
- [ ] **Verificação:** construir objetos `Fonte` e respostas sintéticas, sem rede. Reproduzir o caso atual: fonte Twitch com `ids=['id-original', 'nome comum']` e vídeo YouTube de outro ID com `channel='Nome Comum'` hoje coincidem. Após a correção, o caso é recusado e o caso de identidade legítima continua válido.
- [ ] **Conclusão:** regressões passam, compatibilidade está documentada e nenhum cadastro real foi migrado sem plano próprio.

## B02 — Limites do mapa de repetição

- [ ] **Contexto:** F02, reproduzido localmente. O deslocamento para o trecho deixa intervalos negativos; índices negativos podem pontuar o fim da lista ou gerar `IndexError`. Referências: [orquestrador.py:482](../esteira/cortes/orquestrador.py#L482), [analise.py:171](../esteira/cortes/analise.py#L171).
- [ ] **Escopo:** excluir intervalos sem interseção com a janela e limitar ambas as pontas ao domínio válido. Definir tratamento de tempo fracionário, duração nula, intervalo invertido e dado inválido.
- [ ] **Dependências/riscos:** manter coerência entre tempo da live, início do arquivo baixado e tempo da janela de análise; não deslocar duas vezes.
- [ ] **Critérios de aceitação:** intervalo totalmente anterior/posterior não muda a pontuação; intervalo parcialmente sobreposto afeta só segundos válidos; nunca há índice negativo; mapa válido continua produzindo o mesmo resultado esperado; ausência de mapa mantém os demais sinais funcionando.
- [ ] **Verificação:** chamar `montar_sinais(60, [], [{'start_time': -3600, 'end_time': -3590, 'value': 0.5}], [])`: hoje ocorre `IndexError`; deve terminar sem efeito desse intervalo. O caso `-5` até `0` hoje cria valor positivo no final e deve passar a ser ignorado. Incluir início/fim fracionários e trecho deslocado.
- [ ] **Conclusão:** testes puramente locais passam sem mídia, FFmpeg ou fornecedor.

## B03 — Versão aprovada e cancelamento consistente

- [ ] **Contexto:** F03/F05, evidenciados no código. Cancelamento lê apenas IDs já registrados enquanto publicador conserva seu estado anterior; falha parcial permite corrigir localmente um Short cujo índice será pulado no reenvio. Referências: [m6_publicacao.py:305](../esteira/modulos/m6_publicacao.py#L305), [m6_publicacao.py:527](../esteira/modulos/m6_publicacao.py#L527), [servidor.py:814](../painel/servidor.py#L814).
- [ ] **Escopo 1:** representar por Short a versão editada, versão aprovada, ID ativo e situação do envio. Invalidar aprovação quando arquivo/texto relevante muda. Não usar apenas o estado geral do lote como guarda de edição.
- [ ] **Escopo 2:** registrar pedido de cancelamento persistente; impedir novos envios, resolver o envio em curso e tornar privados todos os IDs conhecidos antes de confirmar. Se houver resultado incerto ou falha remota, mostrar cancelamento pendente e permitir reconciliação.
- [ ] **Alternativa inicial:** guarda comum impede operações concorrentes e expõe pendência; não deve ser apresentada como solução completa para resultado incerto após queda.
- [ ] **Dependências/riscos:** combinar os estados com B04 e definir compatibilidade dos projetos antigos. Atualização permitida de metadados pode conservar ID; substituir o arquivo audiovisual exige novo envio e ID. Não apagar histórico necessário à reconciliação.
- [ ] **Critérios de aceitação:** cancelar durante segundo envio não deixa novo ID com data ativa após confirmação; falha ao privatizar mantém pendência visível; ao substituir vídeo após envio parcial, a versão antiga perde a programação antes da confirmação da substituição e a nova recebe ID e aprovação próprios; seleção/texto alterados não herdam aprovação antiga; reinício preserva pedido de cancelamento.
- [ ] **Verificação:** YouTube falso registra `insert/list/update`; eventos suspendem o segundo envio e o pedido de cancelamento roda concorrentemente. Liberar o envio depois de registrar o pedido, antes de aguardar a confirmação final do cancelamento, para permitir que uma implementação correta reconcilie o ID recebido. Conferir estado final e todos os IDs. Nenhuma função de integração real é chamada e nenhum arquivo de vídeo real é exigido.
- [ ] **Conclusão:** transições documentadas e testes determinísticos de falha parcial, cancelamento, edição e reinício; UI recebe estados suficientes para explicar o que falta.

## B04 — Concorrência, envio de resultado incerto e vigia independente

- [ ] **Contexto:** F04/F06. Travas em memória do painel e lock do worker não coordenam todos os pontos de entrada. Agenda/trechos não têm reserva única; o ID remoto só é salvo após retorno do upload. Worker pode retornar por pendências antes de conferir restrições. Referências: [automacao.py:266](../esteira/automacao.py#L266), [automacao.py:293](../esteira/automacao.py#L293), [m6_publicacao.py:494](../esteira/modulos/m6_publicacao.py#L494).
- [ ] **Escopo 1:** adquirir trabalho de forma atômica e serializar operações por canal entre CLI, painel e worker; reservar horário/trecho ou validar conflitos dentro da mesma transação/coordenação. Manter a solução adequada à estação local.
- [ ] **Escopo 2:** persistir intenção e dados necessários à retomada/reconciliação do envio. Estado “resultado desconhecido” não pode iniciar novo upload sem tentativa de resolver o anterior. Proteger identificadores sensíveis de sessão; nunca registrá-los em log aberto.
- [ ] **Escopo 3:** separar checagem de agendados da produção; limite de revisão e pausa de novas lives não devem ocultar agendamentos existentes. Registrar consulta válida, falha e atraso. Decidir e comunicar quando a publicação fica pendente por consulta obrigatória, respeitando os limites reais da API.
- [ ] **Dependências/riscos:** contrato de B03, restrições da API e compatibilidade com agenda já existente. Começar com serialização; não adotar fila distribuída sem necessidade demonstrada.
- [ ] **Critérios de aceitação:** duas execuções concorrentes não enviam o mesmo Short nem reservam horário conflitante; lock abandonado tem recuperação definida; queda depois do aceite remoto resulta em reconciliação ou pendência explícita, nunca repetição cega; três pendências de revisão não impedem a vigia de ID agendado; falha da consulta aparece com última verificação válida.
- [ ] **Verificação:** processos/testes com banco temporário e YouTube falso, barreiras de sincronização e falhas injetadas nos limites de persistência. Contar inserções e IDs por intenção, não apenas a existência do estado final.
- [ ] **Conclusão:** cenários concorrentes passam e mensagem de restrição descreve apenas rejeição/bloqueio/idade consultáveis, sem alegar ausência universal de Content ID.

## B05 — Retomada incremental e preservação dos Shorts

- [ ] **Contexto:** F07. Edição comum remove saídas antes de gerar substitutas e guarda resultados no fim. A renderização retranscreve, apesar de arquivos de palavras já existirem. Referências: [orquestrador.py:706](../esteira/cortes/orquestrador.py#L706), [edicao.py:384](../esteira/cortes/edicao.py#L384).
- [ ] **Escopo:** manifesto por Short; saída temporária verificada e troca final; preservação da versão anterior até sucesso. Cache de transcrição/tradução com chave por fonte/intervalo/idioma/modelo e configuração pertinente; reutilizar recursos não afetados por ajuste visual ou textual.
- [ ] **Alternativa inicial:** retomar por manifesto compatível de corte concluído, antes de cachear cada suboperação.
- [ ] **Dependências/riscos:** identidade estável da entrada, versão dos templates e política de invalidação; disco para manter temporariamente duas versões. Não reutilizar legenda manual depois de mudar intervalo sem sinalizar sua invalidação.
- [ ] **Critérios de aceitação:** falhar no terceiro corte preserva os dois anteriores; retomar não os transcreve/renderiza; mudar um gancho não altera hashes dos outros Shorts; mudar intervalo invalida palavras/HD incompatíveis; falha de nova edição mantém versão anterior reproduzível e identificada como antiga; manifesto não aponta arquivo incompleto.
- [ ] **Verificação:** substitutos de render/transcrição contam chamadas e gravam pequenos artefatos sintéticos; falha no corte N; validação audiovisual curta posterior quando houver dependências, sem live inteira.
- [ ] **Conclusão:** teste de recuperação prova preservação e economia de operações; medir ganho de tempo posteriormente, sem inventar percentual.

## B06 — Recursos encerrados e instalação com resultado correto

- [ ] **Contexto:** F13/F14. As suítes atuais terminaram em 27/28 e 16/17 no Windows por `WinError 32`; log e bancos temporários ficaram abertos. `instalar.py` ignora o retorno final e o instalador Windows continua depois de falha de preparo. Referências: [log.py:34](../esteira/log.py#L34), [contas.py:43](../painel/contas.py#L43), [historico.py:54](../esteira/historico.py#L54), [instalar.py:201](../instalar.py#L201), [esteira.nsi:60](../instalador/windows/esteira.nsi#L60).
- [ ] **Escopo 1:** fechar conexões SQLite e handlers nos ciclos corretos; manter transações e encerramento em caminhos de erro. Omitir erro de limpeza ou chamar coleta de lixo no teste não é, por si, correção do ciclo de vida.
- [ ] **Escopo 2:** propagar falhas obrigatórias e distinguir pronto de preparação incompleta; só oferecer abertura depois de verificar inicialização. Cobrir runtime JavaScript do YouTube de forma consistente e prontidão específica para cortes/narração.
- [ ] **Escopo 3:** registrar versões validadas e caminho de atualização/reversão; separar dependências opcionais se houver redução prática de instalação.
- [ ] **Dependências/riscos:** Windows limpo, segunda plataforma suportada e arquivos de teste. Não usar canais/contas reais nem baixar grandes modelos em teste de rotina.
- [ ] **Critérios de aceitação:** os 45 casos existentes passam e o processo termina sem exceções finais; após erro deliberado é possível fechar e remover todos os temporários; diagnóstico crítico não termina como sucesso; falha de preparo Windows não cria uma conclusão enganosa; atualização preserva dados sintéticos e pode ser revertida ao conjunto validado.
- [ ] **Verificação:** executar suítes originais em ambiente temporário, verificar retorno real dos subprocessos e testar caminhos de erro com substitutos. Instalação real curta em ambiente limpo somente em etapa autorizada própria.
- [ ] **Conclusão:** evidências de testes anexadas à entrega, com versões e limitações; nenhuma mudança oculta de dados reais.

## B07 — Recuperação, prévia, rascunhos e acessibilidade

- [ ] **Contexto:** F10/F11/F16, estáticos. Erro de publicação fica sem ação na fila, rascunho nasce ao abrir Textos e pode impedir atualização de vídeo/erro, troca de etapa perde valores e padrões podem vir do canal selecionado globalmente. Referências: [projetos.js:49](../painel/static/js/projetos.js#L49), [projetos.js:78](../painel/static/js/projetos.js#L78), [textos.js:40](../painel/static/js/textos.js#L40), [textos.js:79](../painel/static/js/textos.js#L79).
- [ ] **Escopo:** expor retomar/revisar/cancelar quando aplicáveis; informar envio parcial e execução automática realmente disponível. Preservar rascunho por projeto/Short; atualizar player, duração e erro sem apagar edição. Resolver bibliotecas por canal do projeto. Associar rótulos aos campos e completar controles/áreas de toque.
- [ ] **Dependências/riscos:** estados de B03 e resultados de B05; navegador de teste. Evitar “corrigir” prévia reconstruindo todo o cartão durante digitação.
- [ ] **Critérios de aceitação:** abrir Textos sem editar não cria estado sujo; refazer atualiza URL/versionamento e mostra erro; trocar etapa/Short ou recarregar tem preservação/aviso adequado; projeto B com canal A no seletor usa trilhas/padrões de B; falha de publicação tem caminho executável de recuperação; teclado alcança ações e campos têm nomes acessíveis; tela estreita não oculta ações essenciais.
- [ ] **Verificação:** testes DOM com dados/API sintéticos e roteiro manual por teclado; conferir 360 px e desktop como pontos de teste propostos, sem alegar cobertura universal. Não usar autenticação/YouTube reais.
- [ ] **Conclusão:** editor identifica qual versão está vendo, suas pendências e próxima ação sem terminal; regressões visuais/comportamentais relevantes têm evidência.

## B08 — Estado editorial e piloto de qualidade

- [ ] **Contexto:** F08/F09. Falha de tradução pode permanecer no log; “checagem automática” não inspeciona audiovisual e a seleção é textual. Não houve amostra local para avaliar resultado. Referências: [edicao.py:399](../esteira/cortes/edicao.py#L399), [orquestrador.py:612](../esteira/cortes/orquestrador.py#L612), [rotas_etapas.py:261](../painel/rotas_etapas.py#L261).
- [ ] **Escopo 1:** persistir idioma detectado, tradução pedida/concluída/pendente, legenda realmente aplicada e falhas técnicas; conservar possibilidade de repetir tradução automática malsucedida. Requisitos editoriais ausentes devem aparecer na revisão e na decisão de aprovação.
- [ ] **Escopo 2:** checklist curto com contexto, fidelidade, direitos, legibilidade, enquadramento e áudio; motivo de correção/rejeição; acesso a contexto anterior/posterior e ajuste manual de limites/área. Começar sem novo modelo visual.
- [ ] **Escopo 3:** piloto com cerca de 12 trechos curtos autorizados, diversos, sem publicar. Criar referências independentes de momentos/fala e registrar tempo humano, descartes e custo. O número é proposta exploratória, não amostra suficiente para afirmação de mercado.
- [ ] **Dependências/riscos:** editor responsável e avaliador bilíngue quando necessário; critérios da seção 5 do relatório. Limitar trabalho humano exigido pelo checklist para não anular produtividade.
- [ ] **Critérios de aceitação:** falha de tradução nunca aparece como sucesso; ausência de palavras/filtro de legenda é detectada; reprocessar permite resolver pendência; gancho/fato material errado bloqueia liberação editorial; amostra registra começo/meio/fim, nomes e sincronismo, além de duração/resolução; relatório do piloto inclui rejeitados e casos dependentes de imagem.
- [ ] **Verificação:** testes de estados com tradutor/renderer falsos; revisão audiovisual real apenas das amostras permitidas quando o ambiente estiver disponível. Nenhuma chamada paga sem autorização própria.
- [ ] **Conclusão:** responsáveis conseguem escolher a próxima melhoria a partir de erros e tempo reais, sem confundir arquivo renderizado com qualidade aprovada.

## B09 — Contexto do proprietário na automação

- [ ] **Contexto:** F12. O painel prepara ambiente por usuário; o worker agendado não resolve o dono/conexões. Referências: [servidor.py:364](../painel/servidor.py#L364), [automacao.py:43](../esteira/automacao.py#L43), [automacao.py:282](../esteira/automacao.py#L282), [contas.py:375](../painel/contas.py#L375).
- [ ] **Escopo:** resolver proprietário e contexto explícito por execução; usar as mesmas preferências permitidas do modo manual; definir erro claro para canal sem dono ou conexão indisponível. Não misturar variáveis globais entre trabalhos de pessoas diferentes.
- [ ] **Dependências/riscos:** associação canal–usuário e credenciais apenas sintéticas nos testes; definir uso legítimo de configuração global para instalação de um operador sem transformá-la em fallback inesperado entre contas.
- [ ] **Critérios de aceitação:** worker de A usa apenas modelo/chave/endpoint sintéticos de A; worker de B não herda dados de A; endpoint personalizado sem chave não recebe chave global; manual e agendado têm comportamento consistente; logs exibem identificação de provedor/modelo sem segredos; falta de configuração gera pendência compreensível.
- [ ] **Verificação:** dois proprietários e canais em banco temporário, fornecedores substituídos e captura de argumentos no limite da chamada; nada enviado à rede. Incluir reinício e ausência de proprietário.
- [ ] **Conclusão:** testes comprovam isolamento no caminho agendado, não somente no armazenamento das conexões.

## B10 — Medição de custo, retenção e recuperação

- [ ] **Contexto:** custos e capacidade não foram medidos; fontes, HD, intermediários e saídas acumulam disco. Backup/restauração não têm evidência de ensaio neste levantamento.
- [ ] **Escopo 1:** registrar duração por etapa, tentativas, bytes, tamanho de artefatos, modelo e uso retornado; separar processamento de minutos humanos ativos. Calcular custo por aprovado com fórmula explícita, preservando o custo dos descartados.
- [ ] **Escopo 2:** inventário e prévia de limpeza; retenção configurável de intermediários/fontes, proteção de arquivos em uso e dos registros necessários à publicação/autorização. Começar por relatório de espaço, antes de exclusão automática.
- [ ] **Escopo 3:** backup consistente de bancos/configurações/metadados e política para chave de cifra; restauração em pasta isolada; tratar credenciais como material sensível e exigir procedimento próprio. Não testar com segredos reais.
- [ ] **Dependências/riscos:** B05 para saber o que pode ser reutilizado; B09 para atribuir fornecedor/custo; requisitos de retenção do usuário. Instrumentação não pode registrar tokens, falas privadas desnecessárias ou sessões de upload sensíveis.
- [ ] **Critérios de aceitação:** custo calculável com preços fornecidos pelo operador e premissas visíveis; lote sem aprovado não divide por zero; repetição aparece no custo; limpeza simulada nunca remove arquivo em uso/ID/autorização; restauração recupera projeto e conexões sintéticas sem depender do diretório original; nenhum segredo aparece no pacote de diagnóstico.
- [ ] **Verificação:** trabalho sintético com falha/retomada e tamanhos conhecidos, restauração em diretório novo e comparação dos registros. Medição audiovisual de capacidade será etapa separada, sem baixar live inteira nesta auditoria.
- [ ] **Conclusão:** responsável sabe quanto custa operar e consegue recuperar dados de teste; números reais de produção só aparecem depois de medidos.

## Decisões e incrementos condicionados

**M08 — Entrada local e marcações:** abrir tarefa de implementação apenas após piloto confirmar utilidade. Escopo inicial sugerido: arquivo fornecido pelo titular, origem/autorização, limites e marcações manuais, reutilizando o pipeline existente. Aceitação futura: primeiro Short gerado sem chamar downloader, tempo corretamente mapeado e origem preservada; arquivo local não equivale a autorização comprovada.

**M09 — Foco:** decidir quem depende do fluxo narrado antes de congelar sua expansão. Ajustar a comunicação ao estado real do produto; não apagar código, dados ou funcionalidades por esta recomendação. Não iniciar SaaS, novos destinos ou grande modelo multimodal como dependência dos itens acima.

**Critério de reordenação:** se o piloto demonstrar que revisão humana consome mais tempo que montagem manual, priorizar seleção/contexto e edição em vez de quantidade de cortes. Se instalação e recuperação dominarem o custo, concluir M04/M07 antes de ampliar recursos. Toda alteração de prioridade deve declarar a evidência nova.
