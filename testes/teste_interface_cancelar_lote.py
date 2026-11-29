"""Cancelamento por plataforma e retorno visual, com APIs inteiramente sintéticas."""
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
            browser = pw.chromium.launch()
            for plataforma in ("YouTube", "Instagram"):
                pagina = browser.new_page(viewport={"width": 360, "height": 900})
                chamadas, pendentes, erros = [], [], []
                pagina.on("pageerror", lambda e: erros.append(str(e)))
                dados = {"agendados": [{"projeto": "teste/live", "indice": n, "titulo": f"Vídeo {n}",
                    "quando": f"2099-01-01T{10+n:02}:00:00Z"} for n in (1, 2, 3)],
                    "instagram": [{"projeto": "teste/live", "indice": n, "legenda": f"Reel {n}",
                        "estado": estado, "publicar_em": "2099-01-01T14:00:00Z"}
                        for n, estado in ((4, "agendado"), (9, "enviando"), (10, "processando"),
                                          (11, "bloqueado"), (12, "erro"), (7, "publicado"), (8, "incerto"))],
                    "publicados": [{"projeto": "teste/live", "indice": 6, "titulo": "Já publicado"}],
                    "retirados": [], "fila": [], "horarios": []}
                pagina.route("**/teste-cancelar", lambda r: r.fulfill(content_type="text/html", body='''
                    <meta name="viewport" content="width=device-width,initial-scale=1">
                    <link rel="stylesheet" href="/painel/static/estilo.css">
                    <div id="agendados"></div><div id="toast"></div>'''))

                def api(route):
                    if route.request.method == "GET":
                        return route.fulfill(content_type="application/json", body=json.dumps(dados))
                    chamadas.append((route.request.url, route.request.post_data_json))
                    pendentes.append(route)
                    pagina.evaluate("n => window.totalPosts=n", len(chamadas))

                pagina.route("**/api/**", api)
                pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-cancelar#/agendados")
                pagina.evaluate('''async () => {
                    const {estado}=await import('/painel/static/js/estado.js');
                    estado.dados={canais:[{id:'teste',nome:'Teste'}]}; estado.canalId='teste'; estado.aba='agendados';
                    window.agenda=await import('/painel/static/js/agendados.js'); await agenda.renderAgendados(true);
                }''')
                nome = f"Cancelar agendamentos do {plataforma}"
                botao = pagina.get_by_role("button", name=nome, exact=True)
                assert botao.count() == 1, "botão de cancelamento por plataforma existe"
                botao.click()
                dialogo = pagina.get_by_role("dialog")
                assert plataforma in dialogo.inner_text()
                assert str(3 if plataforma == "YouTube" else 5) in dialogo.inner_text()
                dialogo.get_by_role("button", name="Voltar", exact=True).click()
                assert chamadas == []
                botao.click()
                with pagina.expect_request("**/retirar" if plataforma == "YouTube" else "**/cancelar"):
                    dialogo.get_by_role("button", name=nome, exact=True).click()
                total = 3 if plataforma == "YouTube" else 5
                for n in range(total):
                    pagina.wait_for_function("n => window.totalPosts === n", arg=n+1)
                    url, corpo = chamadas[n]
                    if plataforma == "YouTube":
                        assert f"/api/agenda/teste/live/{n+1}/retirar" in url
                        assert corpo == {"somente_agendado": True}
                    else:
                        assert f"/api/projetos/teste/live/instagram/{(4, 9, 10, 11, 12)[n]}/cancelar" in url
                    assert pagina.locator("[data-relatorio-lote] progress").count() == 1
                    resposta = {"detail": {"mensagem": "Falha no cancelamento 2"}} if n == 1 else {"ok": True, "estado": "cancelado"}
                    if n < total - 1:
                        with pagina.expect_request("**/retirar" if plataforma == "YouTube" else "**/cancelar"):
                            pendentes.pop(0).fulfill(status=409 if n == 1 else 200, content_type="application/json", body=json.dumps(resposta))
                    else:
                        pendentes.pop(0).fulfill(status=200, content_type="application/json", body=json.dumps(resposta))
                pagina.get_by_text("Tentativas concluídas", exact=True).wait_for()
                relatorio = pagina.locator("[data-relatorio-lote]")
                assert relatorio.get_by_text("Cancelado", exact=True).count() == total-1
                assert relatorio.get_by_text("Falha no cancelamento 2", exact=True).count() == 1
                assert len(chamadas) == total
                assert not any("publicar-agora" in url or "/6/" in url or "/7/" in url or "/8/" in url for url, _ in chamadas)
                for largura in (360, 1280):
                    pagina.set_viewport_size({"width": largura, "height": 900})
                    assert pagina.evaluate("() => document.documentElement.scrollWidth <= innerWidth")
                assert not erros, erros
                pagina.close()
            browser.close()
    finally:
        servidor.shutdown()
        servidor.server_close()


if __name__ == "__main__":
    testar()
    print("OK: cancelar por plataforma, confirmação, sequência, continuidade após erro e resultado por vídeo.")
