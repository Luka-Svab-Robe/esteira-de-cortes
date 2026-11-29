/* Etapa "Textos": cada Short com vídeo, título, descrição e tags (com ✨ IA), "publicar este" e o editor
   para refazer o vídeo. Textos em edição persistem nesta aba do navegador, separados por usuário/projeto. */
import { IDIOMAS, MODELOS, api, avisar, comCarregando, dataCurta, el, nomeMusica, postar, projetoUrl } from "./base.js";
import { campoComIA } from "./copiloto.js";
import { estado } from "./estado.js";
import { guardarFormulario, lerFormulario, limparFormulario, limparFormularioEnviado } from "./rascunhos.js";

export function rascunho(p, s) {
  if (!estado.rascunhos.has(p.id)) {
    try {
      const salvo = JSON.parse(sessionStorage.getItem(chaveRascunho(p)) || "null");
      if (salvo && typeof salvo === "object" && Object.keys(salvo).length) estado.rascunhos.set(p.id, salvo);
    } catch (_) { /* memória continua disponível quando o armazenamento está indisponível */ }
  }
  return estado.rascunhos.get(p.id)?.[s.indice] || valoresTexto(s);
}
const valoresTexto = (s) => ({ titulo: s.titulo || "", descricao: s.descricao || "", tags: [...(s.tags || [])], selecionado: s.selecionado !== false,
  ...(s.destinos ? { destinos: [...s.destinos], instagram_legenda: s.instagram_legenda ?? null } : {}) });
const chaveRascunho = (p) => `esteira:rascunho:${estado.sessao?.usuario?.id || "local"}:${p.id}`;

export function limparRascunho(p) {
  estado.rascunhos.delete(p.id);
  try { sessionStorage.removeItem(chaveRascunho(p)); } catch (_) { /* sem armazenamento */ }
}

function guardarRascunho(p, s, r) {
  const doProjeto = estado.rascunhos.get(p.id) || {};
  if (JSON.stringify(r) === JSON.stringify(valoresTexto(s))) delete doProjeto[s.indice];
  else doProjeto[s.indice] = r;
  if (!Object.keys(doProjeto).length) return limparRascunho(p);
  estado.rascunhos.set(p.id, doProjeto);
  try { sessionStorage.setItem(chaveRascunho(p), JSON.stringify(doProjeto)); } catch (_) { /* mantém em memória */ }
}
export const temRascunho = (p) => estado.rascunhos.has(p.id) && Object.keys(estado.rascunhos.get(p.id)).length > 0;

export function edicoes(p) {
  return p.shorts.map((s) => ({ indice: s.indice, ...rascunho(p, s) }));
}

export async function salvarTextos(p) {
  const enviados = edicoes(p);
  await api(`${projetoUrl(p)}/metadados`, { method: "PUT", body: JSON.stringify({ shorts: enviados }) });
  limparTextosEnviados(p, enviados);
}

export function limparTextosEnviados(p, enviados) {
  const doProjeto = estado.rascunhos.get(p.id) || {};
  for (const { indice, ...valores } of enviados) {
    if (JSON.stringify(doProjeto[indice]) === JSON.stringify(valores)) delete doProjeto[indice];
  }
  if (!Object.keys(doProjeto).length) return limparRascunho(p);
  try { sessionStorage.setItem(chaveRascunho(p), JSON.stringify(doProjeto)); } catch (_) { /* mantém em memória */ }
}

export const sobreposicaoRefazendo = () =>
  el("div", { class: "refazendo" }, el("span", { class: "giro" }), el("span", { text: "Refazendo este Short…" }));

export function painelTextos(p, editavel, aoMudar) {
  if (!p.shorts.length) return el("p", { class: "pequeno", text: "Os Shorts aparecem aqui depois da edição." });
  const grade = el("div", { class: "shorts" }, p.shorts.map((s) => cardShort(p, s, editavel, aoMudar)));
  if (!editavel) return grade;
  const salvar = el("button", { class: "botao cta", type: "button", text: "💾 Salvar textos" });
  salvar.addEventListener("click", () => comCarregando(salvar, "Salvando…", async () => {
    try { await salvarTextos(p); avisar("Textos salvos.", "ok"); aoMudar(); } catch (e) { avisar(e.message, "erro"); }
  }));
  return el("div", {}, grade, el("div", { class: "acoes" }, salvar));
}

function cardShort(p, s, editavel, aoMudar) {
  const r = rascunho(p, s);
  const fig = el("figure", { class: `short ${r.selecionado ? "" : "fora"}`, "data-indice": s.indice });
  const tela = el("div", { class: "tela" }, el("video", { src: s.video ? `${s.video}#t=1` : "", controls: true, preload: "metadata", playsinline: true }));
  if (s.refazendo) tela.append(sobreposicaoRefazendo());
  fig.append(tela);
  const legenda = el("figcaption");
  const contexto = () => ({ canal: p.canal, projeto: p.id.split("/")[1], indice: s.indice, gancho: s.gancho, titulo: r.titulo });
  if (editavel) {
    const titulo = el("textarea", { rows: 2, maxlength: 100, value: r.titulo, oninput: (ev) => { r.titulo = ev.target.value; guardarRascunho(p, s, r); } });
    const descricao = el("textarea", { rows: 4, value: r.descricao, oninput: (ev) => { r.descricao = ev.target.value; guardarRascunho(p, s, r); } });
    const tags = el("input", { type: "text", value: r.tags.join(", "),
      oninput: (ev) => { r.tags = ev.target.value.split(",").map((t) => t.trim()).filter(Boolean); guardarRascunho(p, s, r); } });
    legenda.append(
      campoComIA("Título", titulo, "titulo", contexto),
      el("label", { class: "marcar" },
        el("input", { type: "checkbox", checked: r.selecionado, onchange: (ev) => { r.selecionado = ev.target.checked; guardarRascunho(p, s, r); fig.classList.toggle("fora", !r.selecionado); } }),
        "Publicar este"),
      el("details", { class: "mais-textos" }, el("summary", { text: "Descrição e tags" }),
        campoComIA("Descrição", descricao, "descricao", contexto),
        campoComIA("Tags (separe por vírgula)", tags, "tags", contexto)));
    const caption = el("textarea", { rows: 5, maxlength: 2200,
      value: r.instagram_legenda ?? s.instagram_legenda_final ?? [r.titulo, r.descricao].filter(Boolean).join("\n\n"),
      oninput: e => { r.instagram_legenda = e.target.value; guardarRascunho(p, s, r); } });
    const grupo = el("div", { class: "instagram-texto", hidden: !(r.destinos || ["youtube"]).includes("instagram") },
      el("label", { class: "campo" }, "Legenda do Instagram", caption),
      el("p", { class: "pequeno", text: "Confira créditos e hashtags. A revisão mostra o texto final com os padrões do canal, até 2200 caracteres." }));
    const escolhas = el("fieldset", { class: "destinos-corte" }, el("legend", { text: "Publicar em" }));
    for (const [id, nome] of [["youtube", "YouTube"], ["instagram", "Instagram Reels"]]) {
      escolhas.append(el("label", { class: "marcar" }, el("input", { type: "checkbox", checked: (r.destinos || ["youtube"]).includes(id),
        onchange: e => {
          const redes = new Set(r.destinos || ["youtube"]);
          if (e.target.checked) redes.add(id); else redes.delete(id);
          r.destinos = ["youtube", "instagram"].filter(d => redes.has(d));
          grupo.hidden = !redes.has("instagram");
          if (redes.has("instagram") && r.instagram_legenda == null) {
            caption.value = s.instagram_legenda_final || [r.titulo, r.descricao].filter(Boolean).join("\n\n");
            r.instagram_legenda = caption.value;
          }
          guardarRascunho(p, s, r);
        } }), nome));
    }
    legenda.append(escolhas, grupo);
  } else {
    legenda.append(el("div", { class: "titulo-fixo", text: s.titulo }));
    legenda.append(el("p", { class: "pequeno", text: `Destinos: ${(s.destinos || ["youtube"]).join(" e ")}` }));
    if ((s.destinos || []).includes("instagram")) legenda.append(el("p", { class: "pequeno", style: "white-space:pre-wrap", text: s.instagram_legenda_final || s.instagram_legenda || "" }));
    if (podeCorrigirNoYouTube(p, s)) legenda.append(corrigirNoYouTube(p, s, aoMudar));
  }
  legenda.append(metaShort(s));
  fig.append(legenda);
  atualizarAvisos(fig, s);
  if (editavel) fig.append(editorVideo(p, s, fig, aoMudar));
  return fig;
}

/* Short já agendado: corrige título/descrição/tags no mesmo vídeo do YouTube (mesmo ID e mesma data). */
const podeCorrigirNoYouTube = (p, s) => p.estado === "agendado" && s.youtube && s.youtube.id && !s.youtube.restricao &&
  !(s.destinos || []).includes("instagram");

function corrigirNoYouTube(p, s, aoMudar) {
  const caixa = el("details", { class: "mais-textos corrigir-youtube" }, el("summary", { text: "✎ Corrigir textos no YouTube" }));
  const titulo = el("textarea", { rows: 2, maxlength: 100, value: s.titulo || "" });
  const descricao = el("textarea", { rows: 4, value: s.descricao || "" });
  const tags = el("input", { type: "text", value: (s.tags || []).join(", ") });
  const erro = el("p", { class: "pequeno texto-erro", role: "alert", tabindex: "-1", hidden: true });
  const enviar = el("button", { class: "botao pequeno cta", type: "button", text: "Enviar correção" });
  enviar.addEventListener("click", () => comCarregando(enviar, "Enviando…", async () => {
    erro.hidden = true;
    try {
      const r = await postar(`/api/agenda/${encodeURIComponent(p.canal)}/${encodeURIComponent(p.id.split("/")[1])}/${s.indice}/textos`, {
        titulo: titulo.value, descricao: descricao.value, versao_previa: p.versao_previa,
        tags: tags.value.split(",").map((x) => x.trim()).filter(Boolean) });
      if (r.versao_previa) p.versao_previa = r.versao_previa;
      avisar(r.alterado ? "Textos corrigidos no YouTube. O vídeo e a data continuam os mesmos." : "Nada mudou nos textos.", "ok");
      delete caixa.dataset.sujo;
      if (r.alterado) aoMudar();
    } catch (e) {
      erro.textContent = e.message;
      erro.hidden = false;
      erro.focus();
    }
  }));
  for (const campo of [titulo, descricao, tags]) campo.addEventListener("input", () => { caixa.dataset.sujo = "1"; });
  caixa.append(
    el("label", { class: "campo" }, "Título", titulo),
    el("label", { class: "campo" }, "Descrição", descricao),
    el("label", { class: "campo" }, "Tags (separe por vírgula)", tags),
    el("p", { class: "pequeno", text: "Só os textos mudam: o mesmo vídeo continua agendado na mesma data. As hashtags fixas do canal entram sozinhas." }),
    erro, el("div", { class: "acoes" }, enviar));
  return caixa;
}

function metaShort(s) {
  const yt = s.youtube || {};
  const meta = el("div", { class: "meta" }, el("span", { class: "etiqueta", text: s.duracao ? `${Math.round(s.duracao)} s` : "" }));
  if (s.trilha) meta.append(el("span", { class: "etiqueta", text: s.trilha === "nenhuma" ? "sem música" : `♫ ${nomeMusica(s.trilha)}` }));
  const modelo = MODELOS.find((m) => m.id === s.modelo);
  if (modelo) meta.append(el("span", { class: "etiqueta", text: `▣ ${modelo.nome}` }));
  if (s.traduzida_de) meta.append(el("span", { class: "etiqueta traducao", text: `traduzido do ${IDIOMAS[s.traduzida_de] || s.traduzida_de}` }));
  if (s.legenda_editada) meta.append(el("span", { class: "etiqueta ok", text: "✎ legenda ajustada" }));
  if (yt.publicar_em) meta.append(el("span", { class: "quando", text: `Sai ${dataCurta(yt.publicar_em)}` }));
  if (yt.url) meta.append(el("a", { href: yt.url, target: "_blank", rel: "noopener", text: "Ver no YouTube" }));
  return meta;
}

function atualizarAvisos(fig, s) {
  fig.querySelectorAll(".erro-refazer, .versao-anterior, .pendencia-editorial").forEach((no) => no.remove());
  const legenda = fig.querySelector("figcaption");
  if (s.erro_refazer) legenda.append(el("div", { class: "aviso erro erro-refazer", role: "alert", text: `Não deu para refazer: ${s.erro_refazer}` }));
  if (s.versao_anterior) legenda.append(el("div", { class: "aviso versao-anterior", role: "status", text: "Você está vendo a versão anterior. A edição solicitada ainda não foi concluída." }));
  for (const pendencia of s.editorial?.pendencias || []) legenda.append(el("div", { class: "aviso erro pendencia-editorial", role: "alert", text: pendencia }));
}

export function atualizarPrevia(fig, s, p) {
  const video = fig.querySelector("video");
  const src = s.video ? `${s.video}#t=1` : "";
  if (video && video.getAttribute("src") !== src) video.setAttribute("src", src);
  fig.querySelector(".meta")?.replaceWith(metaShort(s));
  atualizarAvisos(fig, s);
  fig.querySelector(".editor")?.atualizarReferencia?.(p, s);
}

const referenciaVideo = (s) => JSON.stringify([s.video, s.inicio, s.duracao]);

function editorVideo(p, s, fig, aoMudar) {
  const c = (estado.dados?.canais || []).find((c) => c.id === p.canal) || {};
  const referencia = referenciaVideo(s);
  const inicial = { gancho: s.gancho || "", ajuste_inicio: "0", ajuste_fim: "0", trilha: s.trilha || "nenhuma", modelo: s.modelo || "padrao" };
  let salvo = lerFormulario(p, "video", s.indice);
  const valores = salvo?.referencia === referencia ? { ...inicial, ...salvo.valor } : inicial;
  const aviso = el("div", { class: "aviso rascunho-video", role: "status", hidden: !salvo });
  const editor = el("details", { class: "editor", open: Boolean(salvo) });
  const gancho = el("input", { type: "text", maxlength: 80, value: valores.gancho });
  const ajusteIni = el("input", { type: "number", step: "0.5", value: valores.ajuste_inicio, "aria-label": "Ajuste do começo em segundos" });
  const ajusteFim = el("input", { type: "number", step: "0.5", value: valores.ajuste_fim, "aria-label": "Ajuste do fim em segundos" });
  const musica = el("select", { "aria-label": "Música" },
    el("option", { value: "nenhuma", text: "Sem música", selected: valores.trilha === "nenhuma" }),
    (c.trilhas || []).map((t) => el("option", { value: t.nome, text: `${t.original ? "★ " : ""}${nomeMusica(t.nome)}`, selected: valores.trilha === t.nome })));
  const modelo = el("select", { "aria-label": "Modelo visual" },
    MODELOS.map((m) => el("option", { value: m.id, text: `${m.nome} — ${m.dica}`, selected: valores.modelo === m.id })));
  const coletar = () => ({ gancho: gancho.value, ajuste_inicio: ajusteIni.value, ajuste_fim: ajusteFim.value,
    trilha: musica.value, modelo: modelo.value });
  const preencher = (v) => { gancho.value = v.gancho; ajusteIni.value = v.ajuste_inicio; ajusteFim.value = v.ajuste_fim;
    musica.value = v.trilha; modelo.value = v.modelo; };
  const descartar = () => {
    limparFormulario(p, "video", s.indice); salvo = null; preencher(inicial);
    delete editor.dataset.sujo; aviso.hidden = true;
  };
  const guardar = () => {
    if (JSON.stringify(coletar()) === JSON.stringify(inicial)) { descartar(); return; }
    guardarFormulario(p, "video", s.indice, referencia, coletar());
    editor.dataset.sujo = "1";
    aviso.hidden = false;
    aviso.replaceChildren(el("p", { text: "Rascunho salvo nesta aba; ainda não foi aplicado ao vídeo." }),
      el("button", { class: "botao pequeno", type: "button", text: "Descartar ajustes", onclick: descartar }));
  };
  editor.addEventListener("input", guardar);
  editor.addEventListener("change", guardar);
  if (salvo) {
    editor.dataset.sujo = "1";
    if (salvo.referencia === referencia) guardar();
    else aviso.append(el("p", { text: "Há ajustes de uma prévia anterior. Confira os tempos antes de aplicá-los ao vídeo atual." }),
      el("button", { class: "botao pequeno", type: "button", text: "Recuperar ajustes para conferir", onclick: () => { preencher({ ...inicial, ...salvo.valor }); guardar(); } }),
      el("button", { class: "botao pequeno", type: "button", text: "Descartar ajustes", onclick: descartar }));
  }
  let versaoEsperada = p.versao_previa;
  const refazer = el("button", { class: "botao cta pequeno", type: "button", text: "↻ Refazer o vídeo" });
  refazer.addEventListener("click", () => comCarregando(refazer, "Enviando…", async () => {
    const enviados = coletar();
    try {
      await postar(`${projetoUrl(p)}/shorts/${s.indice}/refazer`, { gancho: gancho.value.trim(),
        ajuste_inicio: Number(ajusteIni.value) || 0, ajuste_fim: Number(ajusteFim.value) || 0,
        trilha: musica.value, modelo: modelo.value, versao_previa: versaoEsperada });
      if (limparFormularioEnviado(p, "video", s.indice, referencia, enviados)) {
        delete editor.dataset.sujo; aviso.hidden = true;
      }
      avisar(`Refazendo o Short ${s.indice}… leva cerca de 1 minuto.`, "ok");
      fig.querySelector(".tela").append(sobreposicaoRefazendo());
      aoMudar();
    } catch (e) { avisar(e.message, "erro"); }
  }));
  editor.atualizarReferencia = (novoProjeto, novoShort) => {
    if (referenciaVideo(novoShort) === referencia) { versaoEsperada = novoProjeto?.versao_previa; return; }
    refazer.disabled = true;
    aviso.hidden = false;
    aviso.replaceChildren(el("p", { text: "A prévia mudou. Confira seus ajustes antes de refazer este vídeo." }),
      el("button", { class: "botao pequeno", type: "button", text: "Conferir na nova prévia", onclick: () => {
        editor.replaceWith(editorVideo(novoProjeto || p, novoShort, fig, aoMudar));
      } }));
  };
  const contexto = () => ({ canal: p.canal, projeto: p.id.split("/")[1], indice: s.indice, titulo: s.titulo });
  editor.append(
    el("summary", { text: "✎ Mudar o vídeo deste Short" }),
    aviso,
    campoComIA("Gancho (texto grande no topo)", gancho, "gancho", contexto, "Use *palavra* para pintar uma palavra na cor de destaque."),
    el("div", { class: "lado-a-lado" },
      el("label", { class: "campo" }, "Começo (± segundos)", ajusteIni),
      el("label", { class: "campo" }, "Fim (± segundos)", ajusteFim)),
    el("label", { class: "campo" }, "Música", musica),
    el("label", { class: "campo" }, "Modelo visual", modelo),
    el("div", { class: "acoes" }, refazer));
  return editor;
}
