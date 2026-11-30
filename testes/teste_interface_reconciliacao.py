"""Recuperação pelo painel, em Chromium, com API e vídeos sintéticos."""
from functools import partial
from http.server import ThreadingHTTPServer
from threading import Thread
import json
from pathlib import Path
import sys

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
                page.route("**/teste-ui", lambda r: r.fulfill(content_type="text/html", body="""
                  <meta name="viewport" content="width=device-width,initial-scale=1">
                  <link rel="stylesheet" href="/painel/static/estilo.css">
                  <div id="lista-projetos"></div><span id="qtd-projetos"></span>
                  <a id="link-agendados"></a><div id="toast"></div>
                """))
                pedidos = []
                estado_api = {"recusar": True}

                def api(route):
                    pedido = route.request
                    assert "/b/live/reconciliacao" in pedido.url, "Usou canal do seletor ou tentou publicar"
                    if pedido.method == "GET":
                        resposta = [{"envio": "short_1", "tipo": "short", "indice": 1, "versao": "versao-1"}]
                    else:
                        dados = pedido.post_data_json
                        pedidos.append(dados)
                        if dados.get("confirmacao"):
                            if estado_api["recusar"]:
                                route.fulfill(status=409, content_type="application/json", body=json.dumps({
                                    "detail": {"mensagem": "O vídeo mudou. Faça nova conferência."}}))
                                return
                            resposta = {"confirmado": True}
                        else:
                            resposta = {"confirmado": False, "confirmacao": "0123456789abcdef", "envio": "short_1",
                                        "remoto": {"id": dados["video_id"], "titulo": "<img src=x> Vídeo encontrado",
                                                   "privacidade": "private", "publicar_em": None}, "versao": "versao-1"}
                    route.fulfill(content_type="application/json", body=json.dumps(resposta))

                page.route("**/api/**", api)
                page.goto(f"http://127.0.0.1:{server.server_port}/teste-ui")
                preparar(page)
                page.evaluate("""() => {
                  p.estado='publicacao_incerta'; p.estado_texto='Resultado desconhecido'; p.atualizado_em='2';
                  estado.abertos.set(p.id,'publicar'); ui.renderProjetos();
                }""")
                campo = page.get_by_label("Link ou ID do vídeo no YouTube", exact=True)
                campo.wait_for(timeout=4000)
                campo.fill("https://youtube.com.evil.invalid/watch?v=id-ficticio")
                page.get_by_role("button", name="Consultar vídeo encontrado", exact=True).click()
                page.get_by_role("alert").filter(has_text="link ou ID").wait_for()
                assert not pedidos, "Consultou ID de um endereço desconhecido"
                campo.fill("https://youtu.be/id-ficticio")
                page.get_by_role("button", name="Consultar vídeo encontrado", exact=True).click()
                botao = page.get_by_role("button", name="Associar vídeo encontrado", exact=True)
                botao.wait_for()
                assert pedidos[-1]["video_id"] == "id-ficticio"
                assert botao.is_disabled(), "Associar liberado sem conferência humana"
                assert page.locator(".conferencia-remota img").count() == 0, "Título remoto virou HTML"
                caixa = page.get_by_label("Conferi o vídeo completo e ele corresponde à versão deste Short.", exact=True)
                caixa.check()
                assert botao.is_enabled()
                campo.fill("outro-id")
                assert botao.count() == 0 or botao.is_disabled(), "Confirmação antiga permaneceu disponível após trocar ID"
                campo.fill("id-ficticio")
                page.get_by_role("button", name="Consultar vídeo encontrado", exact=True).click()
                caixa.check()
                botao.click()
                erro = page.get_by_role("alert").filter(has_text="Faça nova conferência")
                erro.wait_for()
                assert erro.evaluate("e => e === document.activeElement"), "Erro não recebeu foco"
                assert campo.input_value() == "id-ficticio"
                estado_api["recusar"] = False
                page.get_by_role("button", name="Consultar vídeo encontrado", exact=True).click()
                caixa.check()
                botao.click()
                page.get_by_role("status").filter(has_text="ID associado").wait_for()
                assert pedidos[-1]["conteudo_conferido"] is True
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Formulário transborda a tela"
                page.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    testar()
    print("OK: reconciliação pelo painel, confirmação, erro e acessibilidade em 360 e 1280 px.")
