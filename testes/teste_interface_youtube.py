"""Assistente completo com Google/API falsos, sem conta ou credencial real."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_acessibilidade import AUDITORIA
from teste_interface_erros_edicao import Handler

ROOT = Path(__file__).resolve().parents[1]


def auditar(pagina, etapa):
    problemas = pagina.evaluate(AUDITORIA)
    assert not problemas, (etapa, problemas)


def testar():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 360, "height": 900})
            page.route("**/teste-youtube", lambda r: r.fulfill(content_type="text/html", body="""
              <meta name="viewport" content="width=device-width,initial-scale=1">
              <link rel="stylesheet" href="/painel/static/estilo.css">
              <dialog class="dialogo largo" id="dialogo-youtube" aria-labelledby="youtube-titulo">
                <h2 id="youtube-titulo">Conectar YouTube</h2><div id="youtube-corpo"></div>
                <button id="btn-fechar-youtube" onclick="this.closest('dialog').close()">Fechar</button>
              </dialog><div id="toast"></div>"""))
            info = {"configurado": False, "origem": "nenhuma", "conectado": False, "verificado": False,
                    "perfil": {}, "horarios": ["20:00"], "dias": ["seg", "ter"], "fuso": "America/Sao_Paulo",
                    "revisao_obrigatoria": True, "conexao": {}}
            chamadas = []

            def api(route):
                metodo = route.request.method
                chamadas.append((metodo, route.request.url, route.request.post_data_json if metodo == "PUT" and route.request.headers.get("content-type") == "application/json" else None))
                if route.request.url.endswith("/configuracao"):
                    if metodo == "PUT":
                        dados = json.loads(route.request.post_data)
                        if not dados.get("installed"):
                            return route.fulfill(status=400, content_type="application/json", body=json.dumps({"detail": {"mensagem": "Escolha o JSON de App para computador."}}))
                        info.update(configurado=True, origem="canal")
                        return route.fulfill(content_type="application/json", body='{"ok":true,"configurado":true}')
                    return route.fulfill(content_type="application/json", body=json.dumps(info))
                if route.request.url.endswith("/youtube"):
                    info["conexao"] = {"em_andamento": True, "url": "https://accounts.google.com/o/oauth2/v2/auth?state=sintetico"}
                    return route.fulfill(content_type="application/json", body='{"ok":true,"em_andamento":true}')
                if route.request.url.endswith("/youtube/confirmar"):
                    corpo = route.request.post_data_json
                    assert corpo == {"tentativa": "tentativa-sintetica", "canal_remoto_id": "remoto-ana"}
                    info.update(pendente=False, conectado=True, verificado=True)
                    return route.fulfill(content_type="application/json", body=json.dumps({"ok": True, "perfil": info["perfil"]}))
                if route.request.url.endswith("/agenda"):
                    corpo = route.request.post_data_json
                    return route.fulfill(content_type="application/json", body=json.dumps({"ok": True, **corpo}))
                route.fulfill(status=409, content_type="application/json", body='{"detail":{"mensagem":"Falha sintética de conexão; autorize novamente."}}')

            page.route("**/api/**", api)
            def fonte(route):
                arquivo = ROOT / "assets/fontes" / route.request.url.rsplit("/", 1)[-1]
                route.fulfill(content_type="font/ttf", body=arquivo.read_bytes()) if arquivo.is_file() else route.fulfill(status=404)
            page.route("**/fontes/**", fonte)
            page.goto(f"http://127.0.0.1:{server.server_port}/teste-youtube")
            page.evaluate("""async () => {
              const {estado}=await import('/painel/static/js/estado.js'); window.estado=estado;
              estado.sessao={usuario:{id:42}}; estado.canalId='ana';
              estado.dados={canais:[{id:'ana',nome:'Canal Ana',youtube:{},horarios:['20:00'],dias:['seg']},
                {id:'bia',nome:'Canal Bia',youtube:{}}]};
              window.ui=await import('/painel/static/js/canal.js'); ui.abrirYoutube();
            }""")
            page.get_by_role("heading", name="Prepare o acesso no Google", exact=True).wait_for()
            auditar(page, "preparar")
            page.evaluate("() => document.fonts.ready")
            (ROOT / "logs").mkdir(exist_ok=True)
            page.screenshot(path=str(ROOT / "logs/youtube-wizard-preparar-360.png"))
            assert page.get_by_role("link", name="Criar acesso pessoal no Google", exact=True).get_attribute("href") == "https://console.cloud.google.com/auth/overview/personal"
            arquivo = page.get_by_label("Arquivo do Google (.json)", exact=True)
            arquivo.set_input_files({"name": "errado.json", "mimeType": "application/json", "buffer": b'{"web":{}}'})
            page.get_by_role("button", name="Importar arquivo do Google", exact=True).click()
            page.get_by_role("alert").filter(has_text="App para computador").wait_for()
            arquivo.set_input_files({"name": "cliente.json", "mimeType": "application/json", "buffer": b'{"installed":{"client_secret":"ficticio"}}'})
            page.get_by_role("button", name="Importar arquivo do Google", exact=True).click()
            page.get_by_role("button", name="Continuar para autorizar", exact=True).click()
            page.get_by_role("button", name="Autorizar no Google", exact=True).click()
            page.get_by_role("link", name="Abrir autorização do Google", exact=True).wait_for()
            auditar(page, "autorizar")
            page.get_by_role("button", name="Fechar", exact=True).click()
            page.evaluate("() => ui.abrirYoutube()")
            page.get_by_role("link", name="Abrir autorização do Google", exact=True).wait_for()
            info.update(conectado=False, verificado=True, pendente=True, tentativa="tentativa-sintetica",
                        perfil={"id": "remoto-ana", "titulo": "Ana no YouTube", "handle": "@ana"},
                        conexao={"em_andamento": False, "verificado_em": "2026-11-28T12:00:00Z"})
            page.evaluate("""() => {estado.dados.canais[0].youtube={conectado:true,nome:'Ana no YouTube',handle:'@ana',verificado_em:'agora'};
              estado.canalId='bia'; ui.renderYoutube();}""")
            page.get_by_role("button", name="Confirmar este canal", exact=True).wait_for()
            auditar(page, "confirmar")
            assert not info["conectado"], "OAuth ativou destino antes da confirmação"
            page.get_by_role("button", name="Fechar", exact=True).click()
            page.evaluate("() => {estado.canalId='ana'; ui.abrirYoutube();}")
            page.get_by_role("button", name="Confirmar este canal", exact=True).wait_for()
            assert not any(url.endswith("/youtube/confirmar") for _, url, _ in chamadas)
            page.get_by_role("button", name="Confirmar este canal", exact=True).click()
            assert info["conectado"], "confirmação não ativou destino"
            hora = page.get_by_label("Horário 1", exact=True)
            hora.fill("21:30")
            page.evaluate("() => ui.renderYoutube()")
            assert hora.input_value() == "21:30", "atualização apagou horário"
            page.screenshot(path=str(ROOT / "logs/youtube-wizard-horarios-360.png"))
            assert "Canal Ana" in page.locator("#youtube-corpo").inner_text(), "assistente mudou de canal junto do seletor"
            for largura in (360, 1280):
                page.set_viewport_size({"width": largura, "height": 900})
                auditar(page, f"horarios@{largura}")
                caixa = page.get_by_role("button", name="Salvar horários e continuar", exact=True).bounding_box()
                assert caixa and caixa["x"] >= 0 and caixa["x"] + caixa["width"] <= largura + 1
            page.get_by_role("button", name="Salvar horários e continuar", exact=True).click()
            page.get_by_role("heading", name="Conexão e horários preparados", exact=True).wait_for()
            assert "revise os cortes" in page.locator("#youtube-corpo").inner_text().lower()
            assert any(m == "PUT" and url.endswith("/ana/agenda") and dados["horarios"] == ["21:30"] for m, url, dados in chamadas)
            assert all("/canais/ana/" in url for _, url, _ in chamadas), "requisição foi para canal do seletor global"
            assert not any(any(acao in url for acao in ("/aprovar", "/publicar", "/revisao", "/automacao")) for _, url, _ in chamadas)
            page.get_by_role("button", name="Voltar", exact=True).click()
            assert hora.input_value() == "21:30", "voltar da conclusão perdeu horários"
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    testar()
    print("OK: assistente YouTube completo, canal fixo, horários preservados e nenhuma publicação.")
