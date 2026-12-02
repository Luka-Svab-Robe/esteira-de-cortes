"""Rotas privadas da conexão Instagram, sem callbacks públicos ou publicação.

O middleware existente do painel confere x-esteira nas mutações. Cada rota
resolve o canal com _canal_cortes antes de ler corpo ou credenciais.
"""
from fastapi import APIRouter, HTTPException, Request

from esteira import instagram_conexao
from esteira.modulos.instagram_api import ErroInstagram
from esteira.trava_publicacao import ErroPublicacao, trava_publicacao

router = APIRouter()


def _srv():
    from painel import servidor
    return servidor


async def _corpo(request):
    import json
    tamanho, partes = 0, []
    try:
        async for parte in request.stream():
            tamanho += len(parte)
            if tamanho > 20000:
                raise HTTPException(413, {"mensagem": "Os dados da conexão são grandes demais."})
            partes.append(parte)
        dados = json.loads(b"".join(partes))
        if not isinstance(dados, dict):
            raise ValueError
        return dados
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, {"mensagem": "Informe os dados da conexão em um objeto válido."}) from None


def _executar(canal, funcao, *args):
    try:
        with trava_publicacao(canal):
            return funcao(canal, *args)
    except (ErroInstagram, ErroPublicacao) as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None
    except Exception:
        raise HTTPException(502, {"mensagem": "Não consegui concluir a conexão com o Instagram. Tente novamente."}) from None


@router.get("/api/canais/{canal}/instagram/configuracao")
def configuracao(canal: str):
    c = _srv()._canal_cortes(canal)
    return _executar(c, instagram_conexao.situacao)


@router.put("/api/canais/{canal}/instagram/configuracao")
async def configurar(canal: str, request: Request):
    c = _srv()._canal_cortes(canal)
    dados = await _corpo(request)
    return _executar(c, instagram_conexao.configurar, dados)


@router.post("/api/canais/{canal}/instagram/conectar")
def conectar(canal: str):
    c = _srv()._canal_cortes(canal)
    return _executar(c, instagram_conexao.iniciar)


@router.post("/api/canais/{canal}/instagram/retorno")
async def retorno(canal: str, request: Request):
    c = _srv()._canal_cortes(canal)
    dados = await _corpo(request)
    if set(dados) != {"url"} or not isinstance(dados["url"], str) or not 1 <= len(dados["url"]) <= 16384:
        raise HTTPException(400, {"mensagem": "Cole o endereço final completo devolvido pela Meta."})
    return _executar(c, instagram_conexao.receber_retorno, dados["url"])


@router.post("/api/canais/{canal}/instagram/confirmar")
async def confirmar(canal: str, request: Request):
    c = _srv()._canal_cortes(canal)
    dados = await _corpo(request)
    if (set(dados) != {"tentativa", "perfil_id"}
            or any(not isinstance(dados[k], str) or not 1 <= len(dados[k]) <= 128 for k in dados)):
        raise HTTPException(400, {"mensagem": "Confira o perfil encontrado e confirme essa tentativa de conexão."})
    perfil = _executar(c, instagram_conexao.confirmar, dados["tentativa"], dados["perfil_id"])
    return {"ok": True, "perfil": perfil, "verificado": True}


@router.post("/api/canais/{canal}/instagram/token")
async def token(canal: str, request: Request):
    c = _srv()._canal_cortes(canal)
    dados = await _corpo(request)
    if (set(dados) != {"token"} or not isinstance(dados["token"], str)
            or not 1 <= len(dados["token"]) <= 16384):
        raise HTTPException(400, {"mensagem": "Cole somente o token de usuário gerado na ferramenta oficial da Meta."})
    return _executar(c, instagram_conexao.receber_token, dados["token"])


@router.post("/api/canais/{canal}/instagram/verificar")
def verificar(canal: str):
    c = _srv()._canal_cortes(canal)
    perfil = _executar(c, instagram_conexao.verificar)
    return {"ok": True, "perfil": perfil, "verificado": True}
