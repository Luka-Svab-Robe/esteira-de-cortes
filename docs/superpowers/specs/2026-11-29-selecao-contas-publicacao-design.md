# Escolher contas conectadas na etapa Publicar

## Pedido confirmado

O usuário quer escolher, na etapa Publicar, todas as contas em que deseja publicar os cortes, inicialmente YouTube e Instagram. Confirmou que a lista deve incluir contas ligadas a outros canais da sua conta na Esteira.

## Experiência proposta para aprovação

Na etapa Publicar, mostrar uma seção **Onde publicar**, agrupada por plataforma. Cada opção mostra plataforma, nome/@ da conta conectada e o canal da Esteira ao qual pertence. É possível marcar uma ou várias contas, inclusive várias contas da mesma plataforma. Uma seleção vale para todos os cortes marcados desta live; os demais cortes permanecem fora da publicação.

Exemplo ilustrativo:

```
Onde publicar · vale para os 3 cortes selecionados

YouTube
[x] ForgeCortes · canal ForgeCortes
[ ] Meu segundo canal · canal Secundário

Instagram
[x] @forgecortes · canal ForgeCortes
[ ] @segundoperfil · canal Secundário

3 cortes × 2 contas = 6 publicações
[Revisar destinos e textos]
```

Mostrar somente as contas do usuário autenticado. A conta efetivamente conectada é o destino; nome de canal local não substitui a identidade remota. Contas desconectadas ou vencidas ficam identificadas e indisponíveis, com ação de reconectar. Deduplicar a mesma identidade remota, sem escolher silenciosamente entre conexões conflitantes.

Ao revisar, mostrar cada conta selecionada, seus horários/fuso e os textos finais que serão publicados. YouTube usa título/descrição/tags; Instagram usa a legenda final com créditos. O botão **Aprovar e agendar** confirma a quantidade de cortes, contas e publicações. Selecionar ou salvar destinos não publica nada.

As contas que o usuário conectar no futuro não entram automaticamente em uma aprovação anterior. Ao retornar à live, recuperar a seleção salva. Abrir a tela pela primeira vez preserva os destinos legados do canal da live; outras contas começam desmarcadas. Se os cortes legados tiverem plataformas diferentes, mostrar essa seleção como personalizada até o usuário aplicar uma escolha para todos; não apagar silenciosamente diferenças.

Na etapa de publicação e em Agendados, exibir resultado por corte e conta: aguardando, enviando, agendado/publicado, falhou, cancelado ou resultado incerto. **Retomar** atua somente nos destinos pendentes/recusados que continuam aprovados. Uma falha em uma conta não reenvia às contas que já tiveram sucesso. Resultado incerto exige reconciliação antes de nova tentativa.

Cancelar uma publicação deve permitir identificar a conta afetada. O cancelamento geral da live cancela todos os destinos pendentes, incluindo vídeos já enviados e ainda agendados no YouTube: eles ficam privados e liberam a agenda. No Instagram, cancela apenas tarefas futuras ainda não publicadas; vídeos já publicados mantêm o tratamento existente (sem fingir que ficaram privados).

## Decisões de implementação propostas pelo agente

- Manter o vídeo renderizado e o projeto na origem; reutilizar o mesmo arquivo para todos os destinos, sem renderizar ou copiar projetos por conta.
- Registrar referências explícitas de destino (plataforma, canal local da conexão, ID remoto confirmado). Nunca enviar tokens ao navegador ou gravá-los em metadados públicos.
- Preservar a origem dos créditos e o tratamento da música. Montar o texto de cada destino com suas configurações e mostrá-lo antes de aprovar; não trocar textos ou hashtags depois da aprovação.
- Guardar os envios por corte + plataforma + identidade remota + versão aprovada. Incluir a seleção e a identidade efetiva na aprovação e na precondição da tela.
- Separar a conferência editorial do vídeo da confirmação de conta/texto: escolher uma conta não deve exigir conferir novamente áudio/imagem que não mudaram. Texto novo exige revisão do texto final e nova aprovação de publicação.
- Reservar horários e aplicar cotas por conta de destino, considerando também projetos de outros canais que enviem à mesma conta. Travas de destinos múltiplos têm ordem estável para evitar deadlock.
- Verificar a propriedade de origem e de cada conexão no servidor ao listar, salvar, aprovar, cancelar e retomar. Revalidar no worker, incluindo identidade remota e aprovação durável; revogação de acesso impede novos envios.
- Mudança de vídeo, texto ou conta não pode herdar a autorização de uma versão anterior. Uma reconexão ao mesmo ID remoto pode retomar o que continua aprovado; outra identidade precisa de nova seleção/aprovação.
- Após envio parcial, bloquear a substituição silenciosa de destinos. Exigir cancelamento/reconciliação dos itens afetados antes de editar; preservar os sucessos e seus IDs.
- Manter compatibilidade com `destinos: ["youtube", "instagram"]`, status/intenções antigos e a aprovação antiga do YouTube. Nenhum agendamento anterior será reenviado ou migrado de conta automaticamente.

## Base existente e mudanças necessárias

Hoje `esteira/destinos_publicacao.py` escolhe plataformas, mas o executor recebe apenas o canal dono da live. `esteira/versoes_publicacao.py` e `esteira/instagram_publicacao.py` também resolvem identidade, agenda e histórico pelo canal de origem. O YouTube guarda `status.youtube.shorts` e intenções por Short, sem namespace de conta. Apenas acrescentar checkboxes não atende ao pedido.

A implementação exige:

1. Catálogo privado de destinos pertencentes ao usuário e validação de referências remotas, reaproveitando a autorização existente.
2. Modelo de seleção e aprovação por destino, com leitura compatível de projetos legados e separação entre conferência editorial e confirmação da publicação.
3. Execução e históricos por conta para YouTube e Instagram, incluindo cotas, agenda, anti-duplicidade, retomada, reconciliação e cancelamento. Evitar leitura/escrita de `status.youtube` de outra conta como se fosse a origem.
4. Seletor em Publicar, revisão final e visualização de filas por conta. Preservar rascunhos e as escolhas por Short existentes até aplicação explícita da seleção global.
5. Testes sintéticos e migração compatível; não utilizar credenciais reais ou publicar vídeos para validar o desenvolvimento.

Arquivos de referência: `painel/static/js/projetos.js`, `painel/static/js/textos.js`, `painel/servidor.py`, `painel/rotas_agenda.py`, `painel/rotas_instagram_agenda.py`, `esteira/destinos_publicacao.py`, `esteira/versoes_publicacao.py`, `esteira/modulos/m6_publicacao.py`, `esteira/instagram_publicacao.py` e os módulos de intenções/revisão/cancelamento. Há mudanças locais anteriores em alguns desses arquivos; devem ser preservadas e mantidas fora dos commits desta funcionalidade.

## Critérios de aceite

- Um projeto do canal A pode enviar os mesmos cortes às contas YouTube A, YouTube B e Instagram C do mesmo usuário, escolhidas em Publicar, sem alterar o dono ou os arquivos da live.
- Contas de outro usuário não aparecem e são recusadas pelo servidor mesmo com payload forjado.
- É obrigatório escolher ao menos uma conta válida antes de aprovar. Todos os destinos e textos finais aparecem na revisão.
- Reconexão a uma identidade diferente invalida a seleção antiga; nenhuma conta nova é selecionada automaticamente.
- Uma falha no Instagram C não causa novo upload no YouTube A/B. Resposta perdida de um upload permanece incerta até reconciliação.
- Agenda e anti-duplicidade são calculadas por conta real, inclusive entre projetos de diferentes canais locais.
- Aprovações, agendamentos e cancelamentos antigos permanecem funcionais e sem reenvio automático.
- Testes cobrem seleção/reabertura, zero/múltiplas contas, aprovação por versão, propriedade, publicação parcial, retomada, reconciliação, cancelamento e regressões legadas, com dados temporários e APIs simuladas.

## Estado

Descrição revisada por um agente independente, com esclarecimento incorporado sobre cancelamento dos vídeos já agendados no YouTube. Aprovada pelo usuário com “aplique” em 29/11/2026. A implementação segue o plano correspondente. Nenhum vídeo foi aprovado ou publicado pelo agente.
