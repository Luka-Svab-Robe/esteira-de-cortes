"""Checklist editorial no navegador, sem autenticação ou publicação reais."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_erros_edicao import Handler
from teste_interface_rascunhos import preparar

ROOT = Path(__file__).resolve().parents[1]
CRITERIOS = {"contexto": "Contexto do trecho", "fidelidade": "Fidelidade da fala e do gancho",
             "direitos": "Permissão e música", "legibilidade": "Legibilidade e sincronismo da legenda",
             "enquadramento": "Enquadramento", "audio": "Clareza do áudio"}


def testar():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 360, "height": 900})
            page.route("**/teste-ui", lambda r: r.fulfill(content_type="text/html", body="""
              <meta name="viewport" content="width=device-width,initial-scale=1">
              <link rel="stylesheet" href="/painel/static/estilo.css">
              <div id="lista-projetos"></div><span id="qtd-projetos"></span>
              <a id="link-agendados"></a><div id="toast"></div>
            """))
            pedidos = []
            pendentes = []
            def api(route):
                # rotas do agente de revisão e da revisão automatizada (leitura): respostas vazias
                if route.request.method == "GET" and route.request.url.endswith("/revisao/agente"):
                    return route.fulfill(content_type="application/json", body=json.dumps({"mensagens": []}))
                if route.request.method == "GET" and route.request.url.endswith("/revisao/automatica"):
                    return route.fulfill(content_type="application/json", body=json.dumps(
                        {"feito_em": None, "analise": [], "ia": {"usada": False, "motivo": ""}, "desatualizada": False}))
                if route.request.method == "GET":
                    assert route.request.url.endswith("/b/live/revisao")
                    resposta = {"nivel": "aviso", "criterios": CRITERIOS, "versao_previa": "previa-1", "editavel": True,
                                "shorts": [{"indice": 1, "nivel": "aviso", "itens": [], "versao": "short-1",
                                            "video": "/video-do-relatorio.mp4",
                                            "revisao_humana": {"estado": "nao_registrada", "itens": {}, "motivo": ""}}]}
                else:
                    assert route.request.url.endswith("/b/live/shorts/1/revisao-humana"), "Tentou outra operação"
                    pedidos.append(route.request.post_data_json)
                    pendentes.append(route)
                    return
                route.fulfill(content_type="application/json", body=json.dumps(resposta))

            page.route("**/api/**", api)
            page.goto(f"http://127.0.0.1:{server.server_port}/teste-ui")
            preparar(page)
            page.evaluate("""() => { p.versao_previa='previa-1'; estado.abertos.set(p.id,'revisao');
              p.atualizado_em='2'; ui.renderProjetos(); }""")
            fidelidade = page.get_by_label(CRITERIOS["fidelidade"], exact=True)
            fidelidade.wait_for(timeout=4000)
            assert page.locator(".conferencia-video").get_attribute("src") == "/video-do-relatorio.mp4", "Player usa retrato antigo do cartão"
            assert "Tudo certo para publicar" not in page.locator(".revisao").inner_text()
            fidelidade.select_option("corrigir")
            motivo = page.get_by_label("Motivo da correção ou rejeição", exact=True)
            motivo.fill("O gancho inverte a fala do criador.")
            page.locator('[data-etapa="textos"]').click()
            page.locator('[data-etapa="revisao"]').click()
            fidelidade.wait_for()
            assert fidelidade.input_value() == "corrigir", "Perdeu o rascunho ao trocar etapa"
            assert motivo.input_value() == "O gancho inverte a fala do criador."
            for c, rotulo in CRITERIOS.items():
                if c != "fidelidade":
                    page.get_by_label(rotulo, exact=True).select_option("ok")
            page.get_by_role("button", name="Salvar conferência", exact=True).click()
            motivo.fill("Anotação escrita enquanto a resposta não chegou.")
            assert page.get_by_role("button", name="Salvando…").is_disabled(), "Edição liberou outro pedido simultâneo"
            pendentes[0].fulfill(content_type="application/json", body=json.dumps({
                "revisao": {"estado": "corrigir"}, "versao_previa": "previa-2"}))
            page.get_by_role("status").filter(has_text="Conferência salva").wait_for()
            assert pedidos[-1]["itens"]["fidelidade"] == "corrigir"
            assert pedidos[-1]["motivo"] == "O gancho inverte a fala do criador."
            assert pedidos[-1]["versao_previa"] == "previa-1"
            assert pedidos[-1]["versao_conteudo"] == "short-1"
            page.locator('[data-etapa="textos"]').click()
            page.locator('[data-etapa="revisao"]').click()
            motivo.wait_for()
            assert motivo.input_value() == "Anotação escrita enquanto a resposta não chegou.", "Resposta apagou edição posterior"
            page.get_by_role("button", name="Salvar conferência", exact=True).click()
            page.locator('[data-etapa="textos"]').click()
            page.locator('[data-etapa="revisao"]').click()
            motivo.wait_for()
            motivo.fill("Anotação da nova instância do formulário.")
            pendentes[1].fulfill(content_type="application/json", body=json.dumps({
                "revisao": {"estado": "corrigir"}, "versao_previa": "previa-3"}))
            page.locator('[data-etapa="textos"]').click()
            page.locator('[data-etapa="revisao"]').click()
            motivo.wait_for()
            assert motivo.input_value() == "Anotação da nova instância do formulário.", "Resposta de formulário desmontado apagou o rascunho"
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    testar()
    print("OK: revisão humana, rascunho e salvamento separado de aprovação, em 360 px.")
