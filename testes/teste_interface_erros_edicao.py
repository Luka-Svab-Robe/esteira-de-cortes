"""Teste de navegador sem contas, API real, pipeline ou alteração de projetos."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json
import subprocess
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]

class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def testar(original=False):
    handler = partial(Handler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.route("**/teste-ui", lambda r: r.fulfill(content_type="text/html", body="""
              <style>.oculto{display:none}</style>
              <div id="lista-projetos"></div><span id="qtd-projetos"></span>
              <a id="link-agendados"></a><div id="toast"></div>
            """))
            if original:
                js = subprocess.check_output(["git", "show", "HEAD:painel/static/js/projetos.js"], cwd=ROOT)
                page.route("**/painel/static/js/projetos.js",
                           lambda r: r.fulfill(content_type="text/javascript", body=js))
            page.route("**/api/**", lambda r: r.fulfill(status=409, content_type="application/json",
                        body=json.dumps({"detail": {"mensagem": "A equipe já está trabalhando nesta live."}})))
            page.goto(url + "/teste-ui")
            page.evaluate("""async () => {
              const {estado} = await import('/painel/static/js/estado.js');
              window.projeto = {id:'teste/live',canal:'teste',estado:'erro',estado_texto:'Erro',
                detalhe:'O vídeo baixado está sem áudio.',erro_tecnico:'edicao: tuple index out of range',
                etapa:2,shorts:[],trabalhando:false,
                criado_em:'2026-11-27',atualizado_em:'1',live:{titulo:'Live teste'},
                fonte:{nome:'Teste'},opcoes:{},progresso:{pct:50,rotulo:'Falhou'}};
              estado.dados={projetos:[projeto],envios:[],canais:[]};
              estado.abertos.set(projeto.id,'editar');
              window.ui=await import('/painel/static/js/projetos.js');
              ui.renderProjetos();
            }""")
            erro = page.locator('.etapa-painel [role="alert"]')
            assert erro.count() == 1 and erro.is_visible(), "Erro de edição não aparece dentro da etapa"
            assert "sem áudio" in erro.inner_text()
            assert erro.locator("summary").inner_text() == "Ver detalhes do erro"
            erro.locator("summary").click()
            assert "tuple index out of range" in erro.inner_text()
            page.evaluate("() => ui.renderProjetos()")
            assert erro.locator("details").evaluate("(d) => d.open"), "Detalhes fecharam ao atualizar o progresso"
            page.evaluate("""() => {
              projeto.estado='aguardando_etapa'; projeto.detalhe=''; projeto.atualizado_em='2';
              ui.renderProjetos();
            }""")
            page.get_by_role("button", name="Editar os Shorts agora", exact=False).click()
            page.wait_for_function("""() => [...document.querySelectorAll('.etapa-painel [role="alert"]')]
               .some(e=>e.textContent.includes('já está trabalhando'))""")
            assert page.locator('.etapa-painel [role="alert"]').is_visible()
            page.evaluate("""() => {
              document.activeElement.blur();
              projeto.estado='aguardando_etapa'; projeto.detalhe=''; projeto.atualizado_em='3';
              ui.renderProjetos();
            }""")
            page.locator('[data-etapa="editar"]').focus()
            page.evaluate("""() => {
              projeto.estado='erro'; projeto.detalhe='Falha durante a edição: áudio indisponível.';
              projeto.atualizado_em='4'; ui.renderProjetos();
            }""")
            erro = page.locator('.etapa-painel [role="alert"]')
            assert erro.is_visible() and 'áudio indisponível' in erro.inner_text(), "Falha assíncrona ficou oculta com foco no cartão"
            browser.close()
    finally:
        server.shutdown()
        server.server_close()

if __name__ == "__main__":
    testar("--original" in sys.argv)
    print("OK: erro da etapa e rejeição HTTP permanecem visíveis no painel.")
