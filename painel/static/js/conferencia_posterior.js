/* Aba Agendados: conferência posterior (piloto de qualidade, B08). Confere Short a Short um vídeo que já foi ao
   YouTube, nos mesmos 6 critérios da Revisão. Não aprova, não agenda e não muda o vídeo; se a pessoa marcar
   problema num Short ainda no ar ou agendado, a tela lembra que dá para tirá-lo da agenda (ação separada). */
import { api, avisar, comCarregando, el } from "./base.js";

const OPCOES = { pendente: "Ainda não conferi", ok: "Conferido", corrigir: "Precisa corrigir", rejeitar: "Rejeitar" };
const ROTULOS = {
  nao_registrada: "Conferir este Short (piloto)", conferido: "Conferido depois de publicar ✔",
  corrigir: "Conferência posterior: precisa corrigir", rejeitado: "Conferência posterior: rejeitado",
  pendente: "Conferência posterior incompleta", desatualizada: "Conferir de novo (o envio mudou)",
  invalido: "Registro de conferência inválido",
};

export function conferenciaPosterior(s, criterios, aoMudar) {
  if (!s.conferencia_posterior || !criterios || !Object.keys(criterios).length) return null;
  const atual = s.conferencia_posterior;
  const valido = !["desatualizada", "nao_registrada", "invalido"].includes(atual.estado);
  const base = `cp-${s.projeto.replace(/[^A-Za-z0-9_-]/g, "_")}-${s.indice}`;
  const caixa = el("details", { class: "mais-textos conferencia-posterior", "data-projeto": s.projeto },
    el("summary", { text: ROTULOS[atual.estado] || ROTULOS.nao_registrada }));
  const campos = Object.fromEntries(Object.keys(criterios).map(c => [c, el("select", { id: `${base}-${c}` },
    Object.entries(OPCOES).map(([valor, nome]) => el("option", { value: valor, text: nome,
      selected: (valido ? atual.itens?.[c] || "pendente" : "pendente") === valor })))]));
  const motivo = el("textarea", { id: `${base}-motivo`, rows: 3, maxlength: 2000, value: valido ? atual.motivo || "" : "" });
  const erro = el("p", { class: "pequeno texto-erro", role: "alert", tabindex: "-1", hidden: true });
  const status = el("p", { class: "pequeno", role: "status" });
  const salvar = el("button", { class: "botao pequeno cta", type: "submit", text: "Salvar conferência" });
  const formulario = el("form", { class: "conferencia-humana" },
    s.video ? el("video", { class: "conferencia-video", src: s.video, controls: true, preload: "metadata", playsinline: true,
      "aria-label": `Vídeo do Short ${s.indice} para conferência posterior` }) : null,
    el("p", { class: "pequeno", text: "Assista ao começo, meio e fim. Esta conferência entra no relatório de qualidade e não muda a aprovação, a agenda nem o vídeo." }),
    el("fieldset", { class: "grade-campos" },
      el("legend", { text: "Contexto e qualidade do Short" }),
      Object.entries(criterios).map(([c, nome]) => el("div", { class: "campo-conferencia" },
        el("label", { for: `${base}-${c}`, text: nome }), campos[c])),
      el("div", { class: "campo motivo-conferencia" },
        el("label", { for: `${base}-motivo`, text: "Motivo da correção ou rejeição" }), motivo)),
    erro, el("div", { class: "acoes" }, salvar), status);
  for (const campo of [...Object.values(campos), motivo]) campo.addEventListener("input", () => { caixa.dataset.sujo = "1"; });
  formulario.addEventListener("submit", (ev) => {
    ev.preventDefault();
    return comCarregando(salvar, "Salvando…", async () => {
      erro.hidden = true;
      const [canal, pasta] = s.projeto.split("/");
      try {
        const r = await api(`/api/agenda/${encodeURIComponent(canal)}/${encodeURIComponent(pasta)}/${s.indice}/conferencia-posterior`, {
          method: "PUT", body: JSON.stringify({
            itens: Object.fromEntries(Object.entries(campos).map(([c, campo]) => [c, campo.value])), motivo: motivo.value }) });
        delete caixa.dataset.sujo;
        status.textContent = r.sugestao || `Conferência salva: ${ROTULOS[r.estado] || r.estado}.`;
        avisar(r.sugestao ? "Conferência salva. Veja a sugestão no Short." : "Conferência salva.", r.sugestao ? "aviso" : "ok");
        if (!r.sugestao) { caixa.open = false; aoMudar(); }
      } catch (e) {
        erro.textContent = e.message;
        erro.hidden = false;
        erro.focus();
      }
    });
  });
  caixa.append(formulario);
  return caixa;
}
