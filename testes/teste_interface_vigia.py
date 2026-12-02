"""Aba Agendados: aviso e alternância da vigia com o painel fechado, com APIs inteiramente sintéticas."""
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
            pagina = browser.new_page(viewport={"width": 360, "height": 900})
            chamadas, erros = [], []
            pagina.on("pageerror", lambda e: erros.append(str(e)))
            dados = {"agendados": [{"projeto": "teste/live", "indice": 1, "titulo": "Vídeo 1", "quando": "2099-01-01T10:00:00Z"}],
                     "publicados": [], "retirados": [], "fila": [], "horarios": [], "instagram": [],
                     "vigilancia": {"atrasada": False}, "vigia_independente": {"ativa": False, "intervalo_minutos": 10}}
            respostas = [(502, {"detail": {"mensagem": "O agendador do sistema não aceitou a mudança."}}), (200, {"ok": True})]
            pagina.route("**/teste-vigia", lambda r: r.fulfill(content_type="text/html", body='''
                <meta name="viewport" content="width=device-width,initial-scale=1">
                <link rel="stylesheet" href="/painel/static/estilo.css">
                <div id="agendados"></div><div id="toast"></div>'''))

            def api(route):
                if route.request.method == "GET":
                    return route.fulfill(content_type="application/json", body=json.dumps(dados))
                chamadas.append((route.request.url, route.request.post_data_json))
                status, corpo = respostas.pop(0)
                if status == 200:
                    ativa = route.request.post_data_json["ativa"]
                    dados["vigia_independente"].update(ativa=ativa, automatica=False, desligada_pela_pessoa=not ativa)
                route.fulfill(status=status, content_type="application/json", body=json.dumps(corpo))

            pagina.route("**/api/**", api)
            pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-vigia#/agendados")
            pagina.evaluate('''async () => {
                const {estado}=await import('/painel/static/js/estado.js');
                estado.dados={canais:[{id:'teste',nome:'Teste'}]}; estado.canalId='teste'; estado.aba='agendados';
                window.agenda=await import('/painel/static/js/agendados.js'); await agenda.renderAgendados(true);
            }''')
            ativar = pagina.get_by_role("button", name="Ativar vigia com o painel fechado")
            assert "ninguém confere" in pagina.locator(".vigia-independente").inner_text()
            ativar.click()
            pagina.get_by_text("não aceitou").wait_for()
            assert chamadas[-1] == ("http://127.0.0.1:%d/api/canais/teste/vigia" % servidor.server_port, {"ativa": True})
            assert pagina.get_by_role("button", name="Ativar vigia com o painel fechado").count() == 1, "falha mantém o estado"
            pagina.get_by_role("button", name="Ativar vigia com o painel fechado").click()
            desligar = pagina.get_by_role("button", name="Desligar vigia")
            desligar.wait_for()
            assert "a cada 10 minutos" in pagina.locator(".vigia-independente").inner_text()
            desligar.click()
            dialogo = pagina.get_by_role("dialog")
            dialogo.get_by_role("button", name="Voltar").click()
            assert len(chamadas) == 2, "cancelar a confirmação não desliga"
            respostas.append((200, {"ok": True}))
            pagina.get_by_role("button", name="Desligar vigia").click()
            pagina.get_by_role("dialog").get_by_role("button", name="Desligar", exact=True).click()
            pagina.get_by_role("button", name="Ativar vigia com o painel fechado").wait_for()
            assert chamadas[-1][1] == {"ativa": False}
            assert "não liga sozinha de novo" in pagina.locator(".vigia-independente").inner_text()
            dados["vigia_independente"].update(ativa=True, automatica=True, desligada_pela_pessoa=False)
            pagina.evaluate("() => agenda.renderAgendados(true)")
            pagina.get_by_text("ligada sozinha ao agendar").wait_for()
            assert "se desliga quando não houver mais Shorts agendados" in pagina.locator(".vigia-independente").inner_text()
            dados["vigia_independente"].update(ativa=False, automatica=False)
            dados["agendados"] = []
            pagina.evaluate("() => agenda.renderAgendados(true)")
            pagina.wait_for_function("() => !document.querySelector('.vigia-independente')")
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
    print("OK: aviso só com agendados, falha mantém o estado, ativar, confirmar antes de desligar, ligada sozinha, "
          "desligada pela pessoa e sumir sem agenda.")
