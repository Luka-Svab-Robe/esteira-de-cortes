"""Etapa Revisão sem checklist: mostra a checagem automática e os textos; aprovar continua manual no painel."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_erros_edicao import Handler
from teste_interface_rascunhos import preparar

ROOT = Path(__file__).resolve().parents[1]


def testar():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 360, "height": 900})
            page.route("**/teste-ui", lambda r: r.fulfill(content_type="text/html", body="""
              <meta name="viewport" content="width=device-width,initial-scale=1">
              <link rel="stylesheet" href="/painel/static/estilo.css">
              <div id="lista-projetos"></div><span id="qtd-projetos"></span>
              <a id="link-agendados"></a><div id="toast"></div>
            """))

            def api(route):
                # rotas do agente de revisão e da revisão automatizada (leitura): respostas vazias
                if route.request.method == "GET" and route.request.url.endswith("/revisao/agente"):
                    return route.fulfill(content_type="application/json", body=json.dumps({"mensagens": []}))
                if route.request.method == "GET" and route.request.url.endswith("/revisao/automatica"):
                    return route.fulfill(content_type="application/json", body=json.dumps(
                        {"feito_em": None, "analise": [], "ia": {"usada": False, "motivo": ""}, "desatualizada": False}))
                assert route.request.method == "GET" and route.request.url.endswith("/b/live/revisao"), "A revisão fez outra chamada"
                route.fulfill(content_type="application/json", body=json.dumps({
                    "nivel": "aviso", "versao_previa": "previa-1", "editavel": True,
                    "shorts": [{"indice": 1, "nivel": "aviso", "versao": "short-1",
                                "itens": [{"nivel": "aviso", "texto": "Música fora do acervo original: confirme a licença."}]}]}))

            page.route("**/api/**", api)
            page.goto(f"http://127.0.0.1:{server.server_port}/teste-ui")
            preparar(page)
            page.evaluate("""() => { p.versao_previa='previa-1'; estado.abertos.set(p.id,'revisao');
              p.atualizado_em='2'; ui.renderProjetos(); }""")
            page.get_by_text("Música fora do acervo original: confirme a licença.").wait_for(timeout=4000)
            assert page.get_by_text("Conferência humana").count() == 0, "A conferência por checklist voltou"
            assert page.get_by_role("button", name="Salvar conferência").count() == 0, "O botão de conferência voltou"
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    testar()
    print("OK: revisão sem checklist; a checagem automática aparece em 360 px.")
