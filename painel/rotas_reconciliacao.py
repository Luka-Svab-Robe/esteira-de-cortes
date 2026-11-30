"""Conferência de envios incertos, sem iniciar uploads ou alterar vídeos remotos."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StrictBool

from esteira import reconciliacao_publicacao as reconciliacao
from esteira.trava_publicacao import ErroPublicacao

router = APIRouter()


def _srv():
    from painel import servidor
    return servidor


@router.get("/api/projetos/{canal}/{pasta}/reconciliacao")
def pendencias(canal: str, pasta: str):
    return reconciliacao.pendencias(_srv()._projeto(canal, pasta))


class Conferencia(BaseModel):
    destino: str | None = Field(default=None, max_length=100)
    envio: str = Field(pattern=r"^(video|short_[1-9][0-9]*)$", max_length=40)
    video_id: str = Field(pattern=r"^[A-Za-z0-9_-]+$", min_length=1, max_length=128)
    confirmacao: str | None = Field(default=None, pattern=r"^[0-9a-f]{16}$")
    conteudo_conferido: StrictBool = False


@router.post("/api/projetos/{canal}/{pasta}/reconciliacao")
def conferir(canal: str, pasta: str, corpo: Conferencia):
    srv = _srv()
    projeto = srv._projeto(canal, pasta)
    c = srv._canal_cortes(canal)
    if corpo.destino:
        from esteira.contas_publicacao import visoes, _validar_identidade
        projeto = next((v for v in visoes(projeto) if v.conta['chave'] == corpo.destino), None)
        if projeto is None:
            raise HTTPException(404, {'mensagem': 'Conta de publicação não encontrada.'})
        c = srv._canal_cortes(projeto.canal_id)
        try:
            _validar_identidade(projeto, c)
        except ErroPublicacao as exc:
            raise HTTPException(409, {'mensagem': str(exc)}) from None
    if corpo.confirmacao is not None and not corpo.conteudo_conferido:
        raise HTTPException(400, {"mensagem": "Confira o conteúdo e a versão do vídeo antes de associar o ID."})
    try:
        return reconciliacao.conferir(projeto, c, corpo.envio, corpo.video_id, confirmacao=corpo.confirmacao)
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None
    except Exception:
        # Respostas do fornecedor podem carregar sessão e credenciais; não devolvê-las.
        raise HTTPException(502, {"mensagem": "Não foi possível concluir a conferência. Confira a conexão do YouTube e tente novamente; o ID pode ter sido salvo e nenhuma tentativa de upload será repetida."}) from None
