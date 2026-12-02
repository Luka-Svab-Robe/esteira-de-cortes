"""A nova aba APIs abre o assistente por canal e preserva o formulário durante atualizações."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_erros_edicao import Handler

ROOT = Path(__file__).resolve().parents[1]


def testar():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            navegador = pw.chromium.launch()
            pagina = navegador.new_page(viewport={"width": 360, "height": 900})
            erros, pedidos = [], []
            pagina.on("pageerror", lambda e: erros.append(str(e)))
            pagina.route("**/teste-apis", lambda r: r.fulfill(content_type="text/html", body='''
              <meta name="viewport" content="width=device-width,initial-scale=1">
              <link rel="stylesheet" href="/painel/static/estilo.css">
              <div id="apis-resumo"></div><div id="apis-app"></div><div id="apis-canais"></div>
              <div id="apis-instagram-app"></div><div id="apis-instagram-canais"></div>
              <dialog class="dialogo largo" id="dialogo-youtube"><div id="youtube-corpo"></div></dialog><div id="toast"></div>'''))
            dados = {"app": {"configurado": False, "erro": ""}, "pode_editar_app": True, "pronto": False,
                     "canais": [{"id": "ana", "nome": "Canal Ana", "conectado": False,
                                 "app_configurado": True, "origem_app": "canal",
                                 "instagram": {"configurado": False, "conectado": False, "username": "", "erro": ""}}]}

            def api(route):
                pedidos.append((route.request.method, route.request.url))
                if route.request.url.endswith("/api/apis/youtube"):
                    resposta = dados
                elif route.request.url.endswith("/api/canais/ana/youtube/configuracao"):
                    resposta = {"configurado": True, "conectado": False, "perfil": {}, "conexao": {},
                                "horarios": ["20:00"], "dias": ["seg"]}
                else:
                    raise AssertionError(route.request.url)
                route.fulfill(content_type="application/json", body=json.dumps(resposta))

            pagina.route("**/api/**", api)
            pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-apis")
            pagina.evaluate('''async () => {
              const {estado}=await import('/painel/static/js/estado.js');
              estado.sessao={usuario:{id:7}}; estado.canalId='ana';
              estado.dados={canais:[{id:'ana',nome:'Canal Ana',youtube:{},horarios:['20:00'],dias:['seg']}]};
              window.apis=await import('/painel/static/js/apis.js'); await apis.renderApis();
            }''')
            assert pagina.get_by_role("heading", name="App da Meta (Instagram)", exact=True).is_visible()
            assert pagina.get_by_text("Passo a passo na Meta", exact=True).is_visible()
            assert pagina.get_by_role("link", name="Abrir o Explorador da Graph API").get_attribute("rel") == "noopener noreferrer"
            assert pagina.get_by_role("button", name="Conectar Instagram", exact=True).is_enabled()
            conectar = pagina.get_by_role("button", name="Conectar YouTube", exact=True)
            assert conectar.is_enabled(), "cliente próprio do canal foi bloqueado por falta de app global"
            conectar.click()
            pagina.get_by_role("heading", name="Prepare o acesso no Google", exact=True).wait_for()
            pagina.evaluate("() => document.querySelector('#dialogo-youtube').close()")
            pagina.get_by_label("ID do cliente", exact=True).fill("rascunho-do-id")
            pagina.get_by_label("Segredo do cliente", exact=True).fill("segredo-sintetico-local")
            dados.update(pronto=True)
            dados["canais"][0]["conectado"] = True
            dados["canais"][0]["instagram"] = {"configurado": True, "conectado": True, "username": "ana.cortes", "erro": ""}
            pagina.evaluate("() => apis.atualizarApis()")
            assert "pronto" in pagina.locator("#apis-resumo").inner_text()
            assert "@ana.cortes" in pagina.locator("#apis-instagram-canais").inner_text()
            assert pagina.get_by_role("button", name="Reconectar Instagram", exact=True).is_visible()
            assert pagina.get_by_label("ID do cliente", exact=True).input_value() == "rascunho-do-id"
            assert pagina.get_by_label("Segredo do cliente", exact=True).input_value() == "segredo-sintetico-local"
            assert all(metodo == "GET" for metodo, _ in pedidos), pedidos
            assert not erros, erros
            navegador.close()
    finally:
        servidor.shutdown()
        servidor.server_close()


if __name__ == "__main__":
    testar()
    print("OK: aba APIs usa assistente por canal, mostra o passo a passo do Instagram e preserva rascunhos sem publicar.")
