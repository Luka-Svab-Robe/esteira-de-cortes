"""Seleção e aprovação por conta com navegador e API sintéticos."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_erros_edicao import Handler
from teste_interface_rascunhos import preparar

ROOT = Path(__file__).resolve().parents[1]


def testar():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for largura in (360, 1280):
                page = browser.new_page(viewport={"width": largura, "height": 900})
                erros, pedidos = [], []
                page.on("pageerror", lambda e: erros.append(str(e)))
                page.route("**/teste-ui", lambda r: r.fulfill(content_type="text/html", body='''
                  <meta name="viewport" content="width=device-width,initial-scale=1">
                  <link rel="stylesheet" href="/painel/static/estilo.css">
                  <div id="lista-projetos"></div><span id="qtd-projetos"></span>
                  <a id="link-agendados"></a><div id="toast"></div>'''))
                contas = [{"chave": k, "plataforma": rede, "canal_id": canal, "conta_id": k,
                           "nome": nome, "username": k, "conectado": ok, "disponivel": ok,
                           "motivo": "Conexão vencida" if not ok else "", "horarios": ["21:30"],
                           "dias": ["seg"], "fuso": "America/Sao_Paulo"}
                          for k, rede, canal, nome, ok in [
                              ("yt-a", "youtube", "a", "Conta A", True),
                              ("yt-b", "youtube", "b", "Conta B", True),
                              ("ig-c", "instagram", "c", "Conta C", True),
                              ("ig-x", "instagram", "x", "Conta vencida", False)]]
                info = {"contas": contas, "selecao": ["yt-a"], "personalizada": False, "editavel": True,
                        "versao_previa": "v1", "previas": [], "envios": []}
                falha = {"salvar": False}
                agenda = {"horarios": [], "fila": [], "publicados": [], "retirados": [],
                          "agendados": [{"projeto": "b/live", "destino": "yt-b", "indice": 1,
                            "plataforma": "youtube", "conta_nome": "Conta B", "conta_id": "yt-b", "canal_destino": "b",
                            "estado": "agendado", "url": "https://youtube.invalid/video", "erro": "", "quando": None}],
                          "instagram": [{"projeto": "b/live", "destino": "ig-c", "indice": 1, "plataforma": "instagram",
                            "conta_nome": "Conta C", "conta_id": "ig-c", "canal_destino": "c", "estado": "erro",
                            "url": None, "erro": "Falha sintética desta conta", "publicar_em": None}]}

                def responder(route):
                    req = route.request
                    dados = req.post_data_json if req.method != "GET" else None
                    pedidos.append((req.method, req.url.split("/api/")[-1], dados))
                    if "/api/agenda?" in req.url:
                        return route.fulfill(json=agenda)
                    if req.url.endswith("/retomar") or req.url.endswith("/cancelar"):
                        return route.fulfill(json={"ok": True})
                    if req.url.endswith("/destinos"):
                        if req.method == "PUT":
                            if falha["salvar"]:
                                return route.fulfill(status=409, json={"detail": "Falha ao salvar destinos"})
                            assert dados["versao_previa"] == info["versao_previa"]
                            info.update(selecao=dados["destinos"], personalizada=False, versao_previa="v2")
                        info["previas"] = [{"destino": k, "indice": 1, "titulo": "Título final " + k,
                                            "descricao": "Crédito da origem", "tags": ["tagfinal"],
                                            "legenda": "Legenda final com crédito " + k} for k in info["selecao"]]
                        return route.fulfill(json=info)
                    if req.url.endswith("/metadados"):
                        info["versao_previa"] = "v-texto"
                        return route.fulfill(json={"ok": True})
                    if req.url.endswith("/aprovar"):
                        assert dados["versao_previa"] == info["versao_previa"]
                        return route.fulfill(json={"ok": True})
                    raise AssertionError(req.url)

                page.route("**/api/**", responder)
                page.goto(f"http://127.0.0.1:{server.server_port}/teste-ui")
                preparar(page)
                page.locator('[data-etapa="publicar"]').click()
                page.get_by_role("heading", name="Onde publicar", exact=True).wait_for(timeout=4000)
                page.get_by_label("Conta B · @yt-b · canal b", exact=True).check()
                page.get_by_label("Conta C · @ig-c · canal c", exact=True).check()
                assert page.get_by_label("Conta vencida · @ig-x · canal x", exact=True).is_disabled()
                assert page.get_by_role("button", name="Aprovar e agendar", exact=True).is_disabled()
                page.get_by_role("button", name="Revisar destinos e textos", exact=True).click()
                page.get_by_text("1 corte(s) × 3 conta(s) = 3 publicações", exact=True).wait_for()
                page.get_by_role("heading", name="Título final yt-b", exact=True).wait_for()
                assert "Legenda final com crédito ig-c" in page.locator(".destinos-publicacao").inner_text()
                assert "21:30" in page.locator(".destinos-publicacao").inner_text()
                assert not any(u.endswith("/aprovar") or u.endswith("/publicar") for _, u, _ in pedidos)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.get_by_role("button", name="Aprovar e agendar", exact=True).click()
                page.get_by_role("dialog").wait_for()
                assert "3 publicações" in page.get_by_role("dialog").inner_text()
                page.get_by_role("button", name="Voltar", exact=True).click()
                page.reload()
                preparar(page)
                page.locator('[data-etapa="publicar"]').click()
                page.get_by_label("Conta C · @ig-c · canal c", exact=True).wait_for()
                assert page.get_by_label("Conta C · @ig-c · canal c", exact=True).is_checked()
                page.get_by_label("Conta B · @yt-b · canal b", exact=True).uncheck()
                falha["salvar"] = True
                page.get_by_role("button", name="Revisar destinos e textos", exact=True).click()
                page.get_by_role("alert").filter(has_text="Falha ao salvar").wait_for()
                assert page.get_by_role("button", name="Aprovar e agendar", exact=True).is_disabled()
                assert not page.get_by_label("Conta B · @yt-b · canal b", exact=True).is_checked()
                falha["salvar"] = False
                page.get_by_role("button", name="Revisar destinos e textos", exact=True).click()
                page.get_by_role("button", name="Aprovar e agendar", exact=True).wait_for(state="visible")
                page.evaluate("() => {estado.rascunhos.set(p.id,{1:{titulo:'Novo texto',descricao:'Descrição',tags:[],selecionado:true}});}")
                page.get_by_role("button", name="Aprovar e agendar", exact=True).click()
                page.get_by_text("Textos atualizados. Confira a nova prévia antes de aprovar.", exact=True).wait_for()
                assert not any(u.endswith("/aprovar") for _, u, _ in pedidos)
                page.get_by_role("button", name="Aprovar e agendar", exact=True).click()
                page.get_by_role("dialog").get_by_role("button", name="Agendar", exact=True).click()
                page.wait_for_function("document.querySelector('#toast').textContent.includes('Preparando')")
                assert any(u.endswith("/aprovar") for _, u, _ in pedidos)
                # Personalizada não deve virar seleção global ao abrir.
                info.update(personalizada=True)
                before = len([1 for m, _, _ in pedidos if m == "PUT"])
                page.reload(); preparar(page)
                page.locator('[data-etapa="publicar"]').click()
                page.get_by_text("Seleção personalizada por Short", exact=True).wait_for()
                assert len([1 for m, _, _ in pedidos if m == "PUT"]) == before
                # A alteração remota da prévia exige outra leitura humana.
                info["versao_previa"] = "v-remota"
                page.get_by_role("button", name="Aprovar e agendar", exact=True).click()
                page.get_by_text("A prévia mudou. Confira as contas e os textos antes de aprovar.", exact=True).wait_for()
                assert not page.get_by_role("dialog").count()
                page.evaluate('''async () => {
                  document.querySelector('#lista-projetos').replaceChildren();
                  const raiz=document.createElement('div'); raiz.id='agendados'; document.body.append(raiz);
                  window.agenda=await import('/painel/static/js/agendados.js'); await agenda.renderAgendados(true);
                }''')
                page.get_by_role("heading", name="Agendados no YouTube", exact=False).wait_for()
                lista = page.locator("#agendados")
                assert "Conta B" in lista.inner_text() and "Conta C" in lista.inner_text()
                assert "Falha sintética desta conta" in lista.inner_text()
                assert lista.get_by_role("button", name="Retomar nesta conta", exact=True).count() == 1
                lista.get_by_role("button", name="Retomar nesta conta", exact=True).click()
                page.get_by_role("dialog").get_by_role("button", name="Retomar nesta conta", exact=True).click()
                page.wait_for_function("document.querySelector('#toast').textContent.includes('Solicitação')")
                assert any(u.endswith('/destinos/ig-c/1/retomar') for _, u, d in pedidos)
                info.update(contas=[], selecao=[], personalizada=False)
                page.reload(); preparar(page)
                page.locator('[data-etapa="publicar"]').click()
                page.get_by_text("Nenhuma conta disponível. Conecte uma conta em Conta → Conexões.", exact=True).wait_for()
                assert page.get_by_role("button", name="Aprovar e agendar", exact=True).is_disabled()
                assert not erros, erros
                page.close()
            browser.close()
    finally:
        server.shutdown(); server.server_close()


if __name__ == "__main__":
    testar()
    print("OK: destinos, persistência, aprovação, rascunhos, erros e larguras 360/1280.")
