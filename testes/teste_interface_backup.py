"""Aba Conta → Backup dos registros (administrador), com APIs inteiramente sintéticas."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_acessibilidade import AUDITORIA
from teste_interface_erros_edicao import Handler

ROOT = Path(__file__).resolve().parents[1]
COPIA = {"nome": "registros-2026-11-29_100000", "arquivos": 42, "bytes": 300000, "criado_em": "2026-11-29T13:00:00+00:00"}


def testar():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for papel in ("admin", "usuario"):
                pagina = browser.new_page(viewport={"width": 360, "height": 900})
                chamadas, erros = [], []
                copias = []
                pagina.on("pageerror", lambda e: erros.append(str(e)))
                pagina.route("**/teste-conta", lambda r: r.fulfill(content_type="text/html", body='''
                    <meta name="viewport" content="width=device-width,initial-scale=1">
                    <link rel="stylesheet" href="/painel/static/estilo.css"><div id="conta"></div><div id="toast"></div>'''))

                def fabrica(papel, copias, chamadas):
                  def api(route):
                      url, metodo = route.request.url, route.request.method
                      if url.endswith("/api/conta"):
                          corpo = {"id": 1, "nome": "Pessoa", "email": "pessoa@exemplo.invalid", "papel": papel, "perfil": {},
                                   "visivel": {}, "publico": {"nome": "Pessoa"},
                                 "campos": ["nome_publico", "bio", "cidade", "site", "instagram", "telefone"]}
                      elif url.endswith("/api/conexoes"):
                          corpo = []
                      elif url.endswith("/api/backups") and metodo == "GET":
                          corpo = {"copias": [c for c in copias if c != "limpo"]}
                      elif url.endswith("/api/backups"):
                          chamadas.append("criar")
                          if len(chamadas) == 1:
                              return route.fulfill(status=409, content_type="application/json",
                                                   body=json.dumps({"detail": {"mensagem": "Há produção em andamento em canal."}}))
                          copias.append(COPIA)
                          corpo = {"ok": True, "copia": COPIA, "canais": 1, "projetos": 4, "banco_contas": True}
                      elif "/api/espaco/limpar" in url:
                          chamadas.append(("limpar", route.request.post_data_json))
                          copias.append("limpo")
                          corpo = {"ok": True, "removidos": 3, "bytes_removidos": 52428800, "preservados": 1, "avisos": []}
                      elif "/api/espaco" in url:
                          limpo = "limpo" in copias
                          corpo = {"dias": 30, "total_bytes": 2147483648, "candidatos_bytes": 0 if limpo else 52428800,
                                   "codigo": "" if limpo else "abc", "projetos": [{"projeto": "c/live-grande", "estado": "agendado",
                                   "total_bytes": 2147483648, "candidatos_bytes": 52428800, "candidatos": 3}]}
                      elif url.endswith("/conferir"):
                          chamadas.append("conferir")
                          corpo = {"ok": True, "arquivos": 42}
                      else:
                          corpo = {}
                      route.fulfill(content_type="application/json", body=json.dumps(corpo))

                  return api

                pagina.route("**/api/**", fabrica(papel, copias, chamadas))
                pagina.goto(f"http://127.0.0.1:{servidor.server_port}/teste-conta")
                pagina.evaluate('''async () => {
                    const {estado}=await import('/painel/static/js/estado.js');
                    estado.sessao={modo:'aberto', usuario:{id:1}}; estado.dados={canais:[], projetos:[], envios:[]};
                    const m=await import('/painel/static/js/conta.js'); m.ligarConta({aoMudar(){}, aoMudarSessao(){}});
                    await m.renderConta();
                }''')
                titulo = pagina.get_by_text("Backup dos registros")
                if papel == "usuario":
                    pagina.get_by_text("Seu perfil").wait_for()
                    assert titulo.count() == 0, "membro não vê o backup da instalação"
                    assert pagina.get_by_text("Espaço em disco").count() == 0
                    assert not erros, erros
                    pagina.close()
                    continue
                titulo.wait_for()
                pagina.get_by_text("Nenhuma cópia ainda.").wait_for()
                criar = pagina.get_by_role("button", name="＋ Criar cópia agora")
                criar.click()
                pagina.get_by_text("produção em andamento").wait_for()
                criar.click()
                pagina.get_by_text("42 registros · 293 KB").wait_for()
                assert "4 live(s)" in pagina.locator("#toast").inner_text()
                pagina.get_by_role("button", name="Conferir a cópia", exact=False).click()
                pagina.get_by_text("Cópia íntegra").wait_for()
                assert chamadas == ["criar", "criar", "conferir"]
                assert "2048 MB" in pagina.locator("#conta").inner_text() and "live-grande" in pagina.locator("#conta").inner_text()
                limpar = pagina.get_by_role("button", name="Limpar 50 MB de arquivos de trabalho")
                limpar.click()
                pagina.get_by_role("dialog").get_by_role("button", name="Voltar").click()
                assert len(chamadas) == 3, "voltar não apaga nada"
                limpar.click()
                pagina.get_by_role("dialog").get_by_role("button", name="Apagar", exact=True).click()
                pagina.get_by_text("Nada para limpar").wait_for()
                assert chamadas[-1] == ("limpar", {"dias": 30, "codigo": "abc"})
                assert "1 arquivo(s) mantidos" in pagina.locator("#toast").inner_text()
                assert "chave" in pagina.locator("#conta").inner_text()
                problemas = pagina.evaluate(AUDITORIA)
                assert not problemas, problemas
                for largura in (360, 1280):
                    pagina.set_viewport_size({"width": largura, "height": 900})
                    assert pagina.evaluate("() => document.documentElement.scrollWidth <= innerWidth")
                assert not erros, erros
                pagina.close()
            browser.close()
    finally:
        servidor.shutdown()
        servidor.server_close()


if __name__ == "__main__":
    testar()
    print("OK: backup só para administrador, erro, criação, lista, conferência e aviso da chave em 360/1280 px.")
