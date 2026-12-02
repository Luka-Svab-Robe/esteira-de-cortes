"""Contas de publicação do proprietário autenticado; nunca devolve credenciais."""
from fastapi import APIRouter, Body, HTTPException
from esteira import contas_publicacao as contas
from esteira.trava_publicacao import ErroPublicacao
from painel import sessao

router = APIRouter()


def _projeto(canal, pasta):
    from painel import servidor
    return servidor._projeto(canal, pasta)


def _executar(funcao):
    try:
        return funcao()
    except ErroPublicacao as exc:
        raise HTTPException(409, {'mensagem': str(exc)}) from None


@router.get('/api/projetos/{canal}/{pasta}/destinos')
def listar(canal: str, pasta: str):
    usuario = sessao.usuario_atual()
    return _executar(lambda: contas.resumo(_projeto(canal, pasta), usuario['id']))


@router.put('/api/projetos/{canal}/{pasta}/destinos')
def salvar(canal: str, pasta: str, corpo: dict = Body(...)):
    usuario = sessao.usuario_atual()
    return _executar(lambda: contas.selecionar(_projeto(canal, pasta), usuario['id'], corpo.get('destinos'), corpo.get('versao_previa')))


def _acao(canal, pasta, corpo, acao):
    p = _projeto(canal, pasta)
    usuario = sessao.usuario_atual()
    def executar():
        contas._dono(p.canal_id, usuario['id'])
        destino, indice = corpo.get('destino'), corpo.get('indice')
        if not isinstance(destino, str) or not destino or (indice is not None and (type(indice) is not int or indice < 1)):
            raise ErroPublicacao('Informe uma conta e um corte válidos.')
        resultado = acao(p, destino, indice)
        return {**(resultado if isinstance(resultado, dict) else {'ok': True}), 'destinos': contas.resumo(p, usuario['id'])}
    return _executar(executar)


@router.post('/api/projetos/{canal}/{pasta}/destinos/cancelar')
def cancelar(canal: str, pasta: str, corpo: dict = Body(...)):
    return _acao(canal, pasta, corpo, contas.cancelar)


@router.post('/api/projetos/{canal}/{pasta}/destinos/retomar')
def retomar(canal: str, pasta: str, corpo: dict = Body(...)):
    return _acao(canal, pasta, corpo, contas.retomar)


@router.post('/api/projetos/{canal}/{pasta}/destinos/{destino}/{indice}/cancelar')
def cancelar_item(canal: str, pasta: str, destino: str, indice: int):
    return _acao(canal, pasta, {'destino': destino, 'indice': indice}, contas.cancelar)


@router.post('/api/projetos/{canal}/{pasta}/destinos/{destino}/{indice}/retomar')
def retomar_item(canal: str, pasta: str, destino: str, indice: int):
    return _acao(canal, pasta, {'destino': destino, 'indice': indice}, contas.retomar)
