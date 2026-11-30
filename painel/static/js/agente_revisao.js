/* Etapa Revisão: revisão automatizada (um botão) e agente de revisão por mensagem.
   O agente propõe; nada muda até você clicar em "Aplicar". Aprovar e agendar continuam em outra etapa. */
import { api, avisar, comCarregando, el, postar, projetoUrl } from "./base.js";

const ROTULO_ACAO = { pendente: "aguardando você", aplicada: "aplicada", falhou: "não aplicada", descartada: "descartada" };
const ROTULO_NIVEL = { ok: "conferido", aviso: "conferir", erro: "corrigir" };
const ETIQUETA_NIVEL = { ok: "ok", aviso: "", erro: "ruim" };

export function descreverAcao(a) {
  if (a.tipo === "texto") {
    if (a.campo === "titulo") return `Trocar o título do Short ${a.indice} para “${a.valor}”`;
    if (a.campo === "descricao") return `Trocar a descrição do Short ${a.indice} (${a.valor.length} letras)`;
    return `Trocar as tags do Short ${a.indice} para: ${a.valor.join(", ")}`;
  }
  if (a.tipo === "gancho") return `Refazer o Short ${a.indice} com o gancho “${a.valor}” (o vídeo é renderizado de novo)`;
  const sinal = (n) => (n > 0 ? `+${n}` : `${n}`);
  return `Refazer o Short ${a.indice}: começo ${sinal(a.inicio)} s e fim ${sinal(a.fim)} s (o vídeo é renderizado de novo)`;
}

/* ------------------------------------------------------------ revisão automatizada */
export function secaoAnalise(p, editavel) {
  const corpo = el("div", { class: "analise-ia", "aria-live": "polite" });
  const status = el("p", { class: "pequeno", role: "status" });
  const botao = el("button", { class: "botao cta", type: "button", text: "🔎 Revisar automaticamente", disabled: !editavel });
  const desenhar = (dados) => {
    corpo.replaceChildren(...(dados && dados.feito_em
      ? conteudoAnalise(dados)
      : [el("p", { class: "pequeno", text: "Ainda não rodou. Clique no botão para conferir os textos de cada Short com a fala." })]));
  };
  botao.addEventListener("click", () => comCarregando(botao, "Revisando…", async () => {
    try {
      const r = await postar(`${projetoUrl(p)}/revisao/automatica`, {});
      desenhar(r);
      status.textContent = r.ia.usada ? "Revisão automática concluída." : "Revisão técnica atualizada.";
    } catch (e) { avisar(e.message, "erro"); }
  }));
  api(`${projetoUrl(p)}/revisao/automatica`).then(desenhar).catch(() => desenhar(null));
  return el("section", { class: "card secao-revisao-ia", "aria-labelledby": `titulo-analise-${p.id}` },
    el("h3", { class: "subtitulo", id: `titulo-analise-${p.id}`, text: "Revisão automatizada" }),
    el("p", { class: "pequeno", text: "Compara gancho, título, descrição e tags com a fala de cada Short. Não aprova nem agenda nada." }),
    el("div", { class: "acoes" }, botao), status, corpo);
}

function conteudoAnalise(dados) {
  const blocos = [];
  if (!dados.ia.usada) blocos.push(el("p", { class: "aviso", text: `Análise de texto por IA não feita: ${dados.ia.motivo}` }));
  if (dados.desatualizada) blocos.push(el("p", { class: "aviso", text: "Os textos mudaram depois desta análise. Rode de novo." }));
  for (const item of dados.analise || []) {
    blocos.push(el("div", { class: `analise-item ${item.nivel}` },
      el("div", { class: "analise-cabeca" }, el("strong", { text: `Short ${item.indice}` }),
        el("span", { class: `etiqueta ${ETIQUETA_NIVEL[item.nivel]}`, text: ROTULO_NIVEL[item.nivel] })),
      item.problemas.length
        ? el("ul", { class: "analise-lista" }, ...item.problemas.map((t) => el("li", { text: t })))
        : el("p", { class: "pequeno", text: "Texto conferido com a fala." })));
  }
  blocos.push(el("p", { class: "pequeno", text: `Rodada em ${new Date(dados.feito_em).toLocaleString("pt-BR")}.` }));
  return blocos;
}

/* ------------------------------------------------------------ agente de revisão */
export function secaoAgente(p, editavel, aoMudar) {
  const lista = el("div", { class: "agente-mensagens", role: "log", "aria-live": "polite" });
  const campo = el("textarea", { rows: 2, maxlength: "1000", "aria-label": "Pedido de alteração",
    placeholder: "Ex.: short 2 titulo: Novo título curto", disabled: !editavel });
  const enviar = el("button", { class: "botao turquesa", type: "submit", text: "Enviar", disabled: !editavel });
  const formulario = el("form", { class: "agente-entrada" }, campo, enviar);
  const redesenhar = (mensagens) => {
    lista.replaceChildren(...(mensagens.length ? mensagens.map((m) => mensagem(m, p, editavel, aoMudar, redesenhar))
      : [el("p", { class: "pequeno", text: "Peça alterações aqui, em português. Ex.: “short 3 gancho: NÃO ACREDITO” ou “short 1 descricao: …”." })]));
    lista.scrollTop = lista.scrollHeight;
  };
  api(`${projetoUrl(p)}/revisao/agente`).then((r) => redesenhar(r.mensagens)).catch((e) => avisar(e.message, "erro"));
  campo.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && !ev.shiftKey) { ev.preventDefault(); formulario.requestSubmit(); }
  });
  formulario.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const texto = campo.value.trim();
    if (!texto || enviar.disabled) return;
    comCarregando(enviar, "Pensando…", async () => {
      try {
        const r = await postar(`${projetoUrl(p)}/revisao/agente`, { mensagem: texto });
        campo.value = "";
        redesenhar(r.mensagens);
      } catch (e) { avisar(e.message, "erro"); }
    });
  });
  return el("section", { class: "card secao-revisao-ia", "aria-labelledby": `titulo-agente-${p.id}` },
    el("h3", { class: "subtitulo", id: `titulo-agente-${p.id}`, text: "Agente de revisão" }),
    el("p", { class: "pequeno", text: editavel
      ? "Peça mudanças por mensagem. Ele mostra o que faria, e só aplica quando você clicar em Aplicar."
      : "Este projeto tem envios ativos: o agente só mostra a conversa." }),
    lista, formulario);
}

function mensagem(m, p, editavel, aoMudar, redesenhar) {
  if (m.papel === "usuario") return el("div", { class: "agente-msg usuario" }, el("p", { text: m.texto }));
  if (m.papel === "sistema") return el("div", { class: "agente-msg sistema" }, el("p", { class: "pequeno", text: m.texto }));
  const pendentes = (m.acoes || []).filter((a) => a.estado === "pendente");
  const aplicar = el("button", { class: "botao cta pequeno", type: "button", text: "Aplicar alterações", disabled: !editavel || !pendentes.length });
  aplicar.addEventListener("click", () => comCarregando(aplicar, "Aplicando…", async () => {
    try {
      const r = await postar(`${projetoUrl(p)}/revisao/agente/${m.id}/aplicar`, {});
      redesenhar(r.mensagens);
      avisar("Alterações aplicadas.", "ok");
      aoMudar("revisao");  // recarrega a etapa com os textos novos
    } catch (e) { avisar(e.message, "erro"); }
  }));
  const descartar = el("button", { class: "botao pequeno", type: "button", text: "Descartar", disabled: !pendentes.length });
  descartar.addEventListener("click", () => comCarregando(descartar, "Descartando…", async () => {
    try {
      const r = await postar(`${projetoUrl(p)}/revisao/agente/${m.id}/descartar`, {});
      redesenhar(r.mensagens);
    } catch (e) { avisar(e.message, "erro"); }
  }));
  return el("div", { class: "agente-msg agente" },
    el("p", { class: "agente-texto", text: m.texto }),
    (m.acoes || []).length ? el("ul", { class: "agente-acoes" }, ...m.acoes.map((a) =>
      el("li", { class: `agente-acao ${a.estado}` },
        el("span", { text: descreverAcao(a) }),
        el("span", { class: "etiqueta", text: ROTULO_ACAO[a.estado] || a.estado }),
        a.motivo ? el("span", { class: "pequeno", text: ` — ${a.motivo}` }) : null))) : null,
    pendentes.length ? el("div", { class: "acoes" }, aplicar, descartar) : null);
}
