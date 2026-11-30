"""Seleção privada e execução por identidade, reutilizando a mídia na origem.

As visões são adaptadores dos executores existentes: somente os registros de
publicação têm namespace. Nunca são criados outros projetos nem copiados tokens.
"""
from __future__ import annotations

import copy
from contextlib import ExitStack, contextmanager

from . import util, youtube_conexao
from .canal import Canal
from .projeto import Projeto
from .trava_publicacao import ErroPublicacao, trava_publicacao

ARQUIVO = 'destinos_contas.json'


def configurado(projeto):
    return not isinstance(projeto, VisaoDestino) and hasattr(projeto, 'p') and projeto.p(ARQUIVO).is_file()


def _dono(canal_id, esperado=None):
    from painel import contas
    dono = contas.dono_do_canal(canal_id)
    if dono is None or (esperado is not None and dono != esperado):
        raise ErroPublicacao('Esta conta de publicação não pertence ao proprietário da live.')
    pessoa = contas.usuario(dono)
    if not pessoa or not pessoa.get('ativo'):
        raise ErroPublicacao('O proprietário da conta está inativo.')
    return dono


def catalogo(usuario_id):
    from painel import contas
    from . import instagram_conexao
    saida = []
    for cid in contas.canais_do_usuario(usuario_id):
        try:
            _dono(cid, usuario_id)
            c = Canal.carregar(cid)
        except (ErroPublicacao, FileNotFoundError, ValueError):
            continue
        for rede in ('youtube', 'instagram'):
            perfil, disponivel, motivo = {}, False, ''
            try:
                if rede == 'youtube':
                    perfil = youtube_conexao.perfil_conectado(c)
                    if perfil.get('id'):
                        youtube_conexao.validar_token_configurado(c)
                        disponivel = True
                    cfg = c.publicacao
                    agenda = {'horarios': cfg.get('horarios_shorts', ['20:00']), 'dias': cfg.get('dias_semana', []),
                              'fuso': cfg.get('fuso_horario', 'America/Sao_Paulo')}
                else:
                    info = instagram_conexao.situacao(c)
                    perfil = info.get('perfil') or {}
                    disponivel = bool(info.get('conectado') and info.get('verificado', True))
                    cfg = c.cfg.get('instagram', {})
                    agenda = {'horarios': cfg.get('horarios', ['20:00']), 'dias': cfg.get('dias', []),
                              'fuso': cfg.get('fuso', 'America/Sao_Paulo')}
            except Exception:
                motivo = 'Reconecte e confirme esta conta antes de publicar.'
                agenda = {'horarios': [], 'dias': [], 'fuso': 'America/Sao_Paulo'}
            rid = str(perfil.get('id') or '')
            # Também mostra a conexão indisponível; sua chave muda ao confirmar outra identidade.
            chave = f'{rede}-' + util.hash_dados([rede, cid, rid])
            saida.append({'chave': chave, 'plataforma': rede, 'canal_id': cid, 'conta_id': rid,
                          'nome': perfil.get('titulo') or perfil.get('nome') or c.nome,
                          'username': perfil.get('username') or perfil.get('handle') or '',
                          'conectado': disponivel, 'disponivel': bool(disponivel and rid),
                          'motivo': motivo or ('' if disponivel and rid else 'Conecte e confirme esta conta.'), **agenda})
    for conta in saida:
        if conta['conta_id'] and sum(c['plataforma'] == conta['plataforma'] and c['conta_id'] == conta['conta_id'] for c in saida) > 1:
            conta.update(disponivel=False, motivo='Esta identidade está em mais de uma conexão. Mantenha uma única conexão para publicar.')
    return saida


def _selecao(projeto, contas):
    salvo = projeto.ler(ARQUIVO)
    if salvo is not None:
        return salvo.get('destinos', []), False
    from .destinos_publicacao import destinos
    redes = [destinos(s) for s in (projeto.ler('metadados.json', {}) or {}).get('shorts', []) if s.get('selecionado')]
    personalizada = len({tuple(r) for r in redes}) > 1
    plataformas = {r for grupo in redes for r in grupo}
    return [c['chave'] for c in contas if c['canal_id'] == projeto.canal_id and c['plataforma'] in plataformas], personalizada


def _textos(projeto, conta):
    from .cortes.hashtags import finalizar
    from .instagram_publicacao import legenda
    canal = Canal.carregar(conta['canal_id'])
    saida = []
    for s in (projeto.ler('metadados.json', {}) or {}).get('shorts', []):
        if not s.get('selecionado'):
            continue
        titulo, descricao, tags = finalizar(s.get('titulo', ''), s.get('descricao', ''), s.get('tags', []), canal.cfg.get('cortes', {}))
        texto = legenda(s, canal, projeto) if conta['plataforma'] == 'instagram' else ''
        from .metadados import limitar_tags
        tags = limitar_tags(tags)
        saida.append({'destino': conta['chave'], 'indice': s['indice'], 'titulo': titulo,
                      'descricao': descricao, 'tags': tags, 'legenda': texto})
    return saida


def assinatura(projeto):
    """Parte da precondição pública: conexões e textos finais, sem segredos."""
    dono = _dono(projeto.canal_id)
    contas = catalogo(dono)
    selecao, personalizada = _selecao(projeto, contas)
    previas = [t for c in contas if c['chave'] in selecao for t in _textos(projeto, c)]
    return {'contas': contas, 'selecao': selecao, 'personalizada': personalizada, 'previas': previas}


def _ativa(visao):
    return bool(visao.tem_envios_youtube() or visao.ler('cancelamento.json') or
                any(i.get('estado') != 'cancelado' for i in visao.ler('instagram_fila.json', []) or []))


def editavel(projeto):
    if configurado(projeto):
        return not any(_ativa(v) for v in visoes(projeto))
    return not (projeto.tem_envios_youtube() or projeto.ler('cancelamento.json') or
                any(i.get('estado') != 'cancelado' for i in projeto.ler('instagram_fila.json', []) or []))


def resumo(projeto, usuario_id):
    _dono(projeto.canal_id, usuario_id)
    dados = assinatura(projeto)
    from .versoes_publicacao import versao_previa
    recuperar = any(v.estado == 'publicacao_incerta' or any(
        s.get('id') and not s.get('publicar_em') and not s.get('restricao') and not s.get('publicado_em')
        for s in (v.status.get('youtube') or {}).get('shorts', []))
        for v in visoes(projeto) if v.conta['plataforma'] == 'youtube') if configurado(projeto) else False
    return {**dados, 'estado': projeto.estado, 'editavel': editavel(projeto), 'versao_previa': versao_previa(projeto),
            'recuperacao_pendente': recuperar, 'envios': envios(projeto)}


@contextmanager
def travas(projeto, contas=None):
    # A origem protege seleção/edição. Destinos são adquiridos sempre em ordem.
    canais = {projeto.canal_id}
    canais.update(c['canal_id'] for c in (contas or (projeto.ler(ARQUIVO, {}) or {}).get('contas', [])))
    with ExitStack() as stack:
        for cid in sorted(canais):
            stack.enter_context(trava_publicacao(Canal.carregar(cid)))
        yield


def selecionar(projeto, usuario_id, chaves, versao_previa):
    _dono(projeto.canal_id, usuario_id)
    contas = catalogo(usuario_id)
    with travas(projeto, contas):
        from .versoes_publicacao import versao_previa as atual
        if not versao_previa or versao_previa != atual(projeto):
            raise ErroPublicacao('A prévia mudou. Atualize e revise antes de salvar os destinos.')
        if not isinstance(chaves, list) or not chaves or any(not isinstance(k, str) for k in chaves) or len(set(chaves)) != len(chaves):
            raise ErroPublicacao('Escolha ao menos uma conta válida, sem repetir destinos.')
        escolhidas = [c for c in contas if c['chave'] in chaves and c['disponivel']]
        if len(escolhidas) != len(chaves):
            raise ErroPublicacao('Uma conta escolhida está indisponível ou não pertence a você. Atualize as conexões.')
        if not editavel(projeto):
            raise ErroPublicacao('Conclua o cancelamento ou a reconciliação dos envios antes de trocar destinos.')
        anterior = projeto.ler(ARQUIVO, {}) or {}
        projeto.salvar(ARQUIVO, {'usuario_id': usuario_id, 'destinos': sorted(chaves),
            'contas': sorted(escolhidas, key=lambda c: c['chave']), 'geracao': int(anterior.get('geracao', 0)) + 1})
        projeto.definir_estado('pendente_revisao', 'Confira as contas e os textos finais antes de aprovar.')
        return resumo(projeto, usuario_id)


class VisaoDestino(Projeto):
    """Mesmo projeto e mídia; somente o estado de envio pertence à conta."""
    def __init__(self, origem, conta):
        super().__init__(origem.pasta)
        self.origem, self.conta = origem, conta
        self.raiz = origem.p('publicacao', 'contas', conta['chave'])

    @property
    def canal_id(self):
        return self.conta['canal_id']

    @property
    def status(self):
        base = {k: v for k, v in self.origem.status.items() if k not in
                ('youtube', 'instagram', 'versoes_shorts', 'estado', 'eventos', 'youtube_cancelado', 'youtube_cancelamentos')}
        return {**base, **(util.ler_json(self.raiz / 'status.json', {}) or {}), 'canal': self.canal_id}

    def p(self, *partes):
        relativo = '/'.join(str(p).replace('\\', '/') for p in partes)
        if relativo in ('status.json', 'instagram_fila.json', 'cancelamento.json') or relativo.startswith('publicacao/'):
            return self.raiz.joinpath(*partes)
        return self.origem.p(*partes)

    def ler(self, relativo, padrao=None):
        if relativo == 'metadados.json':
            dados = copy.deepcopy(self.origem.ler(relativo, padrao) or {})
            for s in dados.get('shorts', []):
                s['destinos'] = [self.conta['plataforma']]
                override = next((i for i in (self.status.get('metadados_envio') or {}).get('shorts', []) if i.get('indice') == s.get('indice')), {})
                if override.get('selecionado') is False:
                    s['selecionado'] = False
            return dados
        return super().ler(relativo, padrao)

    def salvar(self, relativo, dados):
        if relativo == 'metadados.json':
            # Restrições/duplicatas de uma conta não podem desmarcar outras contas.
            self.atualizar_status(metadados_envio=dados)
            return
        return super().salvar(relativo, dados)


def visoes(projeto):
    salvo = projeto.ler(ARQUIVO, {}) or {}
    return [VisaoDestino(projeto, c) for c in salvo.get('contas', [])]


def projetos_do_canal(canal_id=None, plataforma=None):
    """Inclui origens de outros canais e preserva a leitura de projetos legados."""
    saida = []
    for p in Projeto.listar():
        if configurado(p):
            for v in visoes(p):
                if (canal_id is not None and v.canal_id != canal_id) or (plataforma and v.conta['plataforma'] != plataforma):
                    continue
                try:
                    dono = _dono(p.canal_id)
                    if p.ler(ARQUIVO).get('usuario_id') != dono:
                        continue
                    _dono(v.canal_id, dono)
                except ErroPublicacao:
                    continue
                saida.append(v)
        elif canal_id is None or getattr(p, 'canal_id', canal_id) == canal_id:
            saida.append(p)
    return saida


def _validar_identidade(visao, canal):
    dono = _dono(visao.origem.canal_id)
    salvo = visao.origem.ler(ARQUIVO, {}) or {}
    if salvo.get('usuario_id') != dono:
        raise ErroPublicacao('A propriedade da live mudou; selecione e aprove os destinos novamente.')
    _dono(canal.id, dono)
    atual = next((c for c in catalogo(dono) if c['chave'] == visao.conta['chave']), None)
    if not atual or not atual['disponivel'] or canal.id != visao.canal_id:
        raise ErroPublicacao('A conexão ou a identidade da conta mudou. Reconecte a conta original ou revise os destinos.')
    return atual


def descrever(visao, canal):
    from .versoes_publicacao import descrever as editorial
    versoes = editorial(visao.origem, Canal.carregar(visao.origem.canal_id))
    textos = _textos(visao.origem, visao.conta)
    return {str(t['indice']): util.hash_dados({'editorial': versoes[str(t['indice'])], 'texto': t,
                'conta': visao.conta['chave'], 'agenda': canal.cfg.get(visao.conta['plataforma'] == 'instagram' and 'instagram' or 'publicacao', {}),
                'geracao': visao.origem.ler(ARQUIVO)['geracao']}) for t in textos}


def aprovar(projeto, canal):
    vistas = visoes(projeto)
    if not vistas:
        raise ErroPublicacao('Escolha ao menos uma conta antes de aprovar.')
    # Valida todas antes de autorizar qualquer uma.
    registros = []
    for v in vistas:
        c = Canal.carregar(v.canal_id)
        _validar_identidade(v, c)
        registros.append((v, descrever(v, c)))
    projeto.definir_estado('pendente_revisao', 'Gravando aprovação das contas selecionadas.')
    for v, versoes in registros:
        v.atualizar_status(estado='aprovado', versoes_shorts={n: {'editada': h, 'aprovada': h} for n, h in versoes.items()},
                          aprovada_em=util.agora_iso(), cancelada=False, metadados_envio={})
    projeto.definir_estado('aprovado')


def validar(visao, canal):
    _validar_identidade(visao, canal)
    if visao.status.get('cancelada') or visao.estado not in ('aprovado', 'erro_publicacao', 'publicando', 'agendado', 'publicacao_incerta'):
        raise ErroPublicacao('Este destino precisa de aprovação antes de enviar.')
    if visao.origem.estado in ('descartado', 'reprovado', 'pendente_revisao') or visao.origem.ler('cancelamento.json'):
        raise ErroPublicacao('A live precisa de nova aprovação ou tem cancelamento pendente.')
    atuais = descrever(visao, canal)
    aprovadas = visao.status.get('versoes_shorts') or {}
    if not atuais or set(atuais) != set(aprovadas) or any(aprovadas[n].get('aprovada') != h for n, h in atuais.items()):
        raise ErroPublicacao('O vídeo, os textos ou a conta mudaram. Revise e aprove novamente antes de enviar.')
    from .versoes_publicacao import validar_envios_existentes
    validar_envios_existentes(visao, atuais)
    return atuais


def publicar(projeto, canal, simular=False):
    from . import instagram_publicacao
    from .modulos import m6_publicacao
    resultados, erros = {}, []
    with travas(projeto):
        for v in visoes(projeto):
            c = Canal.carregar(v.canal_id)
            try:
                if not simular:
                    validar(v, c)
                executor = instagram_publicacao.agendar if v.conta['plataforma'] == 'instagram' else m6_publicacao.publicar_cortes
                resultados[v.conta['chave']] = executor(v, c, simular=simular)
            except Exception as exc:
                erros.append(str(exc) if isinstance(exc, ErroPublicacao) else 'Falha ao publicar nesta conta; confira a conexão.')
                v.atualizar_status(erro=erros[-1])
        if not simular:
            incerto = any(v.estado == 'publicacao_incerta' for v in visoes(projeto))
            projeto.definir_estado('publicacao_incerta' if incerto else 'erro_publicacao' if erros else 'agendado', ' '.join(erros))
        if erros:
            raise ErroPublicacao(' '.join(erros))
    return resultados


def envios(projeto):
    saida = []
    for v in visoes(projeto):
        estado = v.status
        existentes = {}
        for s in (estado.get('youtube') or {}).get('shorts', []):
            existentes[s['indice']] = {**s, 'estado': 'agendado'}
        for i in (v.ler('publicacao/intencoes.json', {}) or {}).values():
            if i.get('indice') is not None and i['indice'] not in existentes:
                existentes[i['indice']] = {**i, 'estado': {'resultado_desconhecido': 'incerto', 'concluido': 'agendado'}.get(i.get('estado'), i.get('estado'))}
        for i in v.ler('instagram_fila.json', []) or []:
            existentes[i['indice']] = i
        for s in (projeto.ler('metadados.json', {}) or {}).get('shorts', []):
            if not s.get('selecionado'):
                continue
            i = existentes.get(s['indice'], {})
            saida.append({'destino': v.conta['chave'], 'indice': s['indice'], 'estado': i.get('estado') or ('cancelado' if estado.get('cancelada') else 'aguardando'),
                          'url': i.get('url', ''), 'erro': i.get('erro') or estado.get('erro', ''), 'publicar_em': i.get('publicar_em')})
    return saida


def cancelar(projeto, destino=None, indice=None):
    from . import instagram_publicacao
    from .modulos import m6_publicacao
    _dono(projeto.canal_id)
    vistas = [v for v in visoes(projeto) if destino is None or v.conta['chave'] == destino]
    if not vistas:
        raise ErroPublicacao('Conta de publicação não encontrada.')
    resultados = []
    with travas(projeto):
        for v in vistas:
            c = Canal.carregar(v.canal_id)
            _validar_identidade(v, c)
            if v.conta['plataforma'] == 'instagram':
                for i in v.ler('instagram_fila.json', []) or []:
                    if (indice is None or i['indice'] == indice) and i.get('estado') not in ('cancelado', 'publicado', 'publicado_sem_link'):
                        resultados.append(instagram_publicacao.cancelar(v, c, i['indice']))
            elif v.tem_envios_youtube() or v.ler('cancelamento.json'):
                if indice is not None:
                    from painel.rotas_agenda import _retirar_short
                    from .modulos import restricoes_youtube
                    resultados.append(_retirar_short(v, c, indice, m6_publicacao, restricoes_youtube))
                else:
                    resultados.append(m6_publicacao.cancelar_agendamento(v, c))
            if indice is None:
                v.atualizar_status(cancelada=True)
        if not any(_ativa(v) for v in visoes(projeto)):
            projeto.definir_estado('pendente_revisao', 'Publicações canceladas. Confira antes de aprovar novamente.')
    return {'ok': True, 'resultados': resultados}


def retomar(projeto, destino, indice=None):
    from . import instagram_publicacao
    from .modulos import m6_publicacao
    with travas(projeto):
        v = next((v for v in visoes(projeto) if v.conta['chave'] == destino), None)
        if v is None:
            raise ErroPublicacao('Conta de publicação não encontrada.')
        c = Canal.carregar(v.canal_id)
        validar(v, c)
        if v.status.get('cancelada'):
            raise ErroPublicacao('Este destino foi cancelado e precisa de nova aprovação.')
        if v.conta['plataforma'] == 'youtube':
            return m6_publicacao.publicar_cortes(v, c)
        respostas = []
        for item in v.ler('instagram_fila.json', []) or []:
            if (indice is None or item['indice'] == indice) and item.get('estado') == 'bloqueado':
                respostas.append(instagram_publicacao.retomar(v, c, item['indice']))
        return {'ok': True, 'resultados': respostas}
