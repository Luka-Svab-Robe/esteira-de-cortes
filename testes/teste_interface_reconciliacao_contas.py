"""Consulta e confirmação identificam a conta, mesmo com índices de Short iguais."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
from threading import Thread

from playwright.sync_api import sync_playwright
from teste_interface_erros_edicao import Handler
from teste_interface_rascunhos import preparar

ROOT = Path(__file__).resolve().parents[1]


def testar(original=False):
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(ROOT)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={'width': 360, 'height': 900})
            page.route('**/teste-ui', lambda r: r.fulfill(content_type='text/html', body='''
              <meta name="viewport" content="width=device-width,initial-scale=1">
              <link rel="stylesheet" href="/painel/static/estilo.css">
              <div id="app"></div><div id="lista-projetos"></div><span id="qtd-projetos"></span>
              <a id="link-agendados"></a><div id="toast"></div>'''))
            if original:
                js = subprocess.check_output(['git', 'show', ':painel/static/js/reconciliacao.js'], cwd=ROOT)
                page.route('**/painel/static/js/reconciliacao.js',
                           lambda r: r.fulfill(content_type='text/javascript', body=js))
            pedidos = []
            itens = [
                {'envio': 'short_1', 'tipo': 'short', 'indice': 1, 'destino': 'yt-a', 'conta_nome': 'Conta A'},
                {'envio': 'short_1', 'tipo': 'short', 'indice': 1, 'destino': 'yt-b', 'conta_nome': 'Conta B'},
                {'envio': 'short_2', 'tipo': 'short', 'indice': 2, 'destino': 'yt-b', 'conta_nome': 'Conta B',
                 'aguardando_agendamento': True, 'id': 'recuperado', 'aprovado': True}]

            def api(route):
                pedido = route.request
                if pedido.url.endswith('/destinos'):
                    resposta = {'contas': [{'chave': 'yt-b', 'plataforma': 'youtube', 'canal_id': 'b',
                        'conta_id': 'yt-b', 'nome': 'Conta B', 'disponivel': True}],
                        'selecao': ['yt-b'], 'personalizada': False, 'editavel': False,
                        'versao_previa': 'v1', 'previas': [], 'envios': [], 'recuperacao_pendente': True}
                elif pedido.method == 'GET':
                    resposta = itens
                else:
                    dados = pedido.post_data_json
                    pedidos.append((pedido.url, dados))
                    if pedido.url.endswith('/agendar-envio'):
                        resposta = {'ok': True, 'id': 'recuperado', 'publicar_em': '2099-01-01T20:00:00Z'}
                    else:
                        resposta = {'confirmado': bool(dados.get('confirmacao')), 'confirmacao': '0123456789abcdef',
                            'destino': dados.get('destino'), 'remoto': {'id': dados['video_id'], 'titulo': 'Vídeo B',
                                'privacidade': 'private', 'publicar_em': None}}
                route.fulfill(content_type='application/json', body=json.dumps(resposta))

            page.route('**/api/**', api)
            page.goto(f'http://127.0.0.1:{server.server_port}/teste-ui')
            page.evaluate('''async () => {
              const { painelReconciliacao } = await import('/painel/static/js/reconciliacao.js');
              document.querySelector('#app').append(await painelReconciliacao({id:'origem/live'}, () => {}));
            }''')
            envio = page.locator('.form-reconciliacao select')
            labels = envio.locator('option').all_text_contents()
            assert any('Conta B' in label for label in labels), 'Escolha de envio não identifica a conta'
            envio.select_option(label=next(label for label in labels if 'Conta B' in label))
            page.get_by_label('Link ou ID do vídeo no YouTube', exact=True).fill('video-b')
            page.get_by_role('button', name='Consultar vídeo encontrado', exact=True).click()
            botao = page.get_by_role('button', name='Associar vídeo encontrado', exact=True)
            botao.wait_for()
            assert pedidos[-1][1]['destino'] == 'yt-b', 'Consulta perdeu o destino'
            assert pedidos[-1][1]['envio'] == 'short_1'
            page.get_by_label('Conferi o vídeo completo e ele corresponde à versão deste Short.', exact=True).check()
            botao.click()
            page.get_by_role('status').filter(has_text='ID associado').wait_for()
            assert pedidos[-1][1]['destino'] == 'yt-b', 'Confirmação perdeu o destino'
            assert pedidos[-1][1]['conteudo_conferido'] is True
            page.get_by_role('button', name='Agendar este envio', exact=True).click()
            page.wait_for_function('document.body.textContent.includes("Envio agendado")')
            assert pedidos[-1][0].endswith('/reconciliacao/agendar-envio')
            assert pedidos[-1][1] == {'destino': 'yt-b', 'indice': 2}
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            # O projeto continua oferecendo a recuperação após associar e após reaprovar.
            page.reload()
            preparar(page)
            page.locator('[data-etapa="publicar"]').click()
            for estado in ('pendente_revisao', 'aprovado', 'erro_publicacao'):
                page.evaluate('''estadoAtual => {
                  document.activeElement.blur();
                  p.estado = estadoAtual; p.atualizado_em = estadoAtual;
                  estado.abertos.set(p.id, 'publicar'); ui.renderProjetos();
                }''', estado)
                page.locator('#lista-projetos .recuperacao-envio').wait_for()
                page.locator('#lista-projetos .form-reconciliacao select').wait_for()
                assert 'Conta B' in page.locator('#lista-projetos .recuperacao-envio').inner_text()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    testar()
    print('OK: recuperação e agendamento identificam a conta correta em 360 px.')
