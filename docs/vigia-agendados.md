# Vigia dos agendados com o painel fechado

A vigia consulta os Shorts agendados independentemente da produção de novas lives. O painel já faz essa consulta enquanto está aberto; agora há um agendamento separado e opcional para continuar com o painel fechado. Ativação, pausa e consulta são executadas pelo operador, a pedido do responsável.

- `python esteira.py vigia ativar --canal C`: configura consulta a cada dez minutos no agendador do sistema.
- `python esteira.py vigia status [--canal C]`: mostra a configuração registrada e a última consulta válida, incluindo atraso. Não consulta a conta do YouTube.
- `python esteira.py vigia executar [--canal C]`: executa um ciclo; sem canal percorre os cadastrados. Não produz lives, não aprova e não envia vídeos.
- `python esteira.py vigia pausar --canal C`: remove/desliga somente esse agendamento. Produção e vigia do painel conservam sua configuração.

`--json` fornece resultado estruturado. Falha ou canal ocupado resulta em saída de erro do ciclo, sem impedir a consulta dos outros canais. A consulta guarda a última verificação válida mesmo quando uma tentativa posterior falha; ausência de agendados não abre conexão remota. Restrições identificadas seguem a proteção existente: retirar da agenda e tornar privado, sem apagar o vídeo.

Windows usa uma tarefa `EsteiraCanalDark\vigia@C` com execução oculta; Linux usa timer `esteira-vigia@C` do systemd do usuário, ou cron quando necessário; macOS usa LaunchAgent separado `com.esteiracanaldark.vigia@C`. O caractere `@` não é permitido no identificador de canal, evitando coincidência com o worker de outro canal. O intervalo é de dez minutos. O computador precisa estar ligado, com rede e sessão do usuário disponível. O timer systemd é persistente; cron não recupera os horários perdidos. A configuração registrada não prova que o agendador continua ativo após mudanças externas no sistema.

Um registro antigo ativo sem o identificador de agendamento permanece pendente de conferência do sistema: ativar ou pausar não substitui nem remove uma tarefa ambígua. Nenhuma configuração antiga real foi migrada nesta entrega.

Pausar novas produções não pausa a vigia independente. Esta entrega não instala tarefas automaticamente ao publicar e não alterou agendamentos reais durante seu desenvolvimento. Os testes substituem o agendador em todos os sistemas; apenas Windows foi o ambiente de execução local. A verificação em Linux/macOS reais permanece pendente.

A API permite consultar recusa de envio, bloqueio regional, restrição de idade e presença do vídeo. Uma consulta sem esses problemas não garante ausência universal de Content ID ou autorização de direitos. Nenhuma consulta periódica garante a retirada antes da publicação se o computador estiver desligado, sem rede ou se a restrição só aparecer depois da consulta.
