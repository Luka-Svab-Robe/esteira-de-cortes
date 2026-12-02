# Execução do backlog — 28/11/2026

Referência: [backlog](backlog-melhorias.md). Estado inicial preservado no commit `b24e70f` a pedido do usuário. Trabalho na árvore atual, com testes locais simples e commits por evolução; sem push, publicação, contas reais ou API paga.

Nova continuação a partir de `200d4cd`: [plano e evidências incrementais](continuacao-backlog-2026-11-28.md). B03/B04 já contam com [procedimento assistido para associar ID perdido](reconciliacao-envios.md), sem iniciar uploads nem aprovar conteúdo. As limitações históricas abaixo descrevem o estado de cada rodada no momento de sua entrega.

Entregas mais recentes: recuperação de IDs no painel, vigia opcional com painel fechado, aquisição atômica do worker, execução direta dos testes no Windows e checklist humano por versão. O registro da continuação contém a revisão independente, as correções e a próxima retomada. O backlog integral permanece aberto, especialmente instalação/atualização reais, migração assistida de fontes, backup/restauração e piloto audiovisual autorizado.

## Situação ao encerrar esta rodada

| Item | Entrega nesta rodada | O que continua aberto |
|---|---|---|
| B01 | Conflitos de identidade, plataformas e cadastros antigos recusados | Migração/reconfirmação assistida de cadastros ambíguos; identidade por login pode mudar |
| B02 | Janela, deslocamento, intervalos inválidos, valores extremos e ausência de mapa cobertos localmente | Sem pendência conhecida nos casos locais especificados |
| B03 | Aprovação por versão/prévia, cancelamento persistente e guardas comuns | Atualização remota de texto preservando ID; UX de reconciliação de resultado desconhecido |
| B04 | Serialização, intenção, recuperação de IDs/datas, reserva de canal incerto e vigia independente no painel | Descoberta assistida do ID nunca salvo; operação da vigia com painel fechado e produção pausada |
| B05 | Preservação de vídeo/manifesto e cache com opções efetivas | Medição audiovisual curta e ampliação do cache de suboperações |
| B06 | Recursos encerrados, propagação de falhas do instalador verificada | Instalação limpa, segunda plataforma e atualização/reversão ensaiada |
| B07 | Rascunhos dos quatro formulários, navegação assíncrona e prévia conferida | Revisão completa por teclado e acessibilidade além das amostras DOM |
| B08 | Pendências de tradução/legenda persistidas e aprovação bloqueada quando necessário | Checklist humano completo e piloto autorizado/bilíngue |
| B09 | Worker/copiloto isolados, processos filhos conferidos e pendência visível no painel | Implantação/fornecedores reais e ferramentas externas arbitrárias não validados |
| B10 | Inventário, prévia de retenção, medições, subtotal com tarifas explícitas e [ensaio isolado de recuperação](recuperacao-dados.md) | Rede/tempo humano automáticos, limpeza efetiva e backup operacional da instalação |

As rodadas iniciais priorizaram garantias de publicação. Esta continuação avançou B09/B10/B07 e corrigiu os casos adicionais da revisão independente. O backlog completo permanece em execução; as notas abaixo registram cada incremento e seus testes no momento da entrega.

Verificação desta continuação: 131 testes `unittest` juntos; cortes 28/28; plataforma 19/19. Seis roteiros DOM em Chromium cobrem textos, vídeo, legenda, momentos, erros e pendência da automação, com amostras de 360 e 1280 px. JavaScript passou na verificação de sintaxe. Sem publicação ou chamada paga. Não houve validação audiovisual real.

Ambiente observado: Windows, Python 3.13.7, yt-dlp 2026.11.23, OpenCV headless 4.14.0.94, FastAPI 0.165.0, google-api-python-client 2.202.0, Playwright 1.65.2, Faster-Whisper 1.2.1 e cryptography 50.0.2. É evidência deste ambiente, não um novo conjunto fixado de dependências.

## Continuação — B09: contexto do proprietário no worker

Retomada a partir de `283d677`, com árvore limpa (não havia alterações para um commit inicial adicional). O diagnóstico rápido passou sem falhas obrigatórias. Mantida a execução na árvore solicitada e a ordem das pendências já registradas; nenhuma entrega anterior foi refeita.

O worker resolve o proprietário ativo a cada execução e aplica as mesmas variáveis permitidas do painel em contexto local à execução, sem alterar `os.environ` de outras threads. Conexões ausentes não recebem chaves, modelos ou endpoints globais. Canal sem dono/inativo produz erro e pendência persistente; conta sem IA conserva o caminho sem IA e informa onde configurar. Instalações sem contas mantêm o modo CLI global. O cache de modelo Ollama distingue endereço e modelo, e só acessa Ollama no contexto de usuário quando cadastrado. O cliente Anthropic recebe credencial explícita e é fechado após uso; não depende da descoberta global do SDK. O log do worker também é liberado em erro/retorno antecipado.

Verificação: seis regressões falharam antes da implementação; nove testes de contexto passaram depois, incluindo dois donos, nova execução, endpoint sem chave, SDK com token global fictício, threads simultâneas, conta inativa e limpeza após erro. A suíte conjunta passou com 100 testes. Apenas banco temporário e fornecedores substituídos; sem chamada paga ou alteração de conta real. Sugestões do copiloto ainda precisam usar a mesma regra de isolamento.

### B09 — Sugestões do painel

O copiloto também usa o contexto completo da conta. Sem conexão cadastrada, as sugestões por regras continuam disponíveis e a fala não segue para uma IA global. A descoberta do modelo Ollama consulta o endereço daquela conta. Assim, o modo manual e o agendado compartilham a escolha de provedor/modelo/credencial, sem fallback silencioso entre pessoas.

Verificação: duas regressões falharam antes (envio da fala a fornecedor global e descoberta no endereço errado). Após a correção, os 102 testes conjuntos passaram. A pendência do worker fica em `automacao/estado.json`; sua apresentação no painel ainda será ampliada.

## Continuação — B10: inventário e prévia de retenção

Adicionado `python esteira.py espaco [--canal C] [--dias 30] [--json]`. O relatório separa fontes, saídas, intermediários e registros, informa tamanhos lógicos e evita somar hardlinks como arquivos físicos distintos. Só aponta intermediários antigos de projetos agendados/descartados como candidatos para conferência. Trabalho/revisão, marca de worker, edição pendente, cancelamento, envio incerto e controle inválido preservam os intermediários. Fontes, saídas e registros nunca viram candidatos nesta etapa.

Não existe comando de exclusão nesta entrega. A lista é uma prévia que exige nova conferência de uso antes de qualquer limpeza futura; não promete quantidade de espaço recuperável. Credenciais, `.env`, links simbólicos e junções não são percorridos. Não são exportados conteúdo de fala, títulos, IDs remotos ou autorizações.

Verificação: oito testes sintéticos passam, incluindo soma, idade, estado corrompido, trava, hardlink, comando JSON e comparação de hashes/datas antes e depois. A suíte conjunta passou com 110 testes; a ajuda do comando também foi executada pela entrada pública. Ainda faltam instrumentação/custo, política efetiva de limpeza e ensaio isolado de backup/restauração.

### B10 — Tentativas e duração por etapa

Novas execuções de download principal, análise, edição e reedição de cortes geram registros independentes em `metricas/<tentativa>.json`. O início é persistido antes do trabalho; interrupção conserva uma tentativa incompleta. Falha e retomada não sobrescrevem medições anteriores. Por Short, a edição registra reaproveitamento e tamanho do resultado. Chamadas de LLM durante uma etapa registram provedor/modelo e contagens retornadas, quando disponíveis; não armazenam chave, endpoint, prompt, fala nem mensagem privada de erro.

`python esteira.py metricas --projeto P [--json]` resume duração e falhas sem somar novamente a duração dos cortes/serviços já contida nas etapas. Não inventa medições retroativas. Tempo humano ativo e bytes de rede permanecem desconhecidos; tamanhos de artefatos não equivalem a tráfego. A instrumentação inicial não cobre todos os caminhos de narração, chamadas externas ao contexto do projeto, tentativas internas de SDK ou o download de chat/legendas.

Verificação: cinco testes do medidor e um teste de integração da edição passaram. O cenário falha no terceiro corte, retoma e registra seis passagens, com dois reaproveitamentos e uma falha. Concorrência conserva os dois registros. Falha de disco ao finalizar uma medição não mascara o erro original do trabalho. Suíte conjunta: 116 testes passaram.

### B10 — Subtotal e custo por aprovado informado

`python esteira.py custos --projeto P --precos tarifas.json --aprovados N [--minutos-humanos M] [--json]` calcula o subtotal conhecido. `--canal C` agrega todos os projetos, inclusive descartados. Esses argumentos não aprovam conteúdo: quantidade de aprovados e tempo humano ativo são dados apurados e informados pelo operador. Tarifas precisam estar na mesma moeda e ser finitas/não negativas.

Formato do arquivo de preços: `moeda` (ex.: `BRL`), `processamento_hora`, `humano_hora` e `modelos`, um objeto cujas chaves são `provedor/modelo`. Cada modelo aceita `entrada_milhao`, `saida_milhao`, `cache_leitura_milhao` e `cache_criacao_milhao`. Nenhum preço de mercado é presumido. Tokens de cache informados pela API compatível são separados do total de entrada para evitar cobrança duplicada.

Fórmula: duração medida das etapas ÷ 3600 × tarifa de processamento + minutos humanos ativos ÷ 60 × tarifa humana + tokens retornados ÷ um milhão × tarifa correspondente. O tempo de serviços/cortes já contido na etapa não é somado novamente. Falhas e repetições permanecem no custo; projetos repetidos na entrada não duplicam o total. Sem aprovados, o valor por aprovado fica ausente. Uso/tarifa/duração ausentes geram pendência, e o relatório identifica sempre um subtotal parcial: rede, armazenamento, chamadas não instrumentadas e trabalho antigo não viram custo zero comprovado.

Verificação: sete testes de custos e uma regressão de cache passaram. A entrada pública JSON foi exercitada com arquivos temporários e confirmou que o estado de aprovação não muda. Suíte conjunta: 124 testes; suítes originais: cortes 28/28 e plataforma 17/17. Nenhuma consulta a preços, cobrança real ou publicação.

## Continuação — B07: rascunho dos ajustes de vídeo

Gancho, ajuste de início/fim, música e modelo persistem por usuário/projeto/Short nesta aba do navegador. Trocar etapa ou recarregar restaura os valores; falha do pedido conserva o rascunho, e aceite do servidor o limpa. O formulário distingue rascunho de alteração já aplicada. O armazenamento usa uma referência da mídia; ajustes de uma prévia anterior não entram silenciosamente em vídeo novo. Há ações de conferência, recuperação e descarte, sem apagar o rascunho de textos.

O player continua recebendo a versão atual enquanto o formulário está em uso. Se a mídia mudar, refazer fica bloqueado até conferir a nova prévia. O pedido inclui a versão vista, conferida pelo servidor sob a guarda existente antes de iniciar qualquer edição.

Verificação: a regressão DOM falhou antes ao trocar de etapa. Depois passou o roteiro de troca/recarga, falha HTTP, atualização da mídia, recuperação explícita e limpeza após aceite em 360 px. Os outros dois roteiros DOM continuam passando; JavaScript sem erros de sintaxe; plataforma 18/18, incluindo recusa de prévia obsoleta. Rascunhos de momentos/legenda e verificação abrangente por teclado continuam pendentes.

### B07 — Legenda e navegação entre etapas

Texto, tempos e linhas da legenda agora têm rascunho por usuário/projeto/Short. Troca de etapa/Short e recarga preservam a edição. Uma prévia diferente mostra o rascunho anterior para recuperação/conferência explícita, sem aplicar os tempos automaticamente. O servidor confere a versão antes de salvar. Respostas antigas de legenda ou etapa não substituem a tela escolhida depois; abrir uma etapa usa o retrato mais recente do projeto, mesmo quando o cartão foi mantido durante uma atualização.

Verificação: regressões de perda na troca de etapa e resposta atrasada foram reproduzidas e corrigidas. O roteiro DOM passou em 360 px, incluindo dois Shorts, recarga, versão divergente, recuperação e resposta fora de ordem. A guarda HTTP recusou legenda de intervalo antigo sem escrever o arquivo. Suíte conjunta: 125 testes; plataforma 18/18. Os outros roteiros DOM permanecem passando. Rascunho de momentos e revisão completa por teclado seguem abertos.

## Revisão desta continuação — fronteiras de conexão

A revisão independente encontrou duas fronteiras que ainda escapavam do contexto. O SDK Anthropic incorporava cabeçalhos globais, apesar da credencial explícita; o comando externo de imagens herdava `os.environ`. Ambas as regressões foram reproduzidas com valores fictícios. Agora cada requisição Anthropic no contexto de conta omite os cabeçalhos globais e repõe apenas sua autenticação; o processo gerador recebe o ambiente materializado do trabalho. FFmpeg/probe, análise de áudio, downloader e navegador recebem ambiente sem as credenciais de IA que não usam.

Verificação: transporte HTTP simulado inspecionou os cabeçalhos efetivamente enviados pelo SDK, incluindo variação de maiúsculas em `Authorization`; nenhuma autorização global chegou ao transporte. O gerador falso recebeu a chave do dono e o FFmpeg falso recebeu as chaves vazias. Suíte conjunta: 128 testes passaram. Nenhum fornecedor real foi acionado. Isso cobre as conexões suportadas pela conta, não configurações arbitrárias de programas externos definidos pelo operador.

### Revisão — atualização concorrente da automação

Cada mudança no estado da automação agora coordena a leitura, alteração e gravação entre processos. Iniciar o worker de um canal não sobrescreve uma pausa ou pendência registrada ao mesmo tempo por outro. Uma trava ocupada aguarda por prazo limitado, e erro não é convertido em gravação sem proteção.

Verificação: o teste com dois processos e uma leitura suspensa reproduziu a perda da pausa antes da correção e passou depois, preservando ambas as alterações. A suíte conjunta passou com 129 testes.

### Revisão — custo desconhecido não equivale a zero

O cálculo agora separa componentes com valor medido de componentes desconhecidos. Etapa iniciada sem duração não vira processamento de zero. Um contador de cache vazio não torna conhecida a cobrança dos tokens positivos sem tarifa. Quando nenhum componente é calculável, subtotal e valor por aprovado ficam ausentes; a saída textual diz que são desconhecidos. Zero continua permitido quando há duração/uso efetivamente medidos e tarifa aplicável.

Verificação: regressão reproduzida antes da correção; oito testes de custos e 130 testes conjuntos passaram depois.

### Revisão — respostas tardias não apagam edições novas

Aceitar um pedido de refazer não limpa mais um rascunho escrito depois do envio. A limpeza compara os valores e a referência efetivamente enviados com o rascunho atual. A mesma proteção vale para salvar legenda, salvar textos e o retorno de aprovação; alterações posteriores permanecem separadas da versão que foi enviada. Uma resposta de legenda também não troca a etapa se o usuário já mudou de Short ou continuou editando.

Verificação: a perda do gancho posterior foi reproduzida antes da correção. Os quatro roteiros DOM passaram depois, incluindo resposta suspensa enquanto se escreve novo gancho/título/legenda e posterior recarga. JavaScript passou na checagem de sintaxe. Os 130 testes conjuntos da etapa anterior permanecem como verificação de backend; este incremento mudou somente JavaScript e testes DOM.

A revisão independente desta continuação cobriu conexões, subprocessos, concorrência do estado, medições/custo e rascunhos. Os cinco achados acionáveis foram reproduzidos e corrigidos. Não avaliou exclusão efetiva, restauração, cobrança real, agendamento real, qualidade audiovisual nem contas reais — continuam fora da evidência desta rodada, conforme escopo parcial do backlog.

### B07 — Rascunho dos momentos

Os momentos também preservam os tempos digitados (inclusive frações), gancho, título e opções por projeto/conta. Troca de etapa e recarga restauram o rascunho; mudança na versão exige recuperação/conferência explícita. O aceite do salvamento limpa somente os valores enviados, conservando edições feitas enquanto a resposta estava pendente. A rota confere a versão e a ausência de envios ativos sob a mesma guarda antes de gravar.

Verificação: a perda do tempo digitado na navegação foi reproduzida antes da correção. O roteiro DOM passou com recarga, versão diferente, recuperação e edição durante o envio; o pedido preservou `62.5` segundos. A regressão de backend recusou momentos obsoletos e envio ativo sem modificar os cortes. Suíte conjunta: 131 testes; plataforma 18/18. A revisão desse incremento posterior foi local, sem nova rodada de subagente.

### B09 — Pendência visível no painel

O painel recebe a pendência de contexto do canal e a mostra no Modo automático como resultado da **última execução**. Isso evita confundir uma falha antiga com a configuração atual ou esconder que falta cadastrar a conexão. A mensagem desaparece quando uma execução posterior registra a configuração resolvida; o aviso não liga/desliga produção nem muda a revisão humana.

Verificação: a ausência da mensagem foi reproduzida no navegador antes da correção. O roteiro DOM passou com automação ligada, mensagem removida e automação pausada, mantendo os controles como estavam. Plataforma 19/19 inclui a passagem do campo pela API com dados temporários; cortes 28/28 também passou após as alterações nos subprocessos.

## B01 — Identidade da fonte

O estado inicial já separa plataformas, IDs fortes e endereços canônicos de nomes livres. A regressão existente de IDs contraditórios do YouTube falhava: uma interseção com qualquer um dos IDs era suficiente para autorizar.

Corrigido: metadados contraditórios não autorizam nem substituem cadastro. Fontes antigas com múltiplos IDs fortes ou correspondência com mais de um cadastro não concedem autorização automaticamente. A declaração antiga permanece intacta; é necessário conferir/reconfirmar a fonte pelo fluxo de cadastro.

Compatibilidade: IDs fortes antigos e endereços canônicos da mesma plataforma continuam aceitos. Nome de exibição e login solto legado não viram prova de identidade. Não houve migração de dados reais. A correspondência por endereço canônico continua sendo a alternativa existente quando o provedor não fornece ID forte; não é uma garantia de identidade imutável do login.

Verificação: `teste_fontes_janelas.py`, 21 testes passaram, incluindo três falhas observadas antes da correção. Abrange também os limites do mapa de repetição do B02 já presentes no estado inicial.

## B02 — Mapa de repetição

Concentrado o deslocamento no combinador de sinais: registros malformados não derrubam mais a análise antes de chegar à validação. O chamador passa o mapa original e o início da janela, evitando subtração duplicada. Intervalos sem interseção são ignorados; os fracionários afetam os segundos intersectados; duração zero produz saída vazia. Mapa ausente/descartado conserva o peso dos demais sinais.

Verificação: `teste_fontes_janelas.py`, 23 testes passaram; o teste novo de trecho deslocado falhou antes da implementação. Sem mídia, rede ou fornecedor.

## B03 — Cancelamento persistente (primeiro incremento)

O pedido é gravado separadamente antes de obter a trava do canal. Durante upload, a resposta informa pendência. O publicador salva o ID recebido, confere o pedido antes de qualquer novo envio e torna privados todos os IDs conhecidos. Falha remota mantém o pedido e o estado `cancelamento_pendente`; a próxima execução do worker tenta concluir antes de publicar. O painel expõe a pendência e permite repetir. O histórico de cancelamentos é preservado.

Verificação: oito testes de segurança passaram. O caso concorrente suspende o segundo envio, registra o pedido e libera a resposta: ambos os IDs ficam privados e o terceiro não começa. Testes adicionais cobrem falha remota e reinício do worker. Todos usam fornecedor falso e arquivos temporários.

Limitação: queda entre aceite remoto e gravação do ID ainda exige o contrato de intenção/resultado desconhecido de B04. Não se declara reconciliação automática desse caso. O registro de versão aprovada por Short é o próximo incremento de B03.

## B03 — Versão aprovada (segundo incremento)

Cada Short registra assinatura dos bytes, textos finais, seleção e intervalo em `versoes_shorts` (`editada`/`aprovada`); cada ID enviado leva sua `versao`. Arquivo/texto/seleção divergente exige nova aprovação. Edição de texto de projeto parcialmente enviado é recusada até o cancelamento, preservando ID e histórico. A aprovação é registrada no ato explícito; a thread de retomada do painel apenas publica e não aprova novamente.

Compatibilidade conservadora: aprovação antiga sem assinatura exige nova revisão. Envio antigo sem versão exige cancelar antes de substituir/retomar; dados antigos não são reescritos automaticamente. Metadados de um envio ativo ainda não são atualizados remotamente: o fluxo implementado é cancelar, editar e aprovar. O contrato é específico dos Shorts de cortes; vídeos narrados mantêm seu fluxo anterior de aprovação.

Verificação: oito testes novos de versão passaram, além dos oito de segurança, 28/28 da suíte de cortes e três de retomada. O teste antigo de reagendamento recebeu a pasta temporária do canal necessária à trava já existente. Suíte de plataforma: 17/17. Os scripts de teste foram executados com UTF-8 porque a saída redirecionada do Windows usa CP1252 por padrão.

## Registro dos incrementos e da revisão

Na execução conjunta, o teste de retradução revelou que o ponto público de reedição conservava a assinatura do log após retornar. O encerramento agora acontece em `finally`, liberando o log inclusive após erro; os 91 testes passaram juntos após a correção.

## Segunda revisão — reedição assíncrona e nova tradução

O painel grava a pendência de reedição e marca o vídeo como anterior antes de iniciar o subprocesso de legenda/refazer. Aprovação consulta essa pendência, mesmo se o processo não chegou a iniciar. A marca só sai depois de salvar os resultados concluídos. A versão da prévia também inclui o pedido e os cortes.

Repetir uma tradução automática que havia falhado agora substitui os textos automáticos pendentes pelos novos textos em português; edições humanas identificadas continuam preservadas. Seis testes de guardas e seis de retomada passaram, além do teste DOM e da suíte de plataforma (17/17).

## Segunda revisão — cota na abertura da sessão

O publicador diferencia a recusa de abertura da sessão (`ResumableUploadError`, sem URI nem bytes transmitidos) da falha após possível transmissão. Cota recusada nesse ponto conserva o fluxo de retomada, sem bloquear o canal como resultado desconhecido. Erro 404 de sessão após possibilidade de envio continua bloqueado.

Verificação: nove testes de intenções passaram, incluindo cota recusada e posterior retomada pelo fornecedor falso. Nenhuma cota real foi consumida.

## Segunda revisão — retirada parcial e janela de encerramento

Retirada individual agora exige o ID confirmado na conta conectada. Um ID ausente não impede a vigia/cancelamento de privatizar os demais vídeos confirmados; a operação termina pendente pelos ausentes. Ao concluir cancelamento, as intenções são limpas antes de retirar o pedido. Recuperação e reagendamento ignoram pedidos pendentes, impedindo reativar IDs já privatizados após uma falha de disco.

Verificação: oito testes de intenções, cinco de guardas e quatro de vigia passaram. Casos novos incluem ID ausente antes de outro bloqueado e falha ao limpar intenções depois da privatização. A pendência continua visível até comprovação completa.

## Revisão independente — recuperação por canal e reservas

A recuperação local incorpora IDs concluídos no status e restaura a agenda pelo ID, de forma idempotente, usando a data durável original. Roda sob a trava antes de publicar, no worker e na vigia do painel. Publicação interrompida passa a erro retomável quando os resultados são conhecidos; se houver intenção pendente, fica explícita como incerta. Estado antigo `publicando` sem intenção também pede conferência, sem pressupor ausência de upload.

Vigia e antirrepetição passam a enxergar IDs das intenções mesmo antes de o status ser reconstruído. Resultado desconhecido bloqueia novos envios de outros lotes do mesmo canal até reconciliação. Quando exclusões automáticas alteram a seleção aprovada, o projeto volta para revisão com a seleção ajustada, em vez de repetir um erro de retomada. A interface oferece cancelamento quando ainda existem IDs ativos.

Verificação: quatro testes novos cobrem recuperação de ID/data, repetição idempotente da agenda, visibilidade para vigia/antirrepetição, bloqueio entre lotes e revisão após retirada de repetido. Também passaram as suítes de intenções, segurança e vigia. Reconciliação de ID remotamente aceito mas nunca salvo continua pendente de procedimento assistido.

## Revisão independente — confirmação do canal e do cancelamento

Intenções novas registram o ID do canal remoto. Cancelamento confere essa identidade e conserva pendência se o canal mudou, um ID está ausente ou a resposta é incompleta. Ausência na consulta de restrições não apaga mais registros nem prova que o vídeo foi retirado. Erro de sessão 404/410 ou outro retorno sem motivo inequívoco de recusa permanece como resultado desconhecido; não libera um novo upload.

Verificação: seis testes de intenções passaram, incluindo conta reconectada, ID ausente e falha 404 de sessão. Oito testes de segurança seguem passando. Intenções antigas sem identidade não ganham uma identidade inventada; a confirmação depende de encontrar seus IDs na conta conectada.

## Revisão independente — entradas e cache

Regressões adicionais confirmaram conflito de ID dentro de URLs legadas, coleção inválida/valor extremo no mapa de repetição e cache que ignorava opções da live. Agora todo endereço de canal do YouTube contribui para a contagem de IDs conflitantes. O mapa aceita somente coleção de intervalos e valores normalizados entre zero e um. A chave de edição inclui opções efetivas da live (modelo/layout etc.) e o indicador de legenda manual.

Verificação: 25 testes de fontes/janelas e cinco de retomada passaram, após reproduzir as falhas. A versão da chave foi incrementada; saídas antigas podem precisar ser refeitas uma vez, mas os arquivos anteriores permanecem preservados até a nova renderização terminar.

## Revisão independente — guardas e aprovação atômica

A revisão identificou caminhos auxiliares sem a proteção comum. Descarte agora recusa ID/intenção ativa, resultado incerto ou cancelamento pendente sob a trava do canal. Retirada individual e alteração de legenda adquirem a mesma trava antes de ler/gravar; a legenda de envio parcial aparece como não editável. O painel omite descarte nesses casos.

A aprovação pelo painel salva as edições e assina os arquivos na mesma operação. O pedido inclui a versão da prévia; se outra aba ou edição alterou o material, a aprovação é recusada até atualizar/revisar. A aprovação explícita pela CLI conserva seu fluxo de decisão sobre o projeto atual.

Verificação: regressões novas de descarte, legenda, prévia obsoleta e retirada concorrente, com fornecedor falso. Achados restantes da revisão estão sendo corrigidos em incrementos separados.

## B08 — Pendências editoriais persistentes (primeiro incremento)

Cada edição nova registra idioma detectado/destino, tradução pedida/necessária, resultado da tradução de legenda e textos, disponibilidade/aplicação da legenda, pendências e conclusão da renderização. Falha de tradução deixa aviso persistente no Short e bloqueia aprovação. Texto automático que não foi traduzido conserva os originais e a marca automática para poder repetir a tradução; cache de edição não pula um resultado com pendência. Ausência de palavras/filtro de legendas também aparece como pendência.

Verificação: quatro testes de estados com tradutores falsos e teste de bloqueio na aprovação. Resultados antigos sem registro editorial recebem aviso de ausência de verificação; não se inventa uma checagem retroativa. Limitações: não houve piloto audiovisual, avaliação bilíngue, aferição de fidelidade ou direitos; arquivo renderizado continua sem equivaler a qualidade editorial aprovada. Checklist humano e amostras autorizadas seguem pendentes.

## B07 — Rascunhos, prévia e recuperação

Abrir Textos ou consultar seleção não cria mais rascunho. Edições de título/descrição/tags/seleção persistem em `sessionStorage`, por usuário/projeto/Short, e sobrevivem à recarga na mesma aba. Salvar/aprovar/descartar limpa esse rascunho. A prévia, duração e erros atualizam sem reconstruir os campos em uso; URLs usam a precisão completa da data do arquivo. Músicas vêm do canal do projeto e os rótulos com IA se associam aos campos.

Falhas de publicação voltam a aparecer na fila de trabalho com retomada. Em envio parcial, o painel oferece cancelamento antes de editar; retomar não aprova uma versão nova. A agenda não promete repetição automática quando ela pode estar desativada.

Verificação: teste DOM em Chromium com dados sintéticos passou: abertura sem estado sujo, preservação após recarga, atualização de vídeo/erro/duração com foco no texto, biblioteca do canal correto, rótulos acessíveis e botão visível em 360 e 1280 px. O teste anterior de erros permanece passando. Limitação: valores ainda não enviados do formulário de gancho/tempo/música e rascunhos de legenda/momentos precisam de tratamento adicional; não se declara B07 inteiro concluído.

## B06 — Recursos e instalação

As correções iniciais de SQLite, logs e retorno do instalador foram verificadas: os dez testes de recursos/instalação passam. A suíte original de cortes passa 28/28 e a de plataforma, 17/17 no Windows atual, sem exceção de limpeza. Além disso, o arquivo de upload agora é fechado explicitamente em sucesso e falha; um teste mantém referência ao objeto de mídia e confere fechamento e remoção imediata do arquivo no Windows (as duas variantes falharam antes da correção).

Limitações: não houve instalação em Windows limpo, teste em segunda plataforma, mudança de dependências nem ensaio de atualização/reversão. Esses itens de B06 continuam abertos. A configuração opcional de narração/tradução ausente no diagnóstico não foi alterada.

## B05 — Preservação do manifesto durante nova edição

O estado inicial já incluía cache de transcrição, manifesto de edição e troca do MP4 após validação. Corrigida uma lacuna adicional: ao reprocessar lote existente, salvar o primeiro resultado não remove mais os demais Shorts do manifesto. Os vídeos aguardando substituição recebem `versao_anterior`; uma falha conserva o arquivo reproduzível e essa identificação no painel. A aprovação recusa uma prévia antiga enquanto a edição pedida não terminar.

Verificação: quatro testes de retomada passam, incluindo falha na segunda edição de um lote completo. Os testes conferem preservação dos bytes e da lista de três Shorts. O teste de versão antiga falhou antes da guarda. Ainda falta medir capacidade com material autorizado e validar audiovisual real curto; não há percentual de ganho alegado.

## B04 — Intenção de envio e resultado incerto

Antes de enviar, grava-se intenção com identificador de tentativa, versão, índice e data. O ID retornado é salvo nesse registro antes do `status.json`. Se o status não for salvo, a retomada reutiliza o ID e a data original. Se a queda ocorrer antes de salvar o ID, `publicacao_incerta` impede reenvio cego e cancelamento falsamente concluído. Cancelamento incorpora IDs duráveis ainda ausentes do status e conserva as intenções no histórico.

Recusas explícitas da API admitem nova tentativa; falha de transporte fica pendente. Não se guardam URLs de sessão, chaves ou mensagens de transporte no registro. A interface explica o bloqueio. Três testes novos passaram, simulando queda após aceite remoto, queda antes do status e cancelamento com ID desconhecido; oito testes de segurança seguem passando.

Limitação deliberada: não há busca automática confiável do ID perdido nem comando de reconciliação nesta entrega. O caso permanece bloqueado para conferência assistida; não limpar a intenção para tentar de novo. Serialização local já existia no estado inicial e segue testada entre processos. A vigilância independente e o registro de consultas ainda serão ampliados.

## B04 — Vigia independente e consulta obrigatória

O painel inicia uma vigia independente a cada dez minutos, enquanto permanecer aberto, apenas para canais com Shorts agendados no futuro. Pausar produção ou atingir o limite de revisão não interrompe esse caminho. O worker também mantém sua verificação antes do limite de revisão. Cada consulta registra tentativa, última conclusão válida e falha; a agenda expõe atraso superior a quinze minutos e o último horário válido.

Falha na consulta obrigatória antes de publicar impede novos envios. Restrições consultáveis são recusa, bloqueio por país, idade e ausência do vídeo; mensagens não atribuem automaticamente a causa a Content ID nem garantem ausência universal de direitos autorais. A vigia não funciona com painel fechado e automação desligada; o computador precisa estar ligado.

Verificação: três testes novos de vigia passaram, incluindo independência da produção e preservação da última consulta válida após falha. Os oito testes de segurança continuam passando. Nenhuma consulta à conta real foi feita.

Infraestrutura dos testes de B04/B06: corrigida uma trava no próprio teste de queda de processo no Windows. Após `terminate()`, não se pode sinalizar o `Event` cujo semáforo o processo morto pode ter adquirido. As duas execuções presas foram encerradas; a suíte de segurança passou seus seis testes em nova execução, inclusive recuperação da trava abandonada.

Próxima retomada: procedimento assistido de reconciliação do ID nunca salvo (B03/B04), vigia com painel fechado, ensaio isolado de atualização/restauração (B06/B10) e checklist/piloto audiovisual autorizado (B08). Ampliar medições de rede e tempo humano somente com definição de coleta. As caixas da auditoria original continuam preservadas: entregas parciais não equivalem à conclusão integral das tarefas.

## Continuação — 29/11/2026: B01 reconfirmação assistida

`fontes verificar` classifica cada fonte em ok, atenção (só endereço/login ou nomes antigos ignorados) ou reconfirmar (sem identidade, IDs conflitantes ou duas fontes com a mesma identidade). `fontes reconfirmar` lê o canal cadastrado e mostra a identidade que passaria a valer, sem gravar. A confirmação exige o código da consulta, lê o canal de novo e recusa se mudou, se pertence a outra fonte ou se é de outra plataforma. Autorização, tipo, crédito e vigia são preservados; IDs anteriores, data, responsável e nome lido ficam em `reconfirmacao`. No painel, a aba Canais mostra a situação e o fluxo Conferir identidade → marcar "mesmo criador" → Confirmar.

Verificação: dez testes unittest (oito do módulo, dois das rotas com leitura substituída) e um roteiro Chromium com erro de consulta, foco no alerta, nova tentativa, confirmação recusada e aceita, sem rolagem horizontal em 360/1280 px. Leitura feita no canal real apenas com `verificar`; nenhuma fonte real foi reconfirmada. Reconfirmar não prova a autorização: só atualiza a identidade técnica depois da conferência humana.

## Continuação — 29/11/2026: B03 correção de textos mantendo o ID

Short agendado (somente YouTube, sem restrição nem cancelamento) pode ter título, descrição e tags corrigidos no mesmo vídeo: aba Agendados → ✎ Corrigir textos, rota `POST /api/agenda/{canal}/{pasta}/{indice}/textos` ou `youtube corrigir-textos`. A operação exige a prévia vista, valida que a versão local é a aprovada e a enviada (arquivo, trecho e textos), confere canal e ID no YouTube e envia `videos.update` só com `snippet` — `status`/`publishAt` não são tocados. Só depois da confirmação remota grava textos, versão nova (com `versao_enviada` preservada), intenção e aprovação com `origem: atualizacao_textos`. Falha remota não altera nada local; repetir é seguro porque a atualização é idempotente. Hashtags fixas e convite do canal entram como no envio; mudança deles que afetaria outros Shorts é recusada.

Decisão: a conferência humana trata do audiovisual (contexto, fala, direitos, legenda, enquadramento, áudio). Se estava completa para a versão enviada, é registrada para a nova versão com `herdada_de`, sem apagar o histórico; incompleta continua bloqueando. Shorts com destino Instagram ficam fora, porque a legenda do Reel deriva dos textos.

Verificação: dez testes unittest com YouTube falso (snippet do mesmo ID, agenda preservada, outros Shorts intocados, idempotência, falha remota, prévia antiga, cancelamento, estado, Instagram, arquivo trocado, canal errado, vídeo ausente, conferência herdada/incompleta, reenvio do lote sem novo upload e rota sem vazar mensagem do fornecedor) e roteiro Chromium (botão só no Short elegível, rascunho protegido da atualização periódica, erro com foco preservando texto, payload e retorno em 360/1280 px). Nenhum vídeo real foi alterado.

## Continuação — 29/11/2026: B10 limpeza confirmada

A prévia de `espaco` passou a mostrar um código da lista exata de candidatos. `espaco --limpar <código>` recalcula a lista e recusa se ela mudou; depois, sob a trava de publicação de cada canal, reconfere a proteção do projeto (estado terminal, sem edição pendente, cancelamento, envio incerto ou marca de worker) e cada arquivo (regular, sem link no caminho, mesmo tamanho, ainda antigo, categoria intermediário) antes de apagar. Canal ocupado, projeto reaberto, arquivo alterado ou em uso ficam preservados e aparecem nos avisos. Fontes, saídas e registros nunca são candidatos; pastas não são removidas. Trechos HD apagados voltam a ser baixados se o Short for refeito.

Verificação: seis testes novos (remove só a prévia, código errado/lista nova, projeto reaberto durante a limpeza, arquivo alterado após a prévia, canal ocupado em outra thread, projeto em revisão) mais os oito do inventário. Na instalação real só foi executada a prévia: 37,9 GB lógicos e nenhum candidato com 30+ dias; nada foi apagado.

## Continuação — 29/11/2026: B04 vigia ligada pelo painel

A aba Agendados mostra, quando há Shorts agendados, se a vigia com o painel fechado está ligada. Desligada, explica que ninguém confere restrições sem o painel aberto e oferece "Ativar vigia com o painel fechado"; ligada, informa o intervalo e permite desligar após confirmação. A rota `POST /api/canais/{canal}/vigia` aceita só booleano estrito, usa o `vigia.ativar/pausar` já existente (agendamento `vigia@C`) e devolve mensagens sem detalhes do agendador. A ativação continua sendo decisão da pessoa: publicar não instala tarefa no sistema sozinho.

Verificação: quatro testes de rota com agendador substituído (alternância, canal ocupado, registro antigo ambíguo, falha do sistema sem vazar comando, registro inválido, booleano estrito) e roteiro Chromium (aviso só com agendados, falha mantém estado, ativar, cancelar/confirmar o desligamento, sumir sem agenda, 360/1280 px). Os quatro roteiros anteriores da aba continuam passando. Nenhuma tarefa real foi instalada.

## Continuação — 29/11/2026: B10 backup operacional

`backup criar | conferir | restaurar` passou a operar sobre a instalação real, reaproveitando as primitivas verificadas do ensaio. Detalhes, coordenação e limites em [recuperação de dados](recuperacao-dados.md#backup-operacional-dos-registros). Seis testes sintéticos novos; cópia real em pasta temporária conferida e removida.

### Correção: lugar da correção de textos e auditoria de acessibilidade (B07)

A primeira versão pôs a correção de textos na etapa Textos, mas projetos agendados não aparecem na lista do Painel — o botão ficaria inalcançável. A auditoria abaixo revelou o problema; a correção foi movida para cada Short agendado na aba Agendados (`corrigir_textos.js`), com a prévia e os textos vindos de `/api/agenda` e a atualização periódica suspensa enquanto o formulário está aberto ou com edição.

Nova auditoria Chromium (`teste_interface_acessibilidade.py`) monta Canais (formulário e fonte a conferir), Textos editável e Agendados (vigia e correção aberta) em 360 e 1280 px e exige, para cada controle visível, nome acessível, alcance por teclado e alvo de pelo menos 24×24 px (WCAG 2.2, 2.5.8; links dentro de uma linha de texto são a exceção do critério). Nenhum controle sem nome foi encontrado; os rótulos de caixas de seleção tinham ~21 px de altura e passaram a 28 px. Os 20 roteiros de navegador passam. Limite: a auditoria não substitui teste com leitor de tela nem cobre todas as telas (Conta, Serviços, Revisão e Publicar continuam cobertas só pelos roteiros funcionais).

### B10 — espaço e limpeza no painel

Aba Conta → **Espaço em disco** (só administrador): total, as cinco lives que mais ocupam e, quando há candidatos, "Limpar N MB de arquivos de trabalho" com confirmação. A rota envia o código da prévia exibida; lista diferente é recusada (409) sem apagar. Três testes de rota (prévia e limpeza com código, membro recusado, dias inválidos) e o roteiro Chromium da aba Conta (cancelar e confirmar a limpeza, arquivos mantidos informados, auditoria de acessibilidade da página inteira).

## Continuação — 29/11/2026: B06 conjunto validado, atualização e reversão

`python esteira.py versoes registrar | conferir | atualizar --confirmar | reverter [--arquivo]` (`esteira/versoes_dependencias.py`). Registrar roda a suíte offline e só grava `instalador/versoes-validadas.txt` (pip freeze, sem editáveis nem links) se ela passar. Atualizar guarda as versões atuais em `logs/dependencias/`, instala pelos requirements com `--upgrade`, roda a suíte e, se a instalação ou os testes falharem, reinstala exatamente as versões guardadas e confere o resultado. Reverter guarda o estado atual e reinstala o validado (ou um arquivo guardado). `python instalar.py --versoes-validadas` usa o arquivo como restrição (`-c`). Só o `.venv` muda; dados, canais e credenciais não são tocados, e o código (git) fica fora.

Verificação: sete testes com pip e suíte substituídos (registro só com testes passando, diferenças, atualização boa, reversão por testes falhando e por instalação falhando, reversão manual com cópia do estado anterior, leitura do freeze). Na instalação real só foram executados `registrar` (95 pacotes, Windows e Python 3.13) e `conferir`; nenhuma atualização ou reinstalação foi feita. O conjunto vale para este sistema e esta versão do Python; outra plataforma precisa registrar o próprio. Instalação limpa e ensaio real de atualização/reversão continuam pendentes.

## Continuação — 29/11/2026: B10 tempo humano ativo medido no painel

O Painel soma o tempo de trabalho em cada live contando só intervalos de até 60 s entre interações (clique, tecla, digitação) dentro do cartão dela; pausas maiores e trocas de live não contam. A cada minuto (e ao esconder a aba) envia o acumulado para `POST /api/projetos/{canal}/{pasta}/tempo-humano`, que aceita até 300 s por envio, limita a frequência e guarda em `metricas/humano.json` apenas segundos por conta e por dia — nenhum texto, página ou conteúdo. Envio que falha é repetido no próximo. `metricas` mostra os minutos medidos; `custos` usa o tempo medido quando `--minutos-humanos` não é informado (o valor informado continua tendo prioridade) e registra como pendência que o trabalho fora do painel não entra e quais lives não têm medição.

Verificação: seis testes unittest (soma por pessoa/dia, valores inválidos, arquivo corrompido, métricas e custos medidos/informados, ausência de medição, rota) e roteiro Chromium com relógio controlado (pausa longa, troca de live, interação fora de cartão, falha e nova tentativa, nenhum conteúdo enviado). Bytes de rede continuam sem medição.

### B07 — acessibilidade dos assistentes de conexão

Os roteiros dos assistentes do YouTube (preparar, autorizar, confirmar, horários em 360/1280 px) e do Instagram (confirmar, horários) passaram a aplicar a mesma auditoria. Achado: o campo de arquivo do Google tinha 21 px de altura; todos os campos de arquivo passaram a 44 px, com botão de seleção ampliado. Com isso a auditoria cobre Canais, Textos, Revisão, Publicar, Agendados, Serviços, Conta e os dois assistentes. Teste com leitor de tela real continua pendente.

## Continuação — 29/11/2026: B05 cache de tradução por Short

Refazer um Short (gancho, música, modelo, ajuste visual) não traduz de novo a legenda nem o gancho/título/descrição quando a entrada é a mesma. `traducao.com_cache` guarda em `cortes/corte_N_traducao_cache.json` até 20 traduções, com chave por tipo (legenda ou textos), texto/palavras de entrada, idioma de origem, contexto do canal e tradutor em uso (provedor/modelo). Trocar o tradutor, o idioma ou o texto invalida; uma tradução que falhou nunca é guardada, então a pendência editorial continua sendo tentada de novo. Arquivo corrompido é ignorado. A transcrição já tinha cache próprio por fonte/intervalo/idioma/modelo.

Verificação: cinco testes (reaproveitamento e invalidação por entrada/idioma/tipo, troca de tradutor, falha não guardada, limite e arquivo corrompido, duas edições seguidas com uma tradução só) e as suítes de estado editorial, retomada e falhas de edição. Ganho de tempo e custo real não foi medido.

## Continuação — 29/11/2026: B08 relatório do piloto de qualidade

`python esteira.py qualidade --canal C [--json]` (`esteira/relatorio_qualidade.py`) consolida, só lendo registros locais: Shorts conferidos sem ressalva, para corrigir, rejeitados e sem conferência; problemas por critério; motivos escritos na revisão; pendências da edição (tradução, legenda); aprovados, enviados e de lives descartadas; tempo humano ativo medido e minutos por Short conferido. Taxas só contam Shorts com decisão humana e não dividem por zero. "Validar tudo" passa a registrar `origem: lote`; registros antigos com o mesmo instante em vários Shorts aparecem como "provável lote", porque marcar todos os critérios de uma vez não equivale a conferir Short a Short.

Na instalação real: 40 Shorts em 4 lives, 30 conferidos — todos no mesmo instante por live, ou seja, via "Validar tudo" —, nenhuma correção ou rejeição registrada e 10 Shorts com tradução da legenda e dos textos pendente (não há tradutor configurado). Isso mostra que ainda não existe evidência de piloto: o relatório está pronto para quando houver conferências Short a Short com amostras autorizadas.

Verificação: três testes novos (situações, critérios, motivos, lotes marcados e prováveis, aprovados/enviados/descartados, tempo humano, divisão por zero, registros corrompidos) e a regressão do "Validar tudo" passa a exigir a origem.

### B08 — contexto antes e depois do corte

Cada Short da etapa Revisão mostra "Ver o contexto na live (a partir de HH:MM:SS)", que abre a live original 15 s antes do corte, e o instante em que o Short começa. O tempo soma o início do arquivo baixado ao início do corte. YouTube recebe `t=Ns` e VOD da Twitch `t=XhYmZs`; Kick abre o link sem tempo, com o horário escrito para procurar. Dois testes unittest (formatos por plataforma, limite em zero, domínio desconhecido, soma do deslocamento, Short sem tempo, live sem link) e o cenário Revisão da auditoria confere link, horário e acessibilidade. Ajuste manual de limites já existia em "Mudar o vídeo deste Short"; ajuste de área/enquadramento continua só pelo modelo de layout.

## Continuação — 29/11/2026: B03 agendar envio recuperado sem data

Um ID recuperado pela reconciliação sem `publishAt` deixava a publicação parada. Agora, na etapa Publicar, cada envio assim mostra "Agendar este envio" (`POST /api/agenda/{canal}/{pasta}/{indice}/agendar-envio`, `esteira/agendar_recuperado.py`). A ação exige a versão atual aprovada e igual à enviada, conferência humana sem pendência, ausência de cancelamento e de envio incerto; confere no YouTube que o vídeo é do canal conectado, foi aceito e segue privado e sem data; escolhe o próximo horário livre (agenda local e do YouTube, antecedência do canal) e faz `videos.update` só com `status`. Grava data, intenção e histórico só depois da confirmação; não muda o estado do projeto, e o resto do lote segue pela publicação normal sem reenviar o recuperado.

Verificação: seis testes com YouTube falso (horário correto no fuso do canal, nenhum reenvio, repetição recusada, lote seguinte só envia o que falta, versão não aprovada ou diferente do envio, conferência pendente, vídeo público/com data/recusado/de outro canal, cancelamento e envio incerto) e roteiro Chromium (botão só no envio sem data, erro explicado, sucesso, acessibilidade, 360/1280 px). Nenhum vídeo real foi alterado.

## Continuação — 01/12/2026 (noite): vigia automática, rede, instalação e ensaios reais

Decisões do responsável nesta rodada (perguntadas antes de começar): a vigia liga sozinha ao agendar e avisa; instalação limpa numa cópia isolada mais um container Linux; medição do B05 numa cópia de uma live real; e quatro itens feitos junto com ele (fonte antiga, tradutor local, leitor de tela e ensaio no YouTube real).

- **B01:** a fonte antiga em atenção (IShowSpeed) já tinha sido reconfirmada em 30/11; `fontes verificar` mostra as 5 fontes ✔. Nada a fazer.
- **B04 — vigia automática:** ver [vigia dos agendados](vigia-agendados.md#ligada-sozinha-ao-agendar-01122026). Liga depois de agendar e no ciclo do painel; desliga sozinha sem agendados só quando foi ligada sozinha; desligada pela pessoa não volta. Doze testes com agendador substituído e roteiro Chromium. A revisão própria achou um erro grave antes do commit: o gancho tinha sido inserido abaixo do decorador `@exclusiva_por_canal`, tirando a trava de `publicar` (os cortes continuavam protegidos só porque `publicar_cortes` também é decorado; vídeos longos ficariam sem trava). Corrigido, com regressão que falha com o erro reintroduzido.
- **B10 — bytes de rede:** `metricas.registrar_rede`. Download HLS (Twitch/Kick) conta os bytes recebidos, inclusive numa tentativa que falha no meio; download inteiro pelo yt-dlp, chat, legendas e envios ao YouTube/Instagram usam o tamanho do arquivo (marcado como aproximado); trecho recodificado pelo FFmpeg fica registrado como "sem medição". `metricas` mostra MB baixados/enviados e `custos` aceita a tarifa opcional `rede_gb`. Nenhum endereço, nome de arquivo ou conteúdo é guardado. Oito testes. Projetos antigos aparecem como "sem medição", sem estimativa retroativa.
- **B08 — tradutor:** Ollama instalado com `qwen2.5:7b` (GPU RTX 3060), conexão cadastrada na conta do painel e testada ("Ollama conectado"); o diagnóstico mostra ✔ em modelo de linguagem e tradução. Os 10 Shorts com tradução pendente eram todos da live descartada "I survived 100 hours in GTA 6": não há o que retraduzir.
- **B06 — teste quebrado pelo merge:** `teste_agenda_contas.py` importava `painel` sem pôr a raiz no caminho; com `discover -s testes` (o mesmo usado por `versoes registrar/atualizar`) a suíte falhava e qualquer atualização seria revertida. Corrigido também em `teste_contas_publicacao.py`.
- **B06 — instalação limpa no Windows** (clone isolado em pasta temporária, `.venv` próprio): instalação com o conjunto validado, conferência igual, 474 testes, atualização real (5 pacotes subiram e os testes passaram), reversão e conferência igual; depois, atualização com um teste propositalmente quebrado voltou sozinha às versões anteriores. Achado: num Windows sem FFmpeg no PATH, o instalador instalava pelo winget, mas o diagnóstico final não o achava (PATH só muda em terminais novos) e a instalação terminava "incompleta". Agora o instalador e a esteira usam o atalho do winget (`%LOCALAPPDATA%\Microsoft\WinGet\Links`); a reinstalação terminou com saída 0. Dois testes novos.
- **B05 — ganho medido** numa cópia da live "Impossível não rir" (10 Shorts, YouTube, RTX 3060): edição fria 333,5 s (média 33 s por Short), retomada sem mudanças 2,2 s (0,03 s por Short reaproveitado) e refazer um Short com gancho novo 19 s.
- **B07 — leitor de tela:** o responsável percorreu Agendados e Canais com o Narrador do Windows só pelo teclado: todos os controles foram anunciados com nome claro.
- **B10 — OAuth:** renovação do token pelo caminho real da esteira (`_credenciais` com o token vencido em memória): renovado, arquivo regravado e a API respondeu como o canal conectado.
- **B03 — envio real:** com autorização explícita, o publicador real tentou enviar um vídeo sintético (barras de cor, 5 s) como privado; o YouTube recusou na abertura da sessão com "limite de envios do dia" (os Shorts reais do dia já tinham usado o limite do canal). A recusa foi tratada como explícita e repetível, sem vídeo criado e sem envio incerto. O ensaio de envio → correção de textos → cancelamento continua pendente para outro dia.
- **B10 — backup com identidade do canal:** a restauração mostrou que o backup não levava `assets/` (logo, foto) nem `trilhas/` (músicas). Agora entram, até 50 MB por arquivo, sem links nem vínculos físicos. Um teste novo.
- **B06/B04 — Linux real** (container Debian descartável, Python 3.12, sem segredos): instalação do zero, 476 testes (4 pulados), cortes 29/29, plataforma 21/21 e `versoes registrar` (94 pacotes, conjunto próprio do Linux, só no container). O Chromium exigiu `playwright install-deps` (bibliotecas do sistema): o instalador avisou com o comando certo e o diagnóstico marcou ✖, como documentado. Vigia pelo cron de verdade: `vigia ativar` gravou `*/10 * * * * … # esteira-canal-dark:vigia@ensaio_linux`, o cron executou a vigia no horário (log "ensaio_linux: sem_agendados") e `vigia pausar` tirou a linha. O timer do systemd de usuário (preferido quando há sessão) e o macOS continuam sem ensaio real: precisam de uma máquina com sessão de usuário e de um Mac.
- **B10 — estação completa restaurada** (pasta temporária; segredos não copiados): código pelo git, `instalar.py --versoes-validadas` (saída 0), `backup criar` da instalação real (63 registros, conferido), `backup restaurar` em pasta nova e cópia dos registros para a estação. Resultado: canal, as 5 fontes com as autorizações, os 7 projetos com os mesmos estados e a mesma agenda da instalação real (0 agendados futuros, 20 publicados, 20 retirados), painel da estação respondendo na porta 8799 com a conta administradora, e o painel real intacto. O que a pessoa refaz numa estação nova, por desenho: provisionar `dados/.chave_plataforma` guardada à parte (sem ela as conexões de IA da conta aparecem como não configuradas), `.env`, `client_secret.json` e reconectar o YouTube; vídeos voltam por `cortes continuar` a partir da live. Achado corrigido: logo e músicas do canal não entravam no backup.

Verificação final: 480 testes unittest pelo mesmo `discover -s testes` do `versoes`, cortes 29/29, plataforma 21/21, 27 roteiros de navegador, sintaxe dos JavaScripts e `git diff --check`. Nenhuma tarefa real do agendador foi criada; nenhum vídeo foi enviado (o único envio real tentado foi recusado pelo YouTube antes de criar o vídeo); a agenda e o histórico reais não foram tocados pelos ensaios. Instalações feitas no computador: Ollama + `qwen2.5:7b` (pedido do responsável) e o FFmpeg pelo winget durante o ensaio de instalação limpa.

Continua aberto: ensaio de envio/correção/cancelamento no YouTube real quando o limite diário do canal permitir (o roteiro está pronto); timer do systemd de usuário e macOS reais; piloto audiovisual com ~12 trechos autorizados e conferência Short a Short das 20 conferências feitas pelo "Validar tudo"; reiniciar o painel para carregar esta versão (a vigia automática passa a valer a partir daí).

## Continuação — 02/12/2026: fechamento de B03 e B04 e preparação do piloto B08

Decisões do responsável (perguntadas antes de começar): não repetir o envio real no YouTube; encerrar o macOS sem ensaio real; piloto com as lives "early access" e "easter eggs"; criar uma conferência posterior para os Shorts que passaram pelo "Validar tudo".

- **B03 — encerrado.** Decisão de não repetir o envio de teste no YouTube real. A evidência fica: fluxo completo (envio com intenção, correção de textos no mesmo ID, cancelamento, reconciliação, agendar envio sem data) nos testes com YouTube falso; renovação do OAuth no caminho real; e a recusa real por "limite de envios do dia" tratada como recusa explícita e repetível, sem vídeo criado (01/12). Risco aceito: a chamada `videos.update` de cancelamento e de correção de textos não foi exercitada contra a API real nesta série de ensaios; o uso real anterior dá evidência parcial: os 10 Shorts da live "easter eggs" foram retirados da agenda pela aba Agendados em 28–30/11 com `videos.update` (privado, sem `publishAt`) em `restricoes_youtube.tornar_privado`; o cancelamento usa código equivalente, mas separado, em `m6_publicacao`, que não teve chamada real.
- **B04 — encerrado.** Timer do systemd de usuário ensaiado num Linux real (container com systemd como PID 1 e *linger*): criado, executado à mão, disparado sozinho no horário e desabilitado ao pausar. Descrição da unidade corrigida para "vigia dos agendados". macOS sem ensaio real por decisão do responsável, registrado em [vigia dos agendados](vigia-agendados.md).
- **B08 — conferência posterior** ([revisão humana](revisao-humana.md#conferência-posterior-piloto-b08-02122026)). A conferência normal é bloqueada quando já há envio no YouTube; isso atingia os 20 Shorts do "Validar tudo" (lives de 30/11) e a live "easter eggs" (10 Shorts enviados e depois retirados da agenda; a tentativa de refazer a edição em 01/12 parou por isso, e o projeto ficou em erro). Agora cada Short da aba Agendados tem "Conferir este Short (piloto)", que entra no relatório de qualidade sem mudar aprovação, agenda ou vídeo. A live "easter eggs" não precisou de cancelamento nem de nova edição para o piloto.
- **Piloto montado, à espera da conferência humana:** 10 Shorts da live "early access" (pendente de revisão; as conferências antigas eram todas do mesmo instante) na etapa Revisão, 10 da "easter eggs" e os 20 do "Validar tudo" na aba Agendados. O relatório final é `python esteira.py qualidade --canal forgecortes`.

### 02/12/2026 — refazer live já publicada, com cancelamento só na esteira

Pedido do responsável: na live "OS MELHORES EASTER EGGS DE GTA 6", o refazer era bloqueado ("tem envios no YouTube"); ao clicar, mostrar os alertas e, com um OK, cancelar os agendamentos só no sistema, sem refletir no YouTube ou no Instagram. Antes de implementar, uma consulta só de leitura ao YouTube mostrou que **os 40 Shorts com ID estavam públicos**, inclusive os 20 que a esteira registrava como "retirados (privados)" — o registro local estava dessincronizado (a vigia só confere agendados).

- `esteira/sincronizar_youtube.py` e `youtube sincronizar --canal C [--projeto P]`: só `videos.list`; atualiza o registro local para o estado real (público, agendado, privado, não encontrado), guarda `youtube_real` por Short, libera a agenda local do que ficou privado/sumiu e alerta cada diferença.
- `esteira/cancelamento_local.py`: `preparar` (sincroniza e monta os alertas com um código da situação) e `cancelar` (com o código): IDs vão para `youtube_cancelado`/`youtube_cancelamentos` com `local: true` e `sem_alterar_plataformas: true`, a fila do Instagram vai para o histórico, a agenda local é liberada, a aprovação é desfeita, o pedido de cancelamento antigo é descartado e a live volta para revisão. Recusa envio em andamento ou incerto e live de várias contas.
- Painel: "Antes de refazer" em Reiniciar etapa (uma tela só, com o que a etapa faz), Refazer todos os Shorts e uma faixa "🔓 Liberar para refazer" em Momentos, Legenda e Textos. Alerta em vermelho que vídeos públicos/agendados continuam no YouTube e que aprovar a nova versão sobe vídeos novos com os mesmos trechos.

Verificação: cinco testes com YouTube falso que falha em qualquer escrita (sincronização, alertas, cancelamento local completo, YouTube fora do ar, recusas, rotas) e o roteiro Chromium `teste_interface_refazer.py`; suíte 491/491, cortes 29/29, plataforma 21/21, 29 roteiros de navegador.
