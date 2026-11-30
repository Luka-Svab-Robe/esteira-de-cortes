"""Publicar agora na agenda, com navegador e respostas sintéticas."""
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
            erros, chamadas = [], []
            pagina.on("pageerror", lambda erro: erros.append(str(erro)))
            pagina.route("**/teste-agenda", lambda r: r.fulfill(content_type="text/html", body='''
                <meta name="viewport" content="width=device-width,initial-scale=1">
                <link rel="stylesheet" href="/painel/static/estilo.css">
                <div id="agendados"></div><div id="toast"></div>'''))
            yt = {"projeto": "teste/live", "indice": 2, "titulo": "Momento do YouTube", "quando": "2099-01-01T20:00:00Z"}
            ig = {"projeto": "teste/live", "indice": 3, "perfil": "teste", "estado": "agendado",
                  "legenda": "Momento do Instagram", "publicar_em": "2099-01-01T20:00:00Z"}
            dados = {"instagram": [ig, {**ig, "indice": 4, "estado": "incerto"},
                                    {**ig, "indice": 5, "estado": "cancelado"}],
                     "agendados": [yt], "publicados": [{**yt, "indice": 7}], "retirados": [], "fila": [], "horarios": []}

            def api(route):
                req = route.request
                if req.method == "GET":
                    return route.fulfill(content_type="application/json", body=json.dumps(dados))
                chamadas.append(req.url)
                assert req.headers.get("x-esteira") == "1"
                assert req.url.endswith("/publicar-agora")
                # Executa o evento de novo enquanto a resposta ainda não chegou.
                pagina.evaluate("() => window.botaoAtivo.dispatchEvent(new MouseEvent('click'))")
                if "/instagram/" in req.url:
                    assert req.url.endswith("/api/projetos/teste/live/instagram/3/publicar-agora")
                    ig["estado"] = "processando"
                    resposta = {"ok": True, "estado": "processando"}
                else:
                    assert req.url.endswith("/api/agenda/teste/live/2/publicar-agora")
                    dados["agendados"] = []
                    dados["publicados"].append(yt)
                    resposta = {"ok": True, "estado": "publicado"}
                return route.fulfill(content_type="application/json", body=json.dumps(resposta))

            pagina.route("**/api/**", api)
            pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-agenda")
            pagina.evaluate('''async () => {
                const {estado}=await import('/painel/static/js/estado.js');
                estado.dados={canais:[{id:'teste'}]}; estado.canalId='teste';
                window.agenda=await import('/painel/static/js/agendados.js');
                await agenda.renderAgendados(true);
            }''')
            botoes = pagina.locator("#agendados button").filter(has_text="Publicar agora")
            assert botoes.count() == 2, "só os vídeos agendados oferecem publicação imediata"
            secao_yt = pagina.locator("section").filter(has=pagina.get_by_role("heading", name="Agendados no YouTube"))
            secao_ig = pagina.locator("section").filter(has=pagina.get_by_role("heading", name="Instagram Reels"))
            yt_botao = secao_yt.get_by_role("button", name="Publicar agora", exact=True)
            yt_botao.click()
            dialogo = pagina.get_by_role("dialog")
            assert "YouTube" in dialogo.inner_text() and "Momento do YouTube" in dialogo.inner_text()
            dialogo.get_by_role("button", name="Voltar", exact=True).click()
            assert chamadas == []
            yt_botao.click()
            pagina.evaluate("() => window.botaoAtivo=[...document.querySelectorAll('#agendados button')].find(b=>b.textContent==='Publicar agora' && b.closest('section').textContent.includes('Agendados no YouTube'))")
            dialogo.get_by_role("button", name="Publicar agora", exact=True).click()
            secao_yt.get_by_text("Nada agendado ainda.", exact=True).wait_for()
            assert len(chamadas) == 1
            ig_botao = secao_ig.get_by_role("button", name="Publicar agora", exact=True)
            for largura in (360, 1280):
                pagina.set_viewport_size({"width": largura, "height": 900})
                caixa = ig_botao.bounding_box()
                assert caixa and caixa["x"] >= 0 and caixa["x"] + caixa["width"] <= largura + 1
            ig_botao.click()
            assert "Instagram" in dialogo.inner_text() and "Momento do Instagram" in dialogo.inner_text()
            pagina.evaluate("() => window.botaoAtivo=[...document.querySelectorAll('#agendados button')].find(b=>b.textContent==='Publicar agora')")
            dialogo.get_by_role("button", name="Publicar agora", exact=True).click()
            secao_ig.get_by_text("Processando", exact=True).wait_for()
            assert len(chamadas) == 2
            assert pagina.locator("#agendados button").filter(has_text="Publicar agora").count() == 0
            dados['agendados'] = [{**yt, 'destino': 'youtube-outra', 'conta_nome': 'Outra conta'}]
            dados['instagram'] = [{**ig, 'estado': 'agendado', 'destino': 'instagram-outra', 'conta_nome': 'Outro perfil'}]
            pagina.evaluate('() => agenda.renderAgendados(true)')
            assert pagina.locator('#agendados button').filter(has_text='Publicar agora').count() == 0, 'Conta nova caiu na ação legada'
            publicar_lote = pagina.get_by_role('button', name='Publicar todos agora', exact=True)
            assert publicar_lote.count() == 0 or publicar_lote.is_disabled(), 'Lote legado inclui conta nova'
            assert not erros, erros
            browser.close()
    finally:
        servidor.shutdown()
        servidor.server_close()


if __name__ == "__main__":
    testar()
    print("OK: publicar agora por vídeo/plataforma, confirmação, cancelamento, duplo clique e atualização em 360/1280.")
