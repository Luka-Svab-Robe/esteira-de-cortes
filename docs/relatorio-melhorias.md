# Avaliação da Esteira de Cortes e plano de melhorias

**Data:** 27/11/2026, referência de calendário de São Paulo. **Revisão analisada:** `dd848ef`. **Escopo:** investigação; nenhuma implementação, publicação ou alteração operacional autorizada nesta etapa. Este documento e o [backlog executável](backlog-melhorias.md) são propostas para decisão posterior.

## 1. Resumo executivo

A Esteira já contém uma implementação substancial: cadastro de fontes, ingestão de três plataformas, seleção por sinais e transcrição, composição vertical, legendas, tradução, edição individual e agendamento no YouTube. Seu melhor uso inicial parece ser **uma ferramenta local de assistência editorial para um editor ou pequena equipe que trabalha com fontes próprias ou autorizadas**, especialmente lives recorrentes em português. Essa conclusão é uma avaliação de produto, não uma validação de demanda.

A recomendação principal é concentrar o próximo ciclo em **confiabilidade e controle editorial no fluxo de cortes**, antes de ampliar formatos ou prometer operação autônoma. O valor está em reduzir busca, montagem repetitiva e retrabalho, mantendo uma decisão humana clara sobre o material que será publicado. Ainda não há evidência de que os momentos escolhidos sejam melhores que uma seleção manual, de economia líquida de tempo ou de custo competitivo por Short aprovado.

Os problemas de maior consequência estão nos limites entre etapas. A autorização pode corresponder ao criador errado; o cancelamento não sincroniza com um envio em andamento; uma falha parcial pode deixar no YouTube uma versão diferente da corrigida localmente; a retomada de edição apaga saídas antes de concluir suas substitutas. São problemas corrigíveis no desenho atual, sem reescrever o sistema.

**Três frentes com maior impacto:**

1. Tornar autorização, aprovação, envio e cancelamento consistentes, com controle por fonte, Short e versão aprovada.
2. Retomar trabalhos por Short, preservando resultados concluídos e reaproveitando transcrição e tradução.
3. Medir qualidade editorial e tempo humano em uma amostra autorizada, com revisão que exponha falhas de contexto, tradução, legenda e enquadramento.

O risco principal é **confirmar um cancelamento enquanto outro Short do lote ainda pode terminar agendado**. A cadeia está evidenciada no código, mas não foi executada contra uma conta real nem reproduzida com um publicador simulado nesta auditoria. O diferencial mais promissor é a combinação de operação local, contexto de canais recorrentes, português, edição individual e rastreabilidade de fontes; legenda automática e escolha por IA, isoladamente, já aparecem em alternativas comerciais.

### O que foi efetivamente verificado

| Verificação local | Resultado | O que permite concluir |
|---|---|---|
| `python esteira.py diagnostico --rapido` | Saída 1; quatro itens críticos | O ambiente desta cópia ainda não produz vídeos: faltam pacotes, FFmpeg, Playwright e Edge-TTS; há outros avisos |
| `python testes/teste_cortes.py` | 27/28; saída 1 | Regras cobertas passaram, exceto um caso que falhou na limpeza de log temporário aberto no Windows |
| `python testes/teste_plataforma.py` | 16/17; saída 1 e erro adicional na limpeza final | Um caso falhou ao remover SQLite temporário aberto; também houve falha ao limpar o histórico temporário |
| Análise de sintaxe com `ast.parse`, sem gerar arquivos compilados | 56 arquivos Python; zero erros de sintaxe | A sintaxe é aceita pelo Python 3.13.7 usado; não demonstra funcionamento das integrações |
| Requisições HTTP em memória, com dados temporários | Página, JS, saúde e sessão: 200; canais anônimo: 401; escrita sem cabeçalho: 403; Host inválido: 400; modo sem senha com cliente não local: 400 | As barreiras básicas desses caminhos responderam como esperado; nenhuma conta foi criada nessa verificação |
| Provas sintéticas de fontes e mapa de repetição | Associação indevida por nome reproduzida; `IndexError` e pontuação no fim da janela reproduzidos | Dois defeitos específicos comprovados sem live, mídia ou fornecedor |
| Investigação de arquivos abertos | Log anexado impede remoção no Windows; coleta de objetos liberou o SQLite do histórico | Há problemas de ciclo de vida de recursos; não é prova de corrupção do banco |

As suítes somam **43 casos aprovados em 45**, mas ambas terminaram com erro. Mensagens de agendamento e restrição nos testes pertencem a substitutos locais do YouTube; nenhum vídeo foi enviado. Não foi executado o teste de fumaça audiovisual, que usa dependências ausentes e escreve canal/projetos de teste na estrutura normal.

## 2. Mapa do produto e da arquitetura

### Componentes e responsabilidades

```mermaid
flowchart TD
    U[Usuário ou agente] --> UI[Painel local e linha de comando]
    UI --> F[Identificação da fonte e autorização]
    F --> I[Ingestão: yt-dlp e HLS]
    I --> A[Transcrição e sinais de interesse]
    A --> M[Momentos: regras, modelo ou agente]
    M --> E[Edição: FFmpeg, câmera e templates]
    E --> L[Legenda e tradução]
    L --> T[Textos, crédito e hashtags]
    T --> R[Revisão humana]
    R --> P[Envio privado e agendamento no YouTube]
    P --> V[Checagem de restrições visíveis pela API]
    UI --> D[Fluxo narrado: pesquisa, roteiro e voz]
    D --> E2[Cenas, vídeo longo, Shorts e capas]
    UI -. lê e grava .-> S[JSON e arquivos por projeto; SQLite por canal e contas]
    W[Agendador do sistema e worker] --> I
    W --> P
```

O diagrama representa responsabilidades, não processos independentes. Legendas e textos são apresentados como etapas no painel, mas a geração automática de ambos ocorre dentro da edição. A revisão humana é o padrão; existe desativação explícita por canal. O acompanhamento implementado concentra-se em agenda/restrições, sem um ciclo completo de aprendizagem por desempenho editorial.

| Camada | Implementação real e referências | Avaliação |
|---|---|---|
| Entrada e operação | [esteira.py:18](../esteira.py#L18), [servidor.py:32](../painel/servidor.py#L32), módulos JS em `painel/static/js/` | Linha de comando reentra no ambiente virtual; painel FastAPI local e interface JavaScript modular |
| Canais e fontes | `esteira/canal.py`, [fontes.py:93](../esteira/cortes/fontes.py#L93), [orquestrador de cortes:78](../esteira/cortes/orquestrador.py#L78) | Identidade visual/editorial por canal; fonte de live separada do canal que publica |
| Ingestão | [plano de download:171](../esteira/cortes/orquestrador.py#L171), `esteira/cortes/ingestao.py`, `hls.py` | Twitch/Kick: trecho leve e obtenção HD por momento; YouTube: download inteiro mesmo quando a análise recebe um trecho |
| Análise | [analise.py:98](../esteira/cortes/analise.py#L98), [analise.py:159](../esteira/cortes/analise.py#L159), [orquestrador:472](../esteira/cortes/orquestrador.py#L472) | VTT quando disponível; caso contrário Whisper em CPU; combina chat, repetição e volume |
| Seleção | [analise.py:222](../esteira/cortes/analise.py#L222), [analise.py:257](../esteira/cortes/analise.py#L257) | Gera candidatos, remove sobreposição e pede seleção textual; modelo não assiste às imagens |
| Edição | [edicao.py:369](../esteira/cortes/edicao.py#L369), `camera.py`, `efeitos.py`, `templates/cenas/` | Layout, gancho, legenda, música, tratamento de voz e masterização por Short |
| Correção editorial | [reeditar_corte:623](../esteira/cortes/orquestrador.py#L623), [rotas_legenda.py:88](../painel/rotas_legenda.py#L88), `painel/copiloto.py` | Refaz um Short, permite ajustar texto/tempo da legenda e preservar textos editados |
| Persistência | [projeto.py:125](../esteira/projeto.py#L125), [util.py:116](../esteira/util.py#L116), [historico.py:15](../esteira/historico.py#L15), `painel/contas.py` | JSON por projeto, SQLite de histórico/agenda por canal, SQLite de contas; não há transação única entre esses meios |
| Publicação | [m6_publicacao.py:494](../esteira/modulos/m6_publicacao.py#L494), [restricoes_youtube.py:70](../esteira/modulos/restricoes_youtube.py#L70) | Upload retomável em memória, registro de IDs, agenda e retirada de vídeos com determinadas restrições |
| Automação | [automacao.py:43](../esteira/automacao.py#L43), [automacao.py:276](../esteira/automacao.py#L276) | Agendador nativo do sistema; worker com trava própria, limite de pendências e retomada de publicação |

### Fluxo de cortes: implementado, parcial e ainda não demonstrado

1. **Fonte autorizada:** há cadastro e registro textual de autorização; a identidade usada para concedê-la tem o defeito F01. O sistema registra uma declaração, sem verificar sua validade jurídica.
2. **Ingestão:** há implementações específicas e alternativas para plataformas, mas nenhum download foi testado nesta sessão. A economia por trecho é evidenciada no plano de Twitch/Kick, não deve ser prometida igualmente para YouTube.
3. **Transcrição:** análise e legendagem final são passagens diferentes. A análise usa Whisper `base` por padrão e a edição `small`, ambos em CPU; há configuração. Não foram medidos acerto, duração ou memória total.
4. **Momentos:** sinais e candidatos existem; seleção por modelo/agente recebe texto e pontuação. Contexto visual, música protegida e publicidade não são verificados pelo seletor.
5. **Edição, legenda e textos:** há implementação e testes de regras. Não há amostra nesta cópia para confirmar aparência, inteligibilidade, sincronismo e tradução.
6. **Revisão:** existe edição individual e checagem de campos. O [revisor-de-qualidade:10](../.claude/agents/revisor-de-qualidade.md#L10) descreve um procedimento de agente; esse arquivo não comprova a execução automática de toda a inspeção audiovisual.
7. **Publicação:** IDs já gravados são pulados na retomada comum. Concorrência, cancelamento e resultado incerto de upload têm lacunas relevantes.
8. **Acompanhamento:** há consultas de agenda e restrições; não foi encontrada coleta sistemática de retenção, causas de reprovação e desempenho para melhorar a próxima seleção. Essa ausência se refere ao código inspecionado, não à operação externa dos criadores.

### Produção de vídeos narrados

O fluxo é real no código: pesquisa web → roteiro estruturado por modelo, agente ou regras → blocos de voz Kokoro/Edge com auditoria Whisper → cenas HTML e mídia → montagem/masterização → Shorts → thumbnails → metadados e aprovação. Referências: [orquestrador.py:27](../esteira/orquestrador.py#L27), [m1_roteiro.py:469](../esteira/modulos/m1_roteiro.py#L469), [m2_narracao.py:446](../esteira/modulos/m2_narracao.py#L446), [m3_montagem.py:440](../esteira/modulos/m3_montagem.py#L440).

Há cache por bloco e cuidado para manter uma voz única. Entretanto, o painel atual filtra canais de cortes, deixando o caminho de revisão dos vídeos narrados incompatível com a orientação documental de simplesmente abrir o painel. A presença de funções antigas de aprovação não resolve a ausência dessa jornada na tela. Ver [servidor.py:119](../painel/servidor.py#L119) e [servidor.py:412](../painel/servidor.py#L412).

## 3. Pontos fortes que merecem ser preservados

- **Correção individual e controle humano.** Refazer um Short e editar sua legenda são capacidades concretas, mais úteis que obrigar o editor a repetir a live inteira. Preservar esses caminhos como operações centrais: [orquestrador de cortes:623](../esteira/cortes/orquestrador.py#L623), [rotas_legenda.py:88](../painel/rotas_legenda.py#L88).
- **Deduplicação temporal em várias etapas.** A regra compara sobreposição de momentos, inclusive entre rodadas, em vez de depender do título: [analise.py:277](../esteira/cortes/analise.py#L277), [m6_publicacao.py:473](../esteira/modulos/m6_publicacao.py#L473). Os testes locais confirmam os cenários sequenciais cobertos, sem garantir concorrência.
- **Ingestão leve seguida de HD na Twitch/Kick.** É uma economia estrutural plausível de rede e trabalho exploratório: [orquestrador:171](../esteira/cortes/orquestrador.py#L171), [edicao.py:284](../esteira/cortes/edicao.py#L284). Não há medição nesta auditoria.
- **Tratamento de áudio com intenção técnica.** Há redução de trilha durante fala, tratamento de voz e normalização; o código mede loudness, em vez de apenas aplicar ganho arbitrário: [edicao.py:342](../esteira/cortes/edicao.py#L342), [ffmpeg.py:187](../esteira/ffmpeg.py#L187). O alvo configurado não comprova qualidade auditiva de cada amostra.
- **Proteções de acesso relevantes já existem.** Senhas com scrypt, comparação constante, sessões com hash, chaves de IA cifradas, propriedade de canais, Host validado e escrita com cabeçalho obrigatório: [contas.py:43](../painel/contas.py#L43), [contas.py:89](../painel/contas.py#L89), [sessao.py:82](../painel/sessao.py#L82), [servidor.py:72](../painel/servidor.py#L72). Evitar uma reescrita que descarte essas garantias.
- **Crédito, configuração e textos manuais têm lugar explícito.** Fonte, link, hashtags e edição do dono integram os metadados: [orquestrador de cortes:573](../esteira/cortes/orquestrador.py#L573), [orquestrador:592](../esteira/cortes/orquestrador.py#L592). É uma base útil para rastreabilidade.
- **Base local simples de operar e inspecionar.** Artefatos por projeto, JSON com troca atômica e histórico SQLite favorecem diagnóstico e recuperação manual: [util.py:116](../esteira/util.py#L116). O fluxo narrado já demonstra cache por entradas em [m2_narracao.py:470](../esteira/modulos/m2_narracao.py#L470); o mesmo princípio pode ser aplicado aos cortes.
- **Alguns cuidados de interface já estão presentes.** Diálogos nativos, avisos acessíveis, redução de animação, adaptação por largura e cache que evita APIs/arquivos pessoais: [base.js:59](../painel/static/js/base.js#L59), [index.html:195](../painel/static/index.html#L195), [estilo.css:254](../painel/static/estilo.css#L254), [sw.js:47](../painel/static/sw.js#L47).

## 4. Achados com evidências, gravidade e grau de certeza

**Legenda:** **E** = confirmado por execução local isolada; **C** = evidenciado por caminho de código; **H** = hipótese a validar com usuários/amostras; **N** = não verificado. Gravidade alta significa risco de publicação indevida, perda de trabalho ou quebra de jornada principal; média indica retrabalho, confiabilidade ou acesso prejudicados. Prioridade de execução aparece na seção 7. Não foi observado incidente em produção.

| ID | Achado e consequência | Gravidade / certeza | Evidência principal |
|---|---|---|---|
| F01 | Nomes livres e identificadores de plataformas diferentes podem conceder autorização à fonte errada; cadastro também pode substituir outra fonte | Alta / E para associação; C para substituição | [fontes.py:93](../esteira/cortes/fontes.py#L93), [fontes.py:108](../esteira/cortes/fontes.py#L108), [fontes.py:134](../esteira/cortes/fontes.py#L134), [verificar:94](../esteira/cortes/orquestrador.py#L94) |
| F02 | Mapa de repetição anterior ao trecho gera índice negativo; pode derrubar a análise ou valorizar o final da janela erradamente | Alta / E | [orquestrador:482](../esteira/cortes/orquestrador.py#L482), [analise.py:171](../esteira/cortes/analise.py#L171) |
| F03 | Cancelamento não coordena com publicação em andamento; um novo ID pode continuar agendado depois da confirmação | Alta / C | [servidor.py:648](../painel/servidor.py#L648), [m6_publicacao.py:305](../esteira/modulos/m6_publicacao.py#L305), [m6_publicacao.py:527](../esteira/modulos/m6_publicacao.py#L527) |
| F04 | Painel, CLI e worker não compartilham exclusão de publicação; agenda e trechos não são reservados transacionalmente. Queda após aceite remoto pode deixar upload órfão | Alta / C para concorrência; média / C para janela de queda | [servidor.py:229](../painel/servidor.py#L229), [automacao.py:266](../esteira/automacao.py#L266), [historico.py:29](../esteira/historico.py#L29), [m6_publicacao.py:220](../esteira/modulos/m6_publicacao.py#L220), [m6_publicacao.py:540](../esteira/modulos/m6_publicacao.py#L540) |
| F05 | Em `erro_publicacao`, Short já enviado pode ser corrigido localmente; a retomada pula seu índice e mantém a versão antiga no YouTube | Alta / C | [servidor.py:814](../painel/servidor.py#L814), [reeditar_corte:627](../esteira/cortes/orquestrador.py#L627), [m6_publicacao.py:529](../esteira/modulos/m6_publicacao.py#L529) |
| F06 | Vigia de restrições depende de novas execuções; limite de pendências interrompe o worker antes da checagem. Consulta com falha não impede envio | Alta / C | [automacao.py:293](../esteira/automacao.py#L293), [automacao.py:303](../esteira/automacao.py#L303), [m6_publicacao.py:504](../esteira/modulos/m6_publicacao.py#L504), [restricoes_youtube.py:104](../esteira/modulos/restricoes_youtube.py#L104) |
| F07 | Edição comum apaga os `corte_*` antes de gerar substitutos; grava manifesto ao final e retranscreve na retomada | Alta / C | [orquestrador:706](../esteira/cortes/orquestrador.py#L706), [orquestrador:714](../esteira/cortes/orquestrador.py#L714), [edicao.py:384](../esteira/cortes/edicao.py#L384) |
| F08 | Tradução pode falhar e conservar idioma original com aviso só no log; textos automáticos são depois marcados como não automáticos, dificultando nova tentativa | Média/alta conforme promessa editorial / C | [edicao.py:399](../esteira/cortes/edicao.py#L399), [orquestrador:612](../esteira/cortes/orquestrador.py#L612), [traducao.py:146](../esteira/cortes/traducao.py#L146) |
| F09 | Checagem automática valida campos e marcadores; não comprova legenda presente/sincronizada, tradução fiel, áudio ou enquadramento. Aprovação não exige passar essa checagem | Alta com operação sem revisão / C | [rotas_etapas.py:261](../painel/rotas_etapas.py#L261), [edicao.py:457](../esteira/cortes/edicao.py#L457), [aprovar:121](../esteira/orquestrador.py#L121) |
| F10 | `erro_publicacao` sai do pipeline e a fila não expõe o botão de tentar novamente. Abrir Textos cria rascunho que pode impedir atualização de prévia e erro após refazer | Alta / C; comportamento DOM N | [projetos.js:19](../painel/static/js/projetos.js#L19), [projetos.js:49](../painel/static/js/projetos.js#L49), [textos.js:40](../painel/static/js/textos.js#L40), [projetos.js:78](../painel/static/js/projetos.js#L78), [agendados.js:91](../painel/static/js/agendados.js#L91) |
| F11 | Trocar etapa pode perder edição de momentos/legenda; editor individual pode usar biblioteca e padrão do canal global em projeto de outro canal | Média / C; comportamento DOM N | [projetos.js:146](../painel/static/js/projetos.js#L146), [projetos.js:166](../painel/static/js/projetos.js#L166), [textos.js:79](../painel/static/js/textos.js#L79), [projetos.js:196](../painel/static/js/projetos.js#L196) |
| F12 | Worker agendado não resolve conexões de IA do proprietário, ao contrário do processo iniciado pelo painel; automático e manual podem usar fornecedores/configurações diferentes | Alta para promessa de isolamento e consistência / C | [automacao.py:43](../esteira/automacao.py#L43), [automacao.py:282](../esteira/automacao.py#L282), [servidor.py:364](../painel/servidor.py#L364), [contas.py:375](../painel/contas.py#L375) |
| F13 | Instalador Python ignora retorno do diagnóstico final; instalador Windows continua após falha de preparo e termina com mensagem de instalado | Alta na adoção / C; instalação completa N | [instalar.py:38](../instalar.py#L38), [instalar.py:201](../instalar.py#L201), [esteira.nsi:60](../instalador/windows/esteira.nsi#L60) |
| F14 | Logs e conexões SQLite têm encerramento insuficiente/diferido. As suítes falham ao remover temporários no Windows | Média / E para falha e log; C para ciclo de vida SQLite | [log.py:34](../esteira/log.py#L34), [contas.py:43](../painel/contas.py#L43), [historico.py:54](../esteira/historico.py#L54), [teste_cortes.py:128](../testes/teste_cortes.py#L128), [teste_plataforma.py:404](../testes/teste_plataforma.py#L404) |
| F15 | Vídeos narrados existem, mas o painel atual exclui seus canais/projetos; revisão prometida não tem percurso correspondente | Alta para esse formato / C | [README.md:47](../README.md#L47), [servidor.py:119](../painel/servidor.py#L119), [servidor.py:412](../painel/servidor.py#L412), [servidor.py:436](../painel/servidor.py#L436) |
| F16 | Campos centrais de texto não têm rótulo associado; estados ARIA incompletos e botão de horário de 24×24 px prejudicam acesso | Média / C; uso assistivo N | [copiloto.js:42](../painel/static/js/copiloto.js#L42), [textos.js:48](../painel/static/js/textos.js#L48), [lives.js:172](../painel/static/js/lives.js#L172), [estilo.css:546](../painel/static/estilo.css#L546) |

### Por que os riscos de publicação merecem vir primeiro

**Cancelamento, F03:** suponha dois Shorts. O primeiro já tem ID; o segundo está dentro do envio. Cancelar lê os IDs existentes, torna o primeiro privado, limpa o registro e informa sucesso. O publicador conserva seu dicionário anterior; ao receber o segundo ID, pode gravar ambos novamente e concluir como agendado. Falta um pedido persistente de cancelamento e uma coordenação comum. É um cenário possível pelo código, não um incidente observado.

**Versão aprovada, F05:** se o primeiro envio sucede e o segundo falha, o estado do projeto vira erro de publicação. Esse estado passa pela guarda de reedição. O primeiro arquivo pode mudar localmente; ao retomar, seu índice já consta em enviados e é pulado. A proteção precisa considerar cada ID ativo e a versão aprovada, não apenas o estado geral da live.

**Concorrência e retomada, F04:** a trava do worker cobre workers, enquanto o painel mantém outra estrutura só em memória. Gravação atômica de JSON impede arquivo parcialmente escrito, mas não impede duas operações de sobrescrever alterações a partir de versões antigas. Upload retomável em memória também não resolve a interrupção entre aceite no YouTube e persistência do ID. Essas janelas justificam trava entre processos e reconciliação; não justificam prometer envio exatamente uma vez sem tratamento de resultado incerto.

Substituir o arquivo audiovisual exige novo envio e URL; alterações permitidas de metadados podem conservar o vídeo existente. Consulta em 27/11/2026: [orientação oficial sobre substituição](https://support.google.com/youtube/answer/55770?hl=en).

### Limite da promessa sobre restrições

O verificador é útil para rejeição de upload, indisponibilidade regional e restrição etária que a API expõe. Isso não equivale a identificar toda reivindicação, música protegida ou elegibilidade de monetização. A API de vídeos descreve disponibilidade por país; a API específica de Content ID exige acesso de parceiro com Content Manager. A interface deveria dizer o que foi consultado e quando, preservando a necessidade de conferir direitos no Studio. Fontes oficiais consultadas em 27/11/2026: [recurso Videos](https://developers.google.com/youtube/data/reference/rest/v3/videos), [acesso à API Content ID](https://developers.google.com/youtube/partner).

Uma reivindicação pode bloquear, monetizar para o titular ou rastrear o conteúdo; portanto, ausência de bloqueio não comprova ausência de reivindicação. A regra particular de Shorts de 1–3 minutos com reivindicação ativa também não deve ser generalizada aos cortes abaixo de um minuto. Consulta em 27/11/2026: [explicação oficial de reivindicações](https://support.google.com/youtube/answer/6013276?hl=en).

## 5. Avaliação de produto, experiência, qualidade editorial e tecnologia

### 5.1 Público, proposta de valor e foco

| Público | Valor possível hoje | Limitação que mais pesa | Adequação inicial, como hipótese |
|---|---|---|---|
| Criador individual | Aproveitar a própria live e manter identidade visual sem repetir toda a montagem | Instalação, OAuth e tempo de revisão podem consumir a economia obtida | Boa para criador recorrente com ajuda técnica; demanda não validada |
| Editor de cortes | Receber candidatos, primeira montagem e legendas; corrigir um Short isoladamente | Precisa confiar em prévias, preservação de textos e recuperação após falha | Melhor público inicial para testar ganho líquido de produtividade |
| Pequena equipe | Padronização de canais, fontes e agenda; divisão de revisão | Estado compartilhado e concorrência ainda frágeis; colaboração por papéis não demonstrada | Possível com operação controlada, após corrigir publicação e retomada |
| Agência | Volume de clientes e reutilização de modelos editoriais | Exige separação por cliente, histórico de decisões, backup e suporte previsível | Prematuro prometer operação de agência sem validar essas exigências |

**Proposta de valor inicial sugerida:** “Transforme lives próprias ou autorizadas em uma primeira seleção de Shorts em português, com o visual do canal e correção individual, mantendo controle sobre o que será publicado.” É uma formulação proposta, não uma alegação já comprovada de economia ou qualidade.

As tarefas com maior potencial de vantagem sobre o trabalho manual são reunir transcrição e candidatos, aplicar identidade e legenda repetidamente, preparar créditos e distribuir horários. A decisão sobre contexto, piada, relevância da jogada, publicidade, música e oportunidade editorial ainda depende de julgamento humano. Um sistema pode renderizar mais vídeos e mesmo assim aumentar o trabalho do editor se a maioria exigir conserto.

**Diferenciais reais da implementação:** arquivos e processamento local; fontes distintas do canal publicador; opções por live/Short; reedição isolada; modo operado por agente; configuração visual por canal. **Diferenciais ainda por provar:** melhor seleção em português, menor custo total, tradução superior e recuperação mais rápida. **Recursos comuns nas alternativas consultadas:** corte por IA, legendas, enquadramento e agenda. A comparação oficial está na seção 6.

As barreiras de adoção são concretas: dependências de vídeo/voz instaladas juntas, autorização do Google, runtime de downloads, modelos locais, máquina ligada, limites de fornecedores e diagnósticos que ainda não asseguram uma instalação pronta. Uso recorrente depende de confiança no resultado mostrado e no que está agendado. A disposição para pagar dependerá de minutos humanos poupados por Short aprovado, não do total bruto de cortes produzidos.

**Uso interno:** priorizar uma estação confiável, corpus próprio, backup e um operador responsável; medir economia antes de automatizar mais. **Se houver comercialização:** primeiro testar instalação assistida, suporte ou licença de distribuição com usuários-piloto; só depois avaliar cobrança recorrente, multiusuário mais elaborado e hospedagem. Licença MIT do código não concede direitos sobre vídeos, músicas, modelos e serviços integrados. SaaS não é uma conclusão necessária.

Recomendo manter os módulos de vídeos narrados disponíveis para quem já os utiliza, mas **suspender sua expansão e sua promessa na jornada principal** até existir revisão funcional. Os dois produtos compartilham renderização e publicação, porém resolvem problemas editoriais diferentes. Conservar ambos como promessas equivalentes agora amplia instalação, suporte, testes e risco factual antes de demonstrar qualidade dos cortes.

### 5.2 Qualidade editorial: o que o código permite e o que falta medir

**Seleção e contexto.** A análise combina sinais de reação e transcrição, gera janelas e reduz sobreposição antes da escolha final. Isso favorece eventos audíveis; pode perder jogadas silenciosas, ironia visual e contexto anterior. Gritos, explosões e anúncio animado também podem pontuar bem. Essas são hipóteses de qualidade decorrentes do mecanismo, sem taxa de erro medida. O modelo recebe candidatos textuais em [analise.py:257](../esteira/cortes/analise.py#L257), e não imagens do acontecimento.

**Começo e fim.** Há tentativa de agrupar frases completas, mas seus tempos são estimados pela posição dos caracteres em segmentos. Uma frase gramaticalmente completa pode começar sem sujeito identificável ou terminar antes do resultado da jogada. A revisão deve assistir também alguns segundos antes/depois do corte; a duração-alvo não deve vencer a compreensão do momento. Ver [analise.py:189](../esteira/cortes/analise.py#L189).

**Ganchos e títulos.** As instruções pedem honestidade e arco narrativo, mas essa exigência em texto não é uma checagem de fidelidade. O editor precisa conseguir comparar título/gancho com transcrição e fonte, marcar exagero e conservar autoria das alterações. O copiloto tem alternativa por regras, útil para disponibilidade; não equivale a validação do fato narrado. Ver [copiloto.py:123](../painel/copiloto.py#L123).

**Transcrição e tradução.** Nomes, gírias, fala sobreposta, idioma misturado e áudio de jogo são casos que precisam de corpus. Na tradução, as palavras em português recebem tempos distribuídos por comprimento dentro das frases; a legenda destacada palavra a palavra é uma aproximação, não alinhamento acústico de uma fala em português. Não há dublagem da fala original neste caminho. Exibir “traduzido” precisa vir acompanhado de estado de revisão; falha de fornecedor deve permanecer visível e permitir nova tentativa.

**Imagem e enquadramento.** A câmera usa detector frontal e amostras de rosto estável; não identifica semanticamente o streamer. Personagem, convidado ou vídeo de reação pode ser confundido com webcam. O recorte do jogo não entende onde está a ação, e zooms seguem picos de volume. Um ajuste manual de área por fonte teria benefício mais previsível que trocar imediatamente o detector por um modelo caro. Ver [camera.py:69](../esteira/cortes/camera.py#L69), [camera.py:114](../esteira/cortes/camera.py#L114), [efeitos.py:52](../esteira/cortes/efeitos.py#L52).

**Legenda, áreas de interface e ritmo.** O layout tem posições predefinidas e modelos úteis, mas não houve avaliação em tela pequena nem com sobreposição da interface do Shorts. Legendas, gancho, crédito, rosto e ação podem disputar espaço. A prévia de revisão deveria permitir uma máscara configurável das áreas ocupadas pela plataforma. Não foi identificado um teste audiovisual que assegure essas margens em todos os modelos.

**Áudio e música.** Normalização e redução de trilha são boas bases. Ainda é preciso ouvir distorção, ruído, cortes de fala e competição com áudio do jogo. Música synthwave gerada localmente reduz a necessidade de buscar faixas externas, mas não permite garantir ausência futura de reivindicação. Música já presente na live continua presente mesmo quando a trilha adicional é original.

**Repetição.** A deduplicação temporal sequencial funciona nos testes cobertos, mas não identifica o mesmo acontecimento vindo de outro VOD/reupload ou várias janelas editoriais quase iguais sem grande sobreposição. Não ampliar agora para reconhecimento audiovisual global: primeiro medir quantas duplicatas reais escapam e corrigir concorrência de publicação.

**Vídeos narrados.** O roteiro recebe fontes e instrução para não inventar fatos. A finalização registra uma lista de URLs citadas, sem ligar cada afirmação ao trecho que a sustenta: [m1_roteiro.py:436](../esteira/modulos/m1_roteiro.py#L436). Auditoria de pronúncia compara fala com texto, não verifica veracidade histórica, científica ou financeira. Manter revisão factual separada; gerar uma imagem convincente não transforma uma reconstrução em evidência.

### Critérios objetivos propostos para revisão

Os limites abaixo são **metas iniciais sugeridas**, não medições do produto nem exigências universais do YouTube. Devem ser calibrados com o corpus e o editor responsável. Itens de direitos, fidelidade e identidade são impeditivos independentemente da média obtida.

| Dimensão | Como medir | Gatilho de intervenção humana / critério inicial |
|---|---|---|
| Fonte e direitos | Identidade estável, autorização registrada, escopo e música identificada | Fonte ambígua, autorização ausente/expirada ou material de terceiro sem situação conhecida: não liberar |
| Contexto | Dois avaliadores julgam início, acontecimento e fechamento em escala de 1–5 | Nota abaixo de 4 em qualquer parte exige ajuste de limites ou descarte |
| Fidelidade | Conferência de gancho/título contra fala e imagem; erros materiais por Short | Zero atribuições, fatos ou promessas que o trecho não sustenta |
| Transcrição | WER em transcrição de referência; erro em nomes/números contado separadamente | Meta exploratória: WER até 10% em fala clara; nome/número relevante errado sempre exige revisão |
| Tradução | Avaliação bilíngue de sentido, sujeito, tom e nomes; itens não traduzidos | Zero mudança material de sentido; idioma detectado diferente do esperado ou tradução incompleta gera pendência |
| Sincronismo | Amostra de inícios/fins de frases e erro temporal absoluto | Meta exploratória: erro p95 até 300 ms em fronteiras de frase; palavra traduzida não deve ser tratada como alinhamento exato |
| Leitura | Palavras por segundo, número de linhas e teste em tela pequena | Começar por até duas linhas e aproximadamente três palavras/s; sobreposição/ilegibilidade exige ajuste |
| Enquadramento | Revisão de quadros de início/meio/fim e do clímax, com máscara da interface | Zero rosto principal, texto essencial ou ação central cortados/ocultos no clímax |
| Áudio | Loudness integrado, pico real, reprodução com fone e alto-falante simples | Referência interna: −14 LUFS ±1 e pico até −1,5 dBTP; distorção/fala mascarada reprova mesmo com medição correta |
| Preservação | Comparar hashes dos Shorts não alterados após corrigir um | Todos os não afetados permanecem iguais e reproduzíveis |
| Publicação | Versão aprovada comparada ao arquivo/texto e ID remoto | ID desconhecido, versão divergente, cancelamento pendente ou consulta obrigatória vencida impede confirmação de pronto |

Uma primeira amostra pode reunir **12 trechos curtos autorizados**: webcam pequena, câmera cheia, gameplay sem webcam, várias pessoas, áudio difícil e idiomas misturados, com e sem anúncio/música. O número é uma proposta de piloto, não amostra estatística suficiente para alegar superioridade. Incluir rejeições é essencial: medir só os melhores resultados esconde o custo de descarte. Nenhuma amostra foi processada nesta auditoria.

### 5.3 Experiência de quem chega pela primeira vez

| Momento | O que já ajuda | O que precisa melhorar |
|---|---|---|
| Instalar e abrir | Scripts, diagnóstico em português, opção de app e instalador Windows | Não declarar pronto após diagnóstico crítico; unificar runtime JS; testar instalação sem ambiente prévio |
| Primeiro acesso | Escolha entre local sem senha e protegido; textos explicam a diferença | Mostrar requisitos do primeiro corte e o que ainda falta, sem obrigar entender todos os serviços |
| Conectar YouTube/fontes | Fontes e destino separados; autorização de terceiro tem pergunta explícita | Dar resultado verificável da conexão e situação do acesso; impedir fonte errada por coincidência de nome |
| Primeiro corte | Tudo automático ou passo a passo; opções por live e modelos visuais | Oferecer um caminho curto com poucos padrões; separar tempo de máquina de tempo humano e mostrar pendências de tradução |
| Acompanhar etapas | Pipeline, progresso e mensagens amigáveis | Estado de etapa concluída não deve significar conteúdo editorialmente aprovado; expor falta de requisito e próxima ação |
| Revisar/refazer | Correção individual e legenda por frase/tempo | Atualizar vídeo e erro sem sobrescrever texto em edição; preservar rascunho ao navegar; usar o canal dono do projeto |
| Aprovar/agendar | Seleção de Shorts e horários por canal | Vincular aprovação à versão; exibir o que já foi enviado quando um lote falha; recuperar pela própria fila |
| Recuperar de falha | CLI de continuação e informações no estado/log | Retomar do último Short íntegro; não prometer repetição automática se nenhum worker ativo fará isso |

**Acessibilidade e telas menores:** existem bases positivas de foco, diálogo, aviso e redução de movimento. Corrigir primeiro nomes acessíveis dos campos, estado dos controles e alvos pequenos; não fazer um redesenho cosmético como substituto dessas correções. A revisão usou a [diretriz pública de interface](https://raw.githubusercontent.com/vercel-labs/web-interface-guidelines/main/command.md), consultada em 27/11/2026, além das referências locais das habilidades de UX. Contraste visual final, navegação completa por teclado, leitor de tela e comportamento em celular permanecem não verificados: faltava navegador de teste e não foi instalado.

### 5.4 Engenharia, operação e requisitos de máquina

**Organização.** O sistema tem separações úteis de domínio: ingestão, análise, câmera, tradução, publicação e rotas de conta/legenda. Há concentração de responsabilidades em `painel/servidor.py` (944 linhas) e `esteira/cortes/orquestrador.py` (808 linhas), contagens desta revisão. Tamanho não é defeito por si; o problema demonstrado é regra de estado repetida em frontend, rotas, orquestradores, arquivos e histórico. Extrair operações consistentes de publicação e versão é mais valioso que repartir arquivos por uma meta de tamanho.

**Processamentos longos.** O painel inicia processos e mantém referências em memória; não há uma fila durável completa de trabalhos com capacidade, cancelamento e reconciliação após reinício. O download possui limite de tempo, enquanto o executor genérico do FFmpeg não tem timeout/cancelamento integrado: [ingestao.py:27](../esteira/cortes/ingestao.py#L27), [ffmpeg.py:60](../esteira/ffmpeg.py#L60), [servidor.py:350](../painel/servidor.py#L350). Retomada por etapa existe, mas precisa representar também o progresso por Short. Um registro simples de trabalhos em SQLite e um executor limitado já pode resolver o contexto local; não é necessário introduzir uma infraestrutura distribuída.

**Integridade.** Troca atômica de JSON é positiva; falta coordenação para atualizações concorrentes e para a transição entre JSON, agenda SQLite e efeito remoto. Uma correção pequena inicial é serializar operações por canal e projeto; a solução durável inclui versão, intenção, resultado e reconciliação, especialmente para uploads cujo resultado seja desconhecido.

**Isolamento e credenciais.** A propriedade do canal é conferida nos caminhos principais; os testes e a inspeção não demonstraram acesso cruzado trivial. Isso não equivale a uma auditoria de segurança completa. Os testes existentes de várias rotas substituem a guarda de cortes, e a verificação HTTP desta sessão foi apenas básica. Ampliar testes HTTP com duas contas temporárias, mídia e agenda. Corrigir também o contexto do worker F12: guardar conexões por usuário não basta se a execução agendada deixa de carregá-las. A cifra de conexões protege a cópia isolada do banco, mas a chave local continua necessária à recuperação e deve receber proteção e backup apropriados; nenhuma chave foi lida nesta auditoria.

**Entradas e execução.** Há validação do domínio real dos links, confinamento de caminhos, limites para upload de trilha e comandos passados como listas de argumentos. São pontos fortes. Não foi demonstrada exploração de download, upload ou comando. Endpoints personalizados de IA ampliam a superfície de rede; testes de redirecionamento/DNS seriam aprofundamento posterior, não uma vulnerabilidade comprovada aqui. Tratar transcrição, legenda e saída de modelo como dados não confiáveis, inclusive no seletor editorial.

**CPU, GPU e memória.** GPU pode acelerar o encoder final, mas os dois usos de Whisper examinados permanecem em CPU por padrão. Transcrição da análise captura PCM completo em memória e converte para float32; só esses dois buffers equivalem, por cálculo do formato, a cerca de **330 MiB por hora de áudio** a 16 kHz mono. Isso é uma estimativa derivada do código, não medição de pico, e exclui modelos, cópias temporárias, vídeo e navegador: [analise.py:105](../esteira/cortes/analise.py#L105). A leitura de energia já é feita em fluxo. Reaproveitar essa abordagem na transcrição pode evitar crescimento proporcional à live inteira.

**Disco e rede.** Além do vídeo de análise existem trechos HD, intermediários, áudio, legendas e saídas. A edição recodifica um intermediário e o resultado final, além de possíveis etapas HLS. Não foi identificado um orçamento persistente por trabalho nem política completa de retenção/arquivamento de projetos. Uma live do YouTube com trecho curto ainda pode demandar download inteiro. Publicar mais não apaga automaticamente as fontes pesadas.

**Logs e diagnóstico.** Logs por projeto, eventos e alertas são úteis. Entretanto, tradução com falha pode ficar só no log, e o diagnosticador é amplo para ambos os produtos: marca voz como crítica mesmo para uma tarefa de cortes e deixa yt-dlp/Whisper como avisos no diagnóstico geral. A descrição de imagens por IA como disponível depende de configuração, não de teste real do fornecedor: [diagnostico.py:57](../esteira/diagnostico.py#L57), [diagnostico.py:94](../esteira/diagnostico.py#L94). Mostrar prontidão por tarefa e persistir falhas de requisito evita uma mensagem global enganosa.

**Testes, instalação e atualização.** As suítes existentes são valiosas para regras; vários testes de câmera/tradução usam coordenadas ou textos sintéticos. Não validam a qualidade final de arquivos nem a jornada DOM. As falhas de limpeza do Windows precisam ser tratadas sem simplesmente ocultar exceções. `with` em conexão SQLite controla transação, mas o código não fecha explicitamente a conexão nesses caminhos; os logs anexados ficam em um dicionário global. Dependências com versões mínimas abertas e binários `latest` reduzem reprodutibilidade: [requirements.txt:5](../requirements.txt#L5), [preparar_windows.ps1:74](../instalador/windows/preparar_windows.ps1#L74). Falta validar instalação/upgrade em ambiente limpo e ensaiar restauração. Não foi executada instalação nesta auditoria.

### 5.5 Custo, viabilidade, direitos e privacidade

**Custo deve ser calculado por Short aprovado**, incluindo os descartados e as novas tentativas. Software local sem mensalidade não significa custo zero.

Uma fórmula de trabalho é:

`C_live = C_compute + C_modelos_APIs + C_rede + C_armazenamento + C_revisao + C_suporte_alocado`

`C_short_aprovado = C_live / N_shorts_aprovados`, quando esse número for maior que zero.

| Parcela | Como calcular sem inventar preço | Medição necessária |
|---|---|---|
| Processamento local | Energia consumida × tarifa + parcela de uso/manutenção do equipamento | Tempo por etapa, consumo medido ou estimado identificado, configuração da máquina |
| Processamento alugado, se usado | Horas da máquina × tarifa contratada, incluindo ociosidade atribuível | Duração faturada e concorrência; não somar amortização local da mesma execução |
| Modelos/API | Tokens de entrada/saída × preços efetivamente contratados; transcrição externa por duração se adotada | Modelo/provedor, uso retornado, tentativas e caches; não houve consulta a conta paga |
| Rede | Bytes transferidos × custo marginal aplicável; também considerar tempo até disponibilidade | Volume de análise, HD, repetição e upload; tarifa pode ser fixa na conexão local |
| Armazenamento | GB-dia × custo atribuível, incluindo cópias e backups | Tamanho máximo temporário e final; política real de retenção |
| Revisão | Minutos ativos humanos ÷ 60 × custo-hora interno | Tempo para selecionar, assistir, corrigir, conferir direitos e aprovar |
| Suporte | Tempo para instalar, reconectar, atualizar e recuperar dividido pelo volume atendido | Chamados por instalação, falhas recorrentes e horas de manutenção |

Separar carga inicial de modelos/fontes da produção recorrente. Não converter tempo total de espera automaticamente em custo humano ativo. Havendo zero Shorts aprovados, reportar custo do lote descartado, sem dividir por zero. Não há preço por live nem economia observada disponível para este repositório nesta sessão.

**Plano de medição:** usar os mesmos trechos autorizados em uma estação identificada, guardar duração por etapa, bytes, pico de memória, número de tentativas, modelo e minutos ativos; comparar primeira execução, retomada e correção individual. Em seguida, repetir a seleção/montagem manual de uma parte da amostra com o mesmo padrão editorial. Reportar mediana e p95 separadamente; amostras pequenas não sustentam p95 estável e devem ser identificadas como exploratórias. Não acionar API paga para obter essa referência sem autorização futura.

**Viabilidade:** o modelo local parece mais atraente quando fontes e modelos são recorrentes, a estação já existe e a economia humana supera suporte/revisão. Para produção esporádica ou sem apoio técnico, uma ferramenta hospedada pode ter custo total menor apesar da mensalidade. São hipóteses a testar; não há dados de retenção de usuários, receita, suporte ou intenção de compra.

**Dependências externas:** yt-dlp e runtimes precisam acompanhar mudanças de plataformas; downloads e autenticação podem quebrar sem alteração da Esteira. Modelos locais reduzem dependência de chamada paga, mas exigem instalação e recursos. LLMs remotos recebem texto/contexto; tradução e mídia também podem usar serviços externos. A expressão “tudo no computador” deve explicar quais dados saem em cada modo. Ver [llm.py:126](../esteira/llm.py#L126), [traducao.py:91](../esteira/cortes/traducao.py#L91), `esteira/midia.py`.

**YouTube e disponibilidade:** limites de upload da conta não são a mesma coisa que cota do projeto da API. A documentação consultada em 27/11/2026 já descreve cotas separadas para `videos.insert` e `search.list`, com padrão de 100 chamadas diárias em cada grupo e 10.000 unidades para os demais métodos. A cota real deve ser lida no projeto Google correspondente; não usar cálculos antigos como regra universal. [Calculadora oficial de cotas](https://developers.google.com/youtube/data/determine_quota_cost), [método de upload](https://developers.google.com/youtube/data/reference/rest/v3/videos/insert).

**Autorização, direitos e monetização são verificações distintas.** O dono da live pode autorizar cortes sem ser titular da música, de trechos exibidos ou de todos os elementos da transmissão. Crédito não substitui autorização; ausência de Content ID não prova licença. A política de monetização por conteúdo reutilizado pode ser aplicada mesmo com permissão do criador. Mudanças de formato, legenda, moldura e volume de publicação não garantem contribuição editorial suficiente. Consulta em 27/11/2026: [política oficial de monetização](https://support.google.com/youtubecreatorstudio/answer/1311392?hl=en).

**Risco da forma de ingestão:** as políticas dos clientes da API do YouTube restringem download, armazenamento e cópia de conteúdo audiovisual sem aprovação escrita do YouTube. O projeto combina download por yt-dlp com publicação pela API. A autorização do criador não resolve, por si, essa condição da plataforma. Antes de comercializar a integração, avaliar formalmente seu enquadramento e priorizar entrada de arquivo fornecido pelo titular ou outro meio permitido. Trata-se de risco identificado a partir das regras, não de conclusão jurídica sobre uma operação específica. Consulta em 27/11/2026: [políticas de desenvolvedor, conteúdo audiovisual](https://developers.google.com/youtube/terms/developer-policies).

**Privacidade e retenção:** inventariar fonte, transcrição, chat eventualmente obtido, contas, conexões e IDs de publicação; explicar os destinos externos antes de ativá-los; oferecer retenção configurável. Um backup útil precisa incluir os bancos, configurações, metadados e material necessário à recuperação, com a chave de cifra protegida separadamente conforme o procedimento adotado. Fazer um ensaio de restauração em pasta isolada antes de confiar na cópia. Nenhum backup ou segredo foi lido ou copiado nesta avaliação. A exclusão de intermediários não deve remover prova de autorização nem apagar IDs necessários para controlar publicações.

**O sistema não consegue atestar sozinho:** autorização válida, titularidade de tudo que aparece/toca, fidelidade semântica da tradução, adequação contextual, monetização, alcance e receita. Nenhuma melhoria proposta depende de prometer viralização.

## 6. Comparação com alternativas

As páginas oficiais foram consultadas em **27/11/2026**. Recursos e preços são declarações dos fornecedores, sem teste comparativo nesta auditoria. Valores em dólar não incluem conversão, tributos ou eventuais condições de checkout. Não confundir créditos, horas importadas e número de Shorts aprovados.

| Alternativa | Resultado e controle editorial | Esforço operacional | Custo e privacidade | Quando comparar de perto |
|---|---|---|---|---|
| Processo manual com Shotcut e arquivos locais | Controle direto de começo/fim, corte e áudio; seleção depende do editor. É hipótese que isso produza melhor contexto em material difícil | Busca e montagem exigem trabalho humano; evita configurar uma esteira completa | Editor gratuito e aberto; mídia local quando se trabalha com arquivos locais. Custo dominante pode ser tempo humano. [Fonte oficial](https://shotcut.org/) | Baixo volume, acabamento particular ou amostra de referência para medir a Esteira |
| OpusClip | Fornecedor oferece corte por IA, editor, legendas, reenquadramento e publicação. Qualidade em lives de gameplay em português não foi comparada | Hospedagem reduz preparação da máquina; editor continua responsável por contexto e aprovação | Starter anunciado a US$ 15/mês com 150 créditos; Pro inclui exportação para editores e agenda. Vídeos/transcrições integram dados tratados pelo serviço. [Planos](https://www.opus.pro/pricing), [privacidade](https://www.opus.pro/privacy-policy) | Falas longas, entrevistas e marketing em que conveniência de nuvem pese mais que processamento local |
| Eklipse | Oferta explicitamente voltada a lives e highlights de jogos; anuncia sinais visuais de jogo além de áudio e editor. Esse é um parâmetro competitivo relevante, sem eficácia independente confirmada | Conexão de canais e processamento hospedado; ainda é necessário avaliar escolhas e montagem | Premium web anunciado a US$ 24,99/mês ou US$ 179,99/ano. Serviço declara acesso a vídeo/áudio e infraestrutura de nuvem. [Highlights](https://eklipse.gg/features/ai-highlights/), [preços](https://eklipse.gg/help/how-much-does-eklipse-premium-cost/), [dados](https://eklipse.gg/help/how-does-eklipse-use-my-data/) | Concorrente mais direto para seleção de acontecimentos visuais em gameplay |
| Descript | Edição por texto, criação de clipes e ferramentas de áudio favorecem revisão de fala. Resultado em lives e webcam não foi medido | Menos montagem técnica; maior atenção à edição textual e ao fluxo do serviço | Cobrança por editor com horas de mídia/créditos e limites por plano; operação conectada. Não foi feita auditoria de sua política de retenção. [Recursos](https://www.descript.com/features), [planos](https://www.descript.com/pricing) | Podcast, conversa, entrevista e conteúdo em que a transcrição organiza a edição |
| Esteira | Forte controle por canal/Short e artefatos locais; qualidade editorial e recuperação ainda precisam de validação | Instalação, modelos, OAuth e manutenção local recaem sobre operador/equipe | Código MIT, sem mensalidade de licença imposta pelo repositório; há custo de máquina, serviços opcionais e revisão. Modo remoto de IA envia contexto | Fontes recorrentes, preferência por operação local e possibilidade de adaptar o fluxo |

O teste competitivo útil não é contar funcionalidades. É entregar a cada opção o mesmo material permitido e medir **Shorts aprovados sem erro material, minutos ativos de revisão e custo total**, com o mesmo editor e critérios. A estratégia promissora é vencer num recorte de uso conhecido; competir de imediato em detecção visual de todos os jogos, catálogo de efeitos e distribuição para todas as redes ampliaria muito o custo.

## 7. Tabela priorizada de melhorias e incrementos

**P0:** resolver antes de ampliar publicação automática ou oferecer garantia operacional a terceiros. **P1:** próximo ciclo para reduzir retrabalho e validar valor. **P2:** incremento condicionado aos resultados anteriores. Esforços são estimativas relativas: pequeno é alteração localizada; médio exige vários componentes e testes; grande atravessa estados, persistência e integrações. Não são orçamento ou prazo contratado.

| Proposta | Tipo / prioridade | Problema e usuário afetado | Base | Benefício esperado | Esforço |
|---|---|---|---|---|---|
| M01 — Identidade de fonte e janela de análise confiáveis | A. Corrigir / P0 | Criadores e editores podem usar autorização errada ou não analisar trecho válido | F01 e F02, E | Impedir mistura de fontes e corrigir falha reproduzida de análise | Pequeno para janela; médio com migração de identidade |
| M02 — Publicação vinculada à versão e cancelamento consistente | A. Corrigir / P0 | Quem aprova pode perder controle sobre versão, envio e cancelamento | F03–F06, C | Evitar agenda inesperada, duplicatas concorrentes e correções só locais | Grande, com entregas menores |
| M03 — Edição e retomada por Short | A/B. Corrigir e melhorar / P1 | Editor perde tempo e saídas prontas ao falhar um item do lote | F07, C | Preservar trabalho e reduzir retranscrição, render e rede | Médio |
| M04 — Instalação e verificações confiáveis no Windows | A/B. Corrigir e melhorar / P0 para conclusão falsa; P1 restante | Novo usuário recebe mensagem de pronto sem ambiente funcional | F13/F14, E/C | Primeiro uso previsível e manutenção reproduzível | Médio |
| M05 — Recuperação e edição coerentes na interface | B. Melhorar / P1 | Editor não recupera erro, pode ver prévia antiga ou perder rascunho | F10/F11/F16, C | Revisar a versão certa e corrigir sem depender de terminal | Médio |
| M06 — Revisão editorial verificável e avaliação de qualidade | B. Melhorar / P1 | Aprovação confunde metadados válidos com vídeo adequado; tradução/câmera exigem contexto | F08/F09, C; qualidade final N | Revelar falhas, reduzir correção tardia e demonstrar valor real | Médio; exige editor e amostras |
| M07 — Operação por proprietário, custo e recuperação | A/B. Corrigir e melhorar / P1; contexto do usuário antes de ampliar equipe | Automático diverge do manual; custo/disco e restauração são desconhecidos | F12, C; custos e restauração N | Previsibilidade de fornecedor, gasto, capacidade e recuperação | Médio, em partes |
| M08 — Arquivo local autorizado e marcações editoriais | C. Incrementar / P2 | Fonte depende do downloader e o algoritmo pode não encontrar o momento desejado | Restrição de ingestão e seletor textual, C; demanda H | Reduzir dependência de plataforma e aproveitar conhecimento do criador | Médio |
| M09 — Reduzir escopo anunciado e adiar expansões | D. Adiar/remover da prioridade / imediato como decisão | Vários formatos e promessas competem por testes/suporte antes de confiabilidade | F09/F15 e lacunas da avaliação | Concentrar esforço no trabalho com maior chance de recorrência | Pequeno para posicionamento; nenhum novo motor |

### Solução, alternativa simples, dependências e validação por proposta

**M01.** Usar plataforma + ID estável como identidade de autorização; nomes só para exibição. Cadastros antigos ambíguos ficam pendentes de confirmação, sem ganhar permissão automaticamente. Recortar mapa de repetição ao intervalo válido antes de indexar. Alternativa inicial: recusar correspondência sem ID forte e desconsiderar mapa inteiramente fora da janela. Dependências: dados retornados por cada plataforma e tratamento compatível de fontes antigas. Custo: testes e migração, sem novo fornecedor. Risco: bloquear temporariamente uma fonte legítima; expor motivo e permitir confirmação adequada. Validar com colisão de nomes/plataformas, mudança de nome mantendo ID, limites negativos, fora da janela e intervalos fracionários.

**M02.** Registrar revisão aprovada por Short, intenção de envio, IDs e pedido persistente de cancelamento; serializar publicação/agenda entre processos por canal. Uma edição invalida a aprovação da versão afetada. Aguardar/reconciliar upload em curso antes de confirmar retirada e conservar o ID apenas em atualizações permitidas de metadados; substituir o arquivo audiovisual exige novo envio e ID. Verificar restrições em tarefa independente da produção e indicar a idade da consulta. Alternativa simples inicial: impedir edição/cancelamento concorrente com guarda comum e apresentar “cancelamento pendente”; isso reduz risco, mas não resolve sozinho queda após aceite remoto. Dependências: testes com YouTube falso, controle de estados, regras de atualização da API. Custo: desenvolvimento e chamadas de consulta, sem necessidade de novo serviço pago. Riscos: migrar estados antigos ou deixar upload de resultado incerto; nunca repetir cegamente nesse caso. Validar interleavings de envio/cancelamento, duas execuções, falha parcial, reinício e atualização após envio; zero IDs ativos desconhecidos no cenário simulado. A promessa deve permanecer limitada ao que a API verifica.

**M03.** Gravar resultado e manifesto por corte; renderizar em destino temporário e trocar somente depois da verificação. Cachear palavras/tradução por fonte, intervalo, idioma/modelo e versões de configuração/templates relevantes. Alternativa simples: preservar os Shorts concluídos e pular aqueles com manifesto compatível, mesmo antes de criar cache granular. Dependências: identidade de entrada, invalidação correta e espaço para arquivo novo coexistir com anterior. Custo: disco temporário adicional; menor retrabalho esperado, ainda sem percentual medido. Risco: reutilizar cache incompatível. Validar falha provocada no corte N, reinício, alteração de um gancho e mudança de intervalo: saídas não afetadas mantêm hash e somente operações necessárias se repetem.

**M04.** Encerrar logs/conexões explicitamente, propagar falha do diagnóstico obrigatório, testar app em preparação limpa e unificar runtime de YouTube. Publicar um conjunto de dependências testado e separar dependências opcionais de voz quando isso reduzir instalação de cortes. Alternativa: diagnóstico por tarefa, mensagem de instalação incompleta e roteiro de recuperação com versão conhecida, antes de rearranjar todo o pacote. Dependências: máquina/ambiente Windows limpo e uma segunda plataforma suportada. Custo: tempo de testes/distribuição; não é justificativa para baixar modelos em cada teste. Risco: restringir atualização de downloader demais; manter ciclo de atualização validada e reversão. Validar ambas as suítes sem erros de limpeza, falha simulada de preparo sem tela de sucesso e instalação/upgrade com dados de teste preservados.

**M05.** Criar rascunho somente após mudança real, preservá-lo ao navegar e atualizar player/erro independentemente dos campos editáveis. Resolver trilhas/padrões por canal do projeto; expor retomar, revisar e cancelar na fila com estado parcial. Associar labels e corrigir controles acessíveis. Alternativa: atualização explícita da prévia e confirmação antes de trocar etapa, enquanto se ajusta o gerenciamento de estado. Dependências: contratos de versão/resultados da API e navegador de teste. Custo: testes DOM e manutenção localizada. Risco: corrigir prévia apagando digitação. Validar duas contas/canais temporários, edição não salva, reedição bem-sucedida/com falha, erro de publicação, teclado e tela estreita; o usuário deve reconhecer sem ambiguidade a versão exibida.

**M06.** Persistir estados de transcrição, idioma, tradução, legenda efetivamente aplicada e checagens técnicas; distinguir validação de campos de revisão audiovisual. Oferecer transcrição/contexto ao lado do Short, motivo de rejeição e correção de área da câmera. Registrar avaliação antes/depois e usar o corpus proposto. Alternativa simples: checklist obrigatório com resultado e motivo, prévia com contexto e ajuste manual de limites/área; começar por isso antes de novo modelo de visão. Dependências: editor, revisão bilíngue quando necessária e amostras permitidas. Custo: tempo humano e eventuais novas tentativas do modelo já escolhido. Risco: checklist excessivo ou falsa confiança num marcador “ok”. Validar fidelidade, contexto, sincronismo, tradução e minutos ativos, além de renderização; registrar casos em que o corte foi descartado. Motivos e resultados podem começar em formulário/arquivo local, antes de automatizar qualquer recomendação.

**M07.** Resolver proprietário e conexões no início do worker e carregar contexto explícito por processo; registrar duração, tentativas, bytes e uso do modelo sem segredos. Adicionar inventário de disco, política de retenção com prévia, backup consistente e ensaio de restauração. Alternativa simples: instrumento local por etapa e procedimento de backup documentado/testado, sem painel analítico completo. Dependências: propriedade do canal correta, cuidado com chave local de cifra e classificação dos artefatos necessários. Custo: alguma coleta e espaço de backup. Riscos: misturar credenciais em ambiente global de threads, registrar texto sensível ou apagar fonte necessária à correção. Validar worker usando somente conexões sintéticas do dono, orçamento calculável e recuperação de um projeto de teste; limpeza nunca toca IDs/autorização nem arquivo em uso.

**M08.** Aceitar arquivo de live fornecido pelo titular, com origem/autorização e marcações de tempo; convertê-lo para a mesma estrutura de projeto. Começar por importação local e horários manuais, sem upload remoto, extensão de navegador ou gravador ao vivo. Alternativa ainda mais simples: aceitar lista de momentos para uma fonte já integrada, mantendo o seletor automático opcional. Dependências: limites/validação de arquivo, mapeamento de tempo e vínculo de origem. Custo: disco e implementação; nenhuma API nova obrigatória. Riscos: arquivo sem direitos, formato inválido e armazenamento em excesso. Validar primeiro se piloto prefere essa entrada, depois provar que ela produz/corrige um Short sem consultar o downloader. Arquivo local não comprova titularidade automaticamente.

**M09.** Concentrar comunicação, onboarding e manutenção em cortes assistidos de fontes conhecidas. Retirar promessas absolutas de “sem edição manual”, “nenhum Content ID” e prontidão universal enquanto não forem demonstráveis. Não remover projetos ou código de vídeos narrados; esclarecer seu caminho de revisão e custo de manter o formato. Alternativa: manter documentação separada por produto com status de suporte. Dependências: decisão dos responsáveis, sem migração tecnológica. Custo: revisão de comunicação e escopo. Risco: frustrar usuários que dependem do fluxo narrado; identificá-los antes de congelar suporte. Validar entendimento do primeiro uso e redução de chamados por expectativa incorreta.

## 8. Plano sugerido para 30, 60 e 90 dias

**Premissas de capacidade:** um desenvolvedor com cerca de 30 horas semanais disponíveis, um editor com 6 horas semanais e responsável pelo produto com 2 horas semanais; uma estação Windows para reprodução, ambiente isolado para testes e acesso futuro a material autorizado. São premissas de planejamento propostas. Não há equipe/capacidade confirmada nem promessa de entrega de tudo nesse prazo.

| Horizonte | Resultado esperado | Trabalho principal | Condição para avançar |
|---|---|---|---|
| Até 30 dias | Base confiável de identidade, limites e controle de publicação | Regressões de F01/F02; correções de identidade/janela; impedir versão divergente e cancelamento confirmado antes da reconciliação; fechar recursos no Windows; explicitar instalação incompleta; iniciar corpus/checklist | Casos reproduzidos corrigidos; testes de publicação simulada cobrindo cancelamento/falha parcial; ambas as suítes offline terminam sem exceção |
| Até 60 dias | Recuperação útil e revisão da versão correta | Retomada por Short; cache mínimo de transcrição; trava/reserva compartilhada; contexto do dono no worker; vigia independente; recuperação e rascunhos no painel; tempos/bytes e backup testado | Falha provocada preserva saídas; retomada não repete envio conhecido; prévia/arquivo/aprovação coerentes; restauração em pasta vazia funciona |
| Até 90 dias | Decisão apoiada em resultado editorial e custo | Piloto com critérios da seção 5; comparação manual e, se autorizado, uma alternativa; calibrar tradução/câmera; testar demanda por arquivo local/marcações; decidir foco e eventual modelo comercial | Evidência de economia de tempo ativo sem erro material adicional; custo por aprovado calculável; responsáveis decidem quais incrementos justificam manutenção |

Se houver apenas um mantenedor em tempo parcial, reduzir o escopo a identidade/janelas, segurança da publicação, instalação confiável e piloto editorial. Entrada local, analytics automático, novos formatos e expansão de plataformas ficam para depois. Se o modelo comercial ainda for indefinido, o plano continua útil para uso interno.

## 9. Cinco ações iniciais com conclusão verificável

1. **Transformar F01/F02 em regressões mínimas.** Conclusão: testes com IDs distintos e mesmo nome, plataformas diferentes e mapas fora da janela; demonstram o comportamento atual indesejado e documentam a regra esperada. Em uma etapa posterior de implementação, passam após a correção sem autorizar fontes antigas por nome.
2. **Fechar o contrato de publicação/cancelamento por Short.** Conclusão: teste com YouTube falso e envio interrompido por evento; cancelar impede nova agenda, reconcilia o ID recebido e não confirma retirada incompleta. Falha parcial não permite que uma correção local seja apresentada como versão já enviada. Definir casos de resultado incerto antes de desenvolver uma fila maior.
3. **Preservar saídas na retomada.** Conclusão: provocar falha no terceiro item de um lote sintético; os dois primeiros continuam íntegros e são reutilizados. Corrigir um gancho não altera os demais vídeos nem repete suas transcrições.
4. **Ter instalação e suítes honestas no Windows.** Conclusão: executar os atuais 45 casos sem falhas nem exceções de limpeza; diagnóstico obrigatório com falha resulta em preparação incompleta, e a inicialização é verificada antes de oferecer abrir o app. Ensaiar instalação com dados temporários, sem tocar contas reais.
5. **Medir uma sessão editorial completa.** Conclusão: amostra curta autorizada com referência de fala, avaliação de contexto/fidelidade e tempo humano de seleção/correção; registrar inclusive descartes e custo, sem enviar os vídeos. O resultado deve permitir decidir se o próximo esforço é seleção, legenda, enquadramento ou fluxo de revisão.

Essas ações são propostas futuras, não mudanças executadas nesta auditoria. As tarefas correspondentes estão no [backlog](backlog-melhorias.md).

## 10. Métricas para acompanhar qualidade, confiabilidade, tempo e custo

Não há linha de base medida de produção neste levantamento. Primeiro instrumentar e obter referência; depois pactuar metas de produto. Para garantias de identidade/publicação, o objetivo de teste é zero ocorrências indevidas, não uma média tolerável.

| Métrica | Definição operacional | Uso e cuidado |
|---|---|---|
| Precisão editorial dos candidatos | Candidatos aceitos como interessantes/contextualizados ÷ candidatos revisados | Separar por tipo de live; não chamar pontuação heurística de probabilidade de viralizar |
| Cobertura de momentos relevantes | Momentos de referência encontrados ÷ momentos marcados por editor no trecho | Referência humana independente; medir o que o seletor deixou escapar |
| Aprovação sem correção material | Shorts aprovados sem alterar contexto/fato/limites/idioma ÷ revisados | Mudança cosmética e erro material separados; descartar também conta |
| Fidelidade e tradução | Erros materiais, nomes/números errados e mudanças de sentido por Short/minuto | Erro crítico sempre revisado; WER sozinho não mede qualidade da tradução |
| Legenda e enquadramento | Erro de tempo de frase; eventos com texto/ação ocultos | Registrar layout/idioma e a tela usada na avaliação |
| Tempo humano ativo por aprovado | Minutos de busca, revisão, correção e aprovação ÷ aprovados | Principal candidato a métrica de valor; comparar mesmo padrão editorial |
| Tempo até primeiro aprovado | Instalação/conexão separadas de processamento e revisão recorrente | Não esconder preparação inicial nem confundir espera com trabalho ativo |
| Confiabilidade por etapa | Trabalhos que concluem sem intervenção ÷ iniciados; falhas por causa | Modelo, sistema e versão registrados; não excluir tentativas malsucedidas |
| Retomada e reaproveitamento | Trabalho concluído preservado; tempo para recuperar; transcrições/renders evitados | Confirmar integridade e compatibilidade do cache |
| Controle de publicação | Duplicatas, IDs órfãos, divergências de versão e cancelamentos incompletos | Meta de testes: zero; reconciliação identifica “desconhecido”, sem mascará-lo como sucesso |
| Atualidade das checagens | Tempo desde última consulta válida por ID agendado e falhas consecutivas | Mostrar cobertura real, sem declarar ausência universal de Content ID |
| Custo por aprovado | Fórmula da seção 5.5, com revisão e descarte | Reportar taxa de aprovação e premissas junto do número |
| Capacidade | CPU/GPU, pico de memória, GB temporários/finais e bytes transferidos | Medir por duração de fonte, número de Shorts e concorrência |
| Uso recorrente e suporte | Operadores que repetem ciclo semanal; chamados/horas por estação | Só fará sentido após piloto; não confundir quantidade de vídeos com satisfação |

Meta exploratória possível para o piloto: reduzir em 25% a mediana de tempo humano ativo em relação ao mesmo fluxo manual, sem aumento de erros materiais. **É uma hipótese de sucesso proposta, não resultado observado**; a amostra inicial serve para orientação, não para alegar superioridade estatística ou retorno financeiro.

## 11. O que não fazer agora

- Não reescrever tudo, introduzir microsserviços ou migrar o armazenamento inteiro sem resolver os caminhos concretos de concorrência e recuperação.
- Não aumentar quantidade de cortes/rodadas para compensar baixa aprovação; isso aumenta custo, repetição e revisão.
- Não ampliar publicação sem revisão como promessa principal enquanto versão, cancelamento e restrições estiverem incompletos. Nenhuma configuração desse tipo foi alterada nesta avaliação.
- Não treinar ou contratar imediatamente um grande modelo multimodal. Primeiro comparar candidatos com referência humana e testar ajuste manual de limites/área.
- Não acrescentar TikTok/Reels, marketplace de efeitos, editor completo de timeline ou app móvel antes de estabilizar a revisão e o envio ao destino atual.
- Não construir analytics sofisticado ou prever viralização. Registrar resultado/motivo local e obter dados básicos é suficiente para o primeiro ciclo.
- Não expandir simultaneamente vídeos narrados, gravação contínua de lives e cortes de jogos. Preservar usuários existentes e escolher explicitamente o foco.
- Não usar Content ID, crédito ou autorização declarada como selo de monetização ou de regularidade universal.
- Não adotar SaaS por padrão. Operação local assistida pode ser a forma certa de entrega, desde que seu suporte e custo sejam viáveis.

## 12. Dúvidas estratégicas e limitações do levantamento

### Perguntas para os responsáveis, após a investigação

1. Quem já usa a Esteira toda semana e qual tarefa antes consumia mais tempo: achar momentos, editar, legendar ou publicar?
2. O público inicial é dono da live, editor contratado ou canal de terceiros autorizado? Como a autorização e seus limites são demonstrados?
3. O objetivo dos próximos três meses é eficiência interna, projeto aberto mantido pela comunidade, instalação assistida ou venda de produto?
4. Qual qualidade é inegociável e quantos minutos humanos por Short seriam aceitáveis? Existe um conjunto de vídeos aprovados/reprovados como referência?
5. Que máquinas, sistemas e idiomas realmente precisam ser suportados? Há disposição para restringir o primeiro perfil suportado?
6. Existem usuários ativos do fluxo narrado que justifiquem investir agora numa revisão própria desse formato?
7. Quem responde por manutenção de integrações, credenciais, direitos, cópias e recuperação quando uma plataforma muda?
8. A equipe prefere um lote menor de cortes fortes ou maximizar volume? Que resultado concreto justificaria manter ou pagar pela ferramenta?

### Limites e cuidado com as conclusões

- O diagnóstico ocorreu em Windows, Python 3.13.7, sem `.venv`, FFmpeg, Playwright, modelos de voz e várias dependências opcionais. Não foram instalados pacotes nem baixados modelos. Esses bloqueios descrevem este ambiente e não provam, sozinhos, defeito no código.
- Não havia pasta de projetos nem vídeos locais nesta cópia; a pasta de canais não continha canais. Não foi possível assistir a Shorts, ouvir áudio, medir render, custo ou comparar resultados reais. Todas as conclusões de qualidade audiovisual são limites do mecanismo e propostas de validação.
- A interface foi examinada em código e por HTTP em memória com diretório de dados temporário, sem navegador nem porta aberta. Não houve verificação DOM, contraste final, leitor de tela ou dispositivo móvel. A montagem de testes existentes criou apenas dados sintéticos temporários.
- Corridas de publicação, reenvio após queda e divergência remoto/local foram rastreadas estaticamente; não foram executadas contra fornecedor nem simuladas integralmente. Não há alegação de incidente real, ataque explorado ou perda de dados de usuário.
- Os dois defeitos sintéticos executados foram associação de fonte e indexação do mapa de repetição. As provas são descritas para reprodução no backlog. Falhas de limpeza dos testes e comportamento de log aberto foram observados de fato; não houve ensaio de correção.
- Não foram lidos `.env`, arquivos de credenciais, tokens ou chaves; nem contas reais, filas, agendas ou projetos foram alterados. A existência de arquivo foi usada apenas pelo diagnóstico autorizado. As verificações não acionaram fornecedor pago, upload ou processamento de live.
- Uma busca por nomes/referências de analytics, backup e retenção não é prova matemática de inexistência de toda extensão externa. As ausências reportadas dizem respeito à implementação e aos caminhos examinados nesta revisão.
- Preços e políticas são fotografias das páginas oficiais em 27/11/2026; podem mudar. Não foram abertos planos pagos nem feitos testes comparativos com concorrentes. Alegações de fornecedores não foram usadas como prova de eficácia.
- O repositório estava sem alterações indicadas pelo Git no início. As únicas entregas persistentes pretendidas são este relatório e o backlog; não houve commit, integração ou mudança de implementação.

- A tentativa adicional de limpar os temporários residuais foi bloqueada pela revisão automática com a indicação "blocked by policy"; esses dados sintéticos foram mantidos.

**Decisão recomendada:** validar uma esteira local de cortes assistidos para fontes recorrentes e autorizadas, com publicação controlável, recuperação por Short e qualidade medida. Só expandir formato, público e automação depois de demonstrar que cada corte aprovado custa menos tempo e mantém a confiança editorial.
