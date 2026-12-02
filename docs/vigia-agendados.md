# Vigia dos agendados com o painel fechado

A vigia consulta os Shorts agendados independentemente da produção de novas lives. O painel já faz essa consulta enquanto está aberto; agora há um agendamento separado e opcional para continuar com o painel fechado. Ativação, pausa e consulta são executadas pelo operador, a pedido do responsável.

- `python esteira.py vigia ativar --canal C`: configura consulta a cada dez minutos no agendador do sistema.
- `python esteira.py vigia status [--canal C]`: mostra a configuração registrada e a última consulta válida, incluindo atraso. Não consulta a conta do YouTube.
- `python esteira.py vigia executar [--canal C]`: executa um ciclo; sem canal percorre os cadastrados. Não produz lives, não aprova e não envia vídeos.
- `python esteira.py vigia pausar --canal C`: remove/desliga somente esse agendamento. Produção e vigia do painel conservam sua configuração.

`--json` fornece resultado estruturado. Falha ou canal ocupado resulta em saída de erro do ciclo, sem impedir a consulta dos outros canais. A consulta guarda a última verificação válida mesmo quando uma tentativa posterior falha; ausência de agendados não abre conexão remota. Restrições identificadas seguem a proteção existente: retirar da agenda e tornar privado, sem apagar o vídeo.

Windows usa uma tarefa `EsteiraCanalDark\vigia@C` com execução oculta; Linux usa timer `esteira-vigia@C` do systemd do usuário, ou cron quando necessário; macOS usa LaunchAgent separado `com.esteiracanaldark.vigia@C`. O caractere `@` não é permitido no identificador de canal, evitando coincidência com o worker de outro canal. O intervalo é de dez minutos. O computador precisa estar ligado, com rede e sessão do usuário disponível. O timer systemd é persistente; cron não recupera os horários perdidos. A configuração registrada não prova que o agendador continua ativo após mudanças externas no sistema.

Um registro antigo ativo sem o identificador de agendamento permanece pendente de conferência do sistema: ativar ou pausar não substitui nem remove uma tarefa ambígua. Nenhuma configuração antiga real foi migrada nesta entrega.

Pausar novas produções não pausa a vigia independente.

## Ligada sozinha ao agendar (01/12/2026)

Decisão do responsável: a vigia liga sozinha e avisa. Depois de uma publicação que deixa Shorts agendados (`publicar`, "Agendar este envio") e no ciclo periódico do painel, quando o canal tem agendados e a vigia está desligada, a esteira chama `vigia.ativar` com `origem: automatica` e registra no log "Vigia dos agendados ligada…". A aba Agendados mostra "ligada sozinha ao agendar" e que ela se desliga quando a agenda esvaziar. Quando o ciclo não encontra mais agendados, a vigia que foi ligada sozinha é pausada; uma ligada pela pessoa continua.

Regras: (1) desligar na aba Agendados (ou `vigia pausar`) grava `desligada_pela_pessoa` e ela não volta sozinha até a pessoa ligar de novo; (2) `vigia: {automatica: false}` no `identidade.yaml` desliga o automático daquele canal; (3) `ESTEIRA_VIGIA_AUTOMATICA=0` desliga o automático (ligar e desligar) no processo — use em cópias e ensaios, porque a tarefa do agendador vale para o computador inteiro; (4) só canais guardados na pasta desta instalação (`<raiz>/canais`) recebem tarefa; (5) falha do agendador nunca derruba a publicação: vira aviso para ligar na aba Agendados. Simulações não ligam nada.

Verificação: doze testes com agendador substituído (`testes/teste_vigia_automatica.py`), inclusive a trava de publicação intacta, e o roteiro Chromium da aba Agendados com os dois textos novos. Nenhuma tarefa real foi criada durante os testes (conferido no Agendador de Tarefas antes e depois da suíte). Os testes substituem o agendador em todos os sistemas. Em 01/12/2026 o caminho do cron foi ensaiado num Linux real (container): a tarefa foi criada, executada pelo cron no horário e removida ao pausar. Em 02/12/2026 o timer do systemd de usuário foi ensaiado num Linux com systemd como PID 1 e sessão de usuário (*linger*): `vigia ativar` criou e habilitou `esteira-vigia@C.timer` (`OnCalendar=*:0/10`, `Persistent=true`), o serviço rodou com sucesso ao ser iniciado à mão, o timer o disparou sozinho no horário seguinte e `vigia pausar` o desabilitou (nenhum timer restante). A descrição da unidade passou a dizer "vigia dos agendados" em vez de "worker". **macOS:** por decisão do responsável (02/12/2026), o LaunchAgent fica sem ensaio real, coberto só pelos testes com o agendador substituído; ensaie num Mac antes de oferecer a esteira para esse sistema.

A API permite consultar recusa de envio, bloqueio regional, restrição de idade e presença do vídeo. Uma consulta sem esses problemas não garante ausência universal de Content ID ou autorização de direitos. Nenhuma consulta periódica garante a retirada antes da publicação se o computador estiver desligado, sem rede ou se a restrição só aparecer depois da consulta.
