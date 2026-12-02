"""Contas de publicação: dados temporários, sem credenciais ou rede."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from esteira import util
from esteira.projeto import Projeto
from esteira.trava_publicacao import ErroPublicacao


class ContasPublicacao(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.canais = {}
        for cid in ('a', 'b', 'estranho'):
            pasta = self.root / 'canais' / cid
            pasta.mkdir(parents=True)
            self.canais[cid] = SimpleNamespace(id=cid, nome=cid, pasta=pasta,
                caminho_token_youtube=pasta / 'token.json', pasta_credenciais=pasta,
                pasta_trilhas=pasta / 'trilhas', cfg={'cortes': {}, 'publicacao': {}, 'instagram': {}},
                publicacao={'horarios_shorts': ['20:00'], 'dias_semana': ['seg'], 'fuso_horario': 'UTC'})
        self.p = Projeto(self.root / 'projetos' / 'a' / 'live')
        self.p.salvar_status({'tipo': 'cortes', 'estado': 'pendente_revisao', 'live': {'id': 'live'}})
        self.p.salvar('metadados.json', {'shorts': [{'indice': 1, 'selecionado': True, 'titulo': 'Título', 'descricao': 'Descrição', 'tags': [], 'inicio': 0, 'fim': 30}]})
        self.p.salvar('shorts/shorts.json', [{'indice': 1, 'inicio': 0, 'duracao': 30}])
        self.p.p('shorts/corte_1.mp4').write_bytes(b'video sintetico')
        self.perfis = {'a': 'yt-a', 'b': 'yt-b', 'estranho': 'yt-z'}
        patches = [patch('esteira.canal.Canal.carregar', side_effect=lambda c: self.canais[c]),
            patch('esteira.canal.Canal.listar', return_value=list(self.canais)),
            patch('painel.contas.dono_do_canal', side_effect=lambda c: 2 if c == 'estranho' else 1),
            patch('painel.contas.usuario', return_value={'ativo': True}),
            patch('painel.contas.canais_do_usuario', side_effect=lambda u: ['a', 'b'] if u == 1 else ['estranho']),
            patch('esteira.youtube_conexao.perfil_conectado', side_effect=lambda c: {'id': self.perfis[c.id], 'titulo': c.id}),
            patch('esteira.youtube_conexao.validar_token_configurado'),
            patch('esteira.instagram_conexao.situacao', return_value={'conectado': False, 'perfil': {}}),
            patch('esteira.projeto.PASTA_PROJETOS', self.root / 'projetos')]
        for p in patches:
            p.start(); self.addCleanup(p.stop)
        from esteira import contas_publicacao
        self.api = contas_publicacao

    def resumo(self):
        return self.api.resumo(self.p, 1)

    def selecionar(self, contas=None):
        r = self.resumo()
        chaves = contas or [c['chave'] for c in r['contas'] if c['plataforma'] == 'youtube']
        return self.api.selecionar(self.p, 1, chaves, r['versao_previa'])

    def test_catalogo_so_dono_e_selecao_persistida(self):
        r = self.selecionar()
        self.assertEqual({c['canal_id'] for c in r['contas']}, {'a', 'b'})
        self.assertEqual(len(r['selecao']), 2)
        self.assertEqual(self.resumo()['selecao'], r['selecao'])
        self.assertEqual(len(r['previas']), 2)
        self.assertEqual(self.p.estado, 'pendente_revisao')

    def test_payload_outro_dono_e_zero_e_cas(self):
        r = self.resumo()
        for chaves, versao in [([], r['versao_previa']), (['forjada'], r['versao_previa']), (r['selecao'], 'antiga')]:
            with self.assertRaises(ErroPublicacao):
                self.api.selecionar(self.p, 1, chaves, versao)
        with self.assertRaises(ErroPublicacao): self.api.resumo(self.p, 2)

    def test_identidade_trocada_nao_herda_aprovacao(self):
        self.selecionar()
        self.api.aprovar(self.p, self.canais['a'])
        self.perfis['b'] = 'nova-conta'
        with self.assertRaises(ErroPublicacao): self.api.validar(self.api.visoes(self.p)[1], self.canais['b'])

    def test_estado_isolado_sem_copiar_midia(self):
        self.selecionar()
        a, b = self.api.visoes(self.p)
        a.atualizar_status(youtube={'shorts': [{'indice': 1, 'id': 'sucesso'}]})
        self.assertFalse(b.status.get('youtube'))
        self.assertFalse(self.p.status.get('youtube'))
        self.assertEqual(a.p('shorts/corte_1.mp4'), self.p.p('shorts/corte_1.mp4'))
        self.assertEqual(len(Projeto.listar()), 1)
        with self.assertRaises(ErroPublicacao): self.selecionar()

    def test_aprovacao_invalida_apos_texto_ou_bytes_mudar(self):
        self.selecionar()
        self.api.aprovar(self.p, self.canais['a'])
        a = next(v for v in self.api.visoes(self.p) if v.canal_id == 'a')
        self.api.validar(a, self.canais['a'])
        self.p.p('shorts/corte_1.mp4').write_bytes(b'outro video')
        with self.assertRaises(ErroPublicacao): self.api.validar(a, self.canais['a'])

    def test_legado_personalizado_nao_converte_ao_ler(self):
        m = self.p.ler('metadados.json')
        m['shorts'].append({'indice': 2, 'selecionado': True, 'destinos': ['instagram'], 'inicio': 40, 'fim': 70})
        self.p.salvar('metadados.json', m)
        r = self.resumo()
        self.assertTrue(r['personalizada'])
        self.assertFalse(self.p.p(self.api.ARQUIVO).exists())

    def test_revogacao_dono_bloqueia_worker(self):
        self.selecionar()
        self.api.aprovar(self.p, self.canais['a'])
        with patch('painel.contas.dono_do_canal', side_effect=lambda c: 2 if c == 'b' else 1):
            with self.assertRaises(ErroPublicacao): self.api.validar(self.api.visoes(self.p)[1], self.canais['b'])

    def test_envio_incerto_da_conta_abre_recuperacao_na_live(self):
        self.selecionar()
        self.api.aprovar(self.p, self.canais['a'])
        def perder_resposta(visao, canal, **kwargs):
            visao.definir_estado('publicacao_incerta')
            raise ErroPublicacao('Resposta perdida')
        with patch('esteira.modulos.m6_publicacao.publicar_cortes', side_effect=perder_resposta):
            with self.assertRaises(ErroPublicacao):
                self.api.publicar(self.p, self.canais['a'])
        self.assertEqual(self.p.estado, 'publicacao_incerta')

    def test_identidade_duplicada_indisponivel(self):
        self.perfis['b'] = 'yt-a'
        yt = [c for c in self.resumo()['contas'] if c['plataforma'] == 'youtube']
        self.assertTrue(all(not c['disponivel'] for c in yt))


if __name__ == '__main__': unittest.main()
