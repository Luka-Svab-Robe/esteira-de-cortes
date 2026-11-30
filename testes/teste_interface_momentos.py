"""Momentos preservam campos crus e não perdem alterações feitas durante o salvamento."""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json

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
            page.route("**/teste-momentos", lambda r: r.fulfill(content_type="text/html", body="""
              <link rel="stylesheet" href="/painel/static/estilo.css">
              <div id="lista-projetos"></div><span id="qtd-projetos"></span>
              <a id="link-agendados"></a><div id="toast"></div>"""))
            versao = ["v1"]
            pendentes = []
            pedidos = []
            def momentos(route):
                if route.request.method == "PUT":
                    pedidos.append(route.request.post_data_json)
                    pendentes.append(route)
                    return
                route.fulfill(content_type="application/json", body=json.dumps({
                    "versao_previa": versao[0], "editavel": True, "candidatos": [],
                    "limites": {"duracao_min": 20, "duracao_max": 58, "maximo": 3},
                    "cortes": [{"inicio": 60 if versao[0] == "v1" else 120, "fim": 150,
                                "gancho": "Original", "titulo": "Título"}]}))
            page.route("**/api/**/momentos", momentos)
            page.goto(f"http://127.0.0.1:{server.server_port}/teste-momentos")
            def montar():
                preparar(page)
                page.locator('[data-etapa="momentos"]').click()
            montar()
            inicio = page.get_by_label("Começo", exact=True)
            gancho = page.get_by_label("Gancho", exact=True)
            inicio.fill("1:02.5")
            gancho.fill("Gancho ainda não salvo")
            page.locator('[data-etapa="textos"]').click()
            page.locator('[data-etapa="momentos"]').click()
            assert inicio.input_value() == "1:02.5", "navegação perdeu o tempo digitado"
            page.reload()
            montar()
            assert gancho.input_value() == "Gancho ainda não salvo", "recarga perdeu momentos"
            versao[0] = "v2"
            page.reload()
            montar()
            assert inicio.input_value() == "2:00", "momento de outra versão aplicado silenciosamente"
            page.get_by_role("button", name="Recuperar momentos para conferir", exact=True).click()
            assert inicio.input_value() == "1:02.5"
            page.get_by_role("button", name="Salvar momentos", exact=False).click()
            gancho.fill("Gancho posterior ao envio")
            assert pendentes
            pendentes.pop().fulfill(content_type="application/json", body='{"ok":true}')
            page.wait_for_function("document.querySelector('#toast').textContent.includes('Momentos salvos')")
            assert pedidos[-1]["cortes"][0]["inicio"] == 62.5
            assert pedidos[-1]["versao_previa"] == "v2"
            page.reload()
            montar()
            assert gancho.input_value() == "Gancho posterior ao envio", "resposta apagou momento posterior"
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    testar()
    print("OK: momentos preservados entre navegação, recarga e envio.")
