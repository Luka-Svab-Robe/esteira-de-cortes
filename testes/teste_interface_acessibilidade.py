"""Auditoria de acessibilidade das telas principais, com dados e APIs sintéticos.

Para cada controle visível (botão, campo, seleção, link, resumo de <details>): nome acessível, alcance por teclado
e área de toque mínima de 24×24 px (WCAG 2.2, critério 2.5.8), em 360 e 1280 px de largura.
"""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_erros_edicao import Handler
from teste_interface_conferencia import responder_agente

ROOT = Path(__file__).resolve().parents[1]

AUDITORIA = """() => {
  const problemas = [];
  const texto = (s) => (s || '').replace(/\\s+/g, ' ').trim();
  const rotulos = (el) => texto([...(el.labels || [])].map((l) => l.textContent).join(' '));
  const referencias = (el) => texto((el.getAttribute('aria-labelledby') || '').split(/\\s+/)
    .map((id) => document.getElementById(id)?.textContent || '').join(' '));
  for (const el of document.querySelectorAll('button, input:not([type=hidden]), textarea, select, a[href], summary')) {
    const caixa = el.getBoundingClientRect();
    if (!caixa.width || !caixa.height || getComputedStyle(el).visibility === 'hidden') continue;
    const campo = ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName);
    const nome = texto(el.getAttribute('aria-label')) || referencias(el) || rotulos(el) || texto(el.getAttribute('title'))
      || (campo ? '' : texto(el.textContent || el.value));
    const resumo = el.outerHTML.slice(0, 110);
    if (!nome) problemas.push(`sem nome: ${resumo}`);
    if (el.tabIndex < 0 && !el.disabled) problemas.push(`fora do teclado: ${resumo}`);
    const alvo = el.tagName === 'INPUT' && ['checkbox', 'radio'].includes(el.type) && el.closest('label')
      ? el.closest('label').getBoundingClientRect() : caixa;
    // exceção do critério: link no meio de uma linha de texto
    const embutido = el.tagName === 'A' && el.parentElement && texto(el.parentElement.textContent) !== texto(el.textContent);
    if (!embutido && (alvo.width < 24 || alvo.height < 24)) problemas.push(`alvo pequeno ${Math.round(alvo.width)}x${Math.round(alvo.height)}: ${resumo}`);
  }
  return problemas;
}"""

PAGINA = """<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="/painel/static/estilo.css">
<main><span id="qtd-fontes"></span><div id="integrar-fonte"></div><div id="lista-fontes"></div>
<div id="lista-projetos"></div><span id="qtd-projetos"></span><a id="link-agendados" href="#/agendados">Agendados</a>
<div id="agendados"></div><div id="vitrine"></div></main><div id="toast"></div>"""

FONTE = {"nome": "Criador", "url": "https://kick.com/criador", "plataforma": "kick", "tipo": "autorizado",
         "autorizacao": "e-mail", "monitorar": True,
         "situacao": {"estado": "atencao", "motivo": "so_endereco", "mensagem": "Reconhecido só pelo endereço."}}
SHORT = {"indice": 1, "titulo": "Título", "descricao": "Descrição", "tags": ["a"], "selecionado": True,
         "gancho": "Gancho", "video": "/video.mp4", "duracao": 30, "destinos": ["youtube"],
         "contexto": {"url": "https://www.youtube.com/watch?v=abc&t=3685s", "a_partir_de": 3685, "inicio_na_live": 3700}}
AGENDA = {"agendados": [{"projeto": "c/live", "indice": 1, "titulo": "Vídeo 1", "quando": "2099-01-01T10:00:00Z",
                         "url": "https://youtube.com/shorts/x", "corrigivel": True, "versao_previa": "v1",
                         "descricao": "Desc", "tags": ["a"]}],
          "publicados": [], "retirados": [], "fila": [], "horarios": ["20:00"], "instagram": [],
          "vigilancia": {"atrasada": False}, "vigia_independente": {"ativa": False}}


CRITERIOS = {"contexto": "Contexto do trecho", "fidelidade": "Fidelidade da fala e do gancho",
             "direitos": "Permissão e música", "legibilidade": "Legibilidade e sincronismo da legenda",
             "enquadramento": "Enquadramento", "audio": "Clareza do áudio"}
REVISAO = {"nivel": "aviso", "criterios": CRITERIOS, "versao_previa": "v1", "editavel": True,
           "shorts": [{"indice": 1, "nivel": "aviso", "itens": [{"nivel": "aviso", "texto": "Confira o áudio."}],
                       "versao": "s1", "video": "/video.mp4",
                       "revisao_humana": {"estado": "nao_registrada", "itens": {}, "motivo": ""}}]}


def responder(route):
    if responder_agente(route):
        return
    url = route.request.url
    corpo = REVISAO if url.endswith("/revisao") else [] if url.endswith("/api/conexoes") else AGENDA
    route.fulfill(content_type="application/json", body=json.dumps(corpo))


def montar(pagina, cenario):
    pagina.evaluate("""async ({cenario, fonte, short}) => {
      const {estado} = await import('/painel/static/js/estado.js');
      estado.sessao = {usuario: {id: 1}};
      const projeto = (situacao) => ({id: 'c/live', canal: 'c', estado: situacao, estado_texto: situacao, etapa: 3,
        versao_previa: 'v1', shorts: [{...short, youtube: situacao === 'agendado' ? {id: 'x', publicar_em: '2099-01-01T10:00:00Z',
        url: 'https://youtube.com/shorts/x'} : null}], live: {titulo: 'Live'}, fonte: {nome: 'Criador'},
        criado_em: '2026-11-28', progresso: {pct: 100}});
      const p = projeto(cenario === 'agendado' ? 'agendado' : 'pendente_revisao');
      estado.canalId = 'c'; estado.aba = cenario === 'agenda' ? 'agendados' : 'painel';
      estado.dados = {projetos: cenario === 'fontes' || cenario === 'agenda' ? [] : [p], envios: [],
        canais: [{id: 'c', nome: 'Canal', fontes: [fonte], trilhas: [{nome: 'musica.mp3'}]}]};
      if (cenario === 'servicos') {
        const m = await import('/painel/static/js/servicos.js'); await m.renderServicos();
      } else if (cenario === 'fontes') {
        const m = await import('/painel/static/js/fontes.js');
        m.ligarFontes({aoMudar: async () => {}}); m.renderFontes(true);
      } else if (cenario === 'agenda') {
        const m = await import('/painel/static/js/agendados.js'); await m.renderAgendados(true);
      } else {
        estado.abertos.set(p.id, ['revisao', 'publicar'].includes(cenario) ? cenario : 'textos');
        const ui = await import('/painel/static/js/projetos.js'); ui.renderProjetos();
      }
    }""", {"cenario": cenario, "fonte": FONTE, "short": SHORT})


def preparar_cenario(pagina, cenario):
    if cenario == "fontes":
        pagina.get_by_role("button", name="Conferir identidade").wait_for()
    elif cenario == "agenda":
        pagina.get_by_role("button", name="Ativar vigia com o painel fechado").wait_for()
        pagina.get_by_text("✎ Corrigir textos").click()
    elif cenario == "servicos":
        pagina.locator("#vitrine > *").first.wait_for(state="attached")
        pagina.wait_for_timeout(300)
    elif cenario == "revisao":
        pagina.locator(".revisao").wait_for(state="attached")
        pagina.wait_for_timeout(300)
        link = pagina.get_by_role("link", name="Ver o contexto na live (a partir de 01:01:25)")
        assert link.get_attribute("href") == "https://www.youtube.com/watch?v=abc&t=3685s"
        assert "começa em 01:01:40" in pagina.locator(".item-revisao").inner_text()
    elif cenario == "publicar":
        pagina.locator(".etapa-texto").wait_for(state="attached")
        pagina.wait_for_timeout(300)
    else:
        pagina.locator(".short").first.wait_for(state="attached")
        pagina.wait_for_timeout(300)
        for resumo in pagina.locator("details > summary").all():
            resumo.click()


def testar():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=servidor.serve_forever, daemon=True).start()
    achados = {}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for cenario in ("fontes", "textos", "revisao", "publicar", "agenda", "servicos"):
                for largura in (360, 1280):
                    pagina = browser.new_page(viewport={"width": largura, "height": 900})
                    erros = []
                    pagina.on("pageerror", lambda e: erros.append(str(e)))
                    pagina.route("**/teste-a11y", lambda r: r.fulfill(content_type="text/html", body=PAGINA))
                    pagina.route("**/video.mp4*", lambda r: r.fulfill(status=204, body=""))
                    pagina.route("**/api/**", responder)
                    pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-a11y")
                    montar(pagina, cenario)
                    preparar_cenario(pagina, cenario)
                    problemas = pagina.evaluate(AUDITORIA)
                    assert pagina.evaluate("() => document.documentElement.scrollWidth <= innerWidth"), (cenario, largura)
                    assert not erros, erros
                    if problemas:
                        achados[f"{cenario}@{largura}"] = problemas
                    pagina.close()
            browser.close()
    finally:
        servidor.shutdown()
        servidor.server_close()
    assert not achados, json.dumps(achados, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    testar()
    print("OK: fontes, textos, revisão, publicar, agenda (com correção aberta) e serviços sem controles sem nome, fora do teclado ou pequenos demais.")
