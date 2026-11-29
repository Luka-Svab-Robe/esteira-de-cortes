"""Aba Agendados: corrigir textos de um Short agendado no mesmo vídeo do YouTube, com APIs sintéticas."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_erros_edicao import Handler

ROOT = Path(__file__).resolve().parents[1]


def agenda():
    base = {"projeto": "teste/live", "quando": "2099-01-01T20:00:00Z", "url": "https://youtube.com/shorts/x"}
    return {"agendados": [
        {**base, "indice": 1, "titulo": "Titlo errado", "descricao": "Desc", "tags": ["a"], "corrigivel": True,
         "versao_previa": "v1"},
        {**base, "indice": 2, "titulo": "Também no Instagram"}],
        "publicados": [], "retirados": [], "fila": [], "horarios": [], "instagram": [],
        "vigilancia": {"atrasada": False}, "vigia_independente": {"ativa": True}}


def testar():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            pagina = browser.new_page(viewport={"width": 360, "height": 900})
            chamadas, erros, leituras = [], [], []
            dados = agenda()
            respostas = [(409, {"detail": {"mensagem": "A prévia mudou."}}),
                         (200, {"ok": True, "alterado": True, "versao_previa": "v2"})]
            pagina.on("pageerror", lambda e: erros.append(str(e)))
            pagina.route("**/teste-corrigir", lambda r: r.fulfill(content_type="text/html", body='''
                <meta name="viewport" content="width=device-width,initial-scale=1">
                <link rel="stylesheet" href="/painel/static/estilo.css">
                <div id="agendados"></div><div id="toast"></div>'''))

            def api(route):
                if route.request.method == "GET":
                    leituras.append(route.request.url)
                    return route.fulfill(content_type="application/json", body=json.dumps(dados))
                chamadas.append((route.request.url, route.request.post_data_json))
                status, corpo = respostas.pop(0)
                if status == 200:
                    dados["agendados"][0]["titulo"] = "Título certo"
                route.fulfill(status=status, content_type="application/json", body=json.dumps(corpo))

            pagina.route("**/api/**", api)
            pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-corrigir#/agendados")
            pagina.evaluate('''async () => {
                const {estado}=await import('/painel/static/js/estado.js');
                estado.dados={canais:[{id:'teste',nome:'Teste'}]}; estado.canalId='teste'; estado.aba='agendados';
                window.agenda=await import('/painel/static/js/agendados.js'); await agenda.renderAgendados(true);
            }''')
            resumo = pagina.get_by_text("✎ Corrigir textos")
            assert resumo.count() == 1, "só o Short corrigível mostra a correção"
            resumo.click()
            caixa = pagina.locator(".corrigir-youtube")
            titulo = caixa.get_by_label("Título")
            titulo.fill("Título certo")
            assert caixa.get_attribute("data-sujo") == "1"
            antes = len(leituras)
            pagina.evaluate("() => agenda.renderAgendados()")  # atualização periódica não apaga a edição
            assert len(leituras) == antes and titulo.input_value() == "Título certo"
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
            pagina.locator(".item-agenda .titulo", has_text="Título certo").wait_for()
            assert pagina.locator(".corrigir-youtube[data-sujo]").count() == 0
            assert "continuam os mesmos" in pagina.locator("#toast").inner_text()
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
    print("OK: correção só no Short elegível, edição protegida da atualização, erro com foco, payload e retorno.")
