/* Recuperação de ID perdido: consultar primeiro, conferir o conteúdo e associar separadamente. */
import { api, comCarregando, el, postar, projetoUrl } from "./base.js";

function idDoVideo(texto) {
  const valor = texto.trim();
  if (/^[A-Za-z0-9_-]{1,128}$/.test(valor)) return valor;
  try {
    const url = new URL(valor);
    if (!["http:", "https:"].includes(url.protocol)) return null;
    let id;
    if (["youtu.be", "www.youtu.be"].includes(url.hostname)) id = url.pathname.split("/")[1];
    else if (["youtube.com", "www.youtube.com", "m.youtube.com"].includes(url.hostname)) {
      id = url.pathname === "/watch" ? url.searchParams.get("v")
        : /^\/(shorts|live)\/[^/]+\/?$/.test(url.pathname) ? url.pathname.split("/")[2] : null;
    }
    return id && /^[A-Za-z0-9_-]{1,128}$/.test(id) ? id : null;
  } catch (_) { return null; }
}

export async function painelReconciliacao(p, aoMudar) {
  const caixa = el("div", { class: "recuperacao-envio" });
  const erro = el("div", { class: "aviso erro oculto", role: "alert", tabindex: "-1" });
  const falhar = (mensagem) => { erro.textContent = mensagem; erro.classList.remove("oculto"); erro.focus(); };
  caixa.append(erro);
  let pendentes;
  try { pendentes = await api(`${projetoUrl(p)}/reconciliacao`); }
  catch (e) { erro.textContent = e.message; erro.classList.remove("oculto"); return caixa; }
  const mostrarAgendamento = (item) => {
    const status = el("p", { class: "pequeno", role: "status" });
    const botao = el("button", { class: "botao cta", type: "button", text: "Agendar este envio", disabled: !item.aprovado });
    botao.addEventListener("click", () => comCarregando(botao, "Agendando…", async () => {
      try {
        await postar(`${projetoUrl(p)}/reconciliacao/agendar-envio`, { destino: item.destino, indice: item.indice });
        botao.disabled = true;
        status.textContent = "Envio agendado no mesmo vídeo, sem novo upload.";
        aoMudar("publicar");
      } catch (e) { falhar(e.message); }
    }));
    caixa.append(el("section", { class: "recuperacao-sem-data" },
      el("h4", { text: `Short ${item.indice} · ${item.conta_nome || item.conta_id || item.destino}` }),
      el("p", { text: item.aprovado
        ? "Este vídeo está privado e sem data. Agende o mesmo envio no próximo horário da conta."
        : "ID recuperado sem data. Aprove novamente a versão atual e reabra Publicar para agendar este mesmo vídeo." }),
      botao, status));
  };
  for (const item of pendentes.filter(i => i.aguardando_agendamento)) mostrarAgendamento(item);
  pendentes = pendentes.filter(i => !i.aguardando_agendamento);
  if (!pendentes.length) {
    caixa.append(el("p", { text: "Não há IDs desconhecidos registrados. Atualize o projeto para conferir a revisão ou concluir o cancelamento." }),
      el("button", { class: "botao", type: "button", text: "Atualizar projeto", onclick: () => aoMudar("publicar") }));
    return caixa;
  }
  const chave = i => i.destino ? `${i.destino}:${i.envio}` : i.envio;
  const envio = el("select", {}, pendentes.map((i) => el("option", { value: chave(i),
    text: [i.tipo === "video" ? "Vídeo principal" : i.indice ? `Short ${i.indice}` : "Envio antigo sem identificação",
      i.destino ? i.conta_nome || i.conta_id || i.destino : ""].filter(Boolean).join(" · ") })));
  const campo = el("input", { type: "text", autocomplete: "off", spellcheck: "false", required: true });
  const consultar = el("button", { class: "botao", type: "submit", text: "Consultar vídeo encontrado" });
  const remoto = el("div", { class: "conferencia-remota", "aria-live": "polite" });
  const status = el("p", { role: "status", class: "pequeno" });
  const formulario = el("form", { class: "form-reconciliacao" },
    el("label", { class: "campo" }, "Envio a conferir", envio),
    el("label", { class: "campo" }, "Link ou ID do vídeo no YouTube", campo),
    el("div", { class: "acoes" }, consultar), remoto);
  let consulta = null;
  const invalidar = () => { consulta = null; remoto.replaceChildren(); };
  campo.addEventListener("input", invalidar);
  envio.addEventListener("change", invalidar);
  formulario.addEventListener("submit", async (ev) => {
    ev.preventDefault(); erro.classList.add("oculto"); invalidar();
    const id = idDoVideo(campo.value), escolhido = envio.value, digitado = campo.value;
    const alvo = pendentes.find(i => chave(i) === escolhido);
    if (!id) return falhar("Informe um link ou ID de vídeo válido do YouTube.");
    await comCarregando(consultar, "Consultando…", async () => {
      try {
        const resposta = await postar(`${projetoUrl(p)}/reconciliacao`, { envio: alvo.envio, video_id: id,
          ...(alvo.destino ? { destino: alvo.destino } : {}) });
        if (campo.value !== digitado || envio.value !== escolhido) return;
        consulta = { ...resposta, video_id: id, envio: alvo.envio, destino: alvo.destino };
        const visto = consulta;
        const conferido = el("input", { type: "checkbox" });
        const associar = el("button", { class: "botao cta", type: "button", disabled: true, text: "Associar vídeo encontrado" });
        conferido.addEventListener("change", () => { associar.disabled = !conferido.checked; });
        const privacidade = { private: "Privado", public: "Público", unlisted: "Não listado" }[resposta.remoto.privacidade] || "Desconhecida";
        remoto.replaceChildren(
          el("h4", { text: "Vídeo encontrado no YouTube" }),
          el("a", { href: `https://www.youtube.com/watch?v=${encodeURIComponent(id)}`, target: "_blank", rel: "noopener", text: resposta.remoto.titulo }),
          el("p", { class: "pequeno", text: `${privacidade} · ${resposta.remoto.publicar_em
            ? `agendado para ${new Date(resposta.remoto.publicar_em).toLocaleString("pt-BR")}` : "sem agendamento"}` }),
          el("label", { class: "marcar" }, conferido, "Conferi o vídeo completo e ele corresponde à versão deste Short."),
          el("p", { class: "pequeno", text: "Associar registra o resultado e exige nova revisão. O vídeo no YouTube mantém sua privacidade e sua agenda atuais." }),
          el("div", { class: "acoes" }, associar));
        associar.addEventListener("click", async () => {
          if (!conferido.checked || consulta !== visto) return;
          await comCarregando(associar, "Associando…", async () => {
            campo.disabled = envio.disabled = consultar.disabled = conferido.disabled = true;
            try {
              const resultado = await postar(`${projetoUrl(p)}/reconciliacao`, { envio: visto.envio, video_id: visto.video_id,
                ...(visto.destino ? { destino: visto.destino } : {}),
                confirmacao: visto.confirmacao, conteudo_conferido: true });
              invalidar(); status.textContent = "ID associado. Confira a revisão ou o cancelamento pendente do projeto.";
              if (resultado.aguardando_agendamento) mostrarAgendamento({ ...alvo, ...resultado, aprovado: false });
              aoMudar("publicar");
            } catch (e) { invalidar(); falhar(e.message); }
            finally { campo.disabled = envio.disabled = consultar.disabled = conferido.disabled = false; }
          });
        });
      } catch (e) { if (campo.value === digitado && envio.value === escolhido) falhar(e.message); }
    });
  });
  caixa.append(el("h4", { text: "Encontrar o resultado do envio" }),
    el("p", { text: "Abra o YouTube Studio e encontre o vídeo recebido. Confira o conteúdo e a versão antes de associar o ID ao projeto." }),
    el("a", { href: "https://studio.youtube.com", target: "_blank", rel: "noopener", text: "Abrir YouTube Studio" }),
    formulario, status);
  return caixa;
}
