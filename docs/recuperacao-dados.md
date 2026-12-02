# Ensaio de backup e restauração

A primeira entrega de recuperação do B10 verifica bancos, configurações e registros de publicação **fictícios**, em pastas temporárias. O agente pode executar `python esteira.py backup ensaiar`; `--json` produz o mesmo resultado estruturado. O retorno é zero apenas quando todas as conferências passam.

O ensaio cria uma pessoa e um canal fictícios, uma conexão cifrada, um histórico e registros de projeto. Faz a cópia, apaga a origem temporária, restaura em outra pasta e confere:

- Integridade dos bancos SQLite e preservação do histórico e do proprietário.
- Configurações, metadados, IDs e estados de publicação sem alterações, inclusive resultado desconhecido.
- Leitura da conexão cifrada com a chave original, guardada separadamente em memória.
- Recusa da chave errada e ausência de chave no conjunto copiado.

Depois remove seus arquivos temporários. Não lê canais, contas, mídias, `.env` ou credenciais da instalação. Não chama YouTube, Instagram, IA, worker ou agendador. O relatório contém apenas contagens e resultados das conferências.

## Política da chave de cifra

O banco de contas contém valores cifrados; ele **não substitui a chave original** de `dados/.chave_plataforma`. Uma chave nova não abre os valores antigos. Em um futuro procedimento operacional, a chave deverá ser guardada separadamente pelo administrador, em armazenamento privado, e provisionada antes de abrir a instalação restaurada. Nunca enviá-la em diagnóstico, log, conversa, repositório ou pacote de instalação. Este ensaio não copia nem abre a chave real.

As credenciais OAuth do YouTube e do Instagram e o `.env` exigem procedimento próprio, ainda não implementado. O teste de conexão cifrada trata das conexões da plataforma; não demonstra recuperação de autorização Google/Meta, nem testa a validade de acesso em um fornecedor.

## Primitivas e limites

`esteira/backup.py` oferece cópia e restauração de registros **explicitamente selecionados**. Não há descoberta automática de dados nem comando público para copiar ou restaurar a instalação real nesta entrega.

Cada banco SQLite é copiado pela API de backup, incluindo dados confirmados no WAL, e passa por verificação de integridade. Isso não cria uma transação global entre bancos e arquivos: o chamador deve manter a origem sem alterações durante a cópia. Backup consistente de uma instalação em funcionamento precisa de coordenação adicional antes de ser disponibilizado.

O manifesto registra tamanho e SHA-256. A restauração valida todos os registros antes de criar o destino e confere novamente os bytes copiados para a preparação. Não sobrescreve pasta existente. Caminhos que escapem, colisões no Windows, links, vínculos físicos, junções e outros pontos de redirecionamento são recusados. A origem é conferida antes de resolver aliases 8.3; nomes canônicos de chave, `.env` e pastas `credenciais` são excluídos, e fluxos NTFS não são aceitos. SHA-256 detecta divergência em relação ao manifesto; não autentica uma cópia cujo manifesto também foi substituído. A cópia deve vir de armazenamento confiável. Arquivos são privados nos sistemas que respeitam permissões POSIX; no Windows, as permissões de acesso dependem também da pasta e da conta do sistema.

Uma falha de armazenamento durante a transferência final pode deixar destino incompleto; o erro não é apresentado como sucesso. Deve-se conferir a falha e usar outro diretório novo para repetir. A origem e a cópia não são apagadas pela restauração.

Mídias, modelos, dependências, tarefas do sistema e instalação limpa estão fora do ensaio. Não há evidência de recuperação completa de uma estação real nem de funcionamento após atualização/reversão. O procedimento operacional, sua interface e a política de retenção efetiva continuam pendentes no backlog.

## Evidências

Os testes isolados em `testes/teste_backup.py` incluem SQLite com WAL ainda aberto, adulteração, caminhos maliciosos, segredo renomeado, destinos existentes, links, vínculos físicos, nomes 8.3, fluxos NTFS e junção real. Os casos específicos do Windows foram executados neste sistema, sem serem ignorados. A ausência das APIs recentes `hashlib.file_digest` e `Path.is_junction` é simulada para conferir os caminhos compatíveis com Python 3.10/3.11; não equivale à execução completa nessas versões.

Um teste adicional usa as funções reais de contas do painel com banco e chave fictícios: recupera a pessoa, o dono do canal e a conexão depois de excluir banco/chave da origem. Nenhuma credencial real é usada.

A semântica da chave e da recusa de tokens inválidos segue a [documentação oficial do Fernet](https://cryptography.io/en/latest/fernet/), consultada para a versão 50.0.2 pela ferramenta Context7.

## Backup operacional dos registros

`python esteira.py backup criar [--destino PASTA]` copia os registros da instalação real para uma pasta nova (padrão: `backups/registros-<data>`, ignorada pelo Git). Entram: `identidade.yaml`, `fontes.yaml`, filas, registros de vigia e `historico.db` de cada canal; desde 01/12/2026, também o logo, a foto e as músicas do canal (`assets/` e `trilhas/`, imagens, fontes e áudio até 50 MB por arquivo; links e vínculos físicos ficam de fora), sem os quais uma estação restaurada refaria Shorts sem identidade visual nem trilha; os JSONs de controle de cada projeto (estado, metadados, intenções e IDs de envio, cancelamento, revisão humana, momentos e Shorts); e `dados/plataforma.db`. Ficam de fora vídeos e mídias, `.env`, `credenciais/`, tokens dos canais e `dados/.chave_plataforma`.

Coordenação: o comando recusa se algum canal tem produção em andamento (`.worker.lock`) e segura a trava de publicação de todos os canais durante a cópia, de modo que aprovação, envio, cancelamento, reconciliação e edições protegidas esperam. Escritas que não usam essa trava (por exemplo, a produção narrada fora dos cortes) não são bloqueadas; cada SQLite tem cópia consistente própria, mas não há transação global entre arquivos.

`backup conferir --copia PASTA` restaura numa pasta temporária, confere todos os SHA-256 e apaga o temporário. `backup restaurar --copia PASTA --destino NOVA` restaura numa pasta nova; a instalação ativa nunca é sobrescrita. Para voltar a usar os dados, a pessoa copia os registros desejados com o painel e o worker parados, e provisiona a chave original guardada à parte.

Evidência: seis testes com instalação sintética (seleção sem mídia nem segredos, SQLite com WAL aberto, conferência, restauração, adulteração, produção em andamento, canal ocupado, destino existente). Na instalação real, a cópia para uma pasta temporária gerou 42 registros, passou na conferência e foi apagada em seguida. Em 01/12/2026 houve ensaio de estação completa (código + instalação + registros restaurados, sem segredos): canal, fontes, projetos, estados e agenda iguais à instalação real, painel funcionando; o que falta numa estação nova é provisionar a chave guardada, o `.env`, o `client_secret.json` e reconectar o YouTube. A renovação do OAuth foi ensaiada no caminho real da esteira e funcionou. Detalhes em [execução do backlog](execucao-backlog.md).

### No painel

Aba Conta → **Backup dos registros**, visível só para o administrador (a cópia reúne dados de todas as contas): "Criar cópia agora" e a lista das cópias em `backups/` com "Conferir". Não há botão de restaurar; a restauração continua sendo pedida ao assistente e sempre vai para pasta nova. Rotas `GET/POST /api/backups` e `POST /api/backups/{nome}/conferir` exigem administrador, limitam tentativas e aceitam apenas nomes `registros-AAAA-MM-DD_HHMMSS`. Testes: cinco de rota (administrador, membro recusado, nome inválido, adulteração, produção em andamento, pastas estranhas) e um roteiro Chromium com auditoria de acessibilidade da aba Conta.
