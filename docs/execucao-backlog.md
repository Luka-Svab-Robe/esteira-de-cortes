# Execução do backlog — 28/11/2026

Referência: [backlog](backlog-melhorias.md). Estado inicial preservado no commit `b24e70f` a pedido do usuário. Trabalho na árvore atual, com testes locais simples e commits por evolução; sem push, publicação, contas reais ou API paga.

## B01 — Identidade da fonte

O estado inicial já separa plataformas, IDs fortes e endereços canônicos de nomes livres. A regressão existente de IDs contraditórios do YouTube falhava: uma interseção com qualquer um dos IDs era suficiente para autorizar.

Corrigido: metadados contraditórios não autorizam nem substituem cadastro. Fontes antigas com múltiplos IDs fortes ou correspondência com mais de um cadastro não concedem autorização automaticamente. A declaração antiga permanece intacta; é necessário conferir/reconfirmar a fonte pelo fluxo de cadastro.

Compatibilidade: IDs fortes antigos e endereços canônicos da mesma plataforma continuam aceitos. Nome de exibição e login solto legado não viram prova de identidade. Não houve migração de dados reais. A correspondência por endereço canônico continua sendo a alternativa existente quando o provedor não fornece ID forte; não é uma garantia de identidade imutável do login.

Verificação: `teste_fontes_janelas.py`, 21 testes passaram, incluindo três falhas observadas antes da correção. Abrange também os limites do mapa de repetição do B02 já presentes no estado inicial.

## B02 — Mapa de repetição

Concentrado o deslocamento no combinador de sinais: registros malformados não derrubam mais a análise antes de chegar à validação. O chamador passa o mapa original e o início da janela, evitando subtração duplicada. Intervalos sem interseção são ignorados; os fracionários afetam os segundos intersectados; duração zero produz saída vazia. Mapa ausente/descartado conserva o peso dos demais sinais.

Verificação: `teste_fontes_janelas.py`, 23 testes passaram; o teste novo de trecho deslocado falhou antes da implementação. Sem mídia, rede ou fornecedor.

## Próximos incrementos

Infraestrutura dos testes de B04/B06: corrigida uma trava no próprio teste de queda de processo no Windows. Após `terminate()`, não se pode sinalizar o `Event` cujo semáforo o processo morto pode ter adquirido. As duas execuções presas foram encerradas; a suíte de segurança passou seus seis testes em nova execução, inclusive recuperação da trava abandonada.

Revisar B02 e avançar nos contratos de B03/B04: versão aprovada, cancelamento persistente e envio com resultado incerto. Depois, revisar as entregas existentes de B05/B06 e seguir os demais itens dentro do orçamento disponível. Tarefas grandes permanecem parciais até cumprir os seus critérios; não confundir travas locais com reconciliação de upload após queda.
