"""Botão de aprovação da revisão, com dados e APIs inteiramente fictícios."""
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
                relatorio = {"nivel": "aviso", "criterios": CRITERIOS, "versao_previa": "previa-1",
                    "editavel": True, "aprovado": False, "shorts": [{"indice": 1, "nivel": "aviso",
                        "selecionado": True, "itens": [{"nivel": "aviso", "texto": "Tradução pendente."}],
                        "versao": "short-1", "revisao_humana": {"estado": "nao_registrada", "itens": {}, "motivo": ""}}]}
                pedidos, pendentes = [], []

                def api(route):
                    if responder_agente(route):
                        return
                    if route.request.method == "GET" and route.request.url.endswith("/destinos"):
                        return route.fulfill(content_type="application/json", body=json.dumps({
                            "contas": [{"chave": "youtube-b", "plataforma": "youtube", "nome": "Canal B",
                                "canal_id": "b", "conta_id": "yt-b", "disponivel": True}],
                            "selecao": ["youtube-b"], "personalizada": False, "previas": [], "envios": [],
                            "editavel": True, "versao_previa": relatorio["versao_previa"]}))
                    if route.request.method == "GET":
                        assert route.request.url.endswith("/b/live/revisao")
                        route.fulfill(content_type="application/json", body=json.dumps(relatorio))
                    else:
                        pedidos.append((route.request.method, route.request.url.split("/b/live/")[1], route.request.post_data_json))
                        if route.request.url.endswith("/revisao-humana/aprovar"):
                            assert route.request.method == "PUT"
                            pendentes.append(route)
                        elif route.request.url.endswith("/publicar"):
                            route.fulfill(content_type="application/json", body='{"ok":true,"publicando":true}')
                        else:
                            raise AssertionError("Ação inesperada: " + route.request.url)

                def abrir_revisao(estado="pendente_revisao"):
                    preparar(page)
                    page.evaluate("""estadoAtual => {p.estado=estadoAtual; p.versao_previa='previa-1';
                        estado.dados.canais[1].youtube={conectado:true};
                        estado.abertos.set(p.id,'revisao'); ui.renderProjetos(); }""", estado)

                page.route("**/api/**", api)
                page.route("**/video-*.mp4*", lambda r: r.fulfill(status=204, body=""))
                page.goto(f"http://127.0.0.1:{server.server_port}/teste-ui")
                abrir_revisao()
                aprovar = page.get_by_role("button", name="Aprovar", exact=True)
                aprovar.wait_for(timeout=3000)
                assert aprovar.is_enabled(), "Aviso de tradução impediu a decisão humana"
                page.get_by_label(CRITERIOS["audio"], exact=True).select_option("corrigir")
                assert aprovar.is_disabled(), "Aprovação apagaria rascunho de revisão"
                page.get_by_role("button", name="Descartar rascunho da conferência", exact=True).click()
                aprovar.click()
                page.get_by_role("button", name="Aprovando…", exact=False).wait_for()
                assert len(pedidos) == 1, "Aprovação iniciou publicação sem outra ação"
                assert pedidos[0] == ("PUT", "revisao-humana/aprovar", {
                    "versao_previa": "previa-1", "versoes_conteudo": {"1": "short-1"}})
                pendentes.pop().fulfill(status=409, content_type="application/json", body=json.dumps({
                    "detail": {"mensagem": "A prévia mudou. Reabra a revisão."}}))
                page.get_by_role("alert").filter(has_text="A prévia mudou").wait_for()
                assert aprovar.is_enabled()
                aprovar.click()
                page.get_by_role("button", name="Aprovando…", exact=False).wait_for()
                relatorio["aprovado"] = True
                pendentes.pop().fulfill(content_type="application/json", body=json.dumps({
                    "aprovado": True, "estado": "aprovado", "versao_previa": "previa-1"}))
                aprovado = page.get_by_role("button", name="Aprovado", exact=True)
                aprovado.wait_for()
                assert aprovado.is_disabled()
                assert page.locator('[data-projeto="b/live"]').count() == 1, "Live aprovada sem envio sumiu do Painel"
                assert "Tradução pendente" in page.locator(".revisao").inner_text()
                assert not any(url == "publicar" for _, url, _ in pedidos)
                # Reabrir o navegador recupera a aprovação informada pelo backend, mesmo após falha no envio.
                page.reload()
                abrir_revisao("erro_publicacao")
                aprovado.wait_for()
                assert aprovado.is_disabled()
                page.locator('[data-etapa="publicar"]').click()
                page.get_by_role("button", name="Tentar agendar de novo", exact=True).wait_for()
                # Uma aprovação sem envio continua com a ação para agendar.
                page.reload()
                abrir_revisao("aprovado")
                aprovado.wait_for()
                assert not page.locator('.etapa-botao.rodando').count(), "Aprovação parada parece envio em andamento"
                page.locator('[data-etapa="publicar"]').click()
                agendar = page.get_by_role("button", name="Agendar", exact=True)
                agendar.wait_for()
                agendar.click()
                page.get_by_role("dialog").get_by_role("button", name="Agendar", exact=True).click()
                page.wait_for_function("document.querySelector('#toast').textContent.includes('Preparando')")
                assert pedidos[-1][1] == "publicar", "Pediu outra aprovação para conteúdo já aprovado"
                # Nova versão remove o indicador e libera uma nova decisão.
                relatorio["aprovado"] = False
                relatorio["shorts"][0]["versao"] = "short-2"
                page.reload()
                abrir_revisao()
                aprovar.wait_for()
                assert aprovar.is_enabled()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    testar()
    print("OK: Aprovar/Aprovado persistente, avisos editoriais, nova versão e agendamento separado, 360/1280 px.")
