"""Fila sequencial no navegador, sem contas, mídia ou publicação reais."""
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

            def abrir():
                pagina = browser.new_page(viewport={"width": 360, "height": 900})
                pagina.clock.install()
                yt = lambda n: {"projeto": "teste/live", "indice": n, "titulo": f"Vídeo {n}",
                                "quando": f"2099-01-01T{9+n:02}:00:00Z"}
                ig = {"projeto": "teste/live", "indice": 2, "perfil": "teste", "estado": "agendado",
                      "legenda": "Reel 2", "publicar_em": "2099-01-01T11:00:00Z"}
                dados = {"instagram": [ig], "agendados": [yt(1), yt(3), yt(4)], "publicados": [],
                         "retirados": [], "fila": [], "horarios": []}
                posts, pendentes, erros = [], [], []
                pagina.on("pageerror", lambda e: erros.append(str(e)))
                pagina.route("**/teste-lote", lambda r: r.fulfill(content_type="text/html", body='''
                    <meta name="viewport" content="width=device-width,initial-scale=1">
                    <link rel="stylesheet" href="/painel/static/estilo.css">
                    <div id="agendados"></div><div id="toast"></div>'''))

                def api(route):
                    if route.request.method == "GET":
                        return route.fulfill(content_type="application/json", body=json.dumps(dados))
                    posts.append(route.request.url)
                    pendentes.append(route)
                    pagina.evaluate("n => window.totalPosts=n", len(posts))

                pagina.route("**/api/**", api)
                pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-lote#/agendados")
                pagina.evaluate('''async () => {
                    const {estado}=await import('/painel/static/js/estado.js'); window.estado=estado;
                    estado.dados={canais:[{id:'teste',nome:'Teste'},{id:'outro',nome:'Outro'}]};
                    estado.canalId='teste'; estado.aba='agendados';
                    window.agenda=await import('/painel/static/js/agendados.js');
                    await agenda.renderAgendados(true);
                }''')
                return pagina, dados, ig, posts, pendentes, erros

            def confirmar(pagina):
                pagina.get_by_role("button", name="Publicar todos agora", exact=True).click()
                dialogo = pagina.get_by_role("dialog")
                assert "4" in dialogo.inner_text() and "YouTube" in dialogo.inner_text() and "Instagram" in dialogo.inner_text()
                dialogo.get_by_role("button", name="Publicar todos agora", exact=True).click()

            def responder(route, dados, status=200):
                route.fulfill(status=status, content_type="application/json", body=json.dumps(dados))

            pagina, dados, ig, posts, pendentes, erros = abrir()
            botao = pagina.get_by_role("button", name="Publicar todos agora", exact=True)
            assert botao.count() == 1, "a agenda oferece o botão global"
            botao.click()
            pagina.get_by_role("dialog").get_by_role("button", name="Voltar", exact=True).click()
            assert posts == []
            confirmar(pagina)
            pagina.wait_for_function("() => document.querySelector('[data-relatorio-lote]')?.textContent.includes('Publicando')")
            assert len(posts) == 1 and "/1/publicar-agora" in posts[0]
            pagina.evaluate("() => agenda.renderAgendados(true)")
            assert pagina.locator("#agendados button:enabled").count() == 0
            pagina.evaluate("() => document.querySelectorAll('#agendados button').forEach(b=>b.dispatchEvent(new MouseEvent('click')))")
            assert len(posts) == 1
            dados["agendados"].append({"projeto": "teste/nova", "indice": 9, "titulo": "Fora do lote", "quando": "2099-01-01T09:00:00Z"})
            responder(pendentes.pop(0), {"ok": True, "estado": "publicado", "url": "https://youtube.com/shorts/falso-1"})
            pagina.wait_for_function("() => document.querySelector('[data-relatorio-lote]')?.textContent.includes('Reel 2')")
            assert len(posts) == 2 and "/instagram/2/" in posts[1]
            ig["estado"] = "processando"
            responder(pendentes.pop(0), {"ok": True, "estado": "processando"})
            pagina.get_by_text("Aguardando o Instagram confirmar a publicação", exact=True).wait_for()
            pagina.clock.fast_forward(2000)
            assert len(posts) == 2, "processando não autoriza iniciar o próximo"
            ig.update(estado="publicado", url="https://instagram.com/reel/falso-2/")
            pagina.clock.fast_forward(2000)
            pagina.wait_for_function("() => document.querySelector('[data-relatorio-lote]')?.textContent.includes('Publicando 3 de 4')")
            assert len(posts) == 3 and "/3/publicar-agora" in posts[2]
            with pagina.expect_request("**/4/publicar-agora"):
                responder(pendentes.pop(0), {"detail": {"mensagem": "Falha sintética no terceiro"}}, 409)
            pagina.get_by_text("Falha sintética no terceiro", exact=True).wait_for()
            assert len(posts) == 4, "o erro não impede tentar o quarto vídeo"
            responder(pendentes.pop(0), {"ok": True, "estado": "publicado", "url": "https://youtube.com/shorts/falso-4"})
            pagina.get_by_text("Tentativas concluídas", exact=True).wait_for()
            relatorio = pagina.locator("[data-relatorio-lote]")
            assert relatorio.get_by_text("Publicado", exact=True).count() == 3
            assert relatorio.get_by_text("Não iniciado", exact=True).count() == 0
            assert relatorio.get_by_role("link").count() == 3
            assert relatorio.locator("progress").get_attribute("value") == "4"
            pagina.evaluate("() => agenda.renderAgendados(true)")
            assert "Falha sintética no terceiro" in relatorio.inner_text(), "relatório sobrevive ao render periódico"
            assert "Fora do lote" not in relatorio.inner_text(), "snapshot não incorpora novos itens"
            for largura in (360, 1280):
                pagina.set_viewport_size({"width": largura, "height": 900})
                assert pagina.evaluate("() => document.documentElement.scrollWidth <= innerWidth")
            assert not erros, erros
            pagina.close()

            # Caminho feliz completo; cancelados/incertos e antecipação incerta ficam fora.
            pagina, dados, ig, posts, pendentes, erros = abrir()
            dados["instagram"].extend([{**ig, "indice": 20, "estado": "incerto"},
                                       {**ig, "indice": 21, "estado": "cancelado"}])
            dados["agendados"].append({"projeto": "teste/live", "indice": 22, "titulo": "Antecipação incerta",
                                       "quando": "2099-01-01T09:00:00Z", "antecipacao_pendente": True})
            pagina.evaluate("() => agenda.renderAgendados(true)")
            confirmar(pagina)  # a confirmação continua mostrando exatamente quatro elegíveis.
            pagina.wait_for_function("() => document.querySelector('[data-relatorio-lote]')?.textContent.includes('Publicando 1 de 4')")
            for ordem, indice in enumerate((1, 2, 3, 4), 1):
                assert len(posts) == ordem and f"/{indice}/publicar-agora" in posts[-1]
                url = f"https://instagram.com/reel/falso-{indice}/" if indice == 2 else f"https://youtube.com/shorts/falso-{indice}"
                if indice == 2:
                    ig.update(estado="publicado", url=url)
                else:
                    escolhido = next(s for s in dados["agendados"] if s["indice"] == indice)
                    dados["agendados"].remove(escolhido)
                    dados["publicados"].append(escolhido)
                resposta = {"ok": True, "estado": "publicado", "url": url}
                if ordem < 4:
                    with pagina.expect_request("**/publicar-agora"):
                        responder(pendentes.pop(0), resposta)
                    pagina.wait_for_function(f"() => document.querySelector('[data-relatorio-lote]')?.textContent.includes('Publicando {ordem+1} de 4')")
                else:
                    responder(pendentes.pop(0), resposta)
            pagina.get_by_text("Todos os vídeos do lote foram publicados", exact=True).wait_for()
            assert pagina.locator("[data-relatorio-lote]").get_by_text("Publicado", exact=True).count() == 4
            assert pagina.locator("[data-relatorio-lote]").get_by_role("link").count() == 4
            assert pagina.get_by_role("button", name="Publicar todos agora", exact=True).is_disabled()
            assert len(posts) == 4
            assert not erros, erros
            pagina.close()

            # Falha de rede no envio e no refresh final preserva o relatório completo.
            pagina, dados, ig, posts, pendentes, erros = abrir()
            confirmar(pagina)
            pagina.wait_for_function("() => document.querySelector('[data-relatorio-lote]')?.textContent.includes('Publicando 1 de 4')")
            pagina.route("**/api/agenda?**", lambda r: r.abort("failed"))
            pagina.evaluate("() => agenda.renderAgendados(true)")
            assert "Publicando 1 de 4" in pagina.locator("[data-relatorio-lote]").inner_text()
            for n in range(4):
                pagina.wait_for_function("n => window.totalPosts === n", arg=n+1)
                if n < 3:
                    with pagina.expect_request("**/publicar-agora"):
                        pendentes.pop(0).abort("failed")
                else:
                    pendentes.pop(0).abort("failed")
            pagina.get_by_text("Tentativas concluídas", exact=True).wait_for()
            assert len(posts) == 4
            assert pagina.locator("[data-relatorio-lote]").get_by_text("Sem confirmação", exact=True).count() == 4
            assert not erros, erros
            pagina.close()

            # Sem confirmação no Instagram: registra o problema e tenta os próximos uma vez.
            for falha in ("incerto", "ausente", "timeout"):
                pagina, dados, ig, posts, pendentes, erros = abrir()
                dados["agendados"][0]["quando"] = "2099-01-01T12:00:00Z"  # Instagram passa a ser o primeiro.
                pagina.evaluate("() => agenda.renderAgendados(true)")
                confirmar(pagina)
                pagina.wait_for_function("() => document.querySelector('[data-relatorio-lote]')?.textContent.includes('Publicando 1 de 4')")
                assert "/instagram/2/" in posts[0]
                ig["estado"] = "processando"
                responder(pendentes.pop(0), {"ok": True, "estado": "processando"})
                pagina.get_by_text("Aguardando o Instagram confirmar a publicação", exact=True).wait_for()
                if falha == "incerto":
                    ig["estado"] = "incerto"
                    pagina.clock.fast_forward(2000)
                elif falha == "ausente":
                    dados["instagram"] = []
                    pagina.clock.fast_forward(2000)
                else:
                    pagina.clock.fast_forward(300001)
                pagina.wait_for_function("() => document.querySelector('[data-relatorio-lote]')?.textContent.includes('Publicando 2 de 4')")
                assert len(posts) == 2
                for n in range(3):
                    pagina.wait_for_function("n => window.totalPosts === n", arg=n+2)
                    if n < 2:
                        with pagina.expect_request("**/publicar-agora"):
                            responder(pendentes.pop(0), {"ok": True, "estado": "publicado"})
                    else:
                        responder(pendentes.pop(0), {"ok": True, "estado": "publicado"})
                pagina.get_by_text("Tentativas concluídas", exact=True).wait_for()
                assert len(posts) == 4
                assert pagina.locator("[data-relatorio-lote]").get_by_text("Sem confirmação", exact=True).count() == 1
                assert not erros, erros
                pagina.close()

            for mudar in ("canal", "rota", "fechar"):
                pagina, dados, ig, posts, pendentes, erros = abrir()
                confirmar(pagina)
                pagina.wait_for_function("() => document.querySelector('[data-relatorio-lote]')?.textContent.includes('Publicando 1 de 4')")
                if mudar == "canal":
                    pagina.evaluate("() => { estado.canalId='outro'; return agenda.renderAgendados(true); }")
                elif mudar == "rota":
                    pagina.evaluate("() => { estado.aba='painel'; location.hash='#/painel'; }")
                else:
                    pagina.evaluate("() => window.dispatchEvent(new PageTransitionEvent('pagehide'))")
                responder(pendentes.pop(0), {"ok": True, "estado": "publicado"})
                pagina.evaluate("() => { estado.canalId='teste'; estado.aba='agendados'; location.hash='#/agendados'; return agenda.renderAgendados(true); }")
                pagina.get_by_text("Lote interrompido", exact=True).wait_for()
                assert len(posts) == 1, "trocar canal ou rota impede novos envios"
                assert pagina.locator("[data-relatorio-lote]").get_by_text("Não iniciado", exact=True).count() == 3
                assert not erros, erros
                pagina.close()
            browser.close()
    finally:
        servidor.shutdown()
        servidor.server_close()


if __name__ == "__main__":
    testar()
    print("OK: lote sequencial, confirmação, resultados, Instagram, continuidade após erro e troca de contexto.")
