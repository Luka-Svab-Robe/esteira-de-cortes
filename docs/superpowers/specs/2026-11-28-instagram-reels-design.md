# Conexão e publicação de cortes no Instagram

Data: 28/11/2026. Desenho aprovado pelo usuário com “aplique”; implementação e verificações registradas no plano.

Correção de 29/11/2026: a conexão do próprio aplicativo usa token de usuário gerado no Explorador da Graph API da Meta. O retorno desktop descrito originalmente foi recusado pela configuração web/empresarial e permanece apenas no importador de compatibilidade; o assistente não o solicita. Validação, confirmação do perfil e revisão humana permanecem obrigatórias. Veja [o procedimento atualizado](../../instagram.md).

## Pedido e resultado esperado

Adicionar ao painel existente um assistente de conexão e publicação automática de cortes como Reels, equivalente ao assistente do YouTube. Reaproveitar os vídeos que a esteira já produz, a identidade visual do painel e a revisão humana.

O usuário conecta o perfil, confirma o @ de destino, escolhe os dias e horários e acompanha os Reels na agenda. Ao revisar um corte, escolhe YouTube, Instagram ou ambos e vê o texto final de cada publicação antes de aprovar. Conectar uma conta ou salvar horários não autoriza a publicação de vídeos.

## Decisões propostas pelo agente

- Manter Python/FastAPI e JavaScript do projeto; não criar outro aplicativo.
- Entregar Reels de cortes. Stories, carrosséis, mensagens e métricas ficam para pedidos futuros.
- Reutilizar os MP4 existentes, sem renderizar outra vez quando forem compatíveis com o Instagram.
- Acrescentar um destino Instagram opcional por canal da Esteira. Vários perfis podem usar canais separados, como os destinos do YouTube atuais.
- Preservar os destinos dos projetos existentes. Conectar o Instagram não inclui cortes antigos na fila dele.
- Tratar escolha de destino, perfil remoto, arquivo e texto como parte da versão aprovada. Acrescentar Instagram a uma publicação já aprovada exige nova revisão.
- Manter horários do Instagram independentes dos horários do YouTube; oferecer copiar os horários como ação explícita.
- Agendar localmente e enviar perto do horário previsto, porque a publicação de um container no Instagram torna o Reel público e os containers têm validade limitada.
- No Windows, explicar na configuração da agenda que o computador precisa estar ligado e com acesso à internet para cumprir os horários do Instagram.

## Escolha de conexão aprovada

A documentação atual diferencia duas integrações. O usuário aprovou a recomendada, pela Meta/Facebook Login for Business, com upload direto dos arquivos locais.

| Opção | Preparação | Envio dos vídeos |
| --- | --- | --- |
| Recomendada para esta esteira local: Facebook Login for Business | Instagram profissional (Criador ou Empresa), Página do Facebook vinculada e aplicativo Meta configurado | Upload direto do MP4 local para a Meta, com protocolo retomável |
| Login direto do Instagram | Instagram profissional e aplicativo Meta configurado | A Meta busca o vídeo em URL pública; exige armazenamento temporário configurado |

A recomendação é a primeira opção, para aproveitar os arquivos locais sem acrescentar hospedagem de vídeos. Isso não publica cortes no Facebook: o destino desta entrega continua sendo o Instagram.

O assistente orienta quem ainda precisa preparar o perfil profissional e a Página, mas nunca converte a conta, cria Página ou autoriza acessos sozinho. Cada perfil do Instagram usa um único canal da Esteira por instalação, com vínculo protegido por trava entre processos; várias fontes de lives podem alimentar esse mesmo canal. Essa escolha mantém uma única agenda por conta e evita repetição entre canais locais.

## Assistente no painel

Quatro passos, com a aparência e o comportamento do assistente do YouTube:

1. **Preparar:** guia com links oficiais da Meta, requisitos da conta, modo de uso próprio versus contas de terceiros e campos de configuração necessários à opção escolhida. Não pedir senha do Instagram dentro da Esteira.
2. **Conectar e confirmar:** abrir a autorização oficial, conferir permissões e listar apenas perfis acessíveis. Mostrar nome e @ e exigir confirmação do perfil escolhido antes de ativar a conexão. Permitir corrigir falta de Página, permissão negada, acesso expirado e perfil não elegível.
3. **Horários:** dias, horários e fuso do Instagram, com opção de copiar os atuais do YouTube. Salvar apenas a agenda dos próximos envios.
4. **Pronto:** resumo do perfil, agenda e situação do acesso; ações para voltar ao painel ou verificar a conexão sem publicar.

Pontos de entrada: Conta e área dos canais de publicação/Agendados, ao lado da conexão do YouTube. Manter o canal e o usuário fixos durante o assistente; preservar formulários durante atualizações do painel; suportar celular e teclado.

## Autorização e credenciais

Configuração e tokens pertencem ao canal e ao usuário que o possui. Nenhum segredo entra em respostas de situação, histórico do navegador, logs ou arquivos versionados. A confirmação candidata deve sobreviver ao reinício e expirar; apenas confirmar ativa o destino. Reutilizar o padrão de confirmação do YouTube, sem compartilhar tokens entre plataformas.

Requisições de alteração mantêm as proteções de sessão e de origem existentes. A autorização remota usa uma tentativa curta, única e vinculada ao usuário/canal; respostas repetidas, trocadas ou expiradas são recusadas. O retorno da Meta não altera automaticamente a conta ativa.

**Retorno do login:** usar a página oficial de sucesso desktop da Meta `https://www.facebook.com/connect/login_success.html`, com `response_type=token` e `state` aleatório. O usuário cola o endereço de retorno no assistente, por POST privado, para validar o acesso no servidor. Não há callback público, túnel ou exposição do painel; o endereço com token não é persistido pela Esteira.

Verificar validade, aplicativo emissor, permissões e perfil remoto antes de declarar a conexão pronta e antes dos envios. A renovação segue a modalidade escolhida; nunca prometer acesso permanente. Se precisar de nova autorização, manter a fila bloqueada e apresentar Reconectar.

## Revisão, textos e destinos

Na revisão de cada corte, mostrar destinos selecionados e o perfil que receberá a publicação. Texto para Instagram parte do título, descrição, créditos e hashtags atuais, com campo próprio editável. Mostrar a legenda final completa, após aplicar os padrões do canal e os limites da API. Não truncar ou alterar silenciosamente um texto depois de aprovado.

Um comprovante de aprovação do Instagram inclui o hash do vídeo, a legenda final, a seleção, o ID do perfil de destino e as opções de publicação. Alterações invalidam somente as aprovações afetadas quando for possível fazê-lo com segurança. Manter os comprovantes legados do YouTube válidos para projetos que não adicionaram Instagram.

Guardar estados, resultados e erros por destino. Um erro no Instagram não deve reenviar o corte ao YouTube nem apagar sua situação já registrada. A interface diferencia falha parcial de publicação concluída.

## Agenda e envio

Fluxo de um Reel aprovado: reservar horário local → conferir versão e destino → conferir elegibilidade e limites → criar container → enviar vídeo → aguardar processamento → conferir aprovação/cancelamento novamente → publicar → registrar ID e link remoto.

Criar containers perto do horário de publicação. Persistir container, progresso de upload, tentativa, versão aprovada e ID remoto para continuar após interrupções. Cada operação remota usa prazo de espera e recuperação explícitos, sem travar indefinidamente o trabalhador.

Uma resposta perdida ao publicar não autoriza criar outra publicação: primeiro reconciliar o container e a mídia remota. Se o resultado não puder ser confirmado, mostrar pendência e interromper novas tentativas daquele item. O registro por conta, live e intervalo evita repetir o mesmo momento em lotes distintos; enviar o mesmo corte uma vez em cada plataforma continua permitido.

Antes de enviar e antes de tornar público, conferir que seleção, versão, perfil e autorização continuam válidos. Retirar da agenda cancela envios locais ainda não publicados. Se uma publicação já aconteceu, mostrar o link e a situação real; não oferecer o comportamento de tornar privado do YouTube como se existisse no Instagram.

Fila vencida por PC desligado não deve despejar vários Reels assim que iniciar. Recalcular próximos horários livres, preservando a ordem e o intervalo mínimo, e indicar o atraso. A agenda deve diferenciar Agendado na Esteira, Enviando, Processando, Publicado, Cancelado e Precisa de atenção.

Limites e restrições devem vir da API ou da referência oficial da versão usada. Não reutilizar a checagem de Content ID do YouTube como garantia de elegibilidade no Instagram. Pendências editoriais ou direitos não resolvidos mantêm o corte bloqueado.

## Pontos do projeto afetados

- `painel/static/js/youtube.js`: referência de comportamento do assistente; preservar seu fluxo.
- Novo módulo de interface e novas rotas para configuração, conexão, confirmação, situação e agenda do Instagram.
- `painel/sessao.py`: autorizações do retorno remoto devem ter tratamento específico; não abrir genericamente as rotas privadas.
- `esteira/canal.py`: valores padrão e acesso à configuração opcional do Instagram.
- `esteira/orquestrador.py` e `esteira/automacao.py`: encaminhar destinos aprovados e executar a fila do Instagram sem depender de erro/publicação pendente no YouTube.
- `esteira/versoes_publicacao.py`, `esteira/intencoes_publicacao.py` e `esteira/revisao_humana.py`: reaproveitar os conceitos de aprovação, intenção durável e conferência; manter dados remotos separados por plataforma.
- `painel/rotas_agenda.py` e `painel/static/js/publicacao.js`: exibir destino e estados locais/remotos sem presumir que todos os itens já estão no YouTube.
- Novo adaptador de publicação Meta, testes sintéticos e guia de conexão.

## Verificação prevista

Usar contas, perfis, tokens, vídeos e respostas sintéticos em diretórios temporários. Nenhuma publicação, autorização real, alteração de conta real ou leitura de credenciais reais é necessária para desenvolver e testar.

Cobrir isolamento por usuário/canal, segredos em erros, configuração inválida, tentativa expirada/repetida, recusa de acesso, falta de permissões, confirmação do perfil e reconexão. Cobrir aprovação ausente/obsoleta, troca de destino, agendamento, upload interrompido, processamento atrasado, quota, expiração, cancelamento concorrente e resposta perdida de publicação. Demonstrar que falha parcial e reinício não repetem uploads já concluídos.

Regressões obrigatórias: assistente YouTube, revisão humana, versões/intencões de publicação, agenda, cortes e plataforma. No navegador: quatro passos, retomada, campos preservados, erros recuperáveis, perfil fixo e uso em 360 px e desktop.

## Evidências desta sessão

Árvore Git limpa ao iniciar. Diagnóstico rápido concluído com código 0 e nenhuma falha obrigatória. Há avisos opcionais de voz, IA e bancos de mídia, sem relação com esta integração. Nenhuma credencial real foi aberta e nenhum vídeo foi aprovado ou publicado.

Revisão do desenho concluída antes da implementação. Modalidade e retorno do login definidos no plano aprovado para execução. A revisão independente da implementação encontrou cinco ajustes em versão da prévia, quota, vínculo de perfil, cancelamento entre destinos e retomada de bloqueados; todos receberam correções e regressões. A rechecagem independente confirmou os cinco resolvidos. A autorização Meta e o primeiro envio reais continuam sob ação do usuário no navegador; o desenvolvimento utiliza respostas e arquivos sintéticos.

## Referências oficiais consultadas

- [Instagram API com Facebook Login e elegibilidade de contas](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-facebook-login/).
- [Facebook Login for Business para Instagram e vínculo com Página](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-facebook-login/business-login-for-instagram).
- [Upload direto e retomável de arquivos locais: exclusivo de Facebook Login for Business](https://developers.facebook.com/documentation/instagram-platform/content-publishing/resumable-uploads).
- [Publicação, processamento, containers e consulta de limites](https://developers.facebook.com/documentation/instagram-platform/content-publishing/).
- [Login direto do Instagram e acesso às próprias contas versus contas de terceiros](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/business-login).
- [Fluxo de autorização e endereços de retorno](https://developers.facebook.com/documentation/facebook-login/guides/advanced/manual-flow).
- [Segurança do login e validação de tokens](https://developers.facebook.com/documentation/facebook-login/security).
