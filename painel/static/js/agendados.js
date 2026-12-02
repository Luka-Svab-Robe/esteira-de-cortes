/* Aba "Agendados": gestão do que já foi para o YouTube (agendados, publicados, retirados) e da fila de envio
   (Shorts prontos esperando o YouTube liberar), com o dia previsto. Um Short pode sair da agenda por aqui. */
import { $, api, avisar, comCarregando, confirmar, el, postar } from "./base.js";
import { canal, estado } from "./estado.js";
import { corrigirNoYouTube } from "./corrigir_textos.js";
import { conferenciaPosterior } from "./conferencia_posterior.js";
import { ligarTempoHumano } from "./tempo_humano.js";

const ATUALIZAR_MS = 60000;
let ultimo = 0;
let assinatura = "";
const publicandoAgora = new Set();
const lotes = new Map();
let loteAtivo = null;
const ESPERA_INSTAGRAM_MS = 5 * 60 * 1000;
const INTERVALO_INSTAGRAM_MS = 2000;

function caminhoPublicar(s, plataforma) {
  const partes = s.projeto.split("/").map(encodeURIComponent).join("/");
  return plataforma === "Instagram" ? `/api/projetos/${partes}/instagram/${s.indice}/publicar-agora`
    : `/api/agenda/${partes}/${s.indice}/publicar-agora`;
}

function caminhoCancelar(s) {
  const partes = s.projeto.split("/").map(encodeURIComponent).join("/");
  return s.plataforma === "Instagram" ? `/api/projetos/${partes}/instagram/${s.indice}/cancelar`
    : `/api/agenda/${partes}/${s.indice}/retirar`;
}

function semConfirmacao(mensagem) {
  const erro = new Error(mensagem);
  erro.semConfirmacao = true;
  return erro;
}

function bloquearAcoes() {
  if (loteAtivo?.ativo) {
    document.querySelectorAll("#agendados button").forEach(b => { b.disabled = true; });
  } else {
    document.querySelectorAll("#agendados [data-publicar-agora]").forEach(b => {
      b.disabled = publicandoAgora.has(b.dataset.publicarAgora);
    });
    document.querySelectorAll("#agendados [data-acao-lote]").forEach(b => {
      b.disabled = publicandoAgora.size > 0 || b.dataset.vazio === "true";
    });
  }
}

function pararLote(motivo) {
  if (loteAtivo?.ativo) {
    loteAtivo.parar = motivo;
    desenharRelatorio(loteAtivo);
  }
}

window.addEventListener("hashchange", (evento) => {
  if (!/^#\/agendados(?:$|[/?])/.test(new URL(evento.newURL).hash)) pararLote("Você saiu da aba Agendados. O envio em andamento pode terminar; os próximos não serão iniciados.");
});
window.addEventListener("pagehide", () => pararLote("Esta tela foi fechada. O envio em andamento pode terminar; confira a agenda antes de tentar novamente."));

function conferirContexto(lote) {
  if (!lote.parar && (canal()?.id !== lote.canal || estado.aba !== "agendados")) {
    lote.parar = "Você mudou de canal ou de tela. O envio em andamento pode terminar; os próximos não serão iniciados.";
  }
  if (lote.parar) throw new Error(lote.parar);
}

function relatorioLote(lote) {
  if (!lote) return null;
  const rotulos = { nao_iniciado: "Não iniciado", publicando: "Publicando", aguardando: "Aguardando o Instagram confirmar a publicação",
    publicado: "Publicado", cancelando: "Cancelando", cancelado: "Cancelado", sem_confirmacao: "Sem confirmação",
    erro: "Erro", interrompido: "Confira a operação em andamento" };
  const finalizados = lote.itens.filter(s => ["publicado", "cancelado", "erro", "sem_confirmacao"].includes(s.estado)).length;
  const sucessos = lote.itens.filter(s => ["publicado", "cancelado"].includes(s.estado)).length;
  const falhas = lote.itens.filter(s => s.estado === "erro").length;
  const incertos = lote.itens.filter(s => s.estado === "sem_confirmacao").length;
  return el("div", { "data-relatorio-lote": "", "data-lote-canal": lote.canal },
    el("h3", { text: lote.acao === "cancelar" ? "Resultado de cada cancelamento" : "Acompanhe o envio de cada vídeo" }),
    el("p", { role: "status", "aria-live": "polite", "aria-atomic": "true", text: lote.parar && lote.ativo
      ? "Interrompendo o lote. O envio em andamento pode terminar." : lote.mensagem }),
    el("progress", { max: lote.itens.length, value: finalizados, "aria-label": "Vídeos com tentativa concluída" }),
    el("p", { class: "pequeno resumo-lote", text: `${finalizados}/${lote.itens.length} tentativas concluídas · ${sucessos} ${lote.acao === "cancelar" ? "cancelados" : "publicados"} · ${falhas} com erro · ${incertos} sem confirmação` }),
    el("ol", { class: "lista resultados-lote" }, lote.itens.map((item, indice) => el("li", { class: `resultado-lote estado-${item.estado}` },
      item.video ? el("video", { class: "mini-lote", src: item.video, preload: "metadata", muted: true, playsinline: true }) : null,
      el("div", { class: "resultado-lote-info" },
        el("span", { class: "pequeno", text: `${indice + 1}/${lote.itens.length} · ${item.plataforma}` }),
        el("strong", { text: item.titulo }),
        el("span", { class: `pill ${item.estado === "erro" || item.estado === "sem_confirmacao" ? "erro" : item.estado === "publicado" ? "publicado" : ""}`, text: rotulos[item.estado] }),
        item.retorno ? el("p", { class: "pequeno retorno-lote", text: item.retorno }) : null,
        item.erro ? el("p", { class: "pequeno motivo", text: item.erro }) : null,
        item.url && item.estado === "publicado" ? el("a", { class: "botao pequeno", href: item.url,
          target: "_blank", rel: "noopener noreferrer", text: `Ver no ${item.plataforma}` }) : null)))));
}

function desenharRelatorio(lote) {
  const raiz = document.querySelector("#agendados [data-resultado-lote]");
  if (raiz && canal()?.id === lote.canal) raiz.replaceChildren(relatorioLote(lote));
  bloquearAcoes();
}

async function chamadaLote(url, metodo = "GET", corpo = {}) {
  const controle = new AbortController();
  const timer = setTimeout(() => controle.abort(), metodo === "POST" ? 120000 : 30000);
  try {
    return await api(url, { method: metodo, signal: controle.signal,
      ...(metodo === "POST" ? { body: JSON.stringify(corpo) } : {}) });
  } catch (erro) {
    if (controle.signal.aborted) throw semConfirmacao("O tempo de espera terminou. A operação pode ter concluído; confira a agenda antes de tentar novamente.");
    if (!erro.status || erro.status >= 500) erro.semConfirmacao = true;
    throw erro;
  } finally { clearTimeout(timer); }
}

async function aguardarInstagram(lote, item) {
  const limite = Date.now() + ESPERA_INSTAGRAM_MS;
  item.estado = "aguardando";
  desenharRelatorio(lote);
  while (Date.now() < limite) {
    conferirContexto(lote);
    const dados = await chamadaLote(`/api/agenda?canal=${encodeURIComponent(lote.canal)}`);
    conferirContexto(lote);
    const atual = (dados.instagram || []).find(s => s.projeto === item.projeto && Number(s.indice) === Number(item.indice));
    if (!atual) throw semConfirmacao("O Reel não foi encontrado na agenda. Confira o Instagram antes de tentar novamente este vídeo.");
    if (["publicado", "publicado_sem_link"].includes(atual.estado)) return atual;
    if (!["enviando", "processando", "publicando"].includes(atual.estado) || atual.erro) {
      const mensagem = atual.erro || `O Reel ficou em “${atual.estado}”. Confira este vídeo na agenda.`;
      throw atual.estado === "incerto" ? semConfirmacao(mensagem) : new Error(mensagem);
    }
    await new Promise(resolve => setTimeout(resolve, INTERVALO_INSTAGRAM_MS));
  }
  throw semConfirmacao("O Instagram não confirmou a publicação em 5 minutos. O Reel pode terminar depois; confira a agenda antes de tentar novamente este vídeo.");
}

function itensDoLote(dados, cancelar = false) {
  const itens = [...dados.agendados.filter(s => !s.destino && !s.antecipacao_pendente).map(s => ({ ...s, plataforma: "YouTube", data: s.quando })),
    ...(dados.instagram || []).filter(s => !s.destino).filter(s => cancelar ? ["agendado", "enviando", "processando", "bloqueado", "erro"].includes(s.estado)
      : s.estado === "agendado").map(s => ({ ...s, plataforma: "Instagram", data: s.publicar_em }))];
  return [...new Map(itens.map(s => [caminhoPublicar(s, s.plataforma), { projeto: s.projeto, indice: s.indice,
    plataforma: s.plataforma, titulo: s.titulo || (s.legenda || "").split("\n")[0] || `Vídeo ${s.indice}`,
    data: s.data, video: s.video || "", estado: "nao_iniciado", url: "" }])).values()]
    .sort((a, b) => (Date.parse(a.data) || Infinity) - (Date.parse(b.data) || Infinity));
}

async function iniciarLote(c, itens, acao = "publicar") {
  if (loteAtivo?.ativo || publicandoAgora.size || !itens.length) return;
  const lote = { canal: c.id, acao, ativo: true, itens: itens.map(item => ({ ...item })), mensagem: "Aguardando sua confirmação" };
  loteAtivo = lote;
  bloquearAcoes();
  try {
    const youtube = itens.filter(s => s.plataforma === "YouTube").length;
    const instagram = itens.length - youtube;
    const cancelar = acao === "cancelar";
    const plataforma = itens[0].plataforma;
    const detalhe = cancelar ? `${plataforma === "YouTube" ? "Os vídeos ainda agendados ficarão privados; nada será apagado." : "Os Reels canceláveis sairão da fila local."} Vídeos já publicados serão preservados. Cada erro será registrado e os próximos serão tentados.`
      : `${youtube} no YouTube e ${instagram} no Instagram, um por vez, na ordem dos horários. Mesmo com erros, cada vídeo terá uma tentativa. Mantenha esta tela aberta; sair interrompe as próximas operações.`;
    const ok = await confirmar(cancelar ? `Cancelar ${itens.length} agendamento(s) do ${plataforma} no canal ${c.nome || c.id}?`
      : `Publicar ${itens.length} vídeo(s) agora no canal ${c.nome || c.id}?`, {
      ok: cancelar ? `Cancelar agendamentos do ${plataforma}` : "Publicar todos agora", perigo: cancelar, detalhe });
    if (!ok) return;
    conferirContexto(lote);
    lotes.set(c.id, lote);
    for (let indice = 0; indice < lote.itens.length; indice++) {
      const item = lote.itens[indice];
      try {
        conferirContexto(lote);
        item.estado = cancelar ? "cancelando" : "publicando";
        item.retorno = cancelar ? "Solicitação de cancelamento enviada; aguardando retorno." : "Envio solicitado; aguardando retorno da plataforma.";
        lote.mensagem = `${cancelar ? "Cancelando" : "Publicando"} ${indice + 1} de ${lote.itens.length}`;
        desenharRelatorio(lote);
        let resposta = await chamadaLote(cancelar ? caminhoCancelar(item) : caminhoPublicar(item, item.plataforma), "POST",
          cancelar && item.plataforma === "YouTube" ? { somente_agendado: true } : {});
        if (!cancelar && item.plataforma === "Instagram" && ["enviando", "processando", "publicando"].includes(resposta?.estado)) {
          conferirContexto(lote);
          item.retorno = "O Instagram recebeu o vídeo e está processando. Aguardando a confirmação antes do próximo envio.";
          resposta = await aguardarInstagram(lote, item);
        }
        if (cancelar ? resposta?.ok !== true : !["publicado", "publicado_sem_link"].includes(resposta?.estado)) {
          const mensagem = resposta?.erro || "A plataforma não confirmou esta operação. Confira este vídeo na agenda.";
          throw ["agendado", "erro", "bloqueado", "cancelado"].includes(resposta?.estado) ? new Error(mensagem) : semConfirmacao(mensagem);
        }
        item.estado = cancelar ? "cancelado" : "publicado";
        item.url = resposta.url || "";
        item.retorno = cancelar ? (item.plataforma === "YouTube" ? "Cancelamento confirmado. O vídeo ficou privado no YouTube." : "Cancelamento confirmado. O Reel saiu da fila do Instagram.")
          : `Publicação confirmada pelo ${item.plataforma}.${resposta.estado === "publicado_sem_link" ? " Confira o vídeo no perfil." : ""}`;
        desenharRelatorio(lote);
      } catch (erro) {
        item.estado = lote.parar ? (item.estado === "nao_iniciado" ? "nao_iniciado" : "interrompido") : erro.semConfirmacao ? "sem_confirmacao" : "erro";
        item.erro = erro.message;
        item.retorno = lote.parar ? "Os próximos itens não serão iniciados nesta tela." : "Tentativa registrada. O próximo vídeo será tentado; este item não será repetido no lote.";
        desenharRelatorio(lote);
        if (lote.parar) break;
      }
    }
    if (!cancelar && lote.itens.every(s => s.estado === "publicado")) lote.mensagem = "Todos os vídeos do lote foram publicados";
    else if (lote.parar) lote.mensagem = "Lote interrompido";
    else lote.mensagem = "Tentativas concluídas";
  } catch (erro) {
    lote.mensagem = "Lote interrompido";
    lote.parar = erro.message;
    lotes.set(c.id, lote);
  } finally {
    lote.ativo = false;
    loteAtivo = null;
    desenharRelatorio(lote);
    await renderAgendados(true);
  }
}

function painelLote(c, dados) {
  const itens = dados ? itensDoLote(dados) : [];
  const cancelaveis = dados ? itensDoLote(dados, true) : [];
  const botao = (texto, lista, acao) => el("button", { class: `botao ${acao === "cancelar" ? "perigo" : "cta"}`, type: "button", text: texto,
    "data-acao-lote": acao, "data-vazio": String(!lista.length), disabled: !lista.length || loteAtivo?.ativo || publicandoAgora.size > 0,
    onclick: () => iniciarLote(c, lista, acao) });
  return el("section", { class: "card secao-agenda" }, el("h2", { class: "titulo-gta", text: "Operações em lote" }),
    el("div", { class: "acoes acoes-lote" }, botao("Publicar todos agora", itens, "publicar"),
      ...["YouTube", "Instagram"].map(p => botao(`Cancelar agendamentos do ${p}`, cancelaveis.filter(s => s.plataforma === p), "cancelar"))),
    el("p", { class: "pequeno", text: "Cada vídeo é tentado uma vez, em sequência, mesmo se outro falhar. Acompanhe o retorno individual abaixo. No Instagram, a publicação aguarda confirmação por até 5 minutos por Reel antes do próximo envio." }),
    el("div", { "data-resultado-lote": "" }, relatorioLote(lotes.get(c.id))));
}

const DIA = new Intl.DateTimeFormat("pt-BR", { weekday: "short", day: "2-digit", month: "2-digit" });
const HORA = new Intl.DateTimeFormat("pt-BR", { hour: "2-digit", minute: "2-digit" });

function quando(iso) {
  const d = new Date(iso);
  return isNaN(d) ? "sem data" : `${DIA.format(d)} · ${HORA.format(d)}`;
}

function origem(s) {
  return [s.dono || s.live, s.trecho ? `trecho ${s.trecho.replace("-", " até ")}` : "",
    s.rodada > 1 ? `rodada ${s.rodada}` : "", `Short ${s.indice}`].filter(Boolean).join(" · ");
}

function conta(s) {
  return s.destino ? `${s.plataforma === "instagram" ? "Instagram" : "YouTube"} · ${s.conta_nome || s.conta_id || "Conta"} · canal ${s.canal_destino || ""}` : "";
}

function acaoConta(s, acao) {
  const texto = acao === "retomar" ? "Retomar nesta conta" : "Cancelar nesta conta";
  const botao = el("button", { class: "botao pequeno", type: "button", text: texto });
  botao.addEventListener("click", async () => {
    if (!(await confirmar(`${texto}: Short ${s.indice} em ${conta(s)}?`, { ok: texto,
      detalhe: acao === "cancelar" ? "No YouTube, o envio fica privado. No Instagram, somente as tarefas futuras são canceladas." : "Somente esta conta será retomada; resultados incertos precisam de conferência." }))) return;
    await comCarregando(botao, "Solicitando…", async () => {
      try {
        const projeto = s.projeto.split("/").map(encodeURIComponent).join("/");
        await postar(`/api/projetos/${projeto}/destinos/${encodeURIComponent(s.destino)}/${s.indice}/${acao}`);
        avisar("Solicitação registrada para esta conta.", "ok"); renderAgendados(true);
      } catch (e) { avisar(e.message, "erro"); }
    });
  });
  return botao;
}

function linha(s, { data, pill, acoes = [], extra = null }) {
  return el("li", { class: "item-agenda" },
    s.video ? el("video", { class: "mini", src: s.video, preload: "metadata", muted: true, playsinline: true,
      onmouseenter: (ev) => ev.currentTarget.play().catch(() => {}), onmouseleave: (ev) => ev.currentTarget.pause() })
      : el("div", { class: "mini" }),
    el("div", { class: "info" },
      el("span", { class: "data", text: data }),
      el("strong", { class: "titulo", text: s.titulo || "Short" }),
      el("span", { class: "pequeno", text: origem(s) }),
      s.destino ? el("span", { class: "pequeno", text: conta(s) }) : null,
      s.motivo ? el("span", { class: "pequeno motivo", text: `Motivo: ${s.motivo}` }) : null, extra),
    el("div", { class: "lado" }, pill, ...acoes));
}

function botaoYoutube(s) {
  return s.url ? el("a", { class: "botao pequeno", href: s.url, target: "_blank", rel: "noopener", text: "Ver no YouTube" }) : null;
}

function botaoPublicarAgora(s, plataforma) {
  if (s.destino) return null;
  const instagram = plataforma === "Instagram";
  const caminho = caminhoPublicar(s, plataforma);
  const titulo = s.titulo || (s.legenda || "").split("\n")[0] || `Reel ${s.indice}`;
  const botao = el("button", { class: "botao pequeno cta", type: "button", text: "Publicar agora",
    title: `Publicar este vídeo agora no ${plataforma}`, "data-publicar-agora": caminho,
    disabled: publicandoAgora.has(caminho) || loteAtivo?.ativo });
  botao.addEventListener("click", async () => {
    if (loteAtivo?.ativo || publicandoAgora.has(caminho)) return;
    publicandoAgora.add(caminho);
    botao.disabled = true;
    bloquearAcoes();
    try {
      const ok = await confirmar(`Publicar “${titulo}” agora no ${plataforma}?`, { ok: "Publicar agora",
        detalhe: instagram ? "Só este Reel será antecipado. O Instagram pode levar alguns instantes para processar o vídeo."
          : "Só este Short será antecipado. Ele ficará público agora no YouTube; os demais horários continuam iguais." });
      if (!ok) return;
      const resposta = await comCarregando(botao, "Publicando…", () => postar(caminho));
      if (["publicado", "publicado_sem_link"].includes(resposta.estado)) {
        avisar(`Vídeo publicado no ${plataforma}.`, "ok");
      } else if (["enviando", "processando"].includes(resposta.estado)) {
        avisar("Envio iniciado. O Reel será publicado assim que o Instagram terminar de processar.", "ok");
      } else {
        avisar(resposta.erro || "Confira a situação deste vídeo na agenda antes de tentar novamente.", "erro");
      }
    } catch (e) { avisar(e.message, "erro"); }
    finally {
      publicandoAgora.delete(caminho);
      botao.disabled = false;
      await renderAgendados(true);
    }
  });
  return botao;
}

function botaoRetirar(s) {
  if (s.destino) return acaoConta(s, "cancelar");
  const botao = el("button", { class: "botao pequeno perigo", type: "button", text: "Tirar da agenda" });
  botao.addEventListener("click", async () => {
    if (loteAtivo?.ativo) return;
    const ok = await confirmar(`Tirar “${s.titulo}” da agenda?`, { ok: "Tirar da agenda", perigo: true,
      detalhe: "O Short fica privado no YouTube (nada é apagado) e o horário dele fica livre para o próximo." });
    if (!ok || loteAtivo?.ativo) return;
    const [canalId, pasta] = s.projeto.split("/");
    comCarregando(botao, "Tirando…", async () => {
      try {
        await postar(`/api/agenda/${encodeURIComponent(canalId)}/${encodeURIComponent(pasta)}/${s.indice}/retirar`);
        avisar("Short fora da agenda (ficou privado).", "ok");
        renderAgendados(true);
      } catch (e) { avisar(e.message, "erro"); }
    });
  });
  return botao;
}

/* Vigia com o painel fechado: confere restrições dos agendados pelo agendador do sistema, a cada 10 min. */
function blocoVigia(c, d) {
  const vigia = d.vigia_independente || {};
  if (!vigia.ativa && !d.agendados.length) return null;
  const botao = el("button", { class: `botao pequeno ${vigia.ativa ? "" : "cta"}`, type: "button",
    text: vigia.ativa ? "Desligar vigia" : "Ativar vigia com o painel fechado" });
  botao.addEventListener("click", () => {
    if (loteAtivo?.ativo) return;
    return comCarregando(botao, vigia.ativa ? "Desligando…" : "Ativando…", async () => {
      if (vigia.ativa && !(await confirmar("Desligar a vigia com o painel fechado?", { ok: "Desligar",
        detalhe: "Os Shorts agendados continuam no YouTube; as restrições só serão conferidas enquanto o painel estiver aberto." }))) return;
      try {
        await postar(`/api/canais/${encodeURIComponent(c.id)}/vigia`, { ativa: !vigia.ativa });
        avisar(vigia.ativa ? "Vigia desligada." : "Vigia ligada: o computador confere os agendados a cada 10 minutos.", "ok");
        renderAgendados(true);
      } catch (e) { avisar(e.message, "erro"); }
    });
  });
  const texto = vigia.ativa
    ? `Vigia com o painel fechado ligada${vigia.automatica ? " sozinha ao agendar" : ""}: os agendados são conferidos a cada ${vigia.intervalo_minutos || 10} minutos, mesmo sem o painel aberto (o computador precisa estar ligado).${vigia.automatica ? " Ela se desliga quando não houver mais Shorts agendados." : ""}`
    : vigia.desligada_pela_pessoa
      ? "Você desligou a vigia com o painel fechado; ela não liga sozinha de novo. Com o painel fechado, ninguém confere se o YouTube restringiu um Short agendado."
      : "Com o painel fechado, ninguém confere se o YouTube restringiu um Short agendado. Ative a vigia para o computador conferir a cada 10 minutos.";
  return el("div", { class: `aviso vigia-independente ${vigia.ativa ? "ok" : ""}`, role: "status" },
    el("p", { class: "pequeno", text: texto }), el("div", { class: "acoes" }, botao));
}

function secao(titulo, itens, vazio, montar) {
  return el("section", { class: "card secao-agenda" },
    el("h2", { class: "titulo-gta" }, titulo, " ", el("span", { class: "contador", text: String(itens.length) })),
    itens.length ? el("ul", { class: "lista lista-agenda-gestao" }, itens.map(montar)) : el("p", { class: "pequeno", text: vazio }));
}

export async function renderAgendados(forcar = false) {
  const raiz = $("#agendados");
  const c = canal();
  if (loteAtivo?.ativo && (c?.id !== loteAtivo.canal || estado.aba !== "agendados")) {
    pararLote("Você mudou de canal ou de tela. O envio em andamento pode terminar; os próximos não serão iniciados.");
  }
  if (!c) { raiz.replaceChildren(el("div", { class: "vazio" }, el("strong", { text: "Nenhum canal ainda" }))); return; }
  if (!forcar && Date.now() - ultimo < ATUALIZAR_MS) return;
  if (!forcar && raiz.querySelector(".corrigir-youtube[data-sujo], .corrigir-youtube[open], "
      + ".conferencia-posterior[data-sujo], .conferencia-posterior[open]")) return;  // não apaga edição
  ligarTempoHumano(raiz);  // a conferência posterior também conta como tempo humano da live
  ultimo = Date.now();
  let d;
  try {
    d = await api(`/api/agenda?canal=${encodeURIComponent(c.id)}`);
  } catch (e) {
    raiz.replaceChildren(painelLote(c, null), el("div", { class: "aviso erro", text: e.message }));
    bloquearAcoes();
    return;
  }
  if (canal()?.id !== c.id) return;
  const nova = JSON.stringify(d);
  if (nova === assinatura && !forcar) return;
  assinatura = nova;
  const conferir = (s) => conferenciaPosterior(s, d.criterios, () => renderAgendados(true));
  const horario = (d.horarios || []).join(", ");
  raiz.replaceChildren(...[
    painelLote(c, d),
    secao("Instagram Reels", d.instagram || [], "Nenhum Reel na agenda. Escolha Instagram nos cortes e aprove no Painel.", s => {
      const rotulos = { agendado: "Agendado na Esteira", enviando: "Enviando", processando: "Processando", publicando: "Publicando", publicado: "Publicado", publicado_sem_link: "Publicado; confira o perfil", cancelado: "Cancelado", incerto: "Confira no Instagram", bloqueado: "Precisa de atenção", erro: "Precisa de atenção" };
      const acoes = [];
      if (s.estado === "agendado") acoes.push(botaoPublicarAgora(s, "Instagram"));
      if (s.url) acoes.push(el("a", { class: "botao pequeno", href: s.url, target: "_blank", rel: "noopener noreferrer", text: "Ver no Instagram" }));
      if (s.destino && ["bloqueado", "erro", "aguardando", "pendente"].includes(s.estado)) acoes.push(acaoConta(s, "retomar"));
      if (s.estado === "bloqueado" && !s.destino) {
        const retomar = el("button", { class: "botao pequeno", type: "button", text: "Retomar Reel" });
        retomar.addEventListener("click", () => {
          if (loteAtivo?.ativo) return;
          return comCarregando(retomar, "Conferindo…", async () => {
          try { await postar(`/api/projetos/${s.projeto.split("/").map(encodeURIComponent).join("/")}/instagram/${s.indice}/retomar`); renderAgendados(true); }
          catch (e) { avisar(e.message, "erro"); }
          });
        });
        acoes.push(retomar);
      }
      if (["agendado", "enviando", "processando", "bloqueado", "erro"].includes(s.estado)) {
        if (s.destino) acoes.push(acaoConta(s, "cancelar"));
        else {
        const retirar = el("button", { class: "botao pequeno perigo", type: "button", text: "Cancelar Reel" });
        retirar.addEventListener("click", () => {
          if (loteAtivo?.ativo) return;
          return comCarregando(retirar, "Cancelando…", async () => {
          if (!(await confirmar("Cancelar o agendamento deste Reel?", { ok: "Cancelar Reel", detalhe: "O vídeo sai da fila local. Publicações já feitas não são apagadas." }))) return;
          if (loteAtivo?.ativo) return;
          try { await postar(`/api/projetos/${s.projeto.split("/").map(encodeURIComponent).join("/")}/instagram/${s.indice}/cancelar`); renderAgendados(true); }
          catch (e) { avisar(e.message, "erro"); }
          });
        });
        acoes.push(retirar);
        }
      }
      return linha({ ...s, titulo: `Reel ${s.indice} · @${s.perfil || ""}`, motivo: s.erro, live: "Instagram" },
        { data: quando(s.publicar_em), pill: el("span", { class: "pill", text: rotulos[s.estado] || s.estado }), acoes });
    }),
    d.agendados.length && d.vigilancia && (d.vigilancia.atrasada || d.vigilancia.estado === "erro")
      ? el("div", { class: "aviso", role: "status", text: `Consulta de restrições pendente ou atrasada. Última consulta válida: ${d.vigilancia.ultima_valida_em ? quando(d.vigilancia.ultima_valida_em) : "ainda não realizada"}.` }) : null,
    blocoVigia(c, d),
    el("div", { class: "resumo-agenda" },
      el("div", { class: "numero" }, el("strong", { text: String(d.agendados.length) }), "agendados"),
      el("div", { class: "numero" }, el("strong", { text: String(d.fila.length) }), "na fila de envio"),
      el("div", { class: "numero" }, el("strong", { text: String(d.publicados.length) }), "já publicados"),
      el("div", { class: "numero" }, el("strong", { text: String(d.retirados.length) }), "fora da agenda")),
    horario ? el("p", { class: "pequeno", text: `Horários de publicação deste canal: ${horario}. Para mudar, use "Seus canais de publicação", acima.` }) : null,
    secao("Agendados no YouTube", d.agendados, "Nada agendado ainda.",
      (s) => linha(s, { data: s.antecipacao_pendente ? "Publicação aguardando confirmação" : quando(s.quando),
        pill: el("span", { class: "pill agendado", text: s.antecipacao_pendente ? "Confira no YouTube" : "Agendado" }),
        acoes: [botaoPublicarAgora(s, "YouTube"), botaoYoutube(s), botaoRetirar(s)],
        extra: [s.corrigivel ? corrigirNoYouTube(s, c.id, () => renderAgendados(true)) : null, conferir(s)] })),
    secao("Na fila de envio", d.fila,
      "Nenhum Short esperando. Para retomar um envio que falhou, abra a live no Painel.",
      (s) => linha(s, { data: s.previsto ? `previsto ${quando(s.previsto)}` : "na fila",
        pill: el("span", { class: "pill aprovado", text: "Esperando envio", title: s.espera || "" }),
        acoes: s.espera ? [el("span", { class: "pequeno espera", text: s.espera })] : [] })),
    secao("Já publicados", d.publicados, "Nenhum publicado ainda.",
      (s) => linha(s, { data: quando(s.quando), pill: el("span", { class: "pill publicado", text: "No ar" }),
        acoes: [botaoYoutube(s), botaoRetirar(s)], extra: conferir(s) })),
    secao("Fora da agenda", d.retirados, "Nenhum Short retirado.",
      (s) => linha(s, { data: quando(s.quando), pill: el("span", { class: "pill erro", text: "Privado" }), acoes: [botaoYoutube(s)],
        extra: conferir(s) })),
  ].filter(Boolean));
  bloquearAcoes();
}
