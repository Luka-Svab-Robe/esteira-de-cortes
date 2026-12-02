# Roadmap — Esteira de Cortes

**Data:** 02/12/2026. **Base:** `36b5670` na `main`. Continua o [backlog B01–B10](backlog-melhorias.md) e o [registro de execução](execucao-backlog.md), e segue as recomendações do [relatório de avaliação](relatorio-melhorias.md) (seções 5, 6 e 11).

Resumo: a parte de robustez (B01–B10) está praticamente fechada. O que falta agora é provar que os cortes são bons e dar à esteira um retorno do que funciona no YouTube. Modernizar a interface vem depois.

## Onde o projeto está

**O que já está sólido**

- **Publicação segura:** aprovação por versão, cancelamento persistente, reconciliação de envio incerto, uma operação por vez em cada canal e vigia dos agendados. B03 e B04 estão encerrados.
- **Testes:** 491 testes unittest e 29 roteiros de navegador. A instalação foi ensaiada do zero no Windows e no Linux; backup e restauração de uma estação completa também.
- **Uso real (canal `forgecortes`):** 7 lives, 60 Shorts, 30 enviados ao YouTube. O diagnóstico rápido de 02/12 não tem nenhuma falha obrigatória.

**O que impede de chamar de profissional**

1. **A qualidade ainda não foi medida de verdade.** O `qualidade --canal forgecortes` mostra 100% de aceitos, mas 28 conferências vieram do "Validar tudo" e 30 têm o mesmo horário. O total de tempo humano registrado é 7,7 min. Ainda não existe o número que decide tudo: **quantos minutos de revisão cada Short aprovado custa**.
2. **A esteira não aprende com o resultado.** Ela não lê visualizações nem retenção, então não sabe que tipo de gancho, momento ou layout funciona.
3. **Faltam proteções de engenharia:**
   - não há CI (não existe a pasta `.github`);
   - há 110 `except Exception` em `esteira/` e `painel/`, que podem esconder erros;
   - [servidor.py](../painel/servidor.py) tem 1.131 linhas;
   - o front tem cerca de 12 mil linhas de JavaScript sem tipagem;
   - os trabalhos longos rodam em threads e subprocessos do painel, sem uma fila de trabalhos persistente.

## Fase 0 — Agora (1–2 semanas): provar o valor

| # | Passo | Por quê | Responsável |
|---|---|---|---|
| 1 | **Piloto de verdade (B08):** conferir Short a Short as lives "early access" e "easter eggs" | Dá a taxa de aprovação real e os minutos por Short | Responsável pelo canal, no painel |
| 2 | **CI no GitHub Actions** rodando os testes no Windows e no Linux | Protege tudo o que vem depois e evita regressões nos merges | Desenvolvimento |
| 3 | **Comparação:** a mesma live autorizada na esteira e no OpusClip ou Eklipse | Mostra onde a esteira ganha ou perde de fato (relatório, seção 6) | Responsável + desenvolvimento |
| 4 | **Decidir o foco:** congelar a expansão dos vídeos narrados (M09) | Hoje os vídeos narrados dobram o que precisa ser instalado, testado e suportado | Responsável |

**Conclusão da fase:** relatório de qualidade sem conferências do "Validar tudo" nas lives do piloto, CI verde nas duas plataformas e decisão de foco registrada neste arquivo.

## Fase 1 — Próximo (1–2 meses): cortes melhores e retorno do YouTube

- **Desempenho por Short:** puxar do YouTube Analytics as visualizações, a retenção e a proporção entre quem viu e quem passou direto. Ligar esses números ao momento, ao gancho e ao layout de cada Short. É o que transforma a esteira de "fábrica" em "sistema que aprende".
- **Momentos mais fortes em gameplay:** juntar sinais de imagem (picos de ação, reação do rosto na webcam) aos sinais que já existem (volume, Whisper, mapa de repetição). Uma IA reordena só os melhores candidatos, sem depender de um modelo multimodal grande.
- **Editor de corte profissional:**
  - linha do tempo com a onda do áudio, para arrastar início e fim;
  - prévia instantânea em baixa resolução;
  - estilos de legenda (destaque de palavra, cor, ênfase).
- **Avisos:** Telegram, Discord ou notificação do app quando a live termina de processar, quando o Short fica pronto ou quando há erro ou restrição.

**Conclusão da fase:** retenção média por Short visível no painel e comparável entre rodadas; minutos humanos por Short aprovado iguais ou menores que no piloto.

## Fase 2 — Modernizar o aplicativo (2–3 meses), por partes e sem reescrever tudo

- **Fila de trabalhos em SQLite**, no lugar das threads do painel. Uma aba "Trabalhos" mostra o que está rodando, com opção de cancelar, retomar e dar prioridade.
- **Atualização em tempo real (SSE)**, no lugar das consultas repetidas do painel.
- **Front com TypeScript e Vite**, migrando tela por tela e começando pela Revisão, que é a mais usada. Antes disso, um design system com cores, componentes e tema claro/escuro, ficando o Vice City como um dos temas.
- **API com contratos:**
  - modelos Pydantic nas rotas;
  - cliente tipado gerado a partir do OpenAPI;
  - [servidor.py](../painel/servidor.py) dividido em módulos de rotas;
  - estado crítico (agenda e publicação) passando do `status.json` para o SQLite, com migrações.
- **Observabilidade:** logs estruturados, uma tela de saúde do sistema e a revisão dos `except Exception` que escondem erros.

**Conclusão da fase:** nenhum trabalho longo depende de thread do painel; a tela de Revisão já está no novo front; os testes existentes continuam passando.

## Fase 3 — Depois (3–6 meses), só se a Fase 0 mostrar que vale

- **App de desktop de verdade** (Tauri ou pywebview), com instalador assinado (sem o alerta do SmartScreen) e atualização automática.
- **Modo equipe:** papéis (editor, revisor, aprovador), atribuição de Shorts, comentários por Short e histórico de quem fez o quê.
- **TikTok** como terceiro destino, ao lado do YouTube e do Instagram.
- **Servidor com GPU** acessível de qualquer lugar (Tailscale ou Cloudflare Tunnel). É o degrau anterior a um SaaS, que só vale se houver usuários de fora pagando pela economia de tempo.

## Como medir se deu certo

- Taxa de aprovação real, conferida Short a Short.
- Minutos humanos por Short aprovado.
- Porcentagem de Shorts com restrição no YouTube.
- Retenção média dos Shorts e se ela cresce de uma rodada para a outra.

## Decisões em aberto (do responsável)

1. A esteira é para uso interno do canal ou um produto para vender ou distribuir?
2. Os vídeos narrados continuam ou ficam congelados?
3. TikTok entra no plano?

## O que não fazer agora

Valem as regras da seção 11 do [relatório](relatorio-melhorias.md#11-o-que-não-fazer-agora): não reescrever tudo nem adotar microsserviços; não aumentar a quantidade de cortes para compensar baixa aprovação; não prometer publicação sem revisão; não adotar SaaS por padrão. Toda mudança de prioridade neste roadmap deve citar a evidência nova.
