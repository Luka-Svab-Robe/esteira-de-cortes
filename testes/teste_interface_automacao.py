"""Pendência da última execução aparece sem alterar as chaves da automação."""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_erros_edicao import Handler

ROOT = Path(__file__).resolve().parents[1]


def testar():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.route("**/teste-automacao", lambda r: r.fulfill(content_type="text/html", body="""
              <div id="canal-chip"></div><img id="canal-foto"><span id="canal-chip-texto"></span>
              <select id="seletor-canal"></select><ul id="lista-agenda"></ul><ul id="lista-musicas"></ul>
              <input type="checkbox" id="chave-vigia"><input type="checkbox" id="chave-revisao">
              <p id="texto-vigia"></p><p id="texto-revisao"></p><dialog id="dialogo-youtube"></dialog>"""))
            page.goto(f"http://127.0.0.1:{server.server_port}/teste-automacao")
            page.evaluate("""async () => {
              const {estado}=await import('/painel/static/js/estado.js'); window.estado=estado;
              window.c={id:'teste',nome:'Teste',youtube:{},revisao:true,fontes:[],trilhas:[],
                automacao:{ativa:true,intervalo:60,pendencia:'Configure a IA em Conta → Conexões.'}};
              estado.canalId='teste'; estado.dados={canais:[c],agenda:[]};
              window.ui=await import('/painel/static/js/canal.js'); ui.renderCanal();
            }""")
            texto = page.locator("#texto-vigia")
            assert "Última execução" in texto.inner_text() and "Conexões" in texto.inner_text()
            assert page.locator("#chave-vigia").is_checked()
            page.evaluate("() => {c.automacao.pendencia=''; ui.renderCanal();}")
            assert "Última execução" not in texto.inner_text()
            page.evaluate("() => {c.automacao.ativa=false; c.automacao.pendencia='Proprietário inativo'; ui.renderCanal();}")
            assert "Desligado" in texto.inner_text() and "Proprietário inativo" in texto.inner_text()
            assert not page.locator("#chave-vigia").is_checked()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    testar()
    print("OK: pendência da automação visível e chaves preservadas.")
