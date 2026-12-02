"""Aba Agendados: conferência posterior (piloto B08) num Short publicado e num retirado, com APIs sintéticas."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_acessibilidade import AUDITORIA
from teste_interface_erros_edicao import Handler

ROOT = Path(__file__).resolve().parents[1]
CRITERIOS = {"contexto": "Contexto do trecho", "fidelidade": "Fidelidade da fala e do gancho",
             "direitos": "Permissão e música", "legibilidade": "Legibilidade e sincronismo da legenda",
             "enquadramento": "Enquadramento", "audio": "Clareza do áudio"}


def testar():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            pagina = browser.new_page(viewport={"width": 360, "height": 900})
            chamadas, erros = [], []
            pagina.on("pageerror", lambda e: erros.append(str(e)))
            publicado = {"projeto": "teste/live", "indice": 1, "titulo": "Short publicado", "quando": "2026-11-30T10:00:00Z",
                         "url": "https://youtube.com/shorts/x", "conferencia_posterior": {"estado": "nao_registrada"}}
            retirado = {"projeto": "teste/live2", "indice": 2, "titulo": "Short retirado", "quando": "2026-11-30T12:00:00Z",
                        "motivo": "você tirou da agenda",
                        "conferencia_posterior": {"estado": "conferido", "itens": {c: "ok" for c in CRITERIOS}, "motivo": ""}}
            dados = {"agendados": [], "publicados": [publicado], "retirados": [retirado], "fila": [], "horarios": [],
                     "instagram": [], "vigilancia": {"atrasada": False},
                     "vigia_independente": {"ativa": False, "intervalo_minutos": 10}, "criterios": CRITERIOS}
            respostas = [(400, {"detail": {"mensagem": "Descreva o motivo da correção ou rejeição."}}),
                         (200, {"estado": "corrigir", "sugestao": "Este Short ainda está no YouTube. Se o problema impede a publicação, use \"Tirar da agenda\"."})]
            pagina.route("**/teste-posterior", lambda r: r.fulfill(content_type="text/html", body='''
                <meta name="viewport" content="width=device-width,initial-scale=1">
                <link rel="stylesheet" href="/painel/static/estilo.css">
                <div id="agendados"></div><div id="toast"></div>'''))

            def api(route):
                if route.request.method == "GET":
                    return route.fulfill(content_type="application/json", body=json.dumps(dados))
                chamadas.append((route.request.method, route.request.url, route.request.post_data_json,
                                 route.request.headers.get("x-esteira")))
                status, corpo = respostas.pop(0)
                route.fulfill(status=status, content_type="application/json", body=json.dumps(corpo))

            pagina.route("**/api/**", api)
            pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-posterior#/agendados")
            pagina.evaluate('''async () => {
                const {estado}=await import('/painel/static/js/estado.js');
                estado.dados={canais:[{id:'teste',nome:'Teste'}]}; estado.canalId='teste'; estado.aba='agendados';
                window.agenda=await import('/painel/static/js/agendados.js'); await agenda.renderAgendados(true);
            }''')
            assert pagina.get_by_text("Conferido depois de publicar ✔").count() == 1, "retirado mostra a conferência feita"
            abrir = pagina.get_by_text("Conferir este Short (piloto)")
            abrir.click()
            caixa = pagina.locator(".conferencia-posterior[open]")
            for c, nome in CRITERIOS.items():
                caixa.get_by_label(nome).select_option("ok")
            caixa.get_by_label("Clareza do áudio").select_option("corrigir")
            assert caixa.get_attribute("data-sujo") == "1"
            pagina.evaluate("() => agenda.renderAgendados()")  # atualização periódica não apaga a edição aberta
            assert pagina.locator(".conferencia-posterior[open]").count() == 1
            caixa.get_by_role("button", name="Salvar conferência").click()
            pagina.get_by_text("Descreva o motivo").wait_for()
            assert pagina.evaluate("() => document.activeElement.getAttribute('role')") == "alert"
            caixa.get_by_label("Motivo da correção ou rejeição").fill("Áudio estourado no fim")
            caixa.get_by_role("button", name="Salvar conferência").click()
            caixa.get_by_text("Tirar da agenda").wait_for()
            metodo, url, corpo, cabecalho = chamadas[-1]
            assert (metodo, cabecalho) == ("PUT", "1"), chamadas[-1]
            assert url.endswith("/api/agenda/teste/live/1/conferencia-posterior"), url
            assert corpo["itens"]["audio"] == "corrigir" and corpo["itens"]["contexto"] == "ok"
            assert corpo["motivo"] == "Áudio estourado no fim"
            assert pagina.locator(".conferencia-posterior[open]").count() == 1, "sugestão continua visível"
            assert pagina.locator(".conferencia-posterior").first.get_attribute("data-projeto") == "teste/live"
            problemas = pagina.evaluate(AUDITORIA)
            assert not problemas, problemas
            for largura in (360, 1280):
                pagina.set_viewport_size({"width": largura, "height": 900})
                assert pagina.evaluate("() => document.documentElement.scrollWidth <= innerWidth")
            assert not erros, erros
            browser.close()
    finally:
        servidor.shutdown()
        servidor.server_close()


if __name__ == "__main__":
    testar()
    print("OK: conferência posterior em publicado e retirado, rascunho preservado na atualização, erro com foco, "
          "sugestão de retirar, PUT com cabeçalho do painel e acessibilidade em 360/1280 px.")
