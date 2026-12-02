# Publicar os cortes como Reels no Instagram

O painel conecta um perfil profissional do Instagram a cada canal da Esteira. O mesmo corte pode ir para YouTube, Instagram ou ambos. Cada plataforma tem seu próprio histórico e sua agenda.

Cada perfil do Instagram fica vinculado a um único canal da Esteira nesta instalação. Integre quantas fontes de lives quiser nesse canal; assim os Reels da mesma conta usam uma única agenda e não repetem momentos de lotes diferentes.

## Conectar pelo assistente

1. Abra **APIs → Perfis do Instagram**, **Conta → Canais** ou **Agendados → Seus canais de publicação** e clique em **Conectar Instagram**. A aba **APIs** também mostra, em **App da Meta (Instagram)**, o passo a passo na Meta resumido abaixo.
2. Em **Preparar**, siga os links oficiais para conferir o perfil profissional (Criador ou Empresa), vinculá-lo a uma Página do Facebook e preparar o aplicativo Meta com Facebook Login for Business. A conta que autoriza precisa administrar a Página e poder publicar.
3. Informe o ID e o segredo **do seu aplicativo Meta**, nunca a senha do Facebook ou Instagram. O segredo fica somente na pasta privada deste canal, neste computador. Se já houver uma configuração de Facebook Login for Business, o assistente também aceita o ID dela.
4. Em **Conectar**, abra a [ferramenta oficial de tokens da Meta](https://developers.facebook.com/tools/explorer/). Em **Aplicativo Meta (Meta App)**, selecione o mesmo aplicativo cadastrado no painel. Em **Usuário ou Página (User or Page)**, escolha **Obter token de acesso do usuário (Get User Access Token)**. Adicione `instagram_basic`, `instagram_content_publish`, `pages_show_list` e `pages_read_engagement` em **Permissões**. Gere o token, autorize a Página vinculada ao Instagram e cole somente o token em **Token de usuário da Meta** no assistente. Clique em **Conferir perfis**. Não compartilhe esse token pelo chat.
5. Confira o nome e o `@` retornados pela Meta e clique em **Confirmar** no perfil certo. A autorização candidata não é ativada antes dessa confirmação.
6. Escolha dias, horários e fuso em **Horários**. É possível copiar os horários do YouTube. Salvar muda apenas os próximos agendamentos do Instagram.

O assistente valida o aplicativo emissor, o tipo de token, as permissões e a validade. Quando necessário, troca o token curto por um de maior duração antes de consultar os perfis. O token de usuário recebido não é persistido; as credenciais dos perfis candidatos ficam na pasta privada e só são ativadas após a confirmação. O campo do navegador é apagado depois da tentativa.

Em **Preparar**, o formulário mostra a quantidade de caracteres da chave nova e permite conferi-la com **Mostrar chave colada**. Não compartilhe capturas com a chave revelada. Ao clicar em **Salvar acesso e continuar**, a Esteira valida o ID e a chave diretamente na Meta antes de gravar ou avançar. Se a Meta recusar ou a consulta falhar, os dados anteriores são preservados e a chave colada é apagada do formulário. Deixar o campo vazio mantém a chave cadastrada e confere essa chave na Meta ao salvar.

**Correção de 29/11/2026:** o assistente deixou de solicitar o endereço de retorno desktop do Facebook, recusado por algumas configurações de aplicativos web/empresariais. Não cadastre uma URL do Facebook como domínio próprio ou retorno OAuth para este passo. O importador antigo continua disponível apenas para compatibilidade. Este fluxo local não exige hospedar os vídeos, abrir portas ou expor o painel na internet.

O Explorador da Graph API é uma ferramenta de configuração e testes de aplicativos nos quais sua conta tenha um papel, como administrador, desenvolvedor ou testador. Para uso próprio, a conta e os recursos precisam estar acessíveis ao aplicativo no painel da Meta. Atender contas de terceiros exige as permissões e liberações correspondentes da Meta; esse procedimento não substitui um login público com análise e liberação de acesso.

## Quando a conexão falhar

O painel informa a etapa que falhou: conferência do token, troca por acesso duradouro ou busca das Páginas e perfis. Erros recebidos da Meta mostram somente o status HTTP e os códigos numéricos, sem copiar mensagens remotas, URLs ou tokens. Você pode compartilhar apenas essa mensagem para obter ajuda.

- **Token de outro aplicativo:** selecione no Explorador da Graph API o mesmo aplicativo cujo ID foi salvo na Esteira.
- **Autorização do aplicativo recusada na conferência:** essa etapa usa uma autorização do aplicativo, diferente do token de usuário. Confira o ID e o segredo em **Configurações do app → Básico** na Meta e salve os dois em **Preparar** na Esteira. Use o segredo desse mesmo app; não use o token de usuário, o token do cliente ou as credenciais de outro aplicativo do Instagram. Confira também se **Aplicativo nativo ou para computador** está desligado. Se `me?fields=id,name` funciona no Explorador, isso não valida o segredo salvo na Esteira.
- **Permissões ausentes:** gere um token novamente após selecionar as quatro permissões; marcar a lista não altera o token anterior.
- **Nenhuma Página retornada:** confira se a conta que autorizou tem acesso à Página e se ela foi selecionada na autorização.
- **Páginas sem Instagram profissional vinculado:** confira o vínculo entre a Página autorizada e a conta de Criador ou Empresa.
- **Instagram encontrado, sem acesso para publicar:** confira o acesso da conta para administrar a Página ou criar conteúdo.
- **Falha na troca por acesso duradouro:** confira a mensagem e os códigos, além do ID e segredo do aplicativo salvos na Esteira. Não envie o segredo pelo chat.

Uma falha de reconexão não troca nem ativa um perfil candidato e preserva a conexão confirmada anteriormente, quando ainda válida.

## Revisar e agendar

Em **Painel → live → Textos**, marque **Instagram Reels**, **YouTube** ou os dois em cada corte. Edite a **Legenda do Instagram** quando necessário. O texto final inclui os créditos da fonte e da música e os padrões de convite/hashtags do canal; deve caber em 2200 caracteres.

Salve os textos e confira a legenda final e o perfil de destino em **Revisão** e **Publicar**. Use **Aprovar e agendar** para autorizar esses vídeos e textos. Conectar o perfil não aprova vídeos, não inclui cortes antigos na fila e não desativa a revisão humana.

Os arquivos já gerados são enviados diretamente à Meta. Trocou vídeo, legenda, seleção ou perfil depois de aprovar? A versão anterior não pode ser enviada como se fosse a nova: cancele a agenda antiga e revise novamente.

## Acompanhar os Reels

Em **Agendados → Instagram Reels**, cada item mostra horário, perfil e situação:

- **Agendado na Esteira:** aguardando o horário local.
- **Enviando / Processando:** arquivo em transferência ou processamento na Meta.
- **Publicado:** envio confirmado, com link quando disponível.
- **Publicado; confira o perfil:** a Meta confirmou a publicação, mas o link não foi recuperado. O vídeo não é reenviado.
- **Confira no Instagram / Precisa de atenção:** resultado desconhecido, conexão vencida, versão alterada ou processamento recusado. Confira o perfil e a mensagem antes de reagendar.

**O computador e o painel precisam estar ligados e com internet no horário do Instagram.** A Meta recebe o vídeo perto do horário escolhido; a Esteira acompanha a fila a cada 30 segundos enquanto o painel está aberto. O tempo de processamento da Meta pode atrasar a publicação. Os horários do YouTube continuam funcionando pela agenda remota própria do YouTube.

Se o computador ficar indisponível e o horário atrasar mais de dez minutos, a Esteira reserva os próximos horários livres, mantendo a ordem e o intervalo. Ela não publica vários Reels atrasados de uma vez ao iniciar.

## Cancelar ou reconectar

Use **Cancelar Reel** para retirar um item ainda não publicado da fila local. O cancelamento geral de um projeto também retira os Reels pendentes e preserva o tratamento dos envios do YouTube.

Uma publicação já feita no Instagram não recebe a ação “ficar privado” do YouTube. Confira o conteúdo diretamente no perfil. Se a resposta de uma publicação se perder, a Esteira consulta a mesma tentativa e impede uma nova publicação automática desse momento.

A autorização pode vencer ou ser revogada pela Meta. Use **Conectar Instagram** para autorizar novamente e confirmar o mesmo perfil. Depois use **Retomar Reel** nos itens bloqueados: a Esteira confere se o vídeo, o texto e o perfil continuam exatamente como foram aprovados. Se mudaram, cancele e aprove um novo agendamento. Canais com histórico de envios não podem trocar silenciosamente de aplicativo ou de perfil: cadastre outro canal na Esteira para um destino diferente.

## Referências oficiais

- [Instagram API com Facebook Login](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-facebook-login/).
- [Preparar conta e Página para Instagram](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-facebook-login/business-login-for-instagram).
- [Guia do Explorador da Graph API e geração de tokens](https://developers.facebook.com/docs/graph-api/guides/explorer/).
- [Upload direto e retomável de vídeos](https://developers.facebook.com/documentation/instagram-platform/content-publishing/resumable-uploads).
- [Publicação e processamento de containers](https://developers.facebook.com/documentation/instagram-platform/content-publishing/).

Desenvolvimento e testes realizados com respostas simuladas e arquivos temporários. A autorização e a primeira publicação reais dependem da configuração e das permissões do seu aplicativo e da sua conta na Meta.
