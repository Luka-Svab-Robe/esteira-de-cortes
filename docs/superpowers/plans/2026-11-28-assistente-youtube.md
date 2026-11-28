# Assistente de conexão com o YouTube

**Objetivo:** conectar o canal e preparar os próximos agendamentos pelo painel, inclusive quando o usuário ainda não criou o acesso no Google. Implementação no painel local existente, preservando seus estilos e fluxos de aprovação.

**Decisões:** quatro passos (Preparar acesso → Autorizar → Horários → Pronto); guias com links oficiais; importação local do JSON de aplicativo para computador; credencial por canal, com configuração global legada como alternativa; confirmação do canal retornado pelo Google antes de avançar. A autorização é feita pelo usuário no navegador. Configurar conexão e horários não aprova, envia nem reagenda vídeos e não altera a exigência de revisão humana.

**Visual:** diálogo amplo no tema Vice City existente, passos numerados em ciano/rosa, conteúdo alinhado à esquerda, uma ação principal por passo, rótulos visíveis e erros com ação de recuperação. Preservar formulário durante atualização do painel, fixar o canal do assistente e conferir largura de 360 px e desktop.

## Entregas

- [x] Validar e guardar configuração do Google por canal; aceitar apenas cliente desktop com endereços oficiais e retorno local. Limitar tamanho, não devolver conteúdo/segredos e proteger alterações durante outra operação.
- [x] Expor situação, importação e verificação da conexão. Reutilizar OAuth local, corrigir concorrência da abertura e apresentar erros sem mensagens sensíveis. Só declarar verificação após confirmar canal e permissões necessárias.
- [x] Implementar os quatro passos e integrar todos os pontos existentes de conexão. Reutilizar a API de horários; exigir confirmação do canal; manter revisão humana e projetos existentes.
- [x] Atualizar guia de conexão com referências atuais. Google agora documenta modo Pessoal para uso próprio; Externo em Teste pode expirar em sete dias. Não repetir a afirmação antiga de que todo projeto não auditado só permite vídeo privado.
- [x] Testes sintéticos de backend e navegador, revisão de código, commits por evolução e disponibilização local para teste.

## Verificação

Testar configuração inválida/oversize, tipo web/conta de serviço, destinos não oficiais, isolamento entre canais, substituição explícita, concorrência, erro de OAuth, canal ausente, verificação sem upload e proteção de propriedade. No navegador: fluxo sem arquivo, arquivo recusado/correção, autorização pendente/erro/sucesso, confirmação da identidade, horários preservados durante polling, retomada e canal fixo. Provedores substituídos e diretórios temporários; nenhum upload, aprovação, conta ou credencial real nos testes.

## Referências conferidas em 28/11/2026

- [OAuth para aplicativos de computador](https://developers.google.com/identity/protocols/oauth2/native-app).
- [Biblioteca OAuth usada pelo projeto](https://google-auth-oauthlib.readthedocs.io/en/latest/reference/google_auth_oauthlib.flow.html).
- [Público do aplicativo e modo Pessoal](https://support.google.com/cloud/answer/15549945).
- [Expiração de autorizações de teste](https://developers.google.com/identity/protocols/oauth2).
- [Cotas e auditoria do YouTube](https://developers.google.com/youtube/data/guides/quota_and_compliance_audits).

## Registro

Árvore limpa no início (`fd7b869`). Diagnóstico rápido sem falhas obrigatórias. A preferência anterior do usuário por trabalho na árvore atual e commits incrementais foi mantida. Nenhum arquivo de credenciais real foi aberto.

Backend: nove testes novos e 140 testes conjuntos passaram. Cobrem importação, tipos/URLs inválidos, limite de tamanho, propriedade, substituição/ocupação, configuração legada, verificação sem publicação, erros sem segredo, acesso contínuo/permissões e abertura única do OAuth. A autorização é simulada; nenhum Google real foi chamado.

Revisão independente parcial encontrou dois problemas: credencial salva de outro cliente/permissão somente leitura poderia passar na verificação, e o retorno do Google ativava a conexão antes da confirmação no assistente. Ambos receberam regressões que falharam antes da correção. Agora a autorização candidata fica em arquivo privado por até uma hora e só é ativada por confirmação da tentativa e do ID remoto. Token e identidade são gravados juntos, a renovação preserva esse vínculo e a pendência sobrevive ao reinício do painel. Trocar de destino quando existem envios é recusado para preservar o histórico. Importar outro arquivo invalida a pendência. Uma falha no cache visual não altera a identidade confirmada.

Após essas correções: 17 testes do assistente e 148 testes conjuntos passaram, além dos sete testes de navegador. A revisão independente foi interrompida por limite de uso; o restante foi conferido diretamente, incluindo isolamento por usuário, concorrência, retomada, renovação e ausência de chamadas de aprovação/publicação na interface.

Interface final: preparação pessoal por link oficial (projeto e cliente em uma página), alternativa para projetos existentes/várias contas, importação sem armazenamento no navegador, confirmação no servidor, dias/horários e conclusão. Os pontos de entrada do topo, Conta e Agendados abrem o mesmo assistente. Teste de navegador confere 360/1280 px, arquivo incorreto, autorização em andamento, fechar/reabrir antes de confirmar, destino fixo e preservação dos horários durante atualização. Após ajustar o guia para o link pessoal, o teste foi executado novamente e passou; captura de 360 px inspecionada. Sintaxe JavaScript e `git diff --check` passaram.

Concluído em 28/11/2026: 148 testes de unidade, 28 de cortes, 19 de plataforma e os sete roteiros de navegador passaram. Painel reiniciado somente após confirmar zero processos/projetos/conexões ocupados; `python esteira.py abrir-painel` disponibilizou `http://127.0.0.1:8765/`. Saúde, página, módulo do assistente e configuração do canal responderam HTTP 200. A página e o JavaScript servidos contêm o diálogo e o guia novos. Nenhuma autorização real foi iniciada nem vídeo aprovado/publicado neste trabalho.
