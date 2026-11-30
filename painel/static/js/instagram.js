/* Assistente local: a autorização acontece na Meta, sem senha ou token no armazenamento do navegador. */
import { $, api, comCarregando, el, gravar, postar } from "./base.js";
import { estado } from "./estado.js";

const DIAS = [["seg", "Segunda"], ["ter", "Terça"], ["qua", "Quarta"], ["qui", "Quinta"], ["sex", "Sexta"], ["sab", "Sábado"], ["dom", "Domingo"]];
let atual;
const dono = () => estado.sessao?.usuario?.id || "local";
const url = s => `/api/canais/${encodeURIComponent(s.canal.id)}/instagram`;
const ativa = s => atual === s && s.usuario === dono() && $("#dialogo-instagram")?.open;
const link = (nome, href) => el("a", { class: "botao pequeno", href, target: "_blank", rel: "noopener noreferrer", text: nome });

export async function abrirInstagram(canal, aoMudar = () => {}) {
  let dialogo = $("#dialogo-instagram");
  if (!dialogo) {
    dialogo = el("dialog", { class: "dialogo largo", id: "dialogo-instagram", "aria-labelledby": "instagram-titulo" },
      el("h2", { class: "titulo-gta", id: "instagram-titulo", text: "Conectar Instagram" }), el("div", { id: "instagram-corpo" }),
      el("div", { class: "acoes" }, el("button", { class: "botao", type: "button", text: "Fechar", onclick: () => dialogo.close() })));
    dialogo.addEventListener("close", () => {
      if (!dialogo.open) { atual = null; $("#instagram-corpo").replaceChildren(); }
    });
    document.body.append(dialogo);
  }
  if (!dialogo.open) dialogo.showModal();
  const s = atual = { canal, usuario: dono(), aoMudar, passo: 0, erro: "", ocupado: false };
  $("#instagram-corpo").replaceChildren(el("p", { role: "status", text: "Conferindo o Instagram deste canal…" }));
  try {
    s.info = await api(`${url(s)}/configuracao`);
    if (!ativa(s)) return;
    s.horarios = (s.info.horarios || ["20:00"]).join(", ");
    s.dias = new Set(s.info.dias || DIAS.map(([d]) => d));
    s.fuso = s.info.fuso || "America/Sao_Paulo";
    s.passo = s.info.configurado ? 1 : 0;
    desenhar(s);
  } catch (e) {
    if (ativa(s)) $("#instagram-corpo").replaceChildren(el("p", { class: "aviso erro", role: "alert", text: e.message }),
      botao(s, "Tentar carregar novamente", () => abrirInstagram(canal, aoMudar)));
  }
}

function botao(s, nome, acao, principal = true) {
  const b = el("button", { class: `botao ${principal ? "cta" : ""}`, type: "button", text: nome });
  b.addEventListener("click", () => {
    if (s.ocupado || !ativa(s)) return;
    s.ocupado = true;
    comCarregando(b, "Aguarde…", async () => {
      try { await acao(); }
      catch (e) {
        if (ativa(s)) {
          s.erro = e.message;
          const erro = $("#instagram-erro");
          erro.textContent = s.erro; erro.hidden = false; erro.focus();
        }
      } finally { s.ocupado = false; }
    });
  });
  return b;
}

function avancar(s, passo) { s.passo = passo; s.erro = ""; desenhar(s); }

function desenhar(s) {
  if (!ativa(s)) return;
  const area = el("div", { class: "youtube-etapa" });
  const acoes = el("div", { class: "acoes youtube-acoes" });
  const etapas = el("ol", { class: "youtube-passos", "aria-label": "Etapas da conexão com Instagram" },
    ["Preparar", "Conectar", "Horários", "Pronto"].map((nome, i) => el("li", { class: i === s.passo ? "atual" : i < s.passo ? "feito" : "", "aria-current": i === s.passo ? "step" : null },
      el("span", { class: "youtube-numero", text: String(i + 1) }), el("span", { text: nome }))));
  if (s.passo === 0) preparar(s, area, acoes);
  else if (s.passo === 1) conectar(s, area, acoes);
  else if (s.passo === 2) horarios(s, area, acoes);
  else pronto(s, area, acoes);
  if (s.passo > 0) acoes.prepend(botao(s, "Voltar", () => avancar(s, s.passo - 1), false));
  $("#instagram-corpo").replaceChildren(el("div", { class: "youtube-wizard", "data-canal": s.canal.id },
    el("p", { class: "youtube-destino", text: `Instagram de ${s.canal.nome}` }), etapas,
    el("p", { id: "instagram-erro", class: "aviso erro", role: "alert", tabindex: "-1", hidden: !s.erro, text: s.erro }), area, acoes));
  area.querySelector("h3")?.focus({ preventScroll: true });
}

function titulo(area, texto, apoio) {
  area.append(el("h3", { tabindex: "-1", text: texto }), el("p", { class: "pequeno", text: apoio }));
}

function preparar(s, area, acoes) {
  titulo(area, "Prepare o acesso na Meta", "Você faz esta preparação uma vez. Use um Instagram profissional (Criador ou Empresa) vinculado a uma Página do Facebook.");
  area.append(el("details", { class: "youtube-guia", open: !s.info.configurado },
    el("summary", { text: "Preparar Instagram e aplicativo, passo a passo" }),
    el("ol", { class: "youtube-instrucoes" },
      el("li", {}, "No Instagram, confira se a conta é profissional. No Facebook, vincule essa conta a uma Página que você administra.",
        link("Guia oficial de preparação", "https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-facebook-login/business-login-for-instagram")),
      el("li", {}, "Crie ou selecione seu aplicativo na Meta e habilite Instagram com Facebook Login for Business. Para uso próprio, adicione sua conta aos papéis do aplicativo; atender contas de outras pessoas exige a liberação correspondente da Meta.",
        link("Abrir aplicativos Meta", "https://developers.facebook.com/apps/")),
      el("li", {}, "Habilite as permissões instagram_basic, instagram_content_publish, pages_show_list e pages_read_engagement. Copie o ID e o segredo do seu aplicativo. Na próxima etapa, gere um token de usuário no Explorador da Graph API da Meta.")),
    el("p", { class: "pequeno", text: "A autorização usa a conta que administra a Página. O destino dos vídeos continua sendo o Instagram." })));
  const id = el("input", { type: "text", inputmode: "numeric", autocomplete: "off", value: s.info.app_id || "" });
  const segredo = el("input", { type: "password", name: "meta-app-secret", autocomplete: "off", maxlength: 512,
    spellcheck: "false", "data-lpignore": "true", "data-1p-ignore": "true", "aria-describedby": "instagram-chave-info" });
  const chaveInfo = el("p", { class: "pequeno", id: "instagram-chave-info", role: "status" });
  const informarChave = () => {
    chaveInfo.textContent = segredo.value
      ? `Chave nova colada: ${segredo.value.length} caracteres. Confira se copiou a Chave Secreta do Aplicativo completa na Meta. Ela será validada antes de salvar.`
      : s.info.configurado ? "Nenhuma chave nova colada. Ao salvar, a Esteira vai conferir a chave já cadastrada na Meta."
        : "Cole a Chave Secreta do Aplicativo de Configurações do app → Básico na Meta.";
  };
  segredo.addEventListener("input", informarChave);
  informarChave();
  const mostrarChave = el("button", { class: "botao pequeno", type: "button", text: "Mostrar chave colada", "aria-pressed": "false" });
  mostrarChave.addEventListener("click", () => {
    const mostrar = segredo.type === "password";
    segredo.type = mostrar ? "text" : "password";
    mostrarChave.textContent = mostrar ? "Ocultar chave colada" : "Mostrar chave colada";
    mostrarChave.setAttribute("aria-pressed", String(mostrar));
  });
  const config = el("input", { type: "text", inputmode: "numeric", autocomplete: "off", value: s.info.config_id || "" });
  area.append(el("label", { class: "campo" }, "ID do aplicativo Meta", id),
    el("label", { class: "campo" }, "Segredo do aplicativo Meta", segredo),
    chaveInfo, mostrarChave,
    el("p", { class: "pequeno", text: s.info.configurado ? "Deixe o segredo vazio para manter o atual. Ele fica somente neste computador." : "Use o segredo do seu aplicativo; nunca sua senha do Facebook ou Instagram." }),
    el("details", {}, el("summary", { text: "Já tenho uma configuração de Facebook Login for Business" }),
      el("label", { class: "campo" }, "ID da configuração (opcional)", config)));
  acoes.append(botao(s, "Salvar acesso e continuar", async () => {
    const corpo = { app_id: id.value.trim(), config_id: config.value.trim() };
    if (segredo.value) corpo.app_secret = segredo.value;
    let info;
    try { info = await gravar(`${url(s)}/configuracao`, corpo); }
    finally {
      segredo.value = ""; segredo.type = "password"; informarChave();
      mostrarChave.textContent = "Mostrar chave colada"; mostrarChave.setAttribute("aria-pressed", "false");
    }
    if (!ativa(s)) return;
    s.info = { ...s.info, ...info, configurado: true }; avancar(s, 1);
  }));
}

function conectar(s, area, acoes) {
  titulo(area, "Conecte e confirme seu Instagram", "Para conectar sua própria conta, gere um token de usuário na ferramenta oficial da Meta. Sua conta precisa ter um papel no aplicativo, como administrador, desenvolvedor ou testador.");
  area.append(link("Abrir ferramenta de tokens da Meta", "https://developers.facebook.com/tools/explorer/"),
    el("ol", { class: "youtube-instrucoes" },
      el("li", {}, `Em Aplicativo Meta (Meta App), selecione o mesmo aplicativo cadastrado aqui${s.info.app_id ? `: ${s.info.app_id}` : "."}`),
      el("li", {}, "Em Usuário ou Página (User or Page), escolha Obter token de acesso do usuário (Get User Access Token)."),
      el("li", {}, "Em Permissões, adicione instagram_basic, instagram_content_publish, pages_show_list e pages_read_engagement."),
      el("li", {}, "Clique em Gerar token de acesso (Generate Access Token), autorize a Página vinculada ao Instagram e copie o token para o campo abaixo.")),
    el("p", { class: "pequeno", text: "Essa ferramenta serve à configuração e aos testes do seu próprio aplicativo. Conectar contas de terceiros exige as liberações correspondentes da Meta. Não é necessário cadastrar uma URL do Facebook como retorno para este passo." }));
  const token = el("input", { type: "password", autocomplete: "off", spellcheck: "false", maxlength: 16384 });
  area.append(el("label", { class: "campo" }, "Token de usuário da Meta", token),
    el("p", { class: "pequeno", text: "Cole somente aqui; não envie o token pelo chat. O painel confere o aplicativo e as permissões, e apaga este campo após a tentativa. Sua senha do Facebook ou Instagram nunca é solicitada." }),
    botao(s, "Conferir perfis", async () => {
      let resposta;
      try { resposta = await postar(`${url(s)}/token`, { token: token.value.trim() }); }
      finally { token.value = ""; }
      if (!ativa(s)) return;
      s.info = { ...s.info, ...resposta }; desenhar(s);
    }));
  for (const perfil of s.info.pendente ? s.info.perfis || [] : []) {
    area.append(el("div", { class: "aviso" }, el("strong", { text: `@${perfil.username} · ${perfil.nome || ""}` }),
      botao(s, `Confirmar @${perfil.username}`, async () => {
        const resposta = await postar(`${url(s)}/confirmar`, { tentativa: s.info.tentativa, perfil_id: perfil.id });
        if (!ativa(s)) return;
        s.info = { ...s.info, ...resposta, conectado: true, pendente: false }; avancar(s, 2);
      })));
  }
  if (s.info.conectado && !s.info.pendente) {
    area.append(el("p", { class: "aviso", text: `Perfil conectado: @${s.info.perfil?.username || ""}` }));
    acoes.append(botao(s, "Verificar conexão e continuar", async () => {
      const resposta = await postar(`${url(s)}/verificar`);
      if (!ativa(s)) return;
      s.info = { ...s.info, ...resposta }; avancar(s, 2);
    }));
  }
}

function horarios(s, area, acoes) {
  titulo(area, "Escolha os horários dos Reels", "A agenda do Instagram é independente da agenda do YouTube. O computador e o painel precisam estar ligados e com internet no horário.");
  const horas = el("input", { type: "text", value: s.horarios, oninput: e => { s.horarios = e.target.value; } });
  const fuso = el("input", { type: "text", value: s.fuso, oninput: e => { s.fuso = e.target.value; } });
  area.append(el("label", { class: "campo" }, "Horários do Instagram", horas),
    el("p", { class: "pequeno", text: "Separe por vírgula, por exemplo: 12:00, 20:00. Um Reel por horário livre." }),
    el("label", { class: "campo" }, "Fuso horário do Instagram", fuso),
    el("fieldset", { class: "dias" }, el("legend", { text: "Dias da semana" }), DIAS.map(([id, nome]) =>
      el("label", { class: "marcar" }, el("input", { type: "checkbox", checked: s.dias.has(id), onchange: e => {
        if (e.target.checked) s.dias.add(id); else s.dias.delete(id);
      } }), nome))),
    botao(s, "Copiar horários do YouTube", () => {
      s.horarios = (s.canal.horarios || ["20:00"]).join(", "); s.dias = new Set(s.canal.dias || DIAS.map(([id]) => id)); desenhar(s);
    }, false));
  acoes.append(botao(s, "Salvar horários e continuar", async () => {
    await gravar(`${url(s)}/agenda`, { horarios: s.horarios.split(",").map(h => h.trim()).filter(Boolean), dias: [...s.dias], fuso: s.fuso.trim() });
    if (!ativa(s)) return;
    avancar(s, 3); s.aoMudar();
  }));
}

function pronto(s, area, acoes) {
  titulo(area, "Instagram preparado", `Perfil confirmado: @${s.info.perfil?.username || ""}. Horários: ${s.horarios} (${s.fuso}).`);
  area.append(el("p", { class: "aviso", text: "Agora selecione Instagram nos cortes, confira a legenda e use Aprovar e agendar. Conectar o perfil não publica vídeos nem inclui cortes antigos na fila." }),
    el("p", { class: "pequeno", text: "Se a autorização vencer ou for revogada pela Meta, volte aqui para reconectar. A agenda local retoma sem repetir publicações confirmadas." }));
  acoes.append(botao(s, "Voltar ao painel", () => { $("#dialogo-instagram").close(); s.aoMudar(); }));
}
