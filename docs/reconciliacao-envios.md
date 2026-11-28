# Recuperar um envio de resultado desconhecido

Quando uma queda acontece depois de o YouTube receber o vídeo, o ID pode não chegar a ser salvo. A esteira conserva a tentativa e bloqueia novos uploads no canal até a conferência. Não apague `publicacao/intencoes.json` para tentar de novo.

O operador executa os comandos; a pessoa responsável confere o conteúdo no YouTube Studio e confirma qual vídeo corresponde à tentativa. Associar o ID não aprova conteúdo nem publica, cancela ou altera o vídeo remoto.

No painel, abra a etapa **Publicar** do projeto com envio desconhecido. Em **Encontrar o resultado do envio**, escolha o Short e cole o link ou ID encontrado no YouTube Studio. Use **Consultar vídeo encontrado**, abra o vídeo, confira o conteúdo completo e marque a declaração de correspondência. **Associar vídeo encontrado** registra o resultado. O formulário também aparece no cancelamento pendente, para permitir localizar o envio antes de concluir sua retirada da agenda. Trocar ID/Short exige outra consulta; um erro conserva o que foi digitado e recebe foco de teclado. O canal usado é o do projeto.

1. Listar as pendências locais, sem acessar o YouTube:

   `python esteira.py youtube reconciliar --canal C --projeto P`

2. Encontrado o vídeo no YouTube Studio, consultar seu ID:

   `python esteira.py youtube reconciliar --canal C --projeto P --envio short_1 --video-id ID`

   A consulta mostra título, endereço, canal, privacidade, data efetiva e versão da tentativa. O responsável precisa conferir o conteúdo audiovisual e a versão; a API não comprova igualdade de arquivos. O título sozinho não comprova correspondência.

3. Somente depois dessa conferência e da confirmação humana, associar o ID com o código retornado:

   `python esteira.py youtube reconciliar --canal C --projeto P --envio short_1 --video-id ID --confirmar CODIGO`

O código deixa de valer se tentativa, prévia, aprovação, cancelamento ou situação remota mudarem. A operação verifica o canal conectado e o proprietário do vídeo, recusa IDs de outros envios ou do histórico de cancelamentos e mantém a tentativa original. O índice também não pode receber um segundo ID diferente.

A data remota substitui a planejada no registro ativo; a planejada continua no histórico. Um vídeo privado sem data não recebe automaticamente a data antiga. O projeto volta para revisão humana, ou conserva cancelamento/resultado incerto enquanto houver outra pendência. Confirmar não remove um pedido de cancelamento nem altera o YouTube: a conclusão do cancelamento segue seu fluxo próprio. Uma queda durante a gravação local continua impedindo reenvios e permite recuperar o ID durável.

Quando o ID encontrado não tem data agendada, retomar não inicia outros uploads nem declara o lote agendado: o projeto informa essa situação na revisão. Confira o YouTube Studio; para substituir o envio ou estabelecer outra agenda pelo fluxo atual, conclua o cancelamento antes de retomar. Isso também evita tratar como agendado um vídeo que já está público ou não listado. Dois canais locais conectados ao mesmo canal remoto compartilham uma guarda ao associar IDs; o mesmo vídeo não pode ser associado simultaneamente a dois projetos.

`--json` fornece a listagem ou consulta estruturada. Registros legados sem tentativa, canal ou versão suficientes permanecem bloqueados para investigação; não há opção de declarar, sem evidência, que nenhum vídeo foi enviado.

Referências do contrato da API: [canal autenticado](https://developers.google.com/youtube/v3/docs/channels/list), [consulta do vídeo](https://developers.google.com/youtube/v3/docs/videos/list) e [propriedades de canal, privacidade e agenda](https://developers.google.com/youtube/v3/docs/videos).
