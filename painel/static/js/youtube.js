/* Assistente do YouTube. O canal fica fixo durante o fluxo; nenhum segredo vai para armazenamento do navegador. */
import { $, api, avisar, comCarregando, confirmar, el, gravar, postar } from "./base.js";
import { estado, guardarPreferencia } from "./estado.js";

const PASSOS = ["Preparar", "Autorizar", "Horários", "Pronto"];
const DIAS = [["seg", "Segunda-feira"], ["ter", "Terça-feira"], ["qua", "Quarta-feira"], ["qui", "Quinta-feira"],
  ["sex", "Sexta-feira"], ["sab", "Sábado"], ["dom", "Domingo"]];
const sessoes = new Map();
let atual = null;
const usuario = () => estado.sessao?.usuario?.id || "local";
const url = (s) => `/api/canais/${encodeURIComponent(s.canal.id)}`;
const ativa = (s) => atual === s && s.usuario === usuario() && $("#dialogo-youtube")?.open;
const link = (texto, href) => el("a", { class: "botao pequeno", href, target: "_blank", rel: "noopener noreferrer", text: texto });

export function abrirAssistente(canal, callbacks) {
  const chave = `${usuario()}:${canal.id}`;
  const s = sessoes.get(chave) || { passo: 0, usuario: usuario(), busca: 0 };
  Object.assign(s, { canal, callbacks, erro: "", assinatura: JSON.stringify(canal.youtube || {}) });
  sessoes.set(chave, s);
  atual = s;
  $("#youtube-corpo").replaceChildren(el("p", { role: "status", text: "Conferindo a preparação deste canal…" }));
  buscar(s, true);
}

export function atualizarAssistente(canais) {
  const s = atual;
  if (!s || !ativa(s)) return;
  const canal = canais.find((c) => c.id === s.canal.id);
  if (!canal) {
    $("#youtube-corpo").replaceChildren(el("p", { class: "aviso erro", role: "alert", text: "Este canal não está mais disponível. Feche o assistente e escolha um canal da sua conta." }));
    return;
  }
  s.canal = canal;
  const assinatura = JSON.stringify(canal.youtube || {});
  if (s.passo !== 1 || s.acao || s.carregando || assinatura === s.assinatura) return;
  s.assinatura = assinatura;
  buscar(s);
}

async function buscar(s, abertura = false) {
  const pedido = ++s.busca;
  s.carregando = true;
  try {
    const info = await api(`${url(s)}/youtube/configuracao`);
    if (pedido !== s.busca || s.usuario !== usuario()) return;
    if (s.info?.perfil?.id !== info.perfil?.id || s.info?.tentativa !== info.tentativa) s.confirmado = false;
    s.info = info;
    if (abertura && s.passo === 3) { s.horarios = [...(info.horarios || [])]; s.dias = new Set(info.dias || []); }
    s.horarios ??= info.horarios?.length ? [...info.horarios] : ["20:00"];
    s.dias ??= new Set(info.dias?.length ? info.dias : DIAS.map(([id]) => id));
    if (!info.configurado) s.passo = 0;
    else if (info.pendente || info.conexao?.em_andamento || (s.passo > 1 && (!info.verificado || !s.confirmado))) s.passo = 1;
    if (ativa(s)) desenhar(s, abertura);
  } catch (e) {
    if (ativa(s)) {
      $("#youtube-corpo").replaceChildren(el("p", { class: "aviso erro", role: "alert", text: e.message }),
        el("button", { class: "botao", type: "button", text: "Tentar carregar novamente", onclick: () => buscar(s, true) }));
    }
  } finally {
    if (pedido === s.busca) s.carregando = false;
  }
}

function desenhar(s, focar = false) {
  if (!ativa(s) || !s.info) return;
  const corpo = $("#youtube-corpo");
  const etapas = el("ol", { class: "youtube-passos", "aria-label": "Etapas da conexão" }, PASSOS.map((nome, i) =>
    el("li", { class: i === s.passo ? "atual" : i < s.passo ? "feito" : "", "aria-current": i === s.passo ? "step" : null },
      el("span", { class: "youtube-numero", text: String(i + 1) }), el("span", { text: nome }))));
  const area = el("div", { class: "youtube-etapa" });
  const acoes = el("div", { class: "acoes youtube-acoes" });
  if (s.passo > 0) acoes.append(botao("Voltar", () => avancar(s, s.passo - 1), false));
  if (s.passo === 0) preparar(s, area, acoes);
  else if (s.passo === 1) autorizar(s, area, acoes);
  else if (s.passo === 2) horarios(s, area, acoes);
  else pronto(s, area, acoes);
  corpo.replaceChildren(el("div", { class: "youtube-wizard", "data-canal": s.canal.id },
    el("p", { class: "youtube-destino", text: `Publicações de ${s.canal.nome}` }), etapas,
    s.erro ? el("p", { class: "aviso erro", role: "alert", text: s.erro }) : null, area, acoes));
  if (focar) { $("#dialogo-youtube").scrollTop = 0; area.querySelector("h3")?.focus({ preventScroll: true }); }
}

function titulo(area, texto, apoio) {
  area.append(el("h3", { tabindex: "-1", text: texto }), el("p", { class: "pequeno", text: apoio }));
}
function avancar(s, passo) { s.passo = passo; s.erro = ""; desenhar(s, true); }
function falha(s, e) { s.erro = e.message; desenhar(s); }
function botao(texto, acao, principal = true) {
  const b = el("button", { class: `botao ${principal ? "cta" : ""}`, type: "button", text: texto });
  b.addEventListener("click", () => {
    if (atual?.acao) return avisar("Aguarde a operação atual terminar.");
    return comCarregando(b, "Aguarde…", () => acao(b));
  });
  return b;
}

function preparar(s, area, acoes) {
  titulo(area, "Prepare o acesso no Google", "Você faz esta preparação uma vez. Depois, autoriza o canal e escolhe os horários aqui na Esteira.");
  const guia = el("details", { class: "youtube-guia", open: !s.info.configurado },
    el("summary", { text: "Criar acesso no Google, passo a passo" }),
    el("ol", { class: "youtube-instrucoes" },
      el("li", {}, el("strong", { text: "Prepare para uso pessoal." }), " Entre com a conta Google que administra seu canal. A página abaixo cria o projeto e o cliente juntos. O modo Pessoal permite apenas a conta que o criou.",
        link("Criar acesso pessoal no Google", "https://console.cloud.google.com/auth/overview/personal")),
      el("li", {}, el("strong", { text: "Escolha App para computador e baixe o JSON." }), " Na página do Google, selecione Desktop app (App para computador), aceite os termos e continue. Na janela de cliente criado, clique em Download JSON antes de fechá-la."),
      el("li", {}, el("strong", { text: "Ative o acesso ao YouTube." }), " Selecione o projeto que acabou de criar e ative YouTube Data API v3.",
        link("Ativar API do YouTube", "https://console.cloud.google.com/apis/library/youtube.googleapis.com"))),
    el("details", { class: "youtube-ajuda" }, el("summary", { text: "Já tenho projeto ou preciso usar outras contas Google" }),
      el("p", { class: "pequeno", text: "Um projeto Externo ou Interno não pode ser convertido para Pessoal. Para continuar com Externo, siga os passos abaixo; para Pessoal, crie outro projeto pelo botão acima." }),
      el("ol", { class: "youtube-instrucoes" },
        el("li", {}, "Crie ou selecione o projeto, ative a API do YouTube e informe o nome do aplicativo e o e-mail de suporte.",
          link("Criar projeto no Google", "https://console.cloud.google.com/projectcreate"),
          link("Configurar aplicativo", "https://console.cloud.google.com/auth/branding")),
        el("li", {}, "Escolha Externo. Se estiver em Teste, adicione sua conta aos usuários de teste; a autorização pode vencer em sete dias.",
          link("Definir público do aplicativo", "https://console.cloud.google.com/auth/audience")),
        el("li", {}, "Crie um cliente App para computador e baixe o JSON na janela de cliente criado.",
          link("Criar cliente de computador", "https://console.cloud.google.com/auth/clients")))));
  area.append(guia);
  if (s.info.configurado) area.append(el("p", { class: "aviso", role: "status", text: "O acesso já está preparado. Você pode continuar ou importar outro arquivo abaixo." }));
  const arquivo = el("input", { type: "file", accept: ".json,application/json", "aria-describedby": "youtube-arquivo-ajuda" });
  const importar = botao("Importar arquivo do Google", async () => {
    const escolhido = arquivo.files?.[0];
    if (!escolhido) return falha(s, new Error("Selecione o JSON que você baixou do Google."));
    if (escolhido.size > 65536) return falha(s, new Error("Selecione apenas o pequeno JSON do cliente de computador."));
    s.acao = true;
    try {
      const enviar = (substituir = false) => api(`${url(s)}/youtube/configuracao${substituir ? "?substituir=true" : ""}`,
        { method: "PUT", body: escolhido, headers: { "Content-Type": "application/json" } });
      try { await enviar(); }
      catch (e) {
        if (e.dados?.codigo !== "substituir_configuracao") throw e;
        if (!(await confirmar("Trocar o acesso deste canal?", { ok: "Trocar arquivo", detalhe: "Depois será preciso autorizar e conferir novamente a conta do YouTube." }))) return;
        await enviar(true);
      }
      arquivo.value = ""; s.confirmado = false; s.erro = "";
      await buscar(s);
    } catch (e) { falha(s, e); }
    finally { s.acao = false; }
  });
  area.append(el("label", { class: "campo youtube-arquivo" }, "Arquivo do Google (.json)", arquivo),
    el("p", { class: "pequeno", id: "youtube-arquivo-ajuda", text: "Selecione o arquivo baixado. Ele fica neste computador, vinculado apenas a este canal." }), importar);
  const continuar = botao("Continuar para autorizar", () => avancar(s, 1));
  continuar.disabled = !s.info.configurado;
  acoes.append(continuar);
}

function linkGoogle(valor) {
  try { const u = new URL(valor); return u.protocol === "https:" && u.hostname === "accounts.google.com" && u.pathname.startsWith("/o/oauth2/") && !u.username && !u.password; }
  catch (_) { return false; }
}

function autorizar(s, area, acoes) {
  titulo(area, "Autorize e confira seu canal", "Sua senha é digitada somente na página do Google. Escolha a conta que administra o canal onde os cortes serão publicados.");
  const conexao = s.info.conexao || {};
  if (conexao.erro) area.append(el("p", { class: "aviso erro", role: "alert", text: conexao.erro }));
  if (conexao.em_andamento) {
    area.append(el("p", { role: "status", class: "linha-progresso" }, el("span", { class: "giro" }),
      conexao.url ? "Aguardando você concluir no Google…" : "Preparando a autorização…"));
    if (conexao.url && linkGoogle(conexao.url)) area.append(link("Abrir autorização do Google", conexao.url));
    else if (conexao.url) area.append(el("p", { class: "aviso erro", role: "alert", text: "O endereço recebido não é uma autorização oficial do Google. Feche e tente conectar novamente." }));
    area.append(el("p", { class: "pequeno", text: "Permita publicar e gerenciar vídeos e volte a esta janela. Ela acompanha a conexão automaticamente." }));
    return;
  }
  const perfil = s.info.perfil || {};
  if (s.info.verificado) {
    area.append(el("div", { class: "youtube-identidade" }, el("span", { class: "etiqueta ok", text: "Conexão verificada" }),
      el("strong", { text: perfil.titulo || s.canal.youtube?.nome || "Canal do YouTube" }),
      el("span", { text: perfil.handle || s.canal.youtube?.handle || "" })),
      el("p", { class: "pequeno", text: "Confira o nome acima. Os agendamentos deste canal da Esteira vão para essa conta do YouTube." }));
    if (s.info.pendente) area.append(el("p", { class: "aviso", text: s.info.perfil_atual?.id
      ? `A conexão atual (${s.info.perfil_atual.titulo || s.info.perfil_atual.handle || "canal anterior"}) continua ativa até você confirmar. Fechar esta janela mantém o destino atual.`
      : "O canal só será conectado após sua confirmação abaixo. Fechar esta janela mantém a autorização pendente." }));
    acoes.append(botao("Confirmar este canal", async () => {
      s.acao = true;
      try {
        if (s.info.pendente) {
          const r = await postar(`${url(s)}/youtube/confirmar`, { tentativa: s.info.tentativa, canal_remoto_id: perfil.id });
          s.info.pendente = false; s.info.conectado = true; s.info.perfil = r.perfil;
        }
        s.confirmado = true; avancar(s, 2); s.callbacks.aoMudar?.();
      } catch (e) { falha(s, e); }
      finally { s.acao = false; }
    }));
  } else if (s.info.conectado) {
    area.append(el("p", { text: "Já existe uma conexão salva. Confira se ela continua válida antes de avançar." }));
    acoes.append(botao("Verificar conexão salva", async () => {
      s.acao = true;
      try {
        const r = await postar(`${url(s)}/youtube/verificar`);
        s.info.verificado = r.verificado; s.info.perfil = r.perfil; s.info.conexao = {}; s.erro = "";
        desenhar(s); s.callbacks.aoMudar?.();
      } catch (e) { s.info.verificado = false; falha(s, e); }
      finally { s.acao = false; }
    }));
  }
  area.append(botao(s.info.conectado ? "Autorizar novamente no Google" : "Autorizar no Google", async () => {
    s.acao = true; s.confirmado = false; s.info.verificado = false; s.erro = "";
    try {
      await postar(`${url(s)}/youtube`);
      await buscar(s);
      s.callbacks.aoMudar?.();
    } catch (e) { falha(s, e); }
    finally { s.acao = false; }
  }, !s.info.verificado && !s.info.conectado));
  area.append(el("details", { class: "youtube-ajuda" }, el("summary", { text: "O Google recusou ou mostrou um aviso?" }),
    el("p", { class: "pequeno", text: "Confira o nome do aplicativo e o projeto que você criou. Em modo Teste, sua conta precisa estar na lista de usuários de teste. Se faltar uma permissão, autorize novamente e confira as opções exibidas pelo Google." }),
    link("Orientações oficiais do Google", "https://support.google.com/cloud/answer/15549945")));
}

function horarios(s, area, acoes) {
  if (!s.info.verificado || !s.confirmado) { s.passo = 1; return autorizar(s, area, acoes); }
  titulo(area, "Escolha os horários de publicação", "Esses horários serão usados nos próximos agendamentos. Seus cortes existentes continuam salvos.");
  area.append(el("p", { class: "pequeno", text: `Fuso configurado: ${s.info.fuso || "America/Sao_Paulo"}.` }));
  const campos = el("div", { class: "youtube-horarios" });
  s.horarios.forEach((hora, i) => {
    const entrada = el("input", { type: "time", value: hora, required: true });
    entrada.addEventListener("input", () => { s.horarios[i] = entrada.value; });
    campos.append(el("div", { class: "youtube-horario" }, el("label", { class: "campo" }, `Horário ${i + 1}`, entrada),
      el("button", { class: "botao pequeno", type: "button", "aria-label": `Remover horário ${i + 1}`, text: "Remover",
        onclick: () => { s.horarios.splice(i, 1); desenhar(s); } })));
  });
  area.append(campos, botao("Adicionar horário", () => { if (s.horarios.length < 12) { s.horarios.push("20:00"); desenhar(s); } }, false));
  const dias = el("fieldset", { class: "youtube-dias" }, el("legend", { text: "Dias de publicação" }));
  for (const [id, nome] of DIAS) {
    const entrada = el("input", { type: "checkbox", checked: s.dias.has(id) });
    entrada.addEventListener("change", () => { if (entrada.checked) s.dias.add(id); else s.dias.delete(id); });
    dias.append(el("label", { class: "marcar" }, entrada, nome));
  }
  area.append(dias);
  acoes.append(botao("Salvar horários e continuar", async () => {
    if (!s.horarios.length || s.horarios.some((h) => !/^([01]\d|2[0-3]):[0-5]\d$/.test(h)) || !s.dias.size)
      return falha(s, new Error("Escolha pelo menos um dia e um horário válido."));
    s.acao = true;
    try {
      const r = await gravar(`${url(s)}/agenda`, { horarios: s.horarios, dias: [...s.dias] });
      s.horarios = r.horarios; s.dias = new Set(r.dias); s.agendaSalva = true;
      avancar(s, 3); s.callbacks.aoMudar?.();
    } catch (e) { falha(s, e); }
    finally { s.acao = false; }
  }));
}

function pronto(s, area, acoes) {
  titulo(area, "Conexão e horários preparados", `${s.info.perfil?.titulo || s.canal.nome} · ${(s.horarios || []).join(", ")} · ${s.info.fuso}`);
  area.append(el("p", { class: "aviso", text: s.info.revisao_obrigatoria
    ? "Agora revise os cortes e aprove os que deseja agendar. Após a aprovação, a Esteira envia e o YouTube publica nos horários definidos."
    : "Este canal já está configurado para agendar sem revisão. Os próximos cortes seguem essa escolha; acompanhe os resultados em Agendados." }),
    el("p", { class: "pequeno", text: "A configuração foi conferida sem enviar vídeos. Acompanhe as permissões, cotas e eventuais restrições na sua conta do YouTube." }),
    link("Entender as cotas do YouTube", "https://developers.google.com/youtube/data/guides/quota_and_compliance_audits"));
  acoes.append(botao(s.info.revisao_obrigatoria ? "Ver cortes para revisar" : "Ver agenda do canal", () => {
    estado.canalId = s.canal.id; guardarPreferencia("canal", s.canal.id);
    $("#dialogo-youtube").close();
    location.hash = s.info.revisao_obrigatoria ? "#/painel" : "#/agendados";
    s.callbacks.aoConectar?.(); avisar("Conexão e horários preparados.", "ok");
  }));
}
