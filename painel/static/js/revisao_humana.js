/* Conferir contexto e qualidade é uma decisão humana, separada de aprovar e agendar. */
import { comCarregando, el, gravar, projetoUrl } from "./base.js";
import { guardarFormulario, lerFormulario, limparFormulario, limparFormularioEnviado } from "./rascunhos.js";

export function formularioConferencia(p, short, relatorio, aoMudar) {
  const dados = short.revisao_humana || { estado: "nao_registrada", itens: {}, motivo: "" };
  const referencia = short.versao || p.versao_previa || "";
  const atual = dados.estado !== "desatualizada";
  const criterios = relatorio.criterios || {};
  const idCampo = criterio => `conferencia-${encodeURIComponent(p.id)}-${short.indice}-${criterio}`;
  const opcoes = { pendente: "Ainda não conferi", ok: "Conferido", corrigir: "Precisa corrigir", rejeitar: "Rejeitar" };
  let inicial = { itens: Object.fromEntries(Object.keys(criterios).map(c => [c, atual ? dados.itens?.[c] || "pendente" : "pendente"])), motivo: dados.motivo || "" };
  let salvo = lerFormulario(p, "conferencia", short.indice);
  let enviando = false;
  const formulario = el("form", { class: "conferencia-humana" });
  const aviso = el("div", { class: "aviso", role: "status", hidden: true });
  const status = el("p", { class: "pequeno", role: "status" });
  const erro = el("div", { class: "aviso erro oculto", role: "alert", tabindex: "-1" });
  const campos = Object.fromEntries(Object.entries(criterios).map(([c]) => [c, el("select", { id: idCampo(c) },
    Object.entries(opcoes).map(([valor, nome]) => el("option", { value: valor, text: nome })))]));
  const motivo = el("textarea", { rows: 3, maxlength: 2000 });
  const salvar = el("button", { class: "botao", type: "submit", text: "Salvar conferência" });
  const coletar = () => ({ itens: Object.fromEntries(Object.entries(campos).map(([c, campo]) => [c, campo.value])), motivo: motivo.value });
  const preencher = valor => { for (const [c, campo] of Object.entries(campos)) campo.value = valor.itens[c] || "pendente"; motivo.value = valor.motivo || ""; };
  const atualizarAviso = () => {
    const antigo = salvo && salvo.referencia !== referencia;
    salvar.disabled = enviando || !relatorio.editavel || !!antigo;
    aviso.hidden = !salvo;
    if (salvo) aviso.replaceChildren(...[el("p", { text: antigo
      ? "Há um rascunho de outra versão. Confira o vídeo atual e descarte esse rascunho para preencher uma nova conferência."
      : "Rascunho da conferência mantido nesta aba; ainda não foi salvo." }),
      antigo && salvo.valor.motivo ? el("p", { text: `Anotação anterior: ${salvo.valor.motivo}` }) : null,
      el("button", { class: "botao pequeno", type: "button", text: "Descartar rascunho da conferência", onclick: () => {
        limparFormulario(p, "conferencia", short.indice); salvo = null; preencher(inicial); delete formulario.dataset.sujo; atualizarAviso();
      } })].filter(Boolean));
  };
  const guardar = () => {
    const valor = coletar();
    if (JSON.stringify(valor) === JSON.stringify(inicial)) {
      limparFormulario(p, "conferencia", short.indice); salvo = null; delete formulario.dataset.sujo;
    } else {
      guardarFormulario(p, "conferencia", short.indice, referencia, valor);
      salvo = lerFormulario(p, "conferencia", short.indice); formulario.dataset.sujo = "1";
    }
    atualizarAviso();
  };
  preencher(salvo?.referencia === referencia ? salvo.valor : inicial);
  if (salvo) formulario.dataset.sujo = "1";
  for (const campo of [...Object.values(campos), motivo]) campo.addEventListener("input", guardar);
  formulario.addEventListener("submit", async ev => {
    ev.preventDefault();
    if (salvar.disabled) return;
    const enviado = coletar();
    enviando = true;
    erro.classList.add("oculto");
    await comCarregando(salvar, "Salvando…", async () => {
      try {
        const resultado = await gravar(`${projetoUrl(p)}/shorts/${short.indice}/revisao-humana`, {
          ...enviado, versao_previa: p.versao_previa, versao_conteudo: referencia });
        limparFormularioEnviado(p, "conferencia", short.indice, referencia, enviado);
        if (!formulario.isConnected) return;
        inicial = enviado; p.versao_previa = resultado.versao_previa;
        guardar();
        status.textContent = `Conferência salva: ${resultado.revisao.estado}. Aprovar e agendar continua sendo uma ação separada.`;
        if (formulario.isConnected) aoMudar();
      } catch (e) { erro.textContent = e.message; erro.classList.remove("oculto"); erro.focus(); }
    });
    enviando = false; atualizarAviso();
  });
  const video = "video" in short ? short.video : p.shorts.find(s => s.indice === short.indice)?.video;
  formulario.append(...[el("h4", { text: "Conferência humana" }),
    short.titulo ? el("p", { text: `Título: ${short.titulo}` }) : null,
    short.descricao ? el("p", { class: "pequeno", text: `Descrição: ${short.descricao}` }) : null,
    el("p", { class: "pequeno", text: `Destinos: ${(short.destinos || ["youtube"]).join(" e ")}` }),
    (short.destinos || []).includes("instagram") ? el("div", { class: "aviso" },
      el("strong", { text: `Instagram @${short.instagram_perfil?.username || p.instagram_perfil?.username || "não conectado"}` }),
      el("p", { class: "pequeno", style: "white-space:pre-wrap;overflow-wrap:anywhere", text: short.instagram_legenda_final || "" })) : null,
    video ? el("video", { class: "conferencia-video", src: video, controls: true, preload: "metadata", playsinline: true,
      "aria-label": `Vídeo do Short ${short.indice} para conferência` }) : null,
    el("p", { class: "pequeno", text: dados.estado === "desatualizada"
      ? "O vídeo ou os textos mudaram. A conferência anterior permanece no histórico e precisa ser refeita."
      : "Assista ao começo, meio e fim; confira nomes, gancho, legenda e áudio. Salvar esta conferência não publica o Short." }),
    aviso, erro,
    el("fieldset", { class: "grade-campos", disabled: !relatorio.editavel },
      el("legend", { text: "Contexto e qualidade do Short" }),
      Object.entries(criterios).map(([c, nome]) => el("div", { class: "campo-conferencia" },
        el("label", { for: idCampo(c), text: nome }), campos[c])),
      el("label", { class: "campo motivo-conferencia" }, "Motivo da correção ou rejeição", motivo)),
    relatorio.editavel ? null : el("p", { class: "aviso", text: "Aguarde a edição terminar ou conclua o cancelamento antes de alterar a conferência." }),
    el("div", { class: "acoes" }, salvar), status].filter(Boolean));
  atualizarAviso();
  return formulario;
}
