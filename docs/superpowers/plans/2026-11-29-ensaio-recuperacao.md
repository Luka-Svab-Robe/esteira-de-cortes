# Ensaio isolado de recuperação — B10

> Execução: `executing-plans`, com testes antes da implementação e revisão final independente.

**Objetivo:** provar recuperação de bancos SQLite, configurações e registros de publicação sintéticos, sem depender da pasta original nem ler dados reais.

**Referência:** B10 de `docs/backlog-melhorias.md` e próxima retomada de `docs/continuacao-backlog-2026-11-28.md`.

**Arquitetura:** primitivas de cópia de registros explicitamente selecionados, manifesto de tamanho/SHA-256 e restauração em diretório novo. SQLite usa sua API de backup para incluir transações confirmadas no WAL. O comando público cria sua própria instalação fictícia em diretório temporário. Não descobre canais ou contas da instalação.

**Restrições:** nenhum segredo real, API externa, instalação, aprovação, publicação ou agendamento. Não copiar `.env`, pastas de credenciais ou chave de cifra. A chave do ensaio existe somente em memória, separada da cópia. Não incluir mídia, logs, sessões web ou agendadores do sistema. A cópia de registros não é um pacote de diagnóstico.

**Decisões:** continuar na árvore e branch atuais, preservando a preferência registrada na continuação anterior. Primeiro entregar o ensaio solicitado pelo backlog; backup operacional de instalações ativas e interface no painel exigem coordenação própria e ficam fora deste incremento. As primitivas exigem seleção explícita e origem sem alterações durante a cópia; não constituem backup global atômico de uma instalação ativa. Não criar commit ou push automaticamente nesta retomada.

## Tarefas

1. [x] Testar e implementar `esteira/backup.py`: `criar_copia(arquivos, destino)` e `restaurar_copia(copia, destino)`. Destinos devem ser novos; rejeitar caminhos que escapem, nomes ambíguos no Windows, links/junções, credenciais e chave; validar integralmente antes de restaurar. Manifesto conserva registros de estado/IDs sem alterá-los. Bancos copiados com conexões encerradas.
2. [x] Testar e implementar `esteira/ensaio_recuperacao.py`: `ensaiar() -> dict`. Criar dados fictícios, copiar, destruir a origem temporária, restaurar, comparar configurações/metadados/intenções/histórico e decifrar conexão com chave separada; chave errada deve falhar. Relatório só contém verificações e contagens.
3. [x] Expor `python esteira.py backup ensaiar [--json]`, sem aceitar origem real. Documentar política de chave e limites, executar ensaio pela CLI, suítes offline e revisão independente.

## Foco da revisão

- SQLite com WAL aberto e transações confirmadas.
- Caminhos absolutos, travessia, colisões de nomes no Windows e links/junções.
- Conteúdo alterado, manifesto inválido e destino preexistente sem sobrescrita.
- Chave ausente ou errada; restauração não deve gerar chave substituta nem alegar conexão recuperada.
- IDs e estados incertos permanecem intactos; nenhuma chamada a fornecedor ou automação.

## Registro

- Base `ea3aa0e`, árvore limpa, branch `integracao/youtube-instagram-atualizada`.
- Diagnóstico rápido: retorno zero, sem falhas obrigatórias; avisos opcionais preservados.
- Plano detalha a pendência já autorizada B10. As demais pendências continuam abertas.
- Dez testes iniciais reproduziram a ausência da funcionalidade antes da implementação; um teste adicional confirmou a recuperação pelo código real de contas do painel.
- A revisão independente encontrou três problemas: exclusão de segredo contornável por aliases da origem, hash incompatível com Python 3.10 e junções não reconhecidas nas APIs antigas. Cinco regressões novas reproduziram os problemas antes da correção. Os 16 testes específicos passaram depois, sem casos ignorados neste Windows; o revisor reexecutou a suíte e confirmou os três achados resolvidos.
- Compatibilidade com ausência das APIs recentes foi simulada; não houve execução nativa em Python 3.10/3.11 ou Linux. A documentação mantém explícitos os limites de consistência entre arquivos, autenticação do manifesto e transferência final incompleta em falha de armazenamento.
- Verificação final: 260 testes unittest, cortes 29/29 e plataforma 20/20; CLI em texto/JSON, compilação Python e `git diff --check` sem erros. Nenhuma operação real de conta, publicação ou agendamento. Arquivos mantidos para revisão, sem commit/push nesta retomada.
