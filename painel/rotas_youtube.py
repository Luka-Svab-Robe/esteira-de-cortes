"""Preparação e conferência do YouTube pelo assistente, sem enviar ou aprovar vídeos."""
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from esteira import util, youtube_conexao
from esteira.modulos import m6_publicacao as youtube
from esteira.trava_publicacao import ErroPublicacao, trava_publicacao
from . import youtube_config

router = APIRouter()


def _srv():
    from painel import servidor
    return servidor


@router.get("/api/canais/{canal}/youtube/configuracao")
def configuracao(canal: str):
    srv = _srv()
    c = srv._canal_cortes(canal)
    with srv._trava_conexoes:
        conexao = dict(srv._conexoes.get(canal, {}))
    return youtube_config.situacao(c, conexao)


@router.put("/api/canais/{canal}/youtube/configuracao")
async def importar(canal: str, request: Request, substituir: bool = False):
    srv = _srv()
    c = srv._canal_cortes(canal)
    partes, tamanho = [], 0
    async for parte in request.stream():
        tamanho += len(parte)
        if tamanho > youtube_config.MAX_BYTES:
            raise HTTPException(413, {"mensagem": "O arquivo é grande demais. Selecione apenas o pequeno JSON do cliente de computador."})
        partes.append(parte)
    try:
        dados = youtube_config.validar(b"".join(partes))
    except ValueError as exc:
        raise HTTPException(400, {"mensagem": str(exc)}) from None
    try:
        with trava_publicacao(c), srv._trava_conexoes:
            if srv._conexoes.get(canal, {}).get("em_andamento"):
                raise HTTPException(409, {"mensagem": "A autorização está em andamento. Termine esse passo antes de trocar o arquivo."})
            if not substituir and ((c.pasta_credenciais / "client_secret.json").exists() or c.caminho_token_youtube.exists()):
                raise HTTPException(409, {"codigo": "substituir_configuracao", "mensagem": "Já existe uma configuração neste canal. Confirme a substituição para autorizar novamente."})
            youtube_config.guardar(c, dados)
            srv._conexoes[canal] = {"em_andamento": False, "erro": "", "url": "", "verificado_em": ""}
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None
    return {"ok": True, "configurado": True, "origem": "canal"}


@router.post("/api/canais/{canal}/youtube/verificar")
def verificar(canal: str):
    srv = _srv()
    c = srv._canal_cortes(canal)
    if not c.caminho_token_youtube.is_file():
        raise HTTPException(409, {"mensagem": "Autorize a conta no Google antes de verificar a conexão."})
    try:
        with trava_publicacao(c):
            with srv._trava_conexoes:
                if srv._conexoes.get(canal, {}).get("em_andamento"):
                    raise HTTPException(409, {"mensagem": "Aguarde a autorização terminar no Google."})
                srv._conexoes[canal] = {"em_andamento": False, "erro": "", "url": "", "verificado_em": ""}
            try:
                youtube_conexao.validar_token_configurado(c)
                perfil = youtube.atualizar_perfil(c)
                if not perfil.get("id"):
                    raise ValueError("Canal ausente")
            except youtube.ErroAutorizacao as exc:
                raise HTTPException(409, {"mensagem": str(exc)}) from None
            except Exception as exc:
                mensagem = youtube_config.erro_conexao(exc)
                with srv._trava_conexoes:
                    srv._conexoes[canal] = {"em_andamento": False, "erro": mensagem, "url": "", "verificado_em": ""}
                raise HTTPException(502, {"mensagem": mensagem}) from None
            with srv._trava_conexoes:
                srv._conexoes[canal] = {"em_andamento": False, "erro": "", "url": "", "verificado_em": util.agora_iso()}
            return {"ok": True, "verificado": True, "perfil": perfil}
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None


class Confirmacao(BaseModel):
    tentativa: str = Field(min_length=1, max_length=128)
    canal_remoto_id: str = Field(min_length=1, max_length=128)


@router.post("/api/canais/{canal}/youtube/confirmar")
def confirmar(canal: str, dados: Confirmacao):
    srv = _srv()
    c = srv._canal_cortes(canal)
    try:
        with trava_publicacao(c), srv._trava_conexoes:
            if srv._conexoes.get(canal, {}).get("em_andamento"):
                raise HTTPException(409, {"mensagem": "Aguarde a autorização terminar no Google."})
            perfil = youtube_conexao.confirmar(c, dados.tentativa, dados.canal_remoto_id)
            srv._conexoes[canal] = {"em_andamento": False, "erro": "", "url": "", "verificado_em": util.agora_iso()}
            return {"ok": True, "verificado": True, "perfil": perfil}
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None
