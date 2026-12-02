"""Fluxo DOM de textos/prévia usando dados sintéticos e servidor estático."""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import sys

from playwright.sync_api import sync_playwright
from teste_interface_erros_edicao import Handler

ROOT = Path(__file__).resolve().parents[1]


def preparar(page, usuario=42):
    page.evaluate("""async (usuario) => {
      const {estado} = await import('/painel/static/js/estado.js'); window.estado = estado;
      estado.sessao={usuario:{id:usuario}};
      window.p={id:'b/live',canal:'b',estado:'pendente_revisao',estado_texto:'Revisão',etapa:3,
        shorts:[{indice:1,titulo:'Título original',descricao:'Descrição',tags:['teste'],selecionado:true,
                 gancho:'Gancho',video:'/video-v1.mp4',duracao:30}],
        live:{titulo:'Live teste'},fonte:{nome:'Criador'},criado_em:'2026-11-28',progresso:{pct:100}};
      estado.canalId='a'; estado.dados={projetos:[p],envios:[],canais:[
        {id:'a',trilhas:[{nome:'musica-a.mp3'}]}, {id:'b',trilhas:[{nome:'musica-b.mp3'}]}]};
      estado.abertos.set(p.id,'textos');
      window.textos=await import('/painel/static/js/textos.js');
      window.ui=await import('/painel/static/js/projetos.js'); ui.renderProjetos();
    }""", usuario)


def testar():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.route("**/teste-rascunhos", lambda r: r.fulfill(content_type="text/html", body="""
              <link rel="stylesheet" href="/painel/static/estilo.css">
              <div id="lista-projetos"></div><span id="qtd-projetos"></span>
              <a id="link-agendados"></a><div id="toast"></div>"""))
            page.route("**/video-*.mp4*", lambda r: r.fulfill(status=204, body=""))
            page.goto(f"http://127.0.0.1:{server.server_port}/teste-rascunhos")
            preparar(page)
            assert not page.evaluate("textos.temRascunho(p)"), "abrir Textos criou rascunho sem edição"
            titulo = page.get_by_label("Título", exact=True)
            titulo.fill("Título em edição")
            assert page.evaluate("textos.temRascunho(p)")
            page.evaluate("""() => {p.shorts[0].video='/video-v2.mp4'; p.shorts[0].duracao=42;
              p.shorts[0].erro_refazer='Falha sintética'; ui.renderProjetos();}""")
            assert "video-v2.mp4" in page.locator("video").get_attribute("src"), "prévia ficou na versão anterior"
            assert titulo.input_value() == "Título em edição"
            assert "42 s" in page.locator(".short .meta").inner_text()
            assert "Falha sintética" in page.locator(".short").inner_text()
            page.get_by_text("Mudar o vídeo deste Short", exact=False).click()
            opcoes = page.get_by_label("Música", exact=True).locator("option").all_text_contents()
            assert any("musica-b" in o for o in opcoes) and not any("musica-a" in o for o in opcoes)
            page.reload()
            preparar(page)
            assert page.get_by_label("Título", exact=True).input_value() == "Título em edição", "rascunho perdido após recarga"
            for largura in (360, 1280):
                page.set_viewport_size({"width": largura, "height": 900})
                salvar = page.get_by_role("button", name="Salvar textos", exact=False)
                salvar.scroll_into_view_if_needed()
                caixa = salvar.bounding_box()
                assert caixa and caixa["x"] >= 0 and caixa["x"] + caixa["width"] <= largura + 1
            page.reload()
            preparar(page, usuario=43)
            assert page.get_by_label("Título", exact=True).input_value() == "Título original", "rascunho vazou para outro usuário"
            pendentes = []
            page.route("**/api/**/metadados", lambda r: pendentes.append(r))
            page.get_by_label("Título", exact=True).fill("Título enviado")
            page.get_by_role("button", name="Salvar textos", exact=False).click()
            page.get_by_label("Título", exact=True).fill("Título escrito durante o envio")
            assert pendentes
            pendentes.pop().fulfill(content_type="application/json", body='{"ok":true}')
            page.wait_for_function("document.querySelector('#toast').textContent.includes('Textos salvos')")
            page.reload()
            preparar(page, usuario=43)
            assert page.get_by_label("Título", exact=True).input_value() == "Título escrito durante o envio", "resposta apagou texto posterior"
            page.evaluate("() => {textos.limparRascunho(p); document.activeElement.blur();}")
            page.evaluate("""() => {p.estado='erro_publicacao'; p.detalhe='Falha sintética de envio';
              p.shorts[0].youtube={id:'falso-1'}; estado.abertos.set(p.id,'publicar'); ui.renderProjetos();}""")
            assert page.locator('[data-projeto="b/live"]').count() == 1, "falha de publicação sumiu do Painel"
            page.get_by_role("button", name="Tirar da agenda", exact=True).wait_for(state="visible")
            assert page.get_by_role("button", name="Tentar agendar de novo", exact=True).is_visible()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    testar()
    print("OK: rascunho, prévia, canal do projeto e campos acessíveis.")
