# Publicar os cortes como Reels no Instagram

O painel conecta um perfil profissional do Instagram a cada canal da Esteira. O mesmo corte pode ir para YouTube, Instagram ou ambos. Cada plataforma tem seu próprio histórico e sua agenda.

Cada perfil do Instagram fica vinculado a um único canal da Esteira nesta instalação. Integre quantas fontes de lives quiser nesse canal; assim os Reels da mesma conta usam uma única agenda e não repetem momentos de lotes diferentes.

## Conectar pelo assistente

1. Abra **Conta → Canais** ou **Agendados → Seus canais de publicação** e clique em **Conectar Instagram**.
2. Em **Preparar**, siga os links oficiais para conferir o perfil profissional (Criador ou Empresa), vinculá-lo a uma Página do Facebook e preparar o aplicativo Meta com Facebook Login for Business. A conta que autoriza precisa administrar a Página e poder publicar.
3. Informe o ID e o segredo **do seu aplicativo Meta**, nunca a senha do Facebook ou Instagram. O segredo fica somente na pasta privada deste canal, neste computador. Se já houver uma configuração de Facebook Login for Business, o assistente também aceita o ID dela.
4. Em **Conectar**, gere a autorização e abra a página oficial da Meta. Autorize as permissões solicitadas. Depois copie a barra de endereço inteira da página oficial de retorno e cole no campo do assistente, incluindo o trecho depois de `#`. O endereço contém acesso temporário: cole somente nesse campo e não compartilhe.
5. Confira o nome e o `@` retornados pela Meta e clique em **Confirmar** no perfil certo. A autorização candidata não é ativada antes dessa confirmação.
6. Escolha dias, horários e fuso em **Horários**. É possível copiar os horários do YouTube. Salvar muda apenas os próximos agendamentos do Instagram.

O assistente usa o retorno desktop oficial `https://www.facebook.com/connect/login_success.html`. Não exige hospedar os vídeos, abrir portas ou expor o painel na internet. O usuário realiza o login e aceita os acessos no navegador da Meta.

Para uso próprio, a conta e os recursos precisam estar acessíveis ao aplicativo no painel da Meta. Usar o aplicativo para atender contas de terceiros pode exigir análise e liberação de acesso pela Meta. O assistente não substitui essa configuração externa.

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
- [Login e retorno oficial de aplicativos desktop](https://developers.facebook.com/documentation/facebook-login/guides/advanced/manual-flow).
- [Upload direto e retomável de vídeos](https://developers.facebook.com/documentation/instagram-platform/content-publishing/resumable-uploads).
- [Publicação e processamento de containers](https://developers.facebook.com/documentation/instagram-platform/content-publishing/).

Desenvolvimento e testes realizados com respostas simuladas e arquivos temporários. A autorização e a primeira publicação reais dependem da configuração e das permissões do seu aplicativo e da sua conta na Meta.
