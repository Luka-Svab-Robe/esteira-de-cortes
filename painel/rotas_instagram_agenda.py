"""Agenda local dos Reels, sempre restrita ao proprietário do canal."""
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Body, HTTPException

from esteira import instagram_publicacao as instagram, util
from esteira.trava_publicacao import ErroPublicacao, trava_publicacao

router = APIRouter()
DIAS = ("seg", "ter", "qua", "qui", "sex", "sab", "dom")


def _srv():
    from painel import servidor
    return servidor


@router.get("/api/canais/{canal}/instagram/agenda")
def agenda(canal: str):
    c = _srv()._canal_cortes(canal)
    with trava_publicacao(c):
        return {"reels": instagram.agenda(c), **_config(c)}


def _config(canal):
    cfg = canal.cfg.get("instagram", {})
    return {"horarios": cfg.get("horarios") or ["20:00"], "dias": cfg.get("dias") or list(DIAS),
            "fuso": cfg.get("fuso") or "America/Sao_Paulo"}


@router.put("/api/canais/{canal}/instagram/agenda")
def salvar_agenda(canal: str, corpo: dict = Body(...)):
    c = _srv()._canal_cortes(canal)
    horarios, dias = corpo.get("horarios"), corpo.get("dias")
    fuso = corpo.get("fuso", "America/Sao_Paulo")
    if (not isinstance(horarios, list) or not 1 <= len(horarios) <= 12
            or any(not isinstance(h, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", h) for h in horarios)
            or not isinstance(dias, list) or not dias or any(d not in DIAS for d in dias)):
        raise HTTPException(400, {"mensagem": "Escolha de 1 a 12 horários válidos e pelo menos um dia da semana."})
    try:
        ZoneInfo(fuso)
    except (ZoneInfoNotFoundError, TypeError, ValueError):
        raise HTTPException(400, {"mensagem": "Escolha um fuso horário válido."}) from None
    from .rotas_etapas import gravar_na_secao
    dados = {"horarios": sorted(set(horarios)), "dias": [d for d in DIAS if d in dias], "fuso": fuso}
    try:
        with trava_publicacao(c):
            arquivo = c.pasta / "identidade.yaml"
            texto = arquivo.read_text(encoding="utf-8")
            if not re.search(r"(?m)^instagram:\s*(?:#.*)?$", texto):
                texto = texto.rstrip() + "\n\ninstagram:\n"
            texto = gravar_na_secao(texto, "instagram", dados)
            import yaml
            if not isinstance(yaml.safe_load(texto).get("instagram"), dict):
                raise ValueError("Configuração inválida")
            util.salvar_texto(arquivo, texto)
            c.cfg["instagram"] = {**c.cfg.get("instagram", {}), **dados}
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None
    return {"ok": True, **dados}


@router.post("/api/projetos/{canal}/{pasta}/instagram/{indice}/cancelar")
def cancelar(canal: str, pasta: str, indice: int):
    srv = _srv()
    p, c = srv._projeto(canal, pasta), srv._canal_cortes(canal)
    from esteira.contas_publicacao import configurado
    if configurado(p):
        raise HTTPException(409, {"mensagem": "Escolha a conta de destino do Reel para cancelar este envio."})
    try:
        return instagram.cancelar(p, c, indice)
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None


@router.post("/api/projetos/{canal}/{pasta}/instagram/{indice}/retomar")
def retomar(canal: str, pasta: str, indice: int):
    srv = _srv()
    p, c = srv._projeto(canal, pasta), srv._canal_cortes(canal)
    from esteira.contas_publicacao import configurado
    if configurado(p):
        raise HTTPException(409, {"mensagem": "Escolha a conta de destino do Reel para retomar este envio."})
    try:
        return instagram.retomar(p, c, indice)
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None


@router.post("/api/projetos/{canal}/{pasta}/instagram/{indice}/publicar-agora")
def publicar_agora(canal: str, pasta: str, indice: int):
    srv = _srv()
    p, c = srv._projeto(canal, pasta), srv._canal_cortes(canal)
    from esteira.contas_publicacao import configurado
    if configurado(p):
        raise HTTPException(409, {"mensagem": "Este projeto usa contas de publicação. Use a agenda e as ações da conta de destino."})
    try:
        return instagram.publicar_agora(p, c, indice)
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None
    except Exception:
        raise HTTPException(502, {"mensagem": "O Instagram não confirmou o envio agora. Atualize a agenda e confira o Reel antes de tentar novamente."}) from None
