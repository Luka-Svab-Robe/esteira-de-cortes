"""Refazer live já publicada: tela "Antes de refazer" com alertas, OK cancela só na esteira e segue (APIs sintéticas)."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_acessibilidade import AUDITORIA
from teste_interface_erros_edicao import Handler

ROOT = Path(__file__).resolve().parents[1]
PREPARO = {"consulta_ok": True, "codigo": "abc123", "mudancas": [], "contagem": {"publico": 2},
           "shorts": [{"indice": 1, "id": "a", "url": "https://youtube.com/shorts/a", "estado": "publico", "conferido": True},
                      {"indice": 2, "id": "b", "url": "", "estado": "publico", "conferido": True}],
           "alertas": [{"nivel": "erro", "texto": "2 vídeo(s) estão PÚBLICOS no YouTube e continuam lá."},
                       {"nivel": "info", "texto": "Na esteira: os envios vão para o histórico de cancelados."}]}


def testar():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            pagina = browser.new_page(viewport={"width": 360, "height": 900})
            chamadas, erros = [], []
            pagina.on("pageerror", lambda e: erros.append(str(e)))
            pagina.route("**/teste-refazer", lambda r: r.fulfill(content_type="text/html", body="""
              <meta name="viewport" content="width=device-width,initial-scale=1">
              <link rel="stylesheet" href="/painel/static/estilo.css">
              <div id="lista-projetos"></div><span id="qtd-projetos"></span><a id="link-agendados"></a><div id="toast"></div>"""))

            def api(route):
                url, metodo = route.request.url, route.request.method
                if metodo == "GET":
                    return route.fulfill(content_type="application/json", body="{}")
                chamadas.append(url.split("/api/")[1])
                corpo = route.request.post_data_json
                if url.endswith("/refazer/preparar"):
                    return route.fulfill(content_type="application/json", body=json.dumps(PREPARO))
                if url.endswith("/refazer/cancelar-local"):
                    assert corpo == {"codigo": "abc123"}, corpo
                    return route.fulfill(content_type="application/json", body=json.dumps({"cancelados": 2, "estado": "pendente_revisao"}))
                return route.fulfill(content_type="application/json", body=json.dumps({"ok": True, "envio": "x"}))

            pagina.route("**/api/**", api)
            pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-refazer")
            pagina.evaluate("""async () => {
              const {estado} = await import('/painel/static/js/estado.js');
              window.projeto = {id:'teste/live',canal:'teste',estado:'erro',estado_texto:'Erro',
                detalhe:'Este projeto tem envios no YouTube: cancele o agendamento antes de editar.',erro_tecnico:'',
                etapa:4,shorts:[{indice:1,titulo:'Corte 1',video:'',selecionado:true,destinos:['youtube'],youtube:{id:'a'}}],trabalhando:false,publicando:false,tem_envios:true,publicacao_ativa:true,
                criado_em:'2026-11-28',atualizado_em:'1',live:{titulo:'Easter eggs'},fonte:{nome:'Teste'},opcoes:{},
                progresso:{pct:100,rotulo:'Erro'}};
              estado.dados={projetos:[projeto],envios:[],canais:[]};
              estado.abertos.set(projeto.id,'editar');
              window.ui=await import('/painel/static/js/projetos.js');
              ui.renderProjetos();
            }""")
            refazer = pagina.get_by_role("button", name="Refazer todos os Shorts", exact=False)
            refazer.click()
            dialogo = pagina.get_by_role("dialog")
            dialogo.get_by_text("Antes de refazer").wait_for()
            assert "PÚBLICOS" in dialogo.inner_text() and "Short 2" in dialogo.inner_text()
            assert chamadas == ["projetos/teste/live/refazer/preparar"], chamadas
            problemas = pagina.evaluate(AUDITORIA)
            assert not problemas, problemas
            dialogo.get_by_role("button", name="Voltar").click()  # voltar não cancela nem refaz
            assert chamadas == ["projetos/teste/live/refazer/preparar"], chamadas
            refazer.click()
            pagina.get_by_role("dialog").get_by_role("button", name="OK, cancelar só na esteira e refazer").click()
            pagina.wait_for_function("() => document.querySelector('#toast').textContent.length > 0")
            pagina.wait_for_timeout(300)
            assert chamadas[1:] == ["projetos/teste/live/refazer/preparar", "projetos/teste/live/refazer/cancelar-local",
                                    "projetos/teste/live/etapas/edicao"], chamadas
            # Reiniciar etapa com envios: uma tela só (alertas + o que a etapa faz)
            pagina.evaluate("""() => { Object.assign(projeto,{estado:'erro',publicacao_ativa:true,tem_envios:true,atualizado_em:'2'});
              ui.renderProjetos(); }""")
            antes = len(chamadas)
            reiniciar = pagina.get_by_role("button", name="Reiniciar a etapa Editar")
            assert reiniciar.is_enabled(), "reiniciar precisa abrir a tela de alertas"
            reiniciar.click()
            dialogo = pagina.get_by_role("dialog")
            dialogo.get_by_text("Refazer todos os Shorts do zero?", exact=False).wait_for()
            dialogo.get_by_role("button", name="OK, cancelar só na esteira e refazer").click()
            pagina.wait_for_function(f"() => true")
            pagina.wait_for_timeout(500)
            assert chamadas[antes:] == ["projetos/teste/live/refazer/preparar", "projetos/teste/live/refazer/cancelar-local",
                                        "projetos/teste/live/etapas/editar/reiniciar"], chamadas[antes:]
            assert pagina.get_by_role("dialog").count() == 0, "não pode abrir uma segunda confirmação"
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
    print("OK: tela de alertas antes de refazer, Voltar não muda nada, OK cancela só na esteira e segue (Refazer todos e "
          "Reiniciar etapa numa tela só), acessibilidade e 360/1280 px.")
