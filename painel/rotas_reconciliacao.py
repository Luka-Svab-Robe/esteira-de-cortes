"""Conferência de envios incertos, sem iniciar uploads ou alterar vídeos remotos."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StrictBool, StrictInt

from esteira import contas_publicacao as contas, reconciliacao_publicacao as reconciliacao
from esteira.trava_publicacao import ErroPublicacao

router = APIRouter()


def _srv():
    from painel import servidor
    return servidor


@router.get("/api/projetos/{canal}/{pasta}/reconciliacao")
def pendencias(canal: str, pasta: str):
    origem = _srv()._projeto(canal, pasta)
    if not contas.configurado(origem):
        return reconciliacao.pendencias(origem)
    try:
        saida = []
        for vista in contas.visoes(origem):
            if vista.conta['plataforma'] != 'youtube':
                continue
            vista, c = _alvo(canal, pasta, vista.conta['chave'])
            dados = _dados_conta(vista)
            saida.extend({**i, **dados} for i in reconciliacao.pendencias(vista))
            for s in (vista.status.get('youtube') or {}).get('shorts', []):
                if not s.get('id') or s.get('publicar_em') or s.get('restricao') or s.get('publicado_em'):
                    continue
                try:
                    contas.validar(vista, c)
                    aprovado = True
                except ErroPublicacao:
                    aprovado = False
                saida.append({**dados, 'envio': f"short_{s['indice']}", 'tipo': 'short', 'indice': s['indice'],
                              'id': s['id'], 'aguardando_agendamento': True, 'aprovado': aprovado})
        return saida
    except ErroPublicacao as exc:
        raise HTTPException(409, {'mensagem': str(exc)}) from None


def _dados_conta(projeto):
    conta = projeto.conta
    return {'destino': conta['chave'], 'conta_nome': conta.get('nome') or conta.get('username') or conta['conta_id'],
            'conta_id': conta['conta_id'], 'canal_destino': conta['canal_id']}


def _alvo(canal, pasta, destino):
    srv = _srv()
    origem = srv._projeto(canal, pasta)  # também exige a propriedade da origem
    if not contas.configurado(origem):
        if destino is not None:
            raise HTTPException(404, {'mensagem': 'Conta de publicação não encontrada.'})
        return origem, srv._canal_cortes(canal)
    if not destino:
        raise HTTPException(409, {'mensagem': 'Escolha a conta de destino do envio a recuperar.'})
    vista = next((v for v in contas.visoes(origem) if v.conta['chave'] == destino), None)
    if vista is None:
        raise HTTPException(404, {'mensagem': 'Conta de publicação não encontrada.'})
    if vista.conta['plataforma'] != 'youtube':
        raise HTTPException(409, {'mensagem': 'Esta recuperação é somente para envios do YouTube.'})
    c = srv._canal_cortes(vista.canal_id)  # também exige a propriedade do destino
    contas._validar_identidade(vista, c)
    return vista, c


def _registrar_revisao_da_origem(vista):
    origem = vista.origem
    vistas = contas.visoes(origem)
    cancelando = origem.ler('cancelamento.json') or any(v.ler('cancelamento.json') for v in vistas)
    incerto = any(reconciliacao.pendencias(v) for v in vistas)
    origem.atualizar_status(estado='cancelamento_pendente' if cancelando else
                           'publicacao_incerta' if incerto else 'pendente_revisao',
                           versoes_shorts={n: {**v, 'aprovada': None}
                               for n, v in (origem.status.get('versoes_shorts') or {}).items()})


class Conferencia(BaseModel):
    destino: str | None = Field(default=None, max_length=100)
    envio: str = Field(pattern=r"^(video|short_[1-9][0-9]*)$", max_length=40)
    video_id: str = Field(pattern=r"^[A-Za-z0-9_-]+$", min_length=1, max_length=128)
    confirmacao: str | None = Field(default=None, pattern=r"^[0-9a-f]{16}$")
    conteudo_conferido: StrictBool = False


@router.post("/api/projetos/{canal}/{pasta}/reconciliacao")
def conferir(canal: str, pasta: str, corpo: Conferencia):
    if corpo.confirmacao is not None and not corpo.conteudo_conferido:
        raise HTTPException(400, {"mensagem": "Confira o conteúdo e a versão do vídeo antes de associar o ID."})
    try:
        projeto, c = _alvo(canal, pasta, corpo.destino)
        if not isinstance(projeto, contas.VisaoDestino):
            return reconciliacao.conferir(projeto, c, corpo.envio, corpo.video_id, confirmacao=corpo.confirmacao)
        with contas.travas(projeto.origem):
            projeto, c = _alvo(canal, pasta, corpo.destino)
            resultado = reconciliacao.conferir(projeto, c, corpo.envio, corpo.video_id, confirmacao=corpo.confirmacao)
            if resultado.get('confirmado') and not resultado.get('ja_registrado'):
                _registrar_revisao_da_origem(projeto)
            remoto = resultado.get('remoto') or {}
            return {**resultado, **_dados_conta(projeto),
                    'aguardando_agendamento': bool(resultado.get('confirmado') and corpo.envio.startswith('short_')
                        and remoto.get('privacidade') == 'private' and not remoto.get('publicar_em'))}
    except HTTPException:
        raise
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None
    except Exception:
        # Respostas do fornecedor podem carregar sessão e credenciais; não devolvê-las.
        raise HTTPException(502, {"mensagem": "Não foi possível concluir a conferência. Confira a conexão do YouTube e tente novamente; o ID pode ter sido salvo e nenhuma tentativa de upload será repetida."}) from None


class AgendamentoRecuperado(BaseModel):
    destino: str = Field(min_length=1, max_length=100)
    indice: StrictInt = Field(ge=1)


@router.post('/api/projetos/{canal}/{pasta}/reconciliacao/agendar-envio')
def agendar_envio(canal: str, pasta: str, corpo: AgendamentoRecuperado):
    from esteira import agendar_recuperado

    try:
        origem = _srv()._projeto(canal, pasta)
        with contas.travas(origem):
            vista, c = _alvo(canal, pasta, corpo.destino)
            contas.validar(vista, c)
            return agendar_recuperado.agendar(vista, c, corpo.indice)
    except HTTPException:
        raise
    except ErroPublicacao as exc:
        raise HTTPException(409, {'mensagem': str(exc)}) from None
    except Exception:
        raise HTTPException(502, {'mensagem': 'O YouTube não confirmou a data. Atualize a recuperação e confira o vídeo antes de tentar novamente.'}) from None
