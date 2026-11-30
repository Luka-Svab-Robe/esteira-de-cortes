"""Medição do tempo humano ativo no Painel, com relógio controlado e APIs sintéticas."""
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
            pagina = browser.new_page()
            envios, erros, status = [], [], [500, 200, 200]
            pagina.on("pageerror", lambda e: erros.append(str(e)))
            pagina.route("**/teste-tempo", lambda r: r.fulfill(content_type="text/html", body='''
                <div id="lista"><article data-projeto="c/live-a"><button id="a">A</button><textarea id="t"></textarea></article>
                <article data-projeto="c/live-b"><button id="b">B</button></article></div><div id="toast"></div>'''))

            def api(route):
                envios.append((route.request.url, route.request.post_data_json, route.request.headers.get("x-esteira")))
                route.fulfill(status=status.pop(0), content_type="application/json", body=json.dumps({"ok": True}))

            pagina.route("**/api/**", api)
            pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-tempo")
            pagina.evaluate('''async () => {
                window.t = await import('/painel/static/js/tempo_humano.js');
                t.registrarInteracao('c/live-a', 0);
                t.registrarInteracao('c/live-a', 20000);     // +20 s
                t.registrarInteracao('c/live-a', 200000);    // pausa longa: não conta
                t.registrarInteracao('c/live-a', 210000);    // +10 s
                t.registrarInteracao('c/live-b', 215000);    // troca de live: não conta a troca
                t.registrarInteracao('c/live-b', 218000);    // +3 s em B
                t.registrarInteracao(null, 219000);          // fora de um cartão: ignorado
                await t.enviarTempo();
            }''')
            corpos = {url.rsplit("/api/projetos/", 1)[1]: corpo for url, corpo, _ in envios}
            assert corpos == {"c/live-a/tempo-humano": {"segundos": 30}, "c/live-b/tempo-humano": {"segundos": 3}}, corpos
            assert all(cabecalho == "1" for _, _, cabecalho in envios)
            pagina.evaluate("() => t.enviarTempo()")
            assert len(envios) == 3, "o envio que falhou é repetido; o que deu certo não"
            assert envios[-1][1] == {"segundos": 30}
            pagina.evaluate("() => t.enviarTempo()")
            assert len(envios) == 3, "nada pendente, nada enviado"
            pagina.evaluate('''() => { t.ligarTempoHumano(document.querySelector('#lista'));
                                       t.ligarTempoHumano(document.querySelector('#lista')); }''')
            pagina.click("#a")
            pagina.wait_for_timeout(1200)
            pagina.fill("#t", "texto que não deve sair do navegador")
            status.append(200)
            pagina.evaluate("() => t.enviarTempo()")
            assert len(envios) == 4 and envios[-1][0].endswith("/c/live-a/tempo-humano")
            assert "texto" not in json.dumps(envios), "nenhum conteúdo é enviado"
            assert 1 <= envios[-1][1]["segundos"] <= 5
            assert not erros, erros
            browser.close()
    finally:
        servidor.shutdown()
        servidor.server_close()


if __name__ == "__main__":
    testar()
    print("OK: só intervalos curtos contam, por live, nova tentativa após falha e nenhum conteúdo enviado.")
