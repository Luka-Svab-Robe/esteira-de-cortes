"""Condição comum para CLI, edição e descarte pelo painel."""
from .trava_publicacao import ErroPublicacao


def tem_publicacao_ativa(projeto):
    from .contas_publicacao import configurado, editavel
    if configurado(projeto) and not editavel(projeto):
        return True
    return bool(projeto.tem_envios_youtube() or projeto.ler("cancelamento.json") or
                any(i.get("estado") != "cancelado" for i in projeto.ler("instagram_fila.json", []) or []) or
                projeto.estado in ("publicando", "agendado", "publicacao_incerta", "cancelamento_pendente"))


def exigir_sem_publicacao(projeto):
    if tem_publicacao_ativa(projeto):
        raise ErroPublicacao("Este projeto tem publicação ativa ou incerta: conclua o cancelamento antes de editar ou descartar.")
