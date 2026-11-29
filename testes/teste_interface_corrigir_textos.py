"""Etapa Textos de um projeto agendado: corrigir textos no mesmo vídeo do YouTube, com APIs sintéticas."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_erros_edicao import Handler

ROOT = Path(__file__).resolve().parents[1]
PROJETO = {"id": "teste/live", "canal": "teste", "estado": "agendado", "versao_previa": "v1", "shorts": [
    {"indice": 1, "titulo": "Titlo errado", "descricao": "Desc", "tags": ["a"], "destinos": ["youtube"],
     "youtube": {"id": "video-1", "publicar_em": "2099-01-01T20:00:00Z", "url": "https://youtube.com/shorts/video-1"}},
    {"indice": 2, "titulo": "Também no Instagram", "descricao": "", "tags": [], "destinos": ["youtube", "instagram"],
     "youtube": {"id": "video-2", "publicar_em": "2099-01-01T21:00:00Z"}},
    {"indice": 3, "titulo": "Retirado", "descricao": "", "tags": [], "destinos": ["youtube"],
     "youtube": {"id": "video-3", "restricao": "bloqueado"}}]}


def testar():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            pagina = browser.new_page(viewport={"width": 360, "height": 900})
            chamadas, erros = [], []
            respostas = [(409, {"detail": {"mensagem": "A prévia mudou."}}),
                         (200, {"ok": True, "alterado": True, "versao_previa": "v2"})]
            pagina.on("pageerror", lambda e: erros.append(str(e)))
            pagina.route("**/teste-textos", lambda r: r.fulfill(content_type="text/html", body='''
                <meta name="viewport" content="width=device-width,initial-scale=1">
                <link rel="stylesheet" href="/painel/static/estilo.css">
                <div id="raiz"></div><div id="toast"></div>'''))

            def api(route):
                chamadas.append((route.request.url, route.request.post_data_json))
                status, corpo = respostas.pop(0)
                route.fulfill(status=status, content_type="application/json", body=json.dumps(corpo))

            pagina.route("**/api/agenda/**", api)
            pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-textos")
            pagina.evaluate('''async (p) => {
                window.p = p; window.mudancas = 0;
                const m = await import('/painel/static/js/textos.js');
                document.querySelector('#raiz').replaceChildren(m.painelTextos(p, false, () => { window.mudancas++; }));
            }''', PROJETO)
            botoes = pagina.get_by_text("✎ Corrigir textos no YouTube")
            assert botoes.count() == 1, "só o Short agendado apenas no YouTube e sem restrição pode ser corrigido"
            botoes.click()
            caixa = pagina.locator(".corrigir-youtube")
            titulo = caixa.get_by_label("Título")
            titulo.fill("Título certo")
            assert caixa.get_attribute("data-sujo") == "1", "digitação protege o formulário da atualização periódica"
            caixa.get_by_label("Tags (separe por vírgula)").fill("a, b , ,c")
            caixa.get_by_role("button", name="Enviar correção").click()
            alerta = caixa.get_by_role("alert")
            alerta.wait_for()
            assert "prévia mudou" in alerta.inner_text()
            assert pagina.evaluate("() => document.activeElement.getAttribute('role')") == "alert"
            assert titulo.input_value() == "Título certo", "erro conserva o texto digitado"
            url, corpo = chamadas[0]
            assert url.endswith("/api/agenda/teste/live/1/textos")
            assert corpo == {"titulo": "Título certo", "descricao": "Desc", "versao_previa": "v1", "tags": ["a", "b", "c"]}
            caixa.get_by_role("button", name="Enviar correção").click()
            pagina.wait_for_function("() => window.mudancas === 1")
            assert caixa.get_attribute("data-sujo") is None
            assert pagina.evaluate("() => window.p.versao_previa") == "v2"
            assert "continuam os mesmos" in pagina.locator("#toast").inner_text()
            assert caixa.get_by_role("alert").is_hidden()
            for largura in (360, 1280):
                pagina.set_viewport_size({"width": largura, "height": 900})
                assert pagina.evaluate("() => document.documentElement.scrollWidth <= innerWidth")
            assert len(chamadas) == 2 and not erros, erros
            browser.close()
    finally:
        servidor.shutdown()
        servidor.server_close()


if __name__ == "__main__":
    testar()
    print("OK: correção só onde cabe, rascunho protegido, erro com foco, payload e retorno após sucesso.")
