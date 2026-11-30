"""Recuperação multicontas com arquivos temporários e YouTube sintético."""
import copy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import teste_contas_publicacao as fixtures
from teste_agendar_recuperado import YouTubeSemData
from teste_seguranca_publicacao import HistoricoFalso
from fastapi import FastAPI
from fastapi.testclient import TestClient
from painel import rotas_reconciliacao as rotas
from esteira import intencoes_publicacao, revisao_humana, versoes_publicacao
from esteira.modulos import m6_publicacao as m6


class ReconciliacaoContas(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.ContasPublicacao()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.p, self.cp = self.f.p, self.f.api
        for c in self.f.canais.values():
            c.caminho_db = c.pasta / 'historico.db'
            c.publicacao.update(dias_semana=['seg', 'ter', 'qua', 'qui', 'sex', 'sab', 'dom'],
                                antecedencia_min_horas=3, intervalo_min_minutos=60)
            c.cfg['publicacao'] = c.publicacao
        self.f.selecionar()
        editoriais = versoes_publicacao.descrever(self.p, self.f.canais['a'])
        self.p.atualizar_status(versoes_shorts={n: {'editada': v, 'aprovada': v} for n, v in editoriais.items()})
        self.cp.aprovar(self.p, self.f.canais['a'])
        self.vistas = {v.canal_id: v for v in self.cp.visoes(self.p)}
        for cid, v in self.vistas.items():
            v.salvar(intencoes_publicacao.ARQUIVO, {'short_1': {
                'estado': 'resultado_desconhecido', 'tentativa': f'tentativa-{cid}',
                'tipo': 'short', 'indice': 1, 'canal_remoto_id': self.f.perfis[cid],
                'versao': v.status['versoes_shorts']['1']['aprovada'],
                'publicar_em': '2099-01-01T20:00:00Z'}})
            v.definir_estado('publicacao_incerta')
        self.p.definir_estado('publicacao_incerta')
        self.youtube = YouTubeSemData()
        self.youtube.canal_remoto_id = 'yt-b'
        self.youtube.itens['video-1']['snippet'].update(channelId='yt-b', title='Vídeo recuperado')
        srv = SimpleNamespace(_projeto=lambda *args: self.p,
                              _canal_cortes=lambda cid: self.f.canais[cid])
        for item in (patch.object(rotas, '_srv', return_value=srv),
                     patch.object(m6, 'servico', return_value=self.youtube),
                     patch.object(m6, 'Historico', HistoricoFalso)):
            item.start()
            self.addCleanup(item.stop)
        app = FastAPI()
        app.include_router(rotas.router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.url = '/api/projetos/a/live/reconciliacao'

    def consultar(self, destino=None, **extras):
        return self.client.post(self.url, json={
            'destino': destino or self.vistas['b'].conta['chave'], 'envio': 'short_1',
            'video_id': 'video-1', **extras})

    def test_lista_pendencias_do_mesmo_short_identificando_cada_conta(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200, r.text)
        itens = r.json()
        self.assertEqual(len(itens), 2)
        self.assertEqual({i['destino'] for i in itens}, {v.conta['chave'] for v in self.vistas.values()})
        self.assertEqual({i['conta_id'] for i in itens}, {'yt-a', 'yt-b'})
        self.assertEqual({i['conta_nome'] for i in itens}, {'a', 'b'})

    def test_associacao_preserva_outra_conta_e_exige_reaprovacao_da_origem(self):
        anterior = copy.deepcopy(self.vistas['a'].ler(intencoes_publicacao.ARQUIVO))
        consulta = self.consultar()
        self.assertEqual(consulta.status_code, 200, consulta.text)
        r = self.consultar(confirmacao=consulta.json()['confirmacao'], conteudo_conferido=True)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()['confirmado'])
        self.assertEqual(r.json().get('destino'), self.vistas['b'].conta['chave'])
        self.assertTrue(r.json().get('aguardando_agendamento'))
        self.assertEqual(self.vistas['b'].status['youtube']['shorts'][0]['id'], 'video-1')
        self.assertEqual(self.vistas['a'].ler(intencoes_publicacao.ARQUIVO), anterior)
        self.assertEqual(self.p.estado, 'publicacao_incerta', 'A outra conta ainda exige recuperação')
        self.vistas['a'].salvar(intencoes_publicacao.ARQUIVO, {})
        self.vistas['a'].definir_estado('aprovado')
        self.assertFalse(self.p.status['versoes_shorts']['1']['aprovada'])
        self.assertEqual(self.youtube.envios, [])
        self.assertEqual(self.youtube.alteracoes, [])

    def test_ultima_associacao_libera_revisao_sem_aprovar(self):
        self.vistas['a'].salvar(intencoes_publicacao.ARQUIVO, {})
        self.vistas['a'].definir_estado('aprovado')
        consulta = self.consultar().json()
        r = self.consultar(confirmacao=consulta['confirmacao'], conteudo_conferido=True)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.p.estado, 'pendente_revisao')
        self.assertIsNone(self.p.status['versoes_shorts']['1']['aprovada'])

    def test_recusa_destino_ausente_desconhecido_ou_com_outro_proprietario(self):
        for dados in ({'envio': 'short_1', 'video_id': 'video-1'},
                      {'destino': 'forjado', 'envio': 'short_1', 'video_id': 'video-1'}):
            r = self.client.post(self.url, json=dados)
            self.assertIn(r.status_code, (404, 409), r.text)
        with patch('painel.contas.dono_do_canal', side_effect=lambda cid: 2 if cid == 'b' else 1):
            r = self.consultar()
        self.assertEqual(r.status_code, 409, r.text)

    def test_confirmacao_de_uma_conta_nao_associa_em_outra(self):
        consulta = self.consultar().json()
        self.youtube.canal_remoto_id = 'yt-a'
        self.youtube.itens['video-1']['snippet']['channelId'] = 'yt-a'
        r = self.consultar(destino=self.vistas['a'].conta['chave'],
                           confirmacao=consulta['confirmacao'], conteudo_conferido=True)
        self.assertEqual(r.status_code, 409, r.text)
        self.assertFalse(self.vistas['a'].status.get('youtube'))

    def test_agenda_mesmo_id_da_conta_com_conferencia_editorial_da_origem(self):
        self.vistas['a'].salvar(intencoes_publicacao.ARQUIVO, {})
        self.vistas['a'].definir_estado('aprovado')
        consulta = self.consultar().json()
        self.consultar(confirmacao=consulta['confirmacao'], conteudo_conferido=True)
        self.p.salvar(revisao_humana.ARQUIVO, {'1': [{
            'versao': versoes_publicacao.descrever(self.p, self.f.canais['a'])['1'],
            'itens': {c: 'ok' for c in revisao_humana.CRITERIOS}, 'motivo': ''}]})
        self.cp.aprovar(self.p, self.f.canais['a'])
        itens = self.client.get(self.url).json()
        self.assertEqual(len(itens), 1)
        self.assertTrue(itens[0]['aguardando_agendamento'])
        self.assertTrue(itens[0]['aprovado'])
        r = self.client.post(self.url + '/agendar-envio', json={
            'destino': self.vistas['b'].conta['chave'], 'indice': 1})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()['id'], 'video-1')
        self.assertEqual(len(self.youtube.alteracoes), 1)
        self.assertEqual(self.youtube.envios, [])
        self.assertFalse(self.vistas['a'].status.get('youtube'))

    def test_agendamento_sem_reaprovacao_e_recusado_sem_alterar_youtube(self):
        self.vistas['a'].salvar(intencoes_publicacao.ARQUIVO, {})
        consulta = self.consultar().json()
        self.consultar(confirmacao=consulta['confirmacao'], conteudo_conferido=True)
        r = self.client.post(self.url + '/agendar-envio', json={
            'destino': self.vistas['b'].conta['chave'], 'indice': 1})
        self.assertEqual(r.status_code, 409, r.text)
        self.assertEqual(self.youtube.alteracoes, [])

    def test_confirmacao_repetida_nao_retira_nova_aprovacao(self):
        self.vistas['a'].salvar(intencoes_publicacao.ARQUIVO, {})
        consulta = self.consultar().json()
        self.consultar(confirmacao=consulta['confirmacao'], conteudo_conferido=True)
        self.cp.aprovar(self.p, self.f.canais['a'])
        r = self.consultar(confirmacao=consulta['confirmacao'], conteudo_conferido=True)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()['ja_registrado'])
        self.assertEqual(self.p.estado, 'aprovado')

    def test_conferencia_reprovada_da_origem_bloqueia_agendamento_da_conta(self):
        self.vistas['a'].salvar(intencoes_publicacao.ARQUIVO, {})
        consulta = self.consultar().json()
        self.consultar(confirmacao=consulta['confirmacao'], conteudo_conferido=True)
        itens = {c: 'ok' for c in revisao_humana.CRITERIOS}
        itens['audio'] = 'corrigir'
        self.p.salvar(revisao_humana.ARQUIVO, {'1': [{
            'versao': versoes_publicacao.descrever(self.p, self.f.canais['a'])['1'],
            'itens': itens, 'motivo': 'Áudio precisa de correção'}]})
        self.cp.aprovar(self.p, self.f.canais['a'])
        r = self.client.post(self.url + '/agendar-envio', json={
            'destino': self.vistas['b'].conta['chave'], 'indice': 1})
        self.assertEqual(r.status_code, 409, r.text)
        self.assertEqual(self.youtube.alteracoes, [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
