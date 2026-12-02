/* "Suas lives": cada live cortada vira um cartão com o pipeline visual (Baixar → Momentos → Editar → Legenda →
   Textos → Revisão → Publicar), a barra de progresso real e o painel da etapa escolhida. Nada de log bruto na tela. */
import { $, ROTULOS, api, avisar, comCarregando, confirmar, el, postar, projetoUrl } from "./base.js";
import { abrirYoutube } from "./canal.js";
import { painelDestinos } from "./destinos.js";
import { ESTADOS_TRABALHANDO, canal, estado, guardarPreferencia } from "./estado.js";
import { seletorModelo } from "./lives.js";
import { painelLegenda } from "./legenda.js";
import { painelMomentos } from "./momentos.js";
import { painelReconciliacao } from "./reconciliacao.js";
import { formularioConferencia, painelAprovar, painelValidarTodos } from "./revisao_humana.js";
import { secaoAgente, secaoAnalise } from "./agente_revisao.js";
import { atualizarBarra, barraProgresso } from "./progresso.js";
import { ligarTempoHumano } from "./tempo_humano.js";
import { faixaLiberar, liberarParaRefazer, podeLiberar, precisaLiberar } from "./refazer.js";
import { atualizarPrevia, edicoes, limparRascunho, limparTextosEnviados, painelTextos, salvarTextos, sobreposicaoRefazendo, temRascunho } from "./textos.js";

export const ETAPAS = [
  { id: "baixar", nome: "Baixar", icone: "⬇" }, { id: "momentos", nome: "Momentos", icone: "◎" },
  { id: "editar", nome: "Editar", icone: "✂" }, { id: "legenda", nome: "Legenda", icone: "≡" },
  { id: "textos", nome: "Textos", icone: "✎" },
  { id: "revisao", nome: "Revisão", icone: "✓" }, { id: "publicar", nome: "Publicar", icone: "▶" },
];
const EDITAVEIS = ["aguardando_etapa", "pendente_revisao", "reprovado", "erro"];
const APROVADOS = ["publicando", "agendado"];  // aprovar sem enviar mantém a live disponível no Painel
const assinaturas = new Map();
let recarregar = () => {};
export function quandoPrecisarRecarregar(fn) { recarregar = fn; }

/* ------------------------------------------------------------ situação do pipeline */
export function situacao(p) {
  const feitas = new Set();
  if (p.etapa >= 1) feitas.add("baixar");
  if (p.etapa >= 2) feitas.add("momentos");
  if (p.etapa >= 3 && !p.edicao_desatualizada && p.shorts.length) { feitas.add("editar"); feitas.add("legenda"); feitas.add("textos"); }
  if (["aprovado", "publicando", "agendado"].includes(p.estado)) { feitas.add("revisao"); }
  if (p.estado === "agendado") feitas.add("publicar");
  const atual = (ETAPAS.find((e) => !feitas.has(e.id)) || ETAPAS[ETAPAS.length - 1]).id;
  const rodando = p.trabalhando || (p.estado !== "aprovado" && ESTADOS_TRABALHANDO.includes(p.estado)) || p.publicando;
  return { feitas, atual, rodando };
}

function etapaAberta(p, sit) {
  if (estado.abertos.has(p.id)) return estado.abertos.get(p.id);
  if (p.estado === "pendente_revisao" || p.estado === "reprovado") return "textos";
  if (["agendado", "erro_publicacao", "cancelamento_pendente", "publicacao_incerta"].includes(p.estado) || p.cancelamento) return "publicar";
  return sit.atual;
}

/* ------------------------------------------------------------ lista */
export function renderProjetos() {
  const lista = $("#lista-projetos");
  ligarTempoHumano(lista);
  const d = estado.dados;
  // A aprovação sem envio continua no Painel para permitir revisar e agendar depois.
  const projetos = d.projetos.filter((p) => !APROVADOS.includes(p.estado));
  const aprovadas = d.projetos.length - projetos.length;
  const link = $("#link-agendados");
  if (link) {
    link.classList.toggle("oculto", !aprovadas);
    link.textContent = `${aprovadas} live(s) aprovada(s), agendadas ou na fila de envio → aba Agendados`;
  }
  const comecando = d.envios.filter((e) => !estado.dispensados.has(e.id) && !(e.projeto && projetos.some((p) => p.id === e.projeto))
    && e.estado !== "concluido");
  $("#qtd-projetos").textContent = String(projetos.length);
  if (!projetos.length && !comecando.length) {
    if (!lista.querySelector(".vazio")) lista.replaceChildren(el("div", { class: "vazio" },
      el("strong", { text: "Nenhuma live cortada ainda" }), "Escolha uma live acima e toque em ✂ Cortar esta live."));
    assinaturas.clear();
    return;
  }
  lista.querySelector(".vazio")?.remove();
  for (const no of lista.querySelectorAll(":scope > .esqueleto")) no.remove();  // placeholder da primeira carga
  for (const no of lista.querySelectorAll("[data-envio]")) no.remove();
  for (const e of comecando) lista.prepend(cardComecando(e));
  const ids = new Set(projetos.map((p) => p.id));
  for (const card of lista.querySelectorAll("[data-projeto]")) {
    if (!ids.has(card.dataset.projeto)) { card.remove(); assinaturas.delete(card.dataset.projeto); }
  }
  let anterior = lista.querySelector("[data-envio]:last-of-type");
  for (const p of projetos) {
    let card = lista.querySelector(`[data-projeto="${CSS.escape(p.id)}"]`);
    const assinatura = JSON.stringify({ ...p, progresso: null, atualizado_em: null,
      shorts: p.shorts.map((s) => ({ ...s, refazendo: false })) });
    const emUso = card && (card.contains(document.activeElement) || temRascunho(p) || card.querySelector(".momentos-painel[data-sujo], .legenda-painel[data-sujo], .editor[data-sujo], .conferencia-humana[data-sujo], .destinos-publicacao[data-sujo]"));
    if (!card || (assinaturas.get(p.id) !== assinatura && !emUso)) {
      const novo = cardProjeto(p);
      if (card) card.replaceWith(novo); else lista.append(novo);
      card = novo;
      assinaturas.set(p.id, assinatura);
    } else {
      atualizarAoVivo(card, p);
    }
    if (anterior ? anterior.nextElementSibling !== card : lista.firstElementChild !== card) {
      if (anterior) anterior.after(card); else lista.prepend(card);
    }
    anterior = card;
  }
  destacarDoEndereco();
}

function cardComecando(e) {
  const falhou = e.estado === "erro";
  return el("article", { class: `card projeto ${falhou ? "falhou" : ""}`, "data-envio": e.id },
    el("div", { class: "projeto-topo" },
      el("div", {}, el("h3", { text: e.titulo || "Live enviada" }), el("div", { class: "pequeno", text: e.dono || "" })),
      el("span", { class: `pill ${falhou ? "erro" : "em_producao"}`, text: falhou ? "Não deu certo" : "Começando" })),
    barraProgresso(e.progresso, { erro: falhou }),
    falhou ? el("div", { class: "acoes" }, el("button", { class: "botao pequeno", type: "button", text: "Dispensar",
      onclick: () => { estado.dispensados.add(e.id); renderProjetos(); } })) : null);
}

/* só o que muda sem você mexer: barra, rótulo e "refazendo" (não apaga o que você está digitando) */
function atualizarAoVivo(card, p) {
  const sit = situacao(p);
  let barra = card.querySelector(".progresso");
  if (!barra && (sit.rodando || p.estado === "erro")) {
    barra = barraProgresso(p.progresso, { erro: p.estado === "erro" });
    card.querySelector(".pipeline").before(barra);
  }
  if (barra) {
    atualizarBarra(barra, p.progresso);
    barra.classList.toggle("falhou", p.estado === "erro");
  }
  const falha = card.querySelector(".falha-edicao");
  if (falha && p.estado === "erro") {
    preencherFalhaEdicao(falha, p);
  } else if (falha && (sit.rodando || p.estado === "pendente_revisao")) {
    falha.classList.add("oculto");
    falha.textContent = "";
  }
  for (const s of p.shorts) {
    const tela = card.querySelector(`.short[data-indice="${s.indice}"] .tela`);
    if (!tela) continue;
    atualizarPrevia(tela.closest(".short"), s, p);
    const atual = tela.querySelector(".refazendo");
    if (s.refazendo && !atual) tela.append(sobreposicaoRefazendo());
    if (!s.refazendo && atual) atual.remove();
  }
  card.querySelectorAll(".etapa-botao").forEach((b) => b.classList.toggle("rodando", sit.rodando && b.dataset.etapa === sit.atual));
}

/* ------------------------------------------------------------ cartão de uma live */
function cardProjeto(p) {
  const sit = situacao(p);
  const aberta = etapaAberta(p, sit);
  const card = el("article", { class: "card projeto", "data-projeto": p.id, id: `projeto-${p.id.replace(/[^\w-]/g, "_")}` });
  const quando = new Date(p.criado_em);
  const subtitulo = [p.live.canal || p.fonte.nome, isNaN(quando) ? "" : `cortada em ${quando.toLocaleDateString("pt-BR")}`,
    p.trecho ? `trecho ${p.trecho.replace("-", " até ")}` : "",
    p.rodada > 1 ? `rodada ${p.rodada} (mais Shorts do mesmo trecho)` : ""].filter(Boolean).join(" · ");
  card.append(el("div", { class: "projeto-topo" },
    el("div", {},
      el("h3", {}, p.live.url ? el("a", { href: p.live.url, target: "_blank", rel: "noopener", text: p.live.titulo || "Live" }) : (p.live.titulo || "Live")),
      el("div", { class: "pequeno", text: subtitulo })),
    el("span", { class: `pill ${p.estado}`, text: ROTULOS[p.estado] || p.estado_texto })));
  if (sit.rodando || p.estado === "erro") card.append(barraProgresso(p.progresso, { erro: p.estado === "erro" }));
  else if (p.estado === "aguardando_etapa") card.append(el("div", { class: "aviso dica-etapa", text: `👉 ${p.detalhe || "Esperando você decidir a próxima etapa."}` }));
  if (p.estado === "erro_publicacao" && p.detalhe) card.append(el("div", { class: "aviso erro", text: p.detalhe }));

  const painel = el("div", { class: "etapa-painel" });
  const trilha = el("ol", { class: "pipeline" }, ETAPAS.map((etapa, i) => {
    const botao = el("button", { type: "button", "data-etapa": etapa.id,
      class: `etapa-botao ${sit.feitas.has(etapa.id) ? "feita" : ""} ${etapa.id === sit.atual ? "atual" : ""} ${etapa.id === aberta ? "aberta" : ""} ${sit.rodando && etapa.id === sit.atual ? "rodando" : ""}`,
      "aria-pressed": String(etapa.id === aberta) },
      el("span", { class: "bolinha", text: sit.feitas.has(etapa.id) ? "✓" : etapa.icone }),
      el("span", { class: "nome", text: `${i + 1}. ${etapa.nome}` }));
    botao.addEventListener("click", () => {
      estado.abertos.set(p.id, etapa.id);
      trilha.querySelectorAll(".etapa-botao").forEach((b) => { b.classList.toggle("aberta", b === botao); b.setAttribute("aria-pressed", String(b === botao)); });
      const atual = estado.dados?.projetos.find((projeto) => projeto.id === p.id) || p;
      abrirEtapa(painel, atual, etapa.id);
    });
    return el("li", {}, botao);
  }));
  card.append(trilha, painel);
  abrirEtapa(painel, p, aberta);
  const rodape = el("div", { class: "acoes rodape" });
  if (!sit.rodando && !p.trabalhando && !p.publicando) {
    const bloqueio = p.descartar_bloqueio || [];
    const botao = el("button", { class: "botao pequeno perigo", type: "button", text: "Descartar esta live", onclick: () => descartar(p),
      title: bloqueio.length ? `Ainda não dá: ${bloqueio.join("; ")}.` : "Tira a live do painel e apaga os vídeos dela do computador." });
    botao.disabled = bloqueio.length > 0;
    rodape.append(botao);
    if (bloqueio.length) rodape.append(el("span", { class: "pequeno", text: `Ainda não dá para descartar: ${bloqueio.join("; ")}.` }));
  }
  card.append(rodape);
  return card;
}

async function abrirEtapa(painel, p, etapa) {
  const pedido = Symbol("etapa");
  painel.pedido = pedido;
  const editavel = EDITAVEIS.includes(p.estado) && !p.trabalhando;
  const aoMudar = (proxima) => { if (proxima) estado.abertos.set(p.id, proxima); recarregar(); };
  painel.replaceChildren(el("div", { class: "esqueleto", style: "height:80px" }));
  let conteudo;
  if (etapa === "baixar") conteudo = painelBaixar(p);
  else if (etapa === "momentos") conteudo = await painelMomentos(p, aoMudar);
  else if (etapa === "editar") conteudo = painelEditar(p, editavel, aoMudar);
  else if (etapa === "legenda") conteudo = painelLegenda(p, aoMudar);
  else if (etapa === "textos") conteudo = painelTextos(p,
    ["pendente_revisao", "reprovado", "erro_publicacao", "aprovado"].includes(p.estado) && !p.cancelamento && !p.shorts.some((s) => s.youtube?.id), aoMudar);
  else if (etapa === "revisao") conteudo = await painelRevisao(p, aoMudar);
  else conteudo = await painelPublicar(p, aoMudar);
  if (painel.pedido !== pedido) return;
  painel.replaceChildren(conteudo);
  if (["momentos", "legenda", "textos"].includes(etapa)) {  // travadas por envio: a mesma tela de alertas libera
    const faixa = faixaLiberar(p, aoMudar, etapa);
    if (faixa) painel.prepend(faixa);
  }
  const reiniciar = botaoReiniciar(p, etapa, aoMudar);
  if (reiniciar) painel.append(reiniciar);
}

/* ------------------------------------------------------------ reiniciar a etapa */
const REINICIAR = {
  baixar: { pronta: () => true, pergunta: "Baixar a live de novo?",
    detalhe: "A live é baixada outra vez do zero e tudo é refeito (momentos, Shorts, legendas e textos). Esta versão é descartada e a nova aparece na lista." },
  momentos: { pronta: (p) => p.etapa >= 1, pergunta: "Escolher os momentos de novo?",
    detalhe: "O analista refaz a escolha do zero. Momentos que você ajustou à mão são substituídos; depois é só mandar editar." },
  editar: { pronta: (p) => p.etapa >= 2, pergunta: "Refazer todos os Shorts do zero?",
    detalhe: "Todos os vídeos são editados de novo, sem reaproveitar nada. Os textos que você escreveu continuam." },
  legenda: { pronta: (p) => p.shorts.length > 0, pergunta: "Voltar todas as legendas para a automática?",
    detalhe: "As correções de legenda de todos os Shorts são apagadas e os vídeos com legenda ajustada são refeitos." },
  textos: { pronta: (p) => p.shorts.length > 0, pergunta: "Voltar os textos para os da equipe?",
    detalhe: "Título, descrição, tags e legenda do Instagram de cada Short voltam ao que a equipe escreveu. A seleção e os destinos continuam." },
};

function botaoReiniciar(p, etapa, aoMudar) {
  const regra = REINICIAR[etapa];
  if (!regra || !regra.pronta(p)) return null;
  const travada = p.tem_envios || p.cancelamento || p.shorts.some((s) => s.youtube?.id);
  // "em produção" também vale: se travou, recomeça; se a equipe está nela, o trabalho atual é interrompido
  // com envios, o botão continua disponível: a tela de alertas cancela os agendamentos só na esteira antes
  const pode = (!travada && !p.publicando && [...EDITAVEIS, "em_producao", "aguardando_roteiro"].includes(p.estado)) || podeLiberar(p);
  const andamento = p.trabalhando || ["em_producao", "aguardando_roteiro"].includes(p.estado);
  const botao = el("button", { class: "botao pequeno perigo", type: "button", text: "↺ Reiniciar etapa",
    title: pode ? regra.detalhe : "Só dá para reiniciar antes de aprovar e quando nada foi enviado.",
    "aria-label": `Reiniciar a etapa ${ETAPAS.find((e) => e.id === etapa)?.nome || etapa}` });
  botao.disabled = !pode;
  botao.addEventListener("click", async () => {
    const detalhe = andamento ? `${regra.detalhe} Se a equipe ainda estiver trabalhando nesta live, o trabalho atual é interrompido.` : regra.detalhe;
    if (precisaLiberar(p)) {  // uma tela só: alertas + o que a etapa faz, com o OK para seguir
      if (!(await liberarParaRefazer(p, `${regra.pergunta} ${detalhe}`))) return;
    } else if (!(await confirmar(regra.pergunta, { ok: "Reiniciar", perigo: true, detalhe }))) return;
    await comCarregando(botao, "Reiniciando…", async () => {
      try {
        const r = await postar(`${projetoUrl(p)}/etapas/${etapa}/reiniciar`);
        if (etapa === "textos") limparRascunho(p);
        avisar(r.novo_projeto ? "Baixando a live de novo. Acompanhe na lista." : r.envio
          ? "Etapa reiniciada. Acompanhe a barra de progresso." : "Textos reiniciados.", "ok");
        if (r.novo_projeto) recarregar(true); else aoMudar(etapa);
      } catch (e) { avisar(e.message, "erro"); }
    });
  });
  return el("div", { class: "acoes reiniciar-etapa" }, botao);
}

/* ------------------------------------------------------------ etapas simples */
function preencherFalhaEdicao(falha, p) {
  const assinatura = JSON.stringify([p.detalhe, p.erro_tecnico]);
  if (falha.dataset.erro === assinatura) {
    falha.classList.remove("oculto");
    return;
  }
  falha.dataset.erro = assinatura;
  falha.replaceChildren(el("p", { text: p.detalhe || "A edição não terminou. Tente novamente." }));
  if (p.erro_tecnico) {
    falha.append(el("details", {}, el("summary", { text: "Ver detalhes do erro" }),
      el("pre", { text: p.erro_tecnico, style: "white-space:pre-wrap;overflow-wrap:anywhere" })));
  }
  falha.classList.remove("oculto");
}

function painelBaixar(p) {
  const feito = p.etapa >= 1;
  const caixa = el("div", { class: "etapa-texto" },
    el("p", { text: feito ? "✓ A live foi baixada com o chat e as legendas da plataforma." : p.estado === "erro"
      ? p.detalhe || "O download não terminou." : "O olheiro está baixando a live." }),
    p.live.duracao ? el("p", { class: "pequeno", text: `Duração da live: ${Math.round(p.live.duracao / 60)} min` }) : null);
  if (p.estado === "erro") {
    const botao = el("button", { class: "botao turquesa", type: "button", text: "↻ Tentar de novo" });
    botao.addEventListener("click", () => comCarregando(botao, "Recomeçando…", async () => {
      try { await postar(`${projetoUrl(p)}/tentar`); avisar("Recomeçando…", "ok"); recarregar(); } catch (e) { avisar(e.message, "erro"); }
    }));
    caixa.append(el("div", { class: "acoes" }, botao));
  }
  return caixa;
}

function painelEditar(p, editavel, aoMudar) {
  const c = canal() || {};
  const falha = el("div", { class: `aviso erro falha-edicao ${p.estado === "erro" ? "" : "oculto"}`, role: "alert",
    text: p.estado === "erro" ? p.detalhe || "A edição não terminou. Tente novamente." : "" });
  if (p.estado === "erro") preencherFalhaEdicao(falha, p);
  let modelo = (p.opcoes && p.opcoes.modelo) || c.modelo || "padrao";
  const botao = el("button", { class: "botao cta", type: "button", text: p.shorts.length ? "↻ Refazer todos os Shorts" : "🎬 Editar os Shorts agora" });
  botao.disabled = !(editavel || podeLiberar(p)) || p.etapa < 2;
  botao.addEventListener("click", () => comCarregando(botao, "Enviando ao editor…", async () => {
    if (!(await liberarParaRefazer(p, "Refazer todos os Shorts: os vídeos são editados de novo; os textos que você escreveu continuam."))) return;
    try {
      await postar(`${projetoUrl(p)}/etapas/edicao`, { opcoes: { modelo } });
      avisar("O editor começou. Acompanhe a barra de progresso.", "ok");
      aoMudar("editar");
    } catch (e) {
      falha.textContent = e.message;
      falha.classList.remove("oculto");
      avisar(e.message, "erro");
    }
  }));
  return el("div", { class: "etapa-texto" },
    falha,
    p.edicao_desatualizada ? el("div", { class: "aviso", text: "Você mudou os momentos: edite os Shorts de novo para aplicar." }) : null,
    el("p", { text: p.etapa < 2 ? "Escolha os momentos antes de editar." : p.shorts.length
      ? `✓ ${p.shorts.length} Short(s) editado(s): corte, enquadramento no modelo do canal, legenda palavra por palavra e música.`
      : "O editor corta cada momento, monta no modelo do canal, legenda e põe a música." }),
    el("h4", { class: "subtitulo", text: "Modelo visual" }),
    seletorModelo(modelo, (m) => (modelo = m), p.canal),
    el("div", { class: "acoes" }, botao));
}

const hms = (s) => [Math.floor(s / 3600), Math.floor(s / 60) % 60, Math.floor(s) % 60].map((n) => String(n).padStart(2, "0")).join(":");

/* contexto: abre a live original um pouco antes do corte, para conferir o que veio antes e depois */
function linkContexto(s) {
  const c = s && s.contexto;
  if (!c || !c.url) return null;
  return el("p", { class: "pequeno" }, el("a", { href: c.url, target: "_blank", rel: "noopener noreferrer",
    text: `Ver o contexto na live (a partir de ${hms(c.a_partir_de)})` }), ` · o Short começa em ${hms(c.inicio_na_live)}`);
}

async function painelRevisao(p, aoMudar) {
  if (!p.shorts.length) return el("p", { class: "pequeno", text: "A revisão automática roda quando os Shorts ficarem prontos." });
  let r;
  try { r = await api(`${projetoUrl(p)}/revisao`); } catch (e) { return el("div", { class: "aviso erro", text: e.message }); }
  p.versao_previa = r.versao_previa || p.versao_previa;
  const resumo = { ok: "Verificações técnicas concluídas. Confira o vídeo antes de aprovar.", aviso: "Há avisos para conferir antes de aprovar.", erro: "Corrija os itens em vermelho antes de publicar." };
  const caixa = el("div", { class: "revisao" },
    el("p", { class: `resumo-revisao ${r.nivel}`, text: resumo[r.nivel] }),
    r.desatualizado ? el("div", { class: "aviso", text: "Os momentos mudaram depois da edição: os vídeos ainda são os antigos." }) : null,
    el("div", { class: "lista-revisao" }, r.shorts.map((s) => el("div", { class: `item-revisao ${s.nivel}` },
      el("strong", { text: `Short ${s.indice}` }),
      linkContexto(p.shorts.find((x) => x.indice === s.indice)),
      el("ul", {}, s.itens.map((i) => el("li", { class: i.nivel, text: i.texto }))),
      r.criterios ? formularioConferencia(p, s, r, aoMudar) : null))),
    secaoAnalise(p, r.editavel),
    secaoAgente(p, r.editavel, aoMudar));
  const atualizar = async () => {
    aoMudar();
    if (!caixa.isConnected) return;
    const atualizada = await painelRevisao(p, aoMudar);
    if (caixa.isConnected) caixa.replaceWith(atualizada);
  };
  if (r.criterios) {
    caixa.prepend(painelValidarTodos(p, r, atualizar));
    caixa.append(painelAprovar(p, r, atualizar));
  }
  return caixa;
}

/* envios recuperados que existem no YouTube mas ficaram sem data: agendar o mesmo vídeo, sem reenviar */
function painelSemData(p, shorts, aoMudar) {
  return el("div", { class: "aviso", role: "status" },
    el("p", { text: "Estes envios estão no YouTube, privados e sem data. Depois de aprovar a versão na Revisão, agende o mesmo vídeo no próximo horário livre do canal (nada é reenviado)." }),
    el("ul", { class: "lista" }, ...shorts.map((s) => {
      const botao = el("button", { class: "botao pequeno cta", type: "button", text: "Agendar este envio",
        "aria-label": `Agendar o envio do Short ${s.indice} no próximo horário` });
      botao.addEventListener("click", () => comCarregando(botao, "Agendando…", async () => {
        try {
          const r = await postar(`/api/agenda/${encodeURIComponent(p.canal)}/${encodeURIComponent(p.id.split("/")[1])}/${s.indice}/agendar-envio`);
          avisar(`Short ${s.indice} agendado para ${new Date(r.publicar_em).toLocaleString("pt-BR")}.`, "ok");
          aoMudar();
        } catch (e) { avisar(e.message, "erro"); }
      }));
      return el("li", {}, el("span", { class: "titulo", text: `Short ${s.indice} · ${s.titulo || ""}` }), botao);
    })));
}

async function painelPublicar(p, aoMudar) {
  const caixa = el("div", { class: "etapa-texto" });
  if (p.estado === "publicacao_incerta") {
    caixa.append(el("p", { class: "aviso erro", role: "alert", text: p.detalhe || "O resultado de um envio é desconhecido. Confira o YouTube antes de tentar publicar novamente." }));
    caixa.append(await painelReconciliacao(p, aoMudar), botaoCancelar(p, aoMudar));
    return caixa;
  }
  if (!["agendado", "cancelamento_pendente"].includes(p.estado) && !p.cancelamento && p.shorts.some((s) => s.youtube?.id)) {
    caixa.append(el("p", { class: "aviso", text: "Parte dos Shorts já foi enviada. Você pode retomar os restantes ou cancelar os envios para editar a seleção e os textos." }),
      botaoCancelar(p, aoMudar));
    const semData = p.shorts.filter((s) => s.youtube?.id && !s.youtube.publicar_em && !s.youtube.restricao && !s.youtube.publicado_em);
    if (semData.length) caixa.append(painelSemData(p, semData, aoMudar));
  }
  if (p.estado === "agendado" || p.estado === "cancelamento_pendente" || p.cancelamento) {
    if (p.cancelamento || p.estado === "cancelamento_pendente") {
      caixa.append(el("p", { class: "aviso", role: "status", text: "Cancelamento solicitado. Ainda falta confirmar que todos os envios ficaram privados no YouTube." }));
      if (p.detalhe) caixa.append(el("p", { class: "pequeno", text: p.detalhe }));
      caixa.append(await painelReconciliacao(p, aoMudar));
    }
    caixa.append(el("p", { text: p.cancelamento ? "Envios conhecidos aguardando confirmação do cancelamento:" : "Os cortes aprovados estão nas agendas dos destinos selecionados." }),
      el("ul", { class: "lista agenda" }, p.shorts.filter((s) => s.youtube && s.youtube.publicar_em).map((s) =>
        el("li", {}, el("span", { class: "data", text: new Date(s.youtube.publicar_em).toLocaleString("pt-BR") }),
          el("span", { class: "titulo" }, s.youtube.url ? el("a", { href: s.youtube.url, target: "_blank", rel: "noopener", text: s.titulo }) : s.titulo)))));
    const reels = p.shorts.filter(s => s.instagram);
    if (reels.length) caixa.append(el("p", { class: "aviso", text: "Instagram: acompanhe os horários, o processamento e os links na aba Agendados. O painel precisa estar aberto no horário." }));
    caixa.append(el("div", { class: "acoes" }, botaoCancelar(p, aoMudar)));
    return caixa;
  }
  if (!["pendente_revisao", "reprovado", "erro_publicacao", "aprovado"].includes(p.estado)) {
    caixa.append(el("p", { class: "pequeno", text: "A publicação libera quando os Shorts estiverem prontos para revisar." }));
    return caixa;
  }
  let destinos;
  const aprovar = el("button", { class: "botao cta", type: "button", disabled: true,
    text: p.estado === "erro_publicacao" ? "Tentar agendar de novo" : p.estado === "aprovado" ? "Agendar" : "Aprovar e agendar" });
  const atualizar = () => {
    aprovar.disabled = !destinos?.podeAprovar();
    const situacao = destinos?.estado || p.estado;
    aprovar.textContent = situacao === "erro_publicacao" ? "Tentar agendar de novo" : situacao === "aprovado" ? "Agendar" : "Aprovar e agendar";
  };
  try {
    destinos = await painelDestinos(p, {
      quantidade: () => edicoes(p).filter(s => s.selecionado).length,
      antesRevisar: async () => {
        // Ler edicoes também recupera rascunhos desta sessão após reabrir a live.
        edicoes(p);
        if (!temRascunho(p)) return false;
        const enviados = edicoes(p);
        await salvarTextos(p);
        for (const s of p.shorts) Object.assign(s, enviados.find(e => e.indice === s.indice) || {});
        return true;
      }, aoAlterar: atualizar, aoMudar: () => aoMudar("publicar"),
    });
    caixa.append(destinos.elemento);
    if (destinos.recuperacaoPendente) caixa.append(await painelReconciliacao(p, aoMudar));
    atualizar();
  } catch (e) {
    caixa.append(el("p", { class: "aviso erro", role: "alert", text: e.message }));
  }
  aprovar.addEventListener("click", async () => {
    if (!destinos?.podeAprovar()) return;
    aprovar.disabled = true;
    try {
      if (!(await destinos.conferirAtualizacao())) return;
      if (!(await confirmar(`Agendar ${destinos.resumo()}?`, { ok: "Agendar" }))) return;
      await comCarregando(aprovar, "Enviando…", async () => {
        if (destinos.estado === "aprovado" || (destinos.estado === "erro_publicacao" && destinos.retomar)) await postar(`${projetoUrl(p)}/publicar`);
        else await postar(`${projetoUrl(p)}/aprovar`, { versao_previa: destinos.versao });
        avisar("Preparando as publicações aprovadas…", "ok");
        aoMudar("publicar");
      });
    } catch (e) { avisar(e.message, "erro"); }
    finally { atualizar(); }
  });
  caixa.append(el("div", { class: "acoes" }, aprovar));
  return caixa;
}

function botaoCancelar(p, aoMudar) {
  const botao = el("button", { class: "botao perigo", type: "button", text: p.cancelamento ? "Concluir cancelamento" : "Tirar da agenda" });
  botao.addEventListener("click", async () => {
    if (!(await confirmar("Tirar estes cortes da agenda?", { ok: "Tirar da agenda", perigo: true, detalhe: "No YouTube, os envios ficam privados. No Instagram, os Reels ainda não publicados saem da fila local; publicações já feitas precisam ser conferidas no perfil." }))) return;
    await comCarregando(botao, "Solicitando…", async () => {
      try {
        const r = await postar(`${projetoUrl(p)}/cancelar`);
        avisar(r.pendente ? r.mensagem : `${(r.privados || []).length} Short(s) tirados da agenda.`, r.pendente ? "aviso" : "ok");
        aoMudar();
      } catch (e) { avisar(e.message, "erro"); }
    });
  });
  return botao;
}

async function descartar(p) {
  const enviados = p.envios_feitos || p.tem_envios;
  const detalhe = "A live sai do painel e os vídeos dela (live baixada, trechos e Shorts) são apagados do computador para liberar espaço. "
    + (enviados ? "Os registros dos envios já feitos (links, datas e textos) continuam guardados, e esses trechos não são enviados de novo. Nada muda no YouTube nem no Instagram."
      : "Os Shorts não serão publicados. A live pode ser cortada de novo depois.");
  if (!(await confirmar("Descartar esta live?", { ok: "Descartar e apagar os vídeos", perigo: true, detalhe }))) return;
  try {
    const r = await postar(`${projetoUrl(p)}/descartar`);
    limparRascunho(p);
    const gb = (r.bytes || 0) / 1e9;
    avisar(`Live descartada${gb >= 0.1 ? ` · ${gb.toFixed(1).replace(".", ",")} GB liberados` : ""}.`, "ok");
    recarregar(true);
  } catch (e) { avisar(e.message, "erro"); }
}

export function destacarDoEndereco() {
  const m = location.hash.match(/^#\/painel\/(.+)$/);
  if (!m) return;
  const id = decodeURIComponent(m[1]);
  const card = document.querySelector(`[data-projeto="${CSS.escape(id)}"]`);
  if (card && !card.classList.contains("destaque")) {
    document.querySelectorAll(".destaque").forEach((x) => x.classList.remove("destaque"));
    card.classList.add("destaque");
    const etapa = estado.abertos.get(id);
    if (etapa) card.querySelector(`.etapa-botao[data-etapa="${etapa}"]`)?.click();
    card.scrollIntoView({ block: "start", behavior: "smooth" });
  }
}
