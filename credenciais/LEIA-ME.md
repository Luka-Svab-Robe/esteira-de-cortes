# Conectar o YouTube pelo assistente

No painel, clique em **Conectar YouTube**, no topo, ou no botão de conexão do canal em **Conta** ou **Agendados**. O assistente conduz quatro passos:

1. **Preparar:** criar o projeto no Google Cloud, ativar a YouTube Data API v3, configurar o aplicativo e baixar o JSON de um cliente **App para computador**.
2. **Autorizar:** escolher sua conta no Google, permitir publicação e gerenciamento de vídeos e confirmar o nome do canal retornado. A autorização candidata não substitui a conexão atual antes dessa confirmação, mesmo fechando ou reiniciando o painel. A confirmação fica disponível por uma hora.
3. **Horários:** escolher os dias e horários dos próximos agendamentos, no fuso já configurado para o canal.
4. **Pronto:** voltar aos cortes para revisar e aprovar ou acompanhar a agenda, conforme a escolha de revisão já existente no canal.

Você seleciona o arquivo diretamente no assistente. Ele fica neste computador, em `canais/<canal>/credenciais/client_secret.json`, e só é usado por aquele canal. A configuração compartilhada antiga em `credenciais/client_secret.json` (ou `YOUTUBE_CLIENT_SECRETS`) continua disponível quando não há arquivo específico. O conteúdo não é devolvido ao navegador nem guardado no armazenamento da página. O token de autorização continua separado por canal.

Conectar e salvar horários **não envia nem aprova vídeos**, não muda a escolha de revisão humana e não altera as datas dos vídeos que já estão agendados. A autorização e a senha são tratadas na página do Google; a Esteira recebe o resultado autorizado.

## Preparação no Google

Para seus próprios canais, entre com a conta Google que administra o canal e use a [preparação para uso pessoal](https://console.cloud.google.com/auth/overview/personal). Ela cria o projeto e o cliente juntos: selecione **Desktop app / App para computador**, aceite os termos e baixe o **JSON** na janela de cliente criado antes de fechá-la. Depois [ative a API do YouTube](https://console.cloud.google.com/apis/library/youtube.googleapis.com) no mesmo projeto. Veja o [passo a passo oficial do modo Pessoal](https://support.google.com/cloud/answer/15544987).

Para um projeto existente ou várias contas Google, os links alternativos também aparecem no assistente:

- [Criar projeto](https://console.cloud.google.com/projectcreate) e [ativar a API do YouTube](https://console.cloud.google.com/apis/library/youtube.googleapis.com).
- [Configurar o aplicativo](https://console.cloud.google.com/auth/branding), [definir público](https://console.cloud.google.com/auth/audience) e [criar cliente de computador](https://console.cloud.google.com/auth/clients).

O modo **Pessoal (Personal)** permite somente a conta Google que o criou e não segue a expiração de sete dias do modo de teste externo. Essa escolha ocorre na criação: projetos Externos ou Internos existentes não podem ser convertidos para Pessoal. Se você escolher **Externo → Teste**, inclua a conta entre os usuários de teste; para as permissões do YouTube, essa autorização pode vencer em sete dias. Consulte o [guia atual de público do aplicativo](https://support.google.com/cloud/answer/15549945) e as [regras de expiração do OAuth](https://developers.google.com/identity/protocols/oauth2).

Se aparecer um aviso de aplicativo não verificado, confira se o aplicativo e o projeto são os que você criou e siga as orientações do Google. Não autorize um aplicativo desconhecido. Um arquivo do tipo web ou de conta de serviço não funciona neste fluxo local.

## Falhas e reconexão

- **Acesso não autorizado ou permissão ausente:** volte ao segundo passo e autorize novamente, conferindo publicação e gerenciamento de vídeos.
- **Conta sem canal ou canal incorreto:** escolha a conta que administra o canal desejado. Confira nome e @ antes de confirmar.
- **Troca de destino com envios existentes:** cadastre outro canal na Esteira para conectar um YouTube diferente. A reconexão ao mesmo YouTube continua permitida; o histórico dos vídeos já enviados permanece no canal original.
- **Autorização expirada/revogada:** use **Verificar conexão salva** ou **Autorizar novamente no Google**.
- **Arquivo errado:** baixe novamente o JSON de cliente de computador e importe no primeiro passo. Trocar uma configuração existente exige confirmação e nova conferência da conexão.
- **Limite de envios/cota:** confira a [página de cotas do Google Cloud](https://console.cloud.google.com/apis/api/youtube.googleapis.com/quotas). O assistente não faz envio de teste nem consome cota de upload.

As orientações foram conferidas em **28/11/2026**. A documentação atual do YouTube informa que projetos não verificados não ficam limitados a uploads privados; auditoria não é um requisito geral para upload público dentro da cota padrão. Cotas, restrições do canal e políticas continuam aplicáveis. Veja o [guia oficial de cotas e auditoria](https://developers.google.com/youtube/data/guides/quota_and_compliance_audits). Esse texto substitui a orientação antiga deste arquivo sobre bloqueio universal como privado.

## Alternativa pela linha de comando

O agente também pode iniciar `python esteira.py youtube autenticar --canal <canal>`. A escolha da conta e a autorização continuam sendo feitas por você no navegador, usando o fluxo oficial para [aplicativos de computador](https://developers.google.com/identity/protocols/oauth2/native-app).

Nunca compartilhe o arquivo de configuração nem o token de autorização. Eles ficam fora do versionamento e dos pacotes distribuídos.
