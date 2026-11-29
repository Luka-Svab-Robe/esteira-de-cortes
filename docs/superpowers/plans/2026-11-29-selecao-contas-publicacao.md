# Seleção de contas na publicação — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** escolher todas as contas próprias conectadas, inclusive de outros canais, na etapa Publicar, com aprovação e execução duráveis por destino.

**Architecture:** catálogo de identidades autorizadas e seleção explícita por projeto; registros e versões de publicação por conta, reutilizando os arquivos de origem. Adaptar os executores existentes preservando leitura e execução legadas. API privada fornece catálogo, seleção, revisão e estados; componente independente monta o seletor em Publicar.

**Tech Stack:** Python, FastAPI, JavaScript nativo, unittest e Playwright existentes.

**Spec:** `docs/superpowers/specs/2026-11-29-selecao-contas-publicacao-design.md`, aprovado pelo usuário com “aplique”.

## Global Constraints

- Somente contas do usuário autenticado, com checagem no servidor e no worker.
- Nenhuma publicação real, aprovação de vídeo real ou leitura/exposição de credenciais para testes.
- Compatibilidade com os projetos e filas existentes; não reenviar sucessos.
- Worktree `E:/esteira-contas-publicacao`, interpretador `E:/esteira-de-cortes/.venv/Scripts/python.exe`; preservar todas as mudanças anteriores do checkout principal.
- Reaproveitar o vídeo, guardar somente estado/versões por destino; não duplicar projetos ou credenciais.

## Review Focus

1. Identidade remota trocada após aprovação: impedir envio à nova conta.
2. Outro usuário e revogação de propriedade: catálogo e execução recusam acesso.
3. Dois destinos com sucesso/falha distintos: retomada nunca reenvia sucesso nem ignora resultado incerto.
4. Contas repetidas, filas antigas e projetos de outros canais: agenda/anti-duplicidade por identidade real.
5. Textos em rascunho e escolhas legadas diferentes por Short: não substituir silenciosamente nem aprovar prévia antiga.

## Task 1 — Modelo, publicação e API por conta

**Files:** novos módulos focados em `esteira/` e `painel/rotas_destinos.py`; integrar `destinos_publicacao.py`, `versoes_publicacao.py`, `orquestrador.py`, executores YouTube/Instagram, cancelamento/reconciliação, agenda/worker e `painel/servidor.py` conforme necessário; testes `testes/teste_contas_publicacao.py`.

**Interfaces:** GET e PUT `/api/projetos/{canal}/{pasta}/destinos`.

GET retorna `{contas, selecao, personalizada, editavel, versao_previa, previas, envios}`. Cada conta: `{chave, plataforma, canal_id, conta_id, nome, username, conectado, disponivel, motivo, horarios, dias, fuso}`. Chave estável identifica plataforma + conexão + identidade remota. `selecao` contém chaves globais; `personalizada` indica seleção legada por Short sem conversão silenciosa. Prévia por conta/corte: `{destino, indice, titulo, descricao, tags, legenda}`; cada envio: `{destino, indice, estado, url, erro, publicar_em}`. PUT recebe `{destinos: [chave], versao_previa}` e retorna o mesmo resumo, sem aprovar nem publicar. Uma lista vazia é inválida ao salvar/aprovar. O fluxo existente `/aprovar` usa seleção persistida e sua prévia; `/publicar` retoma apenas tentativas aprovadas.

- [ ] Escrever testes sintéticos que falhem para propriedade, seleção de várias contas, identidade trocada, estado separado, aprovação por versão, agenda e cancelamento.
- [ ] Rodar e observar falhas.
- [ ] Implementar catálogo/seleção e registros por conta, mais integração privada de aprovação/execução/agenda/retomada/cancelamento.
- [ ] Cobrir os cinco itens de Review Focus neste subsistema com testes significativos, incluindo regressão legada.
- [ ] Rodar testes relevantes e revisar segurança, recuperação e compatibilidade.

## Task 2 — Seletor e revisão em Publicar

**Files:** criar `painel/static/js/destinos.js`, integrar `painel/static/js/projetos.js` e cache estático se necessário; criar `testes/teste_interface_destinos.py`.

**Interfaces:** componente consome API da Task 1, expõe seleção/edição e resumo para o botão de aprovação; integração não resolve credenciais no navegador. Salvar rascunhos antes de atualizar a prévia e aplicar seleção global explicitamente.

- [ ] Escrever teste de navegador com API sintética: várias contas/mesma plataforma, reabertura, prévia final, zero contas, indisponíveis, falha de gravação, seleção personalizada e largura 360/1280.
- [ ] Observar falha antes da implementação.
- [ ] Implementar agrupamento por rede, identificação da conta e canal, prévias finais/horários e contagem cortes × contas.
- [ ] Integrar aprovação/retomada sem os bloqueios antigos que verificavam apenas a conta do canal da live; conservar comportamento legado.
- [ ] Validar que seleção/salvamento não chama aprovação/publicação; aprovar exige confirmação humana.

## Task 3 — Verificação conjunta e integração

**Files:** documentação do usuário em `docs/`, testes existentes de publicação, revisão e interfaces.

- [ ] Revisão independente do conjunto e correção de problemas concretos.
- [ ] Rodar suítes offline/unittest relevantes e testes de navegador; registrar resultados reais.
- [ ] Integrar na branch de trabalho original preservando as alterações locais anteriores; resolver conflitos apenas onde necessário.
- [ ] Validar painel, reiniciando somente sem trabalhos ativos. Nenhum vídeo real é aprovado ou enviado.
- [ ] Commit e envio para o fork já autorizado; apresentar o resultado e limitações concretas.

## Ledger

- Baseline: 64 testes de conexão/publicação/APIs passaram no worktree limpo.
- Diagnóstico rápido: sem itens ✖; avisos opcionais de voz/IA/mídia não impedem esta funcionalidade.
- Ruling: mudanças da funcionalidade serão feitas no worktree limpo e integradas sem incluir mudanças preexistentes de revisão/backup — preserva a tarefa simultânea.
