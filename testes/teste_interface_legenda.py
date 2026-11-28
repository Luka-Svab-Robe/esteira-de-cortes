"""Legenda com rascunhos e respostas fora de ordem, sobre API sintética."""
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
            page.route("**/teste-legenda", lambda r: r.fulfill(content_type="text/html", body="""
              <link rel="stylesheet" href="/painel/static/estilo.css">
              <div id="lista-projetos"></div><span id="qtd-projetos"></span>
              <a id="link-agendados"></a><div id="toast"></div>"""))
            page.route("**/video-*.mp4*", lambda r: r.fulfill(status=204, body=""))
            versao = ["v1"]
            atrasar = [False]
            pendentes = []
            pedidos = []
            suspender_envio = [False]
            envios_pendentes = []

            def legenda(route):
                indice = int(route.request.url.split("/")[-2])
                if route.request.method == "PUT":
                    pedidos.append(route.request.post_data_json)
                    if suspender_envio[0]:
                        envios_pendentes.append(route)
                        return
                    return route.fulfill(content_type="application/json", body='{"ok":true}')
                corpo = json.dumps({"indice": indice, "video": f"/video-{indice}.mp4", "duracao": 30,
                    "frases": [{"inicio": 0.5, "fim": 2, "texto": f"Legenda original {indice}"}],
                    "editavel": True, "versao_previa": versao[0]})
                if atrasar[0] and indice == 1:
                    pendentes.append((route, corpo))
                    return
                route.fulfill(content_type="application/json", body=corpo)

            page.route("**/api/**/legenda", legenda)
            page.route("**/api/**/momentos", lambda r: r.fulfill(content_type="application/json", body=json.dumps({
                "cortes": [], "candidatos": [], "editavel": True, "limites": {
                    "duracao_min": 20, "duracao_max": 58, "maximo": 3}})))
            page.goto(f"http://127.0.0.1:{server.server_port}/teste-legenda")
            preparar(page)
            with page.expect_response("**/momentos") as resposta:
                page.evaluate("""() => { document.querySelector('[data-etapa="momentos"]').click();
                  document.querySelector('[data-etapa="textos"]').click(); }""")
            resposta.value.finished()
            page.wait_for_timeout(100)
            assert page.locator(".momentos-painel").count() == 0, "resposta de outra etapa substituiu Textos"

            def montar():
                preparar(page)
                page.evaluate("""() => {p.shorts.push({...p.shorts[0],indice:2});
                  document.querySelector('[data-etapa="legenda"]').click();}""")

            montar()
            texto = page.get_by_label("Texto da linha", exact=True)
            texto.fill("Correção ainda não enviada")
            page.locator('[data-etapa="textos"]').click()
            page.locator('[data-etapa="legenda"]').click()
            assert texto.input_value() == "Correção ainda não enviada", "trocar etapa perdeu legenda"
            page.get_by_role("tab", name="Short 2", exact=True).click()
            assert texto.input_value() == "Legenda original 2"
            page.get_by_role("tab", name="Short 1", exact=True).click()
            assert texto.input_value() == "Correção ainda não enviada", "trocar Short perdeu legenda"
            page.reload()
            montar()
            assert texto.input_value() == "Correção ainda não enviada", "recarga perdeu legenda"
            versao[0] = "v2"
            page.reload()
            montar()
            assert texto.input_value() == "Legenda original 1", "rascunho antigo aplicado sem conferência"
            page.get_by_role("button", name="Recuperar legenda para conferir", exact=True).click()
            assert texto.input_value() == "Correção ainda não enviada"
            page.get_by_role("button", name="Salvar e refazer o vídeo", exact=False).click()
            page.wait_for_function("document.querySelector('#toast').textContent.includes('Refazendo o Short')")
            assert pedidos[-1]["versao_previa"] == "v2"
            page.get_by_role("tab", name="Short 2", exact=True).click()
            assert texto.input_value() == "Legenda original 2"
            atrasar[0] = True
            page.get_by_role("tab", name="Short 1", exact=True).click()
            page.get_by_role("tab", name="Short 2", exact=True).click()
            assert texto.input_value() == "Legenda original 2"
            assert pendentes, "pedido antigo não foi suspenso"
            for rota, corpo in pendentes:
                rota.fulfill(content_type="application/json", body=corpo)
            page.wait_for_timeout(100)
            assert texto.input_value() == "Legenda original 2", "resposta antiga sobrescreveu o Short atual"
            atrasar[0] = False
            suspender_envio[0] = True
            texto.fill("Legenda enviada")
            page.get_by_role("button", name="Salvar e refazer o vídeo", exact=False).click()
            texto.fill("Legenda escrita durante o envio")
            assert envios_pendentes
            envios_pendentes.pop().fulfill(content_type="application/json", body='{"ok":true}')
            page.wait_for_function("document.querySelector('#toast').textContent.includes('Refazendo o Short')")
            page.reload()
            montar()
            page.get_by_role("tab", name="Short 2", exact=True).click()
            assert texto.input_value() == "Legenda escrita durante o envio", "resposta apagou legenda posterior"
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    testar()
    print("OK: legenda preservada e respostas antigas descartadas.")
