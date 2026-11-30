/* Contas autorizadas e textos finais vêm do servidor; nenhuma credencial chega ao componente. */
import { api, el, gravar, postar, projetoUrl, confirmar } from "./base.js";

const redes = { youtube: "YouTube", instagram: "Instagram" };
const nomeConta = c => `${c.nome || c.conta_id}${c.username ? ` · @${c.username.replace(/^@/, "")}` : ""} · canal ${c.canal_id}`;
const rotulos = { aguardando: "Aguardando", pendente: "Aguardando", enviando: "Enviando", agendado: "Agendado", publicado: "Publicado", sucesso: "Publicado", erro: "Falhou", falhou: "Falhou", cancelado: "Cancelado", incerto: "Resultado incerto", publicacao_incerta: "Resultado incerto" };

export async function painelDestinos(p, { antesRevisar = async () => false, aoAlterar = () => {}, aoMudar = () => {}, quantidade = () => 0 } = {}) {
  const raiz = el("section", { class: "destinos-publicacao", "aria-label": "Contas de publicação" });
  const url = `${projetoUrl(p)}/destinos`;
  let dados = await api(url), escolhidas = new Set(dados.selecao || []), alterado = false, ocupado = false;
  const erro = el("p", { class: "aviso erro", role: "alert", tabindex: "-1", hidden: true });
  const informarErro = e => { erro.hidden = false; erro.textContent = e.message; erro.focus(); };
  const selecionadasValidas = () => [...escolhidas].every(k => dados.contas.some(c => c.chave === k && c.disponivel));
  const resumo = () => {
    const cortes = quantidade(), contas = escolhidas.size;
    return dados.personalizada ? `${cortes} corte(s) · seleção personalizada por Short` : `${cortes} corte(s) × ${contas} conta(s) = ${cortes * contas} publicações`;
  };
  const podeAprovar = () => !ocupado && !alterado && quantidade() > 0 && Boolean(dados.versao_previa) &&
    (dados.personalizada ? dados.previas.length > 0 : escolhidas.size > 0 && selecionadasValidas());
  function atualizar(novos) { dados = novos; escolhidas = new Set(dados.selecao || []); alterado = false; desenhar(); }
  function desenhar() {
    raiz.replaceChildren(el("h3", { text: "Onde publicar" }), el("p", { class: "pequeno", text: `Vale para os ${quantidade()} cortes selecionados desta live.` }));
    if (dados.personalizada) raiz.append(el("p", { class: "aviso" }, el("strong", { text: "Seleção personalizada por Short" }),
      el("span", { text: " — as escolhas existentes foram preservadas. Use Revisar destinos e textos para aplicar as contas marcadas a todos os cortes selecionados." })));
    if (!dados.contas.length) raiz.append(el("p", { class: "aviso", text: "Nenhuma conta disponível. Conecte uma conta em Conta → Conexões." }));
    for (const [rede, nome] of Object.entries(redes)) {
      const contas = dados.contas.filter(c => c.plataforma === rede);
      if (!contas.length) continue;
      const grupo = el("fieldset", { class: "destinos-grupo" }, el("legend", { text: nome }));
      for (const c of contas) {
        const input = el("input", { type: "checkbox", checked: escolhidas.has(c.chave), disabled: !c.disponivel || !dados.editavel || ocupado, "aria-label": nomeConta(c) });
        input.addEventListener("change", () => {
          input.checked ? escolhidas.add(c.chave) : escolhidas.delete(c.chave);
          alterado = true; raiz.dataset.sujo = "1"; contador.textContent = resumo(); previa.replaceChildren(el("p", { class: "aviso", text: "Revise os destinos e textos para salvar esta escolha." }));
          revisar.disabled = !escolhidas.size; aoAlterar();
        });
        grupo.append(el("div", { class: "destinos-conta" }, el("label", {}, input, el("span", { text: nomeConta(c) })),
          !c.disponivel ? el("p", { class: "pequeno" }, c.motivo || "Conta indisponível", " · ", el("a", { href: "#conta", text: "Reconectar em Conta" })) : null));
      }
      raiz.append(grupo);
    }
    const contador = el("p", { class: "destinos-contagem", role: "status", "aria-live": "polite", text: resumo() });
    const previa = el("div", { class: "destinos-previas" });
    for (const c of dados.contas.filter(c => escolhidas.has(c.chave) || dados.previas.some(v => v.destino === c.chave))) {
      const textos = dados.previas.filter(v => v.destino === c.chave);
      const bloco = el("details", { open: true }, el("summary", { text: `${redes[c.plataforma] || c.plataforma} · ${nomeConta(c)}` }),
        el("p", { class: "pequeno", text: `Horários: ${(c.horarios || []).join(", ") || "padrão"} · ${(c.dias || []).join(", ")} · ${c.fuso || ""}` }));
      for (const v of textos) bloco.append(el("div", { class: "destinos-texto" }, el("strong", { text: `Short ${v.indice}` }),
        c.plataforma === "instagram" ? el("p", { text: v.legenda || "" }) : el("div", {}, el("h4", { text: v.titulo || "" }), el("p", { text: v.descricao || "" }), el("p", { class: "pequeno", text: `Tags: ${(v.tags || []).join(", ")}` }))));
      previa.append(bloco);
    }
    const revisar = el("button", { class: "botao", type: "button", disabled: ocupado || !dados.editavel || !escolhidas.size, text: "Revisar destinos e textos" });
    revisar.addEventListener("click", async () => {
      ocupado = true; revisar.disabled = true; erro.hidden = true;
      raiz.querySelectorAll("input").forEach(input => { input.disabled = true; });
      aoAlterar();
      try {
        const mudouTexto = await antesRevisar();
        if (mudouTexto) dados = await api(url);
        const resultado = await gravar(url, { destinos: [...escolhidas], versao_previa: dados.versao_previa });
        ocupado = false; delete raiz.dataset.sujo; atualizar(resultado);
      } catch (e) { alterado = true; informarErro(e); }
      finally {
        ocupado = false; revisar.disabled = !dados.editavel || !escolhidas.size;
        raiz.querySelectorAll("input").forEach((input, i) => {
          // A lista preserva a ordem por plataforma exibida no formulário.
          const contas = Object.keys(redes).flatMap(rede => dados.contas.filter(c => c.plataforma === rede));
          input.disabled = !dados.editavel || !contas[i]?.disponivel;
        });
        aoAlterar();
      }
    });
    raiz.append(contador, revisar, previa);
    if (!dados.editavel) raiz.append(el("p", { class: "aviso", text: "Há envios em andamento. Cancele ou confira os resultados antes de alterar as contas." }));
    if (dados.envios.length) {
      const lista = el("div", { class: "destinos-envios" }, el("h4", { text: "Publicações por conta" }));
      for (const envio of dados.envios) {
        const conta = dados.contas.find(c => c.chave === envio.destino);
        const item = el("div", { class: "destinos-envio" }, el("strong", { text: `Short ${envio.indice} · ${conta ? nomeConta(conta) : envio.destino}` }),
          el("p", { text: rotulos[envio.estado] || envio.estado }),
          envio.publicar_em ? el("p", { class: "pequeno", text: new Date(envio.publicar_em).toLocaleString("pt-BR") }) : null,
          envio.erro ? el("p", { class: "aviso erro", text: envio.erro }) : null,
          envio.url && /^https?:\/\//.test(envio.url) ? el("a", { href: envio.url, target: "_blank", rel: "noopener", text: "Ver publicação" }) : null);
        for (const [acao, texto] of [["cancelar", "Cancelar nesta conta"], ["retomar", "Retomar nesta conta"]]) {
          if (acao === "retomar" && !["erro", "falhou", "pendente", "aguardando", "erro_publicacao"].includes(envio.estado)) continue;
          if (acao === "cancelar" && ["cancelado", "publicado", "sucesso"].includes(envio.estado)) continue;
          const botao = el("button", { type: "button", class: "botao", text: texto });
          botao.onclick = async () => {
            if (!(await confirmar(`${texto}: Short ${envio.indice} em ${conta ? nomeConta(conta) : envio.destino}?`, { ok: texto }))) return;
            botao.disabled = true;
            try { await postar(`${url}/${acao}`, { destino: envio.destino, indice: envio.indice }); aoMudar(); }
            catch (e) { informarErro(e); } finally { botao.disabled = false; }
          };
          item.append(botao);
        }
        lista.append(item);
      }
      raiz.append(lista);
    }
    raiz.append(erro); aoAlterar();
  }
  desenhar();
  return { elemento: raiz, podeAprovar, resumo, get versao() { return dados.versao_previa; },
    get estado() { return dados.estado || p.estado; },
    get recuperacaoPendente() { return Boolean(dados.recuperacao_pendente); },
    get retomar() { return !dados.editavel && dados.envios.length > 0; },
    async conferirAtualizacao() {
      const mudouTexto = await antesRevisar();
      const nova = await api(url);
      if (mudouTexto || nova.versao_previa !== dados.versao_previa) {
        atualizar(nova);
        raiz.append(el("p", { class: "aviso", text: mudouTexto ? "Textos atualizados. Confira a nova prévia antes de aprovar." : "A prévia mudou. Confira as contas e os textos antes de aprovar." }));
        return false;
      }
      return podeAprovar();
    } };
}
