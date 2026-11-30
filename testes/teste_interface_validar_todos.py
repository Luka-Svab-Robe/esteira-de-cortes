"""Validação coletiva no navegador, com API e vídeos fictícios."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_erros_edicao import Handler
from teste_interface_rascunhos import preparar
from teste_interface_conferencia import CRITERIOS, responder_agente

ROOT = Path(__file__).resolve().parents[1]


def testar():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for largura in (360, 1280):
                page = browser.new_page(viewport={"width": largura, "height": 900})
                page.route("**/teste-ui", lambda r: r.fulfill(content_type="text/html", body="""
                  <meta name="viewport" content="width=device-width,initial-scale=1">
                  <link rel="stylesheet" href="/painel/static/estilo.css">
                  <div id="lista-projetos"></div><span id="qtd-projetos"></span>
                  <a id="link-agendados"></a><div id="toast"></div>"""))
                relatorio = {"nivel": "aviso", "criterios": CRITERIOS, "versao_previa": "previa-1", "editavel": True,
                    "shorts": [{"indice": i, "nivel": "aviso", "itens": [], "versao": f"short-{i}",
                        "revisao_humana": {"estado": "nao_registrada", "itens": {}, "motivo": ""}} for i in (1, 2)]}
                pedidos, pendentes = [], []

                def api(route):
                    if responder_agente(route):
                        return
                    if route.request.method == "GET":
                        assert route.request.url.endswith("/b/live/revisao")
                        route.fulfill(content_type="application/json", body=json.dumps(relatorio))
                    else:
                        assert route.request.method == "PUT"
                        assert route.request.url.endswith("/b/live/revisao-humana/validar-todos"), "Executou ação fora da conferência"
                        pedidos.append(route.request.post_data_json)
                        pendentes.append(route)

                page.route("**/api/**", api)
                page.goto(f"http://127.0.0.1:{server.server_port}/teste-ui")
                preparar(page)
                page.evaluate("""() => { p.shorts.push({...p.shorts[0],indice:2});
                  estado.abertos.set(p.id,'revisao'); ui.renderProjetos(); }""")
                validar = page.get_by_role("button", name="Validar tudo", exact=True)
                validar.wait_for(timeout=3000)
                assert "2 vídeos desta live" in page.locator(".validar-todos").inner_text()
                criterio = page.get_by_label(CRITERIOS["audio"], exact=True).first
                criterio.select_option("corrigir")
                assert validar.is_disabled(), "Lote pode apagar anotação em rascunho"
                page.get_by_role("button", name="Descartar rascunho da conferência", exact=True).click()
                assert validar.is_enabled()
                validar.click()
                page.get_by_role("button", name="Validando…", exact=False).wait_for()
                assert page.get_by_role("button", name="Validando…", exact=False).is_disabled()
                assert page.locator(".conferencia-humana select:enabled").count() == 0
                assert page.get_by_role("button", name="Salvar conferência", exact=True).first.is_disabled()
                assert pedidos == [{"versao_previa": "previa-1", "versoes_conteudo": {"1": "short-1", "2": "short-2"}}]
                pendentes.pop(0).fulfill(status=409, content_type="application/json", body=json.dumps({
                    "detail": {"mensagem": "A prévia mudou. Reabra a revisão."}}))
                erro = page.get_by_role("alert").filter(has_text="A prévia mudou")
                erro.wait_for()
                assert erro.evaluate("el => el === document.activeElement")
                assert criterio.input_value() == "pendente"
                assert validar.is_enabled()
                validar.click()
                page.get_by_role("button", name="Validando…", exact=False).wait_for()
                revisoes = {str(i): {"estado": "conferido", "itens": {c: "ok" for c in CRITERIOS}, "motivo": ""} for i in (1, 2)}
                relatorio["versao_previa"] = "previa-2"
                for short in relatorio["shorts"]:
                    short["revisao_humana"] = revisoes[str(short["indice"])]
                pendentes.pop(0).fulfill(content_type="application/json", body=json.dumps({
                    "quantidade": 2, "versao_previa": "previa-2", "revisoes": revisoes}))
                page.get_by_role("status").filter(has_text="2 vídeos validados").wait_for()
                assert page.locator(".conferencia-humana select").count() == 12
                assert all(v == "ok" for v in page.locator(".conferencia-humana select").evaluate_all("els => els.map(e => e.value)"))
                assert len(pedidos) == 2
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                # O botão respeita a leitura sem permissão para editar.
                relatorio["editavel"] = False
                page.locator('[data-etapa="textos"]').click()
                page.locator('[data-etapa="revisao"]').click()
                validar.wait_for()
                assert validar.is_disabled()
                assert page.locator(".conferencia-humana select:enabled").count() == 0
                # Uma resposta antiga não pode alterar a revisão reaberta nem apagar rascunhos novos.
                relatorio["editavel"] = True
                page.locator('[data-etapa="textos"]').click()
                page.locator('[data-etapa="revisao"]').click()
                validar.wait_for()
                validar.click()
                page.get_by_role("button", name="Validando…", exact=False).wait_for()
                page.locator('[data-etapa="textos"]').click()
                page.locator('[data-etapa="revisao"]').click()
                motivo = page.get_by_label("Motivo da correção ou rejeição", exact=True).first
                motivo.wait_for()
                motivo.fill("Anotação feita depois de reabrir a revisão.")
                pendentes.pop(0).fulfill(content_type="application/json", body=json.dumps({
                    "quantidade": 2, "versao_previa": "previa-3", "revisoes": revisoes}))
                page.wait_for_load_state("networkidle")
                assert motivo.input_value() == "Anotação feita depois de reabrir a revisão."
                assert page.evaluate("p.versao_previa") == "previa-2", "Resposta desmontada mudou a nova prévia"
                page.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    testar()
    print("OK: validar todos os critérios de todos os vídeos da live, erros e bloqueios, em 360/1280 px.")
