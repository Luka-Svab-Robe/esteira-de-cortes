# Instagram Reels — plano de implementação

> Atualização de 29/11/2026: o retorno desktop foi recusado pelo aplicativo web/empresarial. O assistente agora recebe token de usuário gerado no Explorador da Graph API para configuração do próprio aplicativo, mantendo validação e confirmação explícita. Consulte [o guia atualizado](../../instagram.md).

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** conectar perfis profissionais pela Meta e publicar cortes aprovados como Reels, com agenda local e destinos explícitos.

**Architecture:** adaptador HTTP Meta e conexão por canal separados da fila durável; a fila possui versões e registros próprios. A revisão existente incorpora os destinos e a legenda final sem mudar hashes de projetos legados. O vigia do painel executa a fila independentemente do YouTube.

**Tech Stack:** Python, requests, FastAPI, JavaScript nativo, unittest e Playwright existentes.

**Spec:** `docs/superpowers/specs/2026-11-28-instagram-reels-design.md`.

## Global Constraints

- Autorizado pelo usuário: “aplique”, após proposta da conexão pela Meta com Página vinculada.
- Nenhuma publicação real, aprovação real, criação de conta ou exposição de credenciais durante o desenvolvimento.
- Preservar a implementação e os comprovantes legados do YouTube.
- Rotas privadas verificam propriedade com `_canal_cortes`/`_projeto`; mutações usam `x-esteira` existente.
- Português do Brasil em toda a interface.
- Trabalhar na árvore atual, mantendo a preferência registrada no plano anterior do YouTube; usar uma branch de implementação.

## Decisões técnicas

- Facebook Login for Business, Graph API `v27.0`, permissões `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`.
- Resolver o retorno local com a página oficial de sucesso do login desktop `https://www.facebook.com/connect/login_success.html`, `response_type=token`, tentativa aleatória em `state` e envio do endereço de retorno ao backend pelo assistente. A Meta documenta esse retorno no fluxo desktop. Nenhum servidor público/túnel é necessário; guiar claramente o passo adicional de colar o endereço retornado. Nunca persistir essa URL no navegador ou em logs. Credenciais do aplicativo são fornecidas pelo dono da instalação, não embutidas no pacote.
- Validar emissor/permissões/validade do acesso na Meta; trocar pelo acesso duradouro quando aplicável; apresentar reconexão quando vencer, sem prometer renovação indefinida.
- Configuração e tokens em arquivos privados exclusivos do Instagram. Aprovação inclui conta, bytes e legenda final. Conexão candidata só ativa após confirmar o perfil.
- `destinos` por corte tem padrão legado `["youtube"]`; `instagram_legenda` é opcional e seu texto final é exibido na revisão. Instagram não recebe cortes antigos por conectar a conta.
- Fila por projeto em `instagram_fila.json`, com estados explícitos, ID de container persistido antes do envio e estado incerto antes de publicar; erros e resultados separados de `status.youtube`.
- Nenhuma criação de container até próximo do horário local. Se publicação perdeu a resposta, consultar container antes de qualquer nova tentativa; se não confirmar o ID remoto, bloquear com situação incerta.

## Review Focus

1. Troca de perfil após aprovação: bloquear envio até nova aprovação para a nova conta.
2. Falha após publicação mas antes do registro: não criar outro container nem publicar de novo.
3. Alteração de texto/seleção com fila existente: invalidar autorização antiga e cancelar item ainda não público.
4. Instagram selecionado sozinho: não exigir OAuth do YouTube nem chamar sua API.
5. Reinício com agenda vencida: reagendar com intervalo e não despejar a fila.

## Tarefas

### Task 1: conexão e adaptador Meta

**Files:** criar `esteira/instagram_conexao.py`, `esteira/modulos/instagram_api.py`, `painel/rotas_instagram.py`, `testes/teste_instagram_conexao.py`.

**Interfaces:** conexão expõe `situacao(canal)`, `perfil_conectado(canal)`, `credenciais(canal)`, `configurar(canal,dados)`, `iniciar(canal)`, `receber_retorno(canal,url)`, `confirmar(canal,tentativa,perfil_id)`, `verificar(canal)`. `credenciais` entrega dicionário privado com `access_token`, `app_id`, `app_secret`, `perfil` e `expires_at`. O adaptador expõe `Meta(access_token, app_id, app_secret)` com `criar_container(perfil_id, legenda) -> dict`, `enviar_arquivo(container_id, uri, arquivo)`, `status_container(container_id) -> dict`, `publicar_container(perfil_id, container_id) -> dict`, `limite(perfil_id) -> dict`, `midia(media_id) -> dict`. Demais métodos de conexão podem ser internos.

- [x] Escrever testes sintéticos de isolamento, validação, token errado/expirado, falta de permissões, state trocado, confirmação explícita e segredo ausente em respostas/erros; executar e observar falha.
- [x] Implementar conexão e rotas `/api/canais/{canal}/instagram/{configuracao,conectar,retorno,confirmar,verificar}`; nenhum retorno remoto público nem alteração em `sessao.py` necessária.
- [x] Implementar chamadas Meta com timeout, hosts fixos, upload em fluxo e erros públicos sem conteúdo remoto sensível.
- [x] Executar testes da conexão e conferir ausência de publicação no fluxo de configuração.

### Task 2: versões, seleção e fila durável

**Files:** criar `esteira/instagram_publicacao.py`, `esteira/destinos_publicacao.py`, `testes/teste_instagram_publicacao.py`; modificar `esteira/versoes_publicacao.py`, `esteira/orquestrador.py`, `esteira/modulos/m6_publicacao.py`, `esteira/metadados.py` se necessário.

**Interfaces:** `destinos_publicacao.destinos(short) -> list[str]`; `instagram_publicacao.legenda(short,canal) -> str`, `agendar(projeto,canal,agora=None)`, `executar_fila(canal,agora=None)`, `cancelar(projeto,canal,indice)`, `agenda(canal)`, `aprovar(projeto,canal)`.

- [x] Testar padrões legados, seleção só Instagram, invalidação por texto/conta, fila sem aprovação, cancelamento, duplicidade por live/trecho e falha parcial; observar falha antes de implementar.
- [x] Acrescentar destinos e legenda aos hashes somente quando diferentes do comportamento legado. Preservar textos próprios ao atualizar metadados.
- [x] Agendar apenas itens aprovados; salvar versão e perfil remoto no item, reservar horários entre projetos e conferir novamente no envio. Bloquear fontes/versões com pendências editoriais através da revisão existente.
- [x] Implementar máquina de estados do container, upload, processamento, publicação e reconciliação. Conferir prazo/limites em cada ciclo; não repetir publicação incerta. Reprogramar itens vencidos respeitando intervalos.
- [x] Fazer dispatcher dos cortes conservar o retorno do YouTube e registrar Instagram separadamente, inclusive se uma plataforma falhar. Filtrar YouTube por destino sem alterar projetos legados.
- [x] Executar testes novos e regressões de versões, aprovação, publicação e cortes.

### Task 3: painel e execução da agenda

**Files:** criar `painel/static/js/instagram.js`, `testes/teste_interface_instagram.py`; modificar `painel/servidor.py`, `painel/static/js/{conta,publicacao,textos,revisao_humana,agendados,app}.js`, `painel/rotas_etapas.py`, `esteira/vigia.py`, `esteira/automacao.py` quando necessário.

- [x] Integrar rotas de conexão, agenda e cancelamento com testes de propriedade e respostas sem segredos.
- [x] Implementar quatro passos acessíveis com canal/usuário fixos, campos preservados e colagem de retorno sem armazenamento. A conclusão confirma perfil e agenda; não publica.
- [x] Acrescentar escolhas de destino e legenda Instagram aos rascunhos de cada corte, salvamento e conferência final; manter controles desabilitados quando não editáveis.
- [x] Exibir fila do Instagram separada da agenda remota do YouTube, com horário, perfil, estado e cancelamento apenas de itens não publicados.
- [x] Executar fila do Instagram no painel em ciclo curto separado da vigia de restrições de 10 minutos e no worker existente. Não iniciar automação real ao testar.
- [x] Testar assistente em 360/1280 px, erros, retomada, confirmação e agenda; rodar regressões existentes.

### Task 4: documentação e revisão final

**Files:** criar `docs/instagram.md`; atualizar especificação e este plano com resultados.

- [x] Documentar preparação Meta, Página vinculada, login desktop, expiração, agenda local e aprovação por destino.
- [x] Rodar testes offline apropriados, sintaxe JavaScript, `git diff --check`; registrar falhas preexistentes se houver.
- [x] Pedir revisão independente da implementação, corrigir achados e testar regressões específicas.
- [x] Disponibilizar painel atualizado quando nenhuma produção/conexão estiver ocupada; informar o que foi implementado e o que depende da autorização real do usuário no navegador.

## Registro de execução

Usuário aprovou o desenho com “aplique”; execução contínua sem nova rodada de confirmação. Diagnóstico desta sessão já passou. O retorno desktop da Meta foi escolhido para evitar exigir hospedagem ou expor o painel local. Testes usam exclusivamente dados sintéticos.

Concluído em 28/11/2026 na branch `feat/instagram-reels`. A conexão/adaptador foi iniciada por um agente; após seu limite de uso, o agente principal concluiu a implementação e conferiu seus testes. Nenhuma credencial real foi aberta durante desenvolvimento e testes; a verificação da interface real consultou apenas situação pública de conexão, sem iniciar autorização.

Decisões adicionais: perfil remoto exclusivo por canal local, sob trava entre processos, mantendo múltiplas fontes nesse canal; ação Retomar Reel revalida a aprovação existente e não concede outra; cancelamento incerto no Instagram não impede privatizar os envios conhecidos do YouTube. A prévia do Instagram inclui a legenda final, perfil e intervalo absoluto na live, inclusive créditos, convite e hashtags, para recusar aprovação por tela desatualizada.

Revisão independente: cinco achados corrigidos, cada um com regressão; rechecagem de seis testes direcionados confirmou todos resolvidos, sem problema residual identificado nesse escopo.

Validação final: 241 testes de unidade passaram; os 28 testes do script de cortes e 19 de plataforma passaram; navegador conferiu assistente Instagram em 360/1280 px, retomada, perfil confirmado, horários, escolha só Instagram e preservação dos rascunhos, além dos assistentes YouTube, revisão humana e rascunhos existentes. Sintaxe de todos os módulos JavaScript, compilação Python e `git diff --check` passaram. Captura desktop do assistente inspecionada.

Painel atualizado após conferir zero processos, projetos ou conexões ocupados. `python esteira.py abrir-painel` disponibilizou `http://127.0.0.1:8765/`. Saúde, módulo Instagram e configuração da conexão responderam HTTP 200; o código servido contém o novo assistente e seu botão em canais de publicação. Nenhum vídeo real foi aprovado ou publicado. A autorização Meta e o primeiro envio reais dependem da configuração externa e do consentimento do usuário no navegador.
