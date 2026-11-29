/* Aba Agendados: corrigir título, descrição e tags de um Short já agendado no mesmo vídeo do YouTube (mesmo ID e
   mesma data, sem reenviar). O servidor confere a prévia mostrada aqui e a versão enviada antes de mudar algo. */
import { avisar, comCarregando, el, postar } from "./base.js";

export function corrigirNoYouTube(s, canalId, aoMudar) {
  const caixa = el("details", { class: "mais-textos corrigir-youtube" }, el("summary", { text: "✎ Corrigir textos" }));
  const titulo = el("textarea", { rows: 2, maxlength: 100, value: s.titulo || "" });
  const descricao = el("textarea", { rows: 4, value: s.descricao || "" });
  const tags = el("input", { type: "text", value: (s.tags || []).join(", ") });
  const erro = el("p", { class: "pequeno texto-erro", role: "alert", tabindex: "-1", hidden: true });
  const enviar = el("button", { class: "botao pequeno cta", type: "button", text: "Enviar correção" });
  for (const campo of [titulo, descricao, tags]) campo.addEventListener("input", () => { caixa.dataset.sujo = "1"; });
  enviar.addEventListener("click", () => comCarregando(enviar, "Enviando…", async () => {
    erro.hidden = true;
    const [canal, pasta] = [canalId, s.projeto.split("/")[1]];
    try {
      const r = await postar(`/api/agenda/${encodeURIComponent(canal)}/${encodeURIComponent(pasta)}/${s.indice}/textos`, {
        titulo: titulo.value, descricao: descricao.value, versao_previa: s.versao_previa,
        tags: tags.value.split(",").map((x) => x.trim()).filter(Boolean) });
      if (r.versao_previa) s.versao_previa = r.versao_previa;
      delete caixa.dataset.sujo;
      avisar(r.alterado ? "Textos corrigidos no YouTube. O vídeo e a data continuam os mesmos." : "Nada mudou nos textos.", "ok");
      if (r.alterado) aoMudar();
    } catch (e) {
      erro.textContent = e.message;
      erro.hidden = false;
      erro.focus();
    }
  }));
  caixa.append(
    el("label", { class: "campo" }, "Título", titulo),
    el("label", { class: "campo" }, "Descrição", descricao),
    el("label", { class: "campo" }, "Tags (separe por vírgula)", tags),
    el("p", { class: "pequeno", text: "Só os textos mudam: o mesmo vídeo continua agendado na mesma data. As hashtags fixas do canal entram sozinhas." }),
    erro, el("div", { class: "acoes" }, enviar));
  return caixa;
}
