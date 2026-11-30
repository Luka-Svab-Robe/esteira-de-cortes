"""Equipe em 3D no Painel: oito bonecos, estados (trabalhando, esperando, livre) e clique que abre a etapa.
Sem rede e sem tocar em dados reais: o navegador recebe projetos falsos."""
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_erros_edicao import Handler

ROOT = Path(__file__).resolve().parents[1]
SERVICOS = ["olheiro", "analista", "tradutor", "editor", "compositor", "redator", "revisor", "agendador"]
PAGINA = """<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="/painel/static/estilo.css">
<section class="equipe3d"><div class="secao-topo"></div><div class="equipe-grade" id="equipe-grade"></div></section>
<div id="toast"></div>"""
PREPARAR = """async () => {
  const {estado} = await import('/painel/static/js/estado.js'); window.estado = estado;
  window.equipe = await import('/painel/static/js/equipe3d.js');
  estado.canalId = 'a';
  estado.dados = {projetos: [], envios: [], agenda: [], canais: [{id: 'a', trilhas: [{nome: 'x.mp3'}], fontes: [], youtube: {}}]};
  equipe.renderEquipe();
}"""
DEFINIR = """(projetos) => { estado.dados.projetos = projetos; equipe.renderEquipe(); }"""
SITUACAO = """(servico) => {
  const c = document.querySelector('.equipe-card[data-servico="' + servico + '"]');
  return {estado: c.dataset.estado, projeto: c.dataset.projeto, texto: c.querySelector('.texto-status').textContent,
          emAcao: c.querySelector('.cena').classList.contains('em-acao')};
}"""


def projeto(id_, **extra):
    base = {"id": id_, "canal": "a", "estado": "em_producao", "etapa": 1, "shorts": [], "trabalhando": False,
            "live": {"titulo": "Live A", "url": ""}, "fonte": {"nome": "Criador"}, "criado_em": "2026-11-28",
            "progresso": {"pct": 10}, "tem_envios": False, "publicando": False, "cancelamento": False}
    base.update(extra)
    return base


def situacao(page, servico):
    return page.evaluate(SITUACAO, servico)


def testar():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            erros = []
            page.on("pageerror", lambda e: erros.append(str(e)))
            page.route("**/teste-equipe", lambda r: r.fulfill(content_type="text/html", body=PAGINA))
            page.goto(f"http://127.0.0.1:{server.server_port}/teste-equipe")
            page.evaluate(PREPARAR)

            ids = page.evaluate("() => [...document.querySelectorAll('.equipe-card')].map((c) => c.dataset.servico)")
            assert ids == SERVICOS, ids
            assert page.evaluate("() => getComputedStyle(document.querySelector('.equipe-card .cubo.torso')).transformStyle") == "preserve-3d"
            largura = page.evaluate("() => document.querySelector('.equipe-card .cubo.torso').getBoundingClientRect().width")
            assert 44 <= largura <= 48, largura  # o torso mede 46 px: os cubos estão montados

            # 1. live já baixada (Baixar feita) e rodando em Momentos: o Analista trabalha
            page.evaluate(DEFINIR, [projeto("a/live-1", estado="em_producao", etapa=1)])
            analista = situacao(page, "analista")
            assert analista["estado"] == "trabalhando" and analista["emAcao"], analista
            assert "Live A" in analista["texto"], analista
            assert situacao(page, "olheiro")["estado"] == "livre"
            assert situacao(page, "revisor")["estado"] == "livre"

            # 2. live pendente de revisão: o Revisor é quem espera, e o clique abre a etapa dela
            page.evaluate(DEFINIR, [projeto("a/live-2", estado="pendente_revisao", etapa=3, shorts=[
                {"indice": 1, "selecionado": True, "titulo": "T", "descricao": "", "tags": [], "gancho": "g",
                 "video": "/v.mp4", "duracao": 30}])])
            revisor = situacao(page, "revisor")
            assert revisor["estado"] == "esperando" and revisor["projeto"] == "a/live-2", revisor
            assert "1 live(s) esperando você" in revisor["texto"], revisor
            assert situacao(page, "analista")["estado"] == "livre"
            page.locator('.equipe-card[data-servico="revisor"]').click()
            page.wait_for_function("() => location.hash.startsWith('#/painel/')")
            assert page.evaluate("() => location.hash") == "#/painel/a%2Flive-2", page.evaluate("() => location.hash")
            assert page.evaluate("() => estado.abertos.get('a/live-2')") == "revisao"

            # 3. nada rodando nem esperando: todos livres, e o Analista para de trabalhar
            page.evaluate(DEFINIR, [])
            assert situacao(page, "revisor") == {"estado": "livre", "projeto": "", "texto": "Nada nesta etapa agora", "emAcao": False}
            assert situacao(page, "analista")["emAcao"] is False
            browser.close()
            assert not erros, erros
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    testar()
    print("OK: equipe em 3D — oito bonecos, estados trabalhando/esperando/livre e clique que abre a etapa.")
