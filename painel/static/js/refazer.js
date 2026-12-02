/* Refazer uma live que já foi ao YouTube/Instagram: antes de qualquer "refazer", mostra os alertas (o estado real
   lido do YouTube, só leitura) e, com o OK, cancela os agendamentos SÓ na esteira. Nada vai ao YouTube nem ao
   Instagram: o que está lá continua como está. Depois a ação de refazer segue normalmente. */
import { avisar, el, postar, projetoUrl } from "./base.js";

const ROTULO = { publico: "Público no YouTube", agendado: "Agendado no YouTube", privado: "Privado no YouTube",
  nao_encontrado: "Não existe mais no YouTube" };
const LIBERAVEIS = ["aguardando_etapa", "pendente_revisao", "reprovado", "erro", "aprovado", "agendado",
  "erro_publicacao", "cancelamento_pendente"];

export function precisaLiberar(p) {
  return !!(p.publicacao_ativa || p.tem_envios || p.cancelamento);
}

/* a live pode ser liberada para refazer (não está enviando nem com resultado incerto) */
export function podeLiberar(p) {
  return precisaLiberar(p) && !p.publicando && !p.trabalhando && LIBERAVEIS.includes(p.estado);
}

function telaAlertas(dados, acao) {
  return new Promise((resolver) => {
    const dialogo = el("dialog", { class: "dialogo dialogo-refazer", "aria-labelledby": "titulo-refazer" });
    const fechar = (valor) => { dialogo.close(); dialogo.remove(); resolver(valor); };
    const lista = dados.shorts.length ? el("ul", { class: "lista-refazer" }, dados.shorts.map((s) => el("li", {},
      el("strong", { text: `Short ${s.indice}` }), ` — ${ROTULO[s.estado] || s.estado}`,
      s.conferido ? null : el("span", { class: "pequeno", text: " (registro da esteira)" }),
      s.url ? [" · ", el("a", { href: s.url, target: "_blank", rel: "noopener", text: "ver" })] : null))) : null;
    const ok = el("button", { class: "botao perigo", type: "button", text: "OK, cancelar só na esteira e refazer",
      onclick: () => fechar(true) });
    dialogo.append(...[
      el("h2", { class: "titulo-gta", id: "titulo-refazer", text: "Antes de refazer" }),
      acao ? el("p", { text: acao }) : null,
      el("p", { class: "pequeno", text: "Esta live já foi publicada. Para refazer, a esteira cancela os agendamentos só aqui, sem mexer no YouTube nem no Instagram." }),
      ...dados.alertas.map((a) => el("div", { class: `aviso ${a.nivel === "erro" ? "erro" : a.nivel === "info" ? "" : "aviso"}`,
        role: a.nivel === "erro" ? "alert" : null, text: a.texto })),
      lista ? el("h3", { class: "pequeno", text: "Situação no YouTube" }) : null, lista,
      el("div", { class: "acoes" }, ok, el("button", { class: "botao", type: "button", text: "Voltar", onclick: () => fechar(false) })),
    ].filter(Boolean));
    dialogo.addEventListener("cancel", () => fechar(false));
    document.body.append(dialogo);
    dialogo.showModal();
    ok.focus();
  });
}

/* true quando pode seguir com o refazer (nada a liberar, ou a pessoa deu OK e o cancelamento local deu certo) */
export async function liberarParaRefazer(p, acao = "") {
  if (!precisaLiberar(p)) return true;
  let dados;
  try {
    dados = await postar(`${projetoUrl(p)}/refazer/preparar`, {});
  } catch (e) { avisar(e.message, "erro"); return false; }
  if (!(await telaAlertas(dados, acao))) return false;
  try {
    await postar(`${projetoUrl(p)}/refazer/cancelar-local`, { codigo: dados.codigo });
  } catch (e) { avisar(e.message, "erro"); return false; }
  Object.assign(p, { publicacao_ativa: false, tem_envios: false, cancelamento: false, estado: "pendente_revisao" });
  avisar("Agendamentos cancelados só na esteira. Seguindo com o refazer.", "ok");
  return true;
}

/* faixa nas etapas que ficam travadas por envio (Momentos, Legenda, Textos): um botão abre a mesma tela */
export function faixaLiberar(p, aoMudar, etapa) {
  if (!podeLiberar(p)) return null;
  const botao = el("button", { class: "botao pequeno cta", type: "button", text: "🔓 Liberar para refazer" });
  botao.addEventListener("click", async () => {
    botao.disabled = true;
    try { if (await liberarParaRefazer(p)) aoMudar(etapa); } finally { botao.disabled = false; }
  });
  return el("div", { class: "aviso faixa-refazer", role: "status" },
    el("p", { class: "pequeno", text: "Esta live já foi publicada, por isso refazer está travado. Veja os alertas e libere: os agendamentos são cancelados só na esteira." }),
    el("div", { class: "acoes" }, botao));
}
