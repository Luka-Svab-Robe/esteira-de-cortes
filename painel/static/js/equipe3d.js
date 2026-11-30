/* Equipe em 3D no Painel: cada serviço da vitrine é um boneco de blocos (cubos em CSS 3D) sentado na própria
   bancada. Quando a etapa dele está rodando numa live, ele trabalha (braços, cabeça e tela animados); quando há
   uma live esperando você, fica parado com a tela acesa; quando não há nada, descansa.
   Passe o mouse para girar a cena e clique para abrir a etapa. É CSS puro: sem imagem e sem biblioteca 3D. */
import { $, el } from "./base.js";
import { canal, estado } from "./estado.js";
import { irParaProjeto } from "./lives.js";
import { ETAPAS, situacao } from "./projetos.js";
import { SERVICOS } from "./servicos.js";

const PELE = "#f6c39a", CABELO = "#2a1138", CALCA = "#1d0b33", MESA = "#2b1148", TECLADO = "#24103a", TELA = "#0c0320";
// roupa, gesto de trabalho (classe .acao-*) e o que aparece na tela da bancada
const VISUAL = {
  olheiro: { roupa: "#19e3d6", acao: "escanear", tela: "radar" },
  analista: { roupa: "#8a2be2", acao: "digitar", tela: "barras" },
  tradutor: { roupa: "#3d7bff", acao: "falar", tela: "globo" },
  editor: { roupa: "#ff2d95", acao: "cortar", tela: "trilhas" },
  compositor: { roupa: "#ff8a3d", acao: "teclar", tela: "piano" },
  redator: { roupa: "#ffd23f", acao: "digitar", tela: "linhas" },
  revisor: { roupa: "#3ddc84", acao: "marcar", tela: "checklist" },
  agendador: { roupa: "#ff4d6d", acao: "apontar", tela: "calendario" },
};
const FACES = ["frente", "tras", "dir", "esq", "topo", "base"];
const FORA_DA_EDICAO = ["aprovado", "publicando", "agendado"];  // já estão na aba Agendados
// etapa do pipeline que cada serviço toca (os que não aparecem aqui trabalham fora do pipeline)
const ETAPA_DO_SERVICO = { olheiro: "baixar", analista: "momentos", tradutor: "legenda", editor: "editar", redator: "textos", revisor: "revisao", agendador: "publicar" };
const reduzir = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const CONTEUDO = {
  radar: () => [el("b", { class: "radar" }, el("b", { class: "ponto p1" }), el("b", { class: "ponto p2" }))],
  barras: () => [el("b", { class: "barras" }, ...[0, 1, 2, 3, 4].map((i) => el("b", { style: `--i:${i}` })))],
  globo: () => [el("b", { class: "globo" })],
  trilhas: () => [el("b", { class: "trilhas" }, el("b", { class: "faixa f1" }), el("b", { class: "faixa f2" }),
    el("b", { class: "faixa f3" }), el("b", { class: "cabeca-play" }))],
  piano: () => [el("b", { class: "piano-teclas" }, el("b", { class: "nota n1", text: "♪" }), el("b", { class: "nota n2", text: "♫" }))],
  linhas: () => [el("b", { class: "linhas" }, ...[0, 1, 2].map((i) => el("b", { style: `--i:${i}` })))],
  checklist: () => [el("b", { class: "checklist" }, ...[0, 1, 2].map((i) => el("b", { style: `--i:${i}` })))],
  calendario: () => [el("b", { class: "calendario" }, ...Array.from({ length: 12 }, (_, i) => el("b", { style: `--i:${i}` })))],
};

/* um bloco de 6 faces: w (largura), h (altura), d (profundidade), posição (x, y, z) a partir do centro do boneco */
function cubo(classe, { w, h, d, x = 0, y = 0, z = 0, cor, conteudo = [] }) {
  return el("div", { class: `cubo ${classe}`, style: `--w:${w}px;--h:${h}px;--d:${d}px;--x:${x}px;--y:${y}px;--z:${z}px;--cor:${cor}` },
    ...FACES.map((f) => el("i", { class: `face f-${f}` }, f === "frente" ? conteudo : null)));
}

const olhos = () => [el("b", { class: "olho e" }), el("b", { class: "olho d" }), el("b", { class: "boca" })];

function boneco(servico) {
  const { roupa, acao, tela } = VISUAL[servico.id];
  return el("div", { class: `cena acao-${acao}` },
    el("i", { class: "sombra", "aria-hidden": "true" }),
    cubo("perna", { w: 16, h: 50, d: 16, x: -11, y: 53, cor: CALCA }),
    cubo("perna", { w: 16, h: 50, d: 16, x: 11, y: 53, cor: CALCA }),
    cubo("torso", { w: 46, h: 56, d: 26, cor: roupa }),
    el("div", { class: "gira cabeca", style: "--y:-49px" },
      cubo("cabeca", { w: 42, h: 42, d: 40, cor: PELE, conteudo: olhos() }),
      cubo("cabelo", { w: 44, h: 12, d: 42, y: -27, cor: CABELO })),
    cubo("braco esq", { w: 14, h: 48, d: 14, x: -30, y: -2, cor: roupa }),
    cubo("braco dir", { w: 14, h: 48, d: 14, x: 30, y: -2, cor: roupa }),
    cubo("mesa-tampo", { w: 180, h: 8, d: 40, y: 10, z: 36, cor: MESA }),
    cubo("mesa-frente", { w: 180, h: 60, d: 6, y: 42, z: 53, cor: MESA }),
    cubo("teclado", { w: 72, h: 4, d: 18, y: 4, z: 34, cor: TECLADO }),
    cubo("pe", { w: 6, h: 10, d: 6, x: 62, y: 1, z: 30, cor: MESA }),
    cubo("tela", { w: 66, h: 40, d: 4, x: 62, y: -24, z: 30, cor: TELA, conteudo: CONTEUDO[tela]() }));
}

function etiquetaEtapa(servico) {
  const i = ETAPAS.findIndex((e) => e.id === ETAPA_DO_SERVICO[servico.id]);
  return i >= 0 ? `${i + 1}. ${ETAPAS[i].nome}` : "Sob demanda";
}

/* o que este serviço está fazendo agora, olhando as lives (mesma regra da barra de etapas) */
function situacaoAgente(servico) {
  const d = estado.dados;
  const projetos = d ? d.projetos : [];
  const etapa = ETAPA_DO_SERVICO[servico.id];
  if (!etapa) {
    const c = canal();
    const trilhas = c ? (c.trilhas || []).length : 0;
    return { estado: "livre", texto: servico.id === "compositor" ? `${trilhas} trilha(s) no canal` : "Pronto para a próxima" };
  }
  const ativos = projetos.filter((p) => { const s = situacao(p); return s.rodando && s.atual === etapa; });
  if (ativos.length) return { estado: "trabalhando", texto: `Trabalhando em “${ativos[0].live.titulo || "uma live"}”`, projeto: ativos[0].id };
  if (etapa === "publicar" && d && d.envios.some((e) => e.estado === "rodando")) {
    return { estado: "trabalhando", texto: "Enviando para o YouTube" };
  }
  // a live espera este serviço na etapa atual do pipeline; na revisão, também quando está pendente de revisão
  const aguarda = (p) => situacao(p).atual === etapa || (etapa === "revisao" && p.estado === "pendente_revisao");
  const esperando = projetos.filter((p) => !FORA_DA_EDICAO.includes(p.estado) && aguarda(p));
  if (esperando.length) return { estado: "esperando", texto: `${esperando.length} live(s) esperando você`, projeto: esperando[0].id };
  return { estado: "livre", texto: "Nada nesta etapa agora" };
}

/* girar a cena com o ponteiro (inclinação suave, sem animação quando o sistema pede menos movimento) */
function mexerComPonteiro(palco, cena) {
  palco.addEventListener("pointermove", (ev) => {
    const r = palco.getBoundingClientRect();
    const x = (ev.clientX - r.left) / r.width - 0.5;
    const y = (ev.clientY - r.top) / r.height - 0.5;
    cena.style.setProperty("--ry", `${(x * 44).toFixed(1)}deg`);
    cena.style.setProperty("--rx", `${(-y * 30).toFixed(1)}deg`);
  });
  palco.addEventListener("pointerleave", () => { cena.style.removeProperty("--rx"); cena.style.removeProperty("--ry"); });
}

function abrir(card, servico) {
  const id = card.dataset.projeto;
  if (id) irParaProjeto(id, ETAPA_DO_SERVICO[servico.id]);
  else location.hash = "#/servicos";
}

function cartao(servico) {
  const cena = boneco(servico);
  const palco = el("div", { class: "palco" }, cena);
  const card = el("div", { class: "equipe-card", "data-servico": servico.id, role: "button", tabindex: "0" },
    palco,
    el("div", { class: "equipe-info" },
      el("div", { class: "equipe-nome" }, el("strong", { class: "titulo-gta", text: servico.nome }),
        el("span", { class: "equipe-tag", text: etiquetaEtapa(servico) })),
      el("span", { class: "papel", text: servico.papel }),
      el("span", { class: "equipe-status" }, el("i", { class: "luz", "aria-hidden": "true" }), el("span", { class: "texto-status" }))));
  card.addEventListener("click", () => abrir(card, servico));
  card.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); abrir(card, servico); }
  });
  if (!reduzir) mexerComPonteiro(palco, cena);
  return card;
}

/* só muda o que mudou: o boneco continua na mesma pose e a animação não recomeça a cada atualização do painel */
function atualizar(card, servico) {
  const sit = situacaoAgente(servico);
  card.dataset.estado = sit.estado;
  card.dataset.projeto = sit.projeto || "";
  card.querySelector(".cena").classList.toggle("em-acao", sit.estado === "trabalhando");
  card.querySelector(".texto-status").textContent = sit.texto;
  card.setAttribute("aria-label", `${servico.nome}: ${sit.texto}. Clique para abrir.`);
}

let montada = false;
export function renderEquipe() {
  const grade = $("#equipe-grade");
  if (!grade) return;
  const servicos = SERVICOS.filter((s) => VISUAL[s.id]);
  if (!montada) {
    grade.replaceChildren(...servicos.map(cartao));
    montada = true;
  }
  for (const s of servicos) {
    const card = grade.querySelector(`[data-servico="${s.id}"]`);
    if (card) atualizar(card, s);
  }
}
