"""Rascunho de ajustes do vídeo: navegação, recarga, versão e resposta do servidor."""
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
            page.route("**/teste-video", lambda r: r.fulfill(content_type="text/html", body="""
              <link rel="stylesheet" href="/painel/static/estilo.css">
              <div id="lista-projetos"></div><span id="qtd-projetos"></span>
              <a id="link-agendados"></a><div id="toast"></div>"""))
            page.route("**/video-*.mp4*", lambda r: r.fulfill(status=204, body=""))
            pedidos = []
            aceitar = [False]
            pendentes = []

            def refazer(route):
                pedidos.append(route.request.post_data_json)
                if aceitar[0] is None:
                    pendentes.append(route)
                    return
                route.fulfill(status=200 if aceitar[0] else 409, content_type="application/json",
                    body=json.dumps({"ok": True} if aceitar[0] else {"detail": {"mensagem": "Falha sintética"}}))

            page.route("**/api/**/refazer", refazer)
            page.goto(f"http://127.0.0.1:{server.server_port}/teste-video")
            preparar(page)
            page.get_by_text("Mudar o vídeo deste Short", exact=False).click()
            gancho = page.get_by_label("Gancho (texto grande no topo)", exact=True)
            gancho.fill("Gancho em edição")
            page.get_by_label("Ajuste do começo em segundos").fill("-1.5")
            page.get_by_label("Música", exact=True).select_option("musica-b.mp3")
            page.locator('[data-etapa="editar"]').click()
            page.locator('[data-etapa="textos"]').click()
            assert gancho.input_value() == "Gancho em edição", "trocar etapa perdeu o gancho"
            assert page.get_by_label("Ajuste do começo em segundos").input_value() == "-1.5"
            assert page.get_by_label("Música", exact=True).input_value() == "musica-b.mp3"
            page.reload()
            preparar(page)
            assert gancho.input_value() == "Gancho em edição", "recarga perdeu ajustes do vídeo"
            page.get_by_role("button", name="Refazer o vídeo", exact=False).click()
            page.wait_for_function("document.querySelector('#toast').textContent.includes('Falha sintética')")
            page.reload()
            preparar(page)
            assert gancho.input_value() == "Gancho em edição", "erro apagou rascunho"
            page.evaluate("""() => { p.shorts[0].video='/video-v2.mp4'; p.versao_previa='nova'; ui.renderProjetos(); }""")
            assert "video-v2.mp4" in page.locator("video").get_attribute("src")
            assert page.get_by_role("button", name="Refazer o vídeo", exact=False).is_disabled()
            page.get_by_role("button", name="Conferir na nova prévia", exact=True).click()
            page.get_by_role("button", name="Recuperar ajustes para conferir", exact=True).click()
            assert gancho.input_value() == "Gancho em edição"
            aceitar[0] = True
            page.get_by_role("button", name="Refazer o vídeo", exact=False).click()
            page.wait_for_function("document.querySelector('#toast').textContent.includes('Refazendo o Short')")
            assert pedidos[-1]["versao_previa"] == "nova"
            page.reload()
            preparar(page)
            page.get_by_text("Mudar o vídeo deste Short", exact=False).click()
            assert gancho.input_value() == "Gancho", "pedido aceito não limpou o rascunho"
            aceitar[0] = None
            gancho.fill("Gancho do primeiro pedido")
            page.get_by_role("button", name="Refazer o vídeo", exact=False).click()
            gancho.fill("Gancho escrito durante o envio")
            assert pendentes
            pendentes.pop().fulfill(content_type="application/json", body='{"ok":true}')
            page.wait_for_function("document.querySelector('#toast').textContent.includes('Refazendo o Short')")
            page.reload()
            preparar(page)
            assert gancho.input_value() == "Gancho escrito durante o envio", "resposta antiga apagou rascunho posterior"
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    testar()
    print("OK: ajustes preservados e prévia divergente exige conferência.")
