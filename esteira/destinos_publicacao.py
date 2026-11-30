"""Destinos explícitos de cada corte; ausência preserva o YouTube legado."""
from .trava_publicacao import ErroPublicacao


def destinos(short):
    valor = short.get("destinos", ["youtube"])
    if not isinstance(valor, list) or not valor or any(x not in ("youtube", "instagram") for x in valor):
        raise ErroPublicacao("Escolha YouTube, Instagram ou ambos para cada corte selecionado.")
    return [d for d in ("youtube", "instagram") if d in valor]


def multiplataforma(projeto):
    from .contas_publicacao import configurado
    if configurado(projeto):
        return True
    return any(s.get("selecionado") and destinos(s) != ["youtube"]
               for s in (projeto.ler("metadados.json", {}) or {}).get("shorts", []))


def publicar(projeto, canal, simular=False):
    from . import contas_publicacao as contas
    if contas.configurado(projeto):
        return contas.publicar(projeto, canal, simular)
    from . import instagram_publicacao as instagram
    from .modulos import m6_publicacao as youtube

    selecionados = [s for s in (projeto.ler("metadados.json", {}) or {}).get("shorts", []) if s.get("selecionado")]
    resultado, erros = {}, []
    if any("instagram" in destinos(s) for s in selecionados):
        try:
            resultado["instagram"] = instagram.agendar(projeto, canal, simular=simular)
        except Exception as exc:
            erros.append(str(exc) if isinstance(exc, ErroPublicacao) else "Não foi possível agendar os Reels. Confira a conexão do Instagram.")
    if any("youtube" in destinos(s) for s in selecionados):
        try:
            resultado["youtube"] = youtube.publicar_cortes(projeto, canal, simular)
        except Exception as exc:
            erros.append(str(exc) if isinstance(exc, ErroPublicacao) else "O envio ao YouTube falhou; confira a situação no painel.")
    elif not simular and not erros:
        projeto.definir_estado("agendado", "Reels na agenda local do Instagram; o computador precisa estar ligado no horário.")
    if erros:
        if not simular:
            if projeto.estado not in ("pendente_revisao", "publicacao_incerta", "cancelamento_pendente"):
                projeto.definir_estado("erro_publicacao", " ".join(erros))
        raise ErroPublicacao(" ".join(erros))
    return resultado
