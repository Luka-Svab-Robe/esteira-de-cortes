"""Etapa Publicar: agendar um envio recuperado sem data, com APIs inteiramente sintéticas."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_acessibilidade import AUDITORIA
from teste_interface_erros_edicao import Handler

ROOT = Path(__file__).resolve().parents[1]


def testar():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            pagina = browser.new_page(viewport={"width": 360, "height": 900})
            chamadas, erros = [], []
            respostas = [(409, {"detail": {"mensagem": "Aprove a versão atual deste Short na Revisão antes de agendar o envio."}}),
                         (200, {"ok": True, "publicar_em": "2030-01-01T23:00:00+00:00", "id": "video-1"})]
            pagina.on("pageerror", lambda e: erros.append(str(e)))
            pagina.route("**/teste-publicar", lambda r: r.fulfill(content_type="text/html", body='''
                <meta name="viewport" content="width=device-width,initial-scale=1">
                <link rel="stylesheet" href="/painel/static/estilo.css">
                <div id="lista-projetos"></div><span id="qtd-projetos"></span><a id="link-agendados"></a><div id="toast"></div>'''))

            def api(route):
                if route.request.method == "GET":
                    return route.fulfill(content_type="application/json", body="{}")
                chamadas.append(route.request.url)
                status, corpo = respostas.pop(0)
                route.fulfill(status=status, content_type="application/json", body=json.dumps(corpo))

            pagina.route("**/api/**", api)
            pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-publicar")
            pagina.evaluate('''async () => {
                const {estado}=await import('/painel/static/js/estado.js');
                estado.sessao={usuario:{id:1}};
                const curto=(n, yt)=>({indice:n,titulo:`Corte ${n}`,descricao:'',tags:[],selecionado:true,video:'/v.mp4',duracao:30,youtube:yt});
                window.p={id:'c/live',canal:'c',estado:'pendente_revisao',estado_texto:'Revisão',etapa:7,versao_previa:'v',
                  shorts:[curto(1,{id:'video-1',publicar_em:null}), curto(2,{id:'video-2',publicar_em:'2030-01-02T23:00:00Z'}),
                          curto(3,null)], live:{titulo:'Live'}, fonte:{nome:'Criador'}, criado_em:'2026-11-28', progresso:{pct:100}};
                estado.canalId='c'; estado.dados={projetos:[p],envios:[],canais:[{id:'c',youtube:{conectado:true},horarios:['20:00']}]};
                estado.abertos.set(p.id,'publicar'); window.mudou=0;
                window.ui=await import('/painel/static/js/projetos.js'); ui.renderProjetos();
            }''')
            botao = pagina.get_by_role("button", name="Agendar o envio do Short 1 no próximo horário")
            botao.wait_for()
            assert pagina.get_by_role("button", name="Agendar o envio do Short 2 no próximo horário").count() == 0
            assert "nada é reenviado" in pagina.locator(".etapa-texto").inner_text()
            botao.click()
            pagina.get_by_text("Aprove a versão atual").wait_for()
            assert chamadas == [f"http://127.0.0.1:{servidor.server_port}/api/agenda/c/live/1/agendar-envio"]
            pagina.get_by_role("button", name="Agendar o envio do Short 1 no próximo horário").click()
            pagina.get_by_text("Short 1 agendado para").wait_for()
            assert len(chamadas) == 2
            problemas = pagina.evaluate(AUDITORIA)
            assert not problemas, problemas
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
    print("OK: só o envio sem data oferece agendar, erro explicado, sucesso informado e controles acessíveis.")
