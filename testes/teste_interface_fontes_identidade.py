"""Aba Canais: conferência da identidade de fontes antigas, com APIs inteiramente sintéticas."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_erros_edicao import Handler

ROOT = Path(__file__).resolve().parents[1]
FONTE = {"nome": "Criador", "url": "https://kick.com/criador", "plataforma": "kick", "tipo": "autorizado",
         "autorizacao": "e-mail de 10/11", "monitorar": False,
         "situacao": {"estado": "reconfirmar", "motivo": "sem_identidade",
                      "mensagem": "Sem ID estável nem endereço do canal: nenhuma live dele é reconhecida."}}
PROPOSTA = {"url": FONTE["url"], "plataforma": "kick", "nome_atual": "Criador", "nome_lido": "Criador Oficial",
            "ids_atuais": [], "ids_novos": ["kick:id:123", "kick:url:kick.com/criador"], "codigo": "abc123"}


def testar():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            pagina = browser.new_page(viewport={"width": 360, "height": 900})
            chamadas, erros = [], []
            respostas = {"consultar": [(400, {"detail": {"mensagem": "Canal fora do ar"}}), (200, {"ok": True, "proposta": PROPOSTA})],
                         "confirmar": [(400, {"detail": {"mensagem": "Os dados do canal mudaram"}}),
                                       (200, {"ok": True, "fonte": {"nome": "Criador", "url": FONTE["url"]}})]}
            pagina.on("pageerror", lambda e: erros.append(str(e)))
            pagina.route("**/teste-fontes", lambda r: r.fulfill(content_type="text/html", body='''
                <meta name="viewport" content="width=device-width,initial-scale=1">
                <link rel="stylesheet" href="/painel/static/estilo.css">
                <span id="qtd-fontes"></span><div id="integrar-fonte"></div><div id="lista-fontes"></div>
                <div id="toast"></div>'''))

            def api(route):
                url = route.request.url
                chave = "consultar" if url.endswith("/reconfirmar/consultar") else "confirmar"
                chamadas.append((chave, route.request.post_data_json))
                status, corpo = respostas[chave].pop(0)
                route.fulfill(status=status, content_type="application/json", body=json.dumps(corpo))

            pagina.route("**/api/fontes/reconfirmar**", api)
            pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-fontes")
            pagina.evaluate('''async (fonte) => {
                const {estado}=await import('/painel/static/js/estado.js');
                estado.dados={canais:[{id:'teste',nome:'Teste',fontes:[fonte]}],projetos:[],envios:[]};
                estado.canalId='teste';
                window.recargas=0;
                const m=await import('/painel/static/js/fontes.js');
                m.ligarFontes({aoMudar: async () => {
                    window.recargas++;
                    estado.dados.canais[0].fontes=[{...fonte, situacao:{estado:'ok',motivo:'',mensagem:''}}];
                    m.renderFontes(true);
                }});
                m.renderFontes(true);
            }''', FONTE)
            lista = pagina.locator("#lista-fontes")
            assert lista.get_by_text("✖ Lives não reconhecidas").count() == 1
            lista.get_by_role("button", name="Conferir identidade").click()
            alerta = lista.get_by_role("alert")
            alerta.wait_for()
            assert "Canal fora do ar" in alerta.inner_text()
            assert pagina.evaluate("() => document.activeElement.getAttribute('role')") == "alert"
            lista.get_by_role("button", name="Tentar de novo").click()
            lista.get_by_text("Criador Oficial").wait_for()
            confirmar = lista.get_by_role("button", name="Confirmar identidade")
            assert confirmar.is_disabled(), "só confirma depois de marcar que é o mesmo criador"
            assert "kick:id:123" in lista.inner_text()
            assert pagina.evaluate("() => document.activeElement.type") == "checkbox"
            lista.get_by_label("É o mesmo criador que autorizou").check()
            confirmar.click()
            lista.get_by_role("alert").wait_for()
            assert "mudaram" in lista.get_by_role("alert").inner_text()
            assert chamadas[-1] == ("confirmar", {"canal": "teste", "url": FONTE["url"], "codigo": "abc123",
                                                  "mesmo_criador": True})
            assert pagina.evaluate("() => window.recargas") == 0
            respostas["consultar"].append((200, {"ok": True, "proposta": PROPOSTA}))
            lista.get_by_role("button", name="Tentar de novo").click()
            lista.get_by_label("É o mesmo criador que autorizou").check()
            lista.get_by_role("button", name="Confirmar identidade").click()
            pagina.wait_for_function("() => window.recargas === 1")
            assert lista.locator(".bloco-identidade").count() == 0, "fonte conferida volta ao cartão normal"
            assert "conferida" in pagina.locator("#toast").inner_text()
            assert [c for c, _ in chamadas] == ["consultar", "consultar", "confirmar", "consultar", "confirmar"]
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
    print("OK: situação da fonte, erro com foco, nova tentativa, confirmação explícita e retorno ao cartão normal.")
