"""Assistente Instagram com navegador e API sintéticos, sem conta real."""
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
            navegador = pw.chromium.launch()
            pagina = navegador.new_page(viewport={"width": 360, "height": 900})
            erros = []
            pagina.on("pageerror", lambda erro: erros.append(str(erro)))
            pagina.route("**/teste-instagram", lambda r: r.fulfill(content_type="text/html", body='''
              <meta name="viewport" content="width=device-width,initial-scale=1">
              <link rel="stylesheet" href="/painel/static/estilo.css"><div id="toast"></div>'''))
            info = {"configurado": False, "conectado": False, "verificado": False, "pendente": False,
                    "perfil": {}, "perfis": [], "horarios": ["20:00"], "dias": ["seg", "qua"], "fuso": "America/Sao_Paulo"}
            chamadas = []

            def api(route):
                req = route.request
                chamadas.append((req.method, req.url, req.post_data_json if req.method != "GET" else None))
                dados = req.post_data_json if req.method != "GET" else {}
                resposta = {"ok": True}
                if req.url.endswith("/configuracao"):
                    if req.method == "PUT":
                        assert dados["app_id"] == "12345"
                        assert dados["app_secret"] == "segredo-sintetico"
                        info["configurado"] = True
                    resposta = info
                elif req.url.endswith("/conectar"):
                    resposta = {"url": "https://www.facebook.com/v27.0/dialog/oauth?state=falso", "tentativa": "tentativa-falsa"}
                elif req.url.endswith("/retorno"):
                    if "errado" in dados["url"]:
                        return route.fulfill(status=400, content_type="application/json", body=json.dumps({"detail": {"mensagem": "Confira o endereço de retorno da Meta."}}))
                    info.update(pendente=True, tentativa="tentativa-falsa", perfis=[{"id": "999", "username": "cortes_teste", "nome": "Cortes teste"}])
                    resposta = info
                elif req.url.endswith("/confirmar"):
                    assert dados == {"tentativa": "tentativa-falsa", "perfil_id": "999"}
                    info.update(conectado=True, verificado=True, pendente=False, perfil=info["perfis"][0])
                    resposta = {"ok": True, "perfil": info["perfil"]}
                elif req.url.endswith("/agenda"):
                    info.update(horarios=dados["horarios"], dias=dados["dias"], fuso=dados["fuso"])
                else:
                    raise AssertionError(req.url)
                route.fulfill(content_type="application/json", body=json.dumps(resposta))

            pagina.route("**/api/**", api)
            pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-instagram")
            pagina.evaluate('''async () => {
              const {estado}=await import('/painel/static/js/estado.js'); estado.sessao={usuario:{id:42}};
              window.ig=await import('/painel/static/js/instagram.js');
              window.abrir=()=>ig.abrirInstagram({id:'ana',nome:'Canal Ana',horarios:['19:00'],dias:['seg']},()=>{});
              await abrir();
            }''')
            pagina.get_by_role("heading", name="Prepare o acesso na Meta", exact=True).wait_for()
            pagina.get_by_label("ID do aplicativo Meta", exact=True).fill("12345")
            pagina.get_by_label("Segredo do aplicativo Meta", exact=True).fill("segredo-sintetico")
            pagina.get_by_role("button", name="Salvar acesso e continuar", exact=True).click()
            pagina.get_by_role("heading", name="Conecte e confirme seu Instagram", exact=True).wait_for()
            pagina.get_by_role("button", name="Gerar autorização da Meta", exact=True).click()
            pagina.get_by_role("link", name="Abrir autorização da Meta", exact=True).wait_for()
            pagina.get_by_label("Endereço de retorno da Meta", exact=True).fill("https://www.facebook.com/connect/login_success.html#errado")
            pagina.get_by_role("button", name="Conferir perfis", exact=True).click()
            pagina.get_by_role("alert").filter(has_text="Confira o endereço").wait_for()
            pagina.get_by_label("Endereço de retorno da Meta", exact=True).fill("https://www.facebook.com/connect/login_success.html#access_token=token-falso&state=falso")
            pagina.get_by_role("button", name="Conferir perfis", exact=True).click()
            pagina.get_by_role("button", name="Confirmar @cortes_teste", exact=True).wait_for()
            assert not info["conectado"], "retorno ativou perfil antes da confirmação"
            pagina.get_by_role("button", name="Fechar", exact=True).click()
            pagina.evaluate("() => abrir()")
            pagina.get_by_role("button", name="Confirmar @cortes_teste", exact=True).click()
            horario = pagina.get_by_label("Horários do Instagram", exact=True)
            horario.fill("21:30, 22:30")
            for largura in (360, 1280):
                pagina.set_viewport_size({"width": largura, "height": 900})
                botao = pagina.get_by_role("button", name="Salvar horários e continuar", exact=True)
                caixa = botao.bounding_box()
                assert caixa and caixa["x"] >= 0 and caixa["x"] + caixa["width"] <= largura + 1
            pagina.get_by_role("button", name="Salvar horários e continuar", exact=True).click()
            pagina.get_by_role("heading", name="Instagram preparado", exact=True).wait_for()
            assert info["horarios"] == ["21:30", "22:30"]
            assert "aprovar" in pagina.locator("#instagram-corpo").inner_text().lower()
            pagina.screenshot(path=str(ROOT / "logs/instagram-wizard-1280.png"))
            assert not erros, erros
            assert all("/canais/ana/instagram/" in url for _, url, _ in chamadas)
            assert not any("/aprovar" in url or "/publicar" in url for _, url, _ in chamadas)
            assert pagina.evaluate("() => JSON.stringify({...localStorage,...sessionStorage})").find("token-falso") == -1
            pagina.get_by_role("button", name="Fechar", exact=True).click()
            pagina.evaluate('''async () => {
              const {estado}=await import('/painel/static/js/estado.js');
              window.textos=await import('/painel/static/js/textos.js');
              estado.dados={canais:[{id:'ana',nome:'Canal Ana',instagram:{conectado:true,perfil:{username:'cortes_teste'}}}]};
              window.projeto={id:'ana/live',canal:'ana',shorts:[{indice:1,titulo:'Momento da live',descricao:'Live de Teste',
                tags:[],selecionado:true,destinos:['youtube'],instagram_legenda:null,inicio:100,duracao:25}]};
              document.body.append(textos.painelTextos(projeto,true,()=>{}));
            }''')
            pagina.get_by_label("Instagram Reels", exact=True).check()
            pagina.get_by_label("YouTube", exact=True).uncheck()
            pagina.get_by_label("Legenda do Instagram", exact=True).fill("Meu Reel com crédito da live")
            edicoes = pagina.evaluate("() => textos.edicoes(projeto)")
            assert edicoes[0]["destinos"] == ["instagram"]
            assert edicoes[0]["instagram_legenda"] == "Meu Reel com crédito da live"
            pagina.evaluate("() => { document.querySelector('figure.short').parentNode.replaceWith(textos.painelTextos(projeto,true,()=>{})); }")
            assert pagina.get_by_label("Instagram Reels", exact=True).is_checked()
            assert not pagina.get_by_label("YouTube", exact=True).is_checked()
            assert pagina.get_by_label("Legenda do Instagram", exact=True).input_value() == "Meu Reel com crédito da live"
            navegador.close()
    finally:
        servidor.shutdown()
        servidor.server_close()


if __name__ == "__main__":
    testar()
    print("OK: assistente Instagram, confirmação, agenda e larguras 360/1280, sem publicação.")
