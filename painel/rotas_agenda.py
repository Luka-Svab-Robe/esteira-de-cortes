"""Aba "Agendados": gestão dos Shorts que já foram para o YouTube (agendados, publicados ou retirados) e dos que
estão prontos esperando o envio, com o dia previsto; tirar um Short da agenda; horários e dias de cada canal."""
from __future__ import annotations

import datetime as dt
import re

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel, StrictBool

from esteira.canal import Canal
from esteira.projeto import Projeto

router = APIRouter()

ESPERANDO_ENVIO = ("aprovado", "publicando", "erro_publicacao")
MOTIVO_DONO = "você tirou da agenda"
DIAS_SEMANA = ("seg", "ter", "qua", "qui", "sex", "sab", "dom")
MAX_HORARIOS = 12
_HORA = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


@router.put("/api/canais/{canal}/agenda")
def salvar_agenda_do_canal(canal: str, corpo: dict = Body(...)):
    """Quando os Shorts aprovados do canal vão ao ar: horários e dias da semana (seção publicacao do identidade.yaml).
    Vale para os próximos envios; os já agendados no YouTube continuam como estão."""
    from painel.rotas_etapas import gravar_na_secao

    horarios = sorted({str(h).strip() for h in (corpo.get("horarios") or [])})
    escolhidos = {str(d).strip().lower() for d in (corpo.get("dias") or [])}
    dias = [d for d in DIAS_SEMANA if d in escolhidos]
    if not horarios or len(horarios) > MAX_HORARIOS or not all(_HORA.match(h) for h in horarios):
        raise HTTPException(400, {"mensagem": f"Coloque de 1 a {MAX_HORARIOS} horários no formato 20:00."})
    if not dias:
        raise HTTPException(400, {"mensagem": "Escolha pelo menos um dia da semana."})
    c = _srv()._canal_cortes(canal)
    caminho = c.pasta / "identidade.yaml"
    try:
        texto = gravar_na_secao(caminho.read_text(encoding="utf-8"), "publicacao",
                                {"horarios_shorts": horarios, "dias_semana": dias})
    except ValueError as exc:
        raise HTTPException(500, {"mensagem": str(exc)})
    caminho.write_text(texto, encoding="utf-8")
    Canal.carregar(canal)  # confere que o arquivo continua válido
    return {"ok": True, "horarios": horarios, "dias": dias}


def _srv():
    from painel import servidor  # import tardio: o servidor inclui este router

    return servidor


def _origem(p: Projeto) -> dict:
    st = p.status
    live = st.get("live") or {}
    conta = getattr(p, "conta", None)
    destino = ({"destino": conta["chave"], "plataforma": conta["plataforma"],
                "conta_id": conta["conta_id"], "conta_nome": conta.get("nome") or conta.get("username", ""),
                "canal_destino": conta["canal_id"], "canal_origem": p.origem.canal_id} if conta else {})
    return {**destino, "projeto": p.id, "live": live.get("titulo", ""), "dono": (st.get("fonte") or {}).get("nome") or live.get("canal", ""),
            "trecho": st.get("trecho"), "rodada": st.get("rodada") or 1, "estado_projeto": p.estado}


def _situacao(short: dict, agora: dt.datetime) -> str:
    if short.get("restricao"):
        return "retirado"
    try:
        return "publicado" if dt.datetime.fromisoformat(short.get("publicar_em", "")) <= agora else "agendado"
    except ValueError:
        return "agendado"


def _motivo_da_espera(p: Projeto) -> str:
    """Por que os Shorts aprovados ainda não subiram, em palavras simples."""
    if p.estado in ("aprovado", "publicando"):
        return "enviando ao YouTube agora"
    detalhe = str(p.status.get("detalhe_estado") or "")
    if "limite de envios" in detalhe or "quotaExceeded" in detalhe or "cota" in detalhe:
        return "o YouTube limita os envios por dia; retome o envio quando liberar"
    if "renovar o acesso" in detalhe or "Unable to find the server" in detalhe or "HTTPSConnectionPool" in detalhe:
        return "a conexão falhou; confira o erro e retome pelo Painel"
    return f"o envio falhou ({detalhe[:120]}); retome pelo Painel" if detalhe else "na fila de envio"


def _shorts_do_projeto(p: Projeto, agora: dt.datetime) -> tuple[list[dict], list[dict]]:
    """(os que já foram ao YouTube, os prontos esperando envio) de um projeto."""
    if getattr(p, "conta", {}).get("plataforma") == "instagram":
        return [], []
    srv = _srv()
    meta = {int(s["indice"]): s for s in (p.ler("metadados.json", {}) or {}).get("shorts", [])}
    feitos = {int(s["indice"]): s for s in p.ler("shorts/shorts.json", []) or []}
    no_yt = {int(s["indice"]): s for s in (p.status.get("youtube") or {}).get("shorts", []) if s.get("id")}
    origem = _origem(p)

    def item(n: int) -> dict:
        texto, feito = meta.get(n, {}), feitos.get(n, {})
        return {**origem, "indice": n, "titulo": texto.get("titulo") or feito.get("titulo", ""),
                "video": srv._url(p, feito.get("arquivo")), "duracao": feito.get("duracao")}

    from esteira.destinos_publicacao import destinos

    enviados = [{**item(n), "id": s["id"], "url": s.get("url", ""), "quando": s.get("publicar_em", ""),
                 "situacao": _situacao(s, agora), "antecipacao_pendente": bool(s.get("antecipacao_pendente")),
                 "motivo": s.get("restricao") or ("publicação imediata aguardando confirmação; confira no YouTube ou tente novamente"
                     if s.get("antecipacao_pendente") else "")} for n, s in sorted(no_yt.items())]
    if not getattr(p, "conta", None):  # conferência posterior do piloto (B08): não mexe em aprovação nem agenda
        from esteira import revisao_posterior
        for e in enviados:
            e["conferencia_posterior"] = revisao_posterior.situacao(p, e["indice"]) or {"estado": "nao_registrada"}
    corrigiveis = [e for e in enviados if not getattr(p, "conta", None) and p.estado == "agendado" and not p.ler("cancelamento.json")
                   and e["situacao"] == "agendado" and not e["antecipacao_pendente"]
                   and "instagram" not in destinos(meta.get(e["indice"], {}))]
    if corrigiveis:  # textos editáveis no mesmo ID: o painel envia a prévia que mostrou
        from esteira.versoes_publicacao import versao_previa
        previa = versao_previa(p)
        for e in corrigiveis:
            texto = meta.get(e["indice"], {})
            e.update(corrigivel=True, versao_previa=previa, descricao=texto.get("descricao", ""), tags=texto.get("tags", []))
    espera = _motivo_da_espera(p)
    fila = [{**item(n), "espera": espera} for n, t in sorted(meta.items())
            if p.estado in ESPERANDO_ENVIO and t.get("selecionado") and n not in no_yt and "youtube" in destinos(t)]
    return enviados, fila


def _previsoes(canal, ocupados: list[dt.datetime], quantidade: int) -> list[str]:
    """Dias em que os Shorts da fila devem sair, na ordem de envio (os horários livres do canal)."""
    from esteira.modulos import m6_publicacao as m6

    cfg = canal.publicacao
    apos = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=float(cfg.get("antecedencia_min_horas", 3)))
    try:
        return [q.isoformat() for q in m6.proximos_horarios(cfg["horarios_shorts"], cfg["dias_semana"], cfg["fuso_horario"],
                                                            ocupados, apos, quantidade, int(cfg.get("intervalo_min_minutos", 60)))]
    except Exception:  # sem horários configurados: a fila aparece sem data
        return [""] * quantidade


@router.get("/api/agenda")
def ver_agenda(canal: str):
    from esteira.modulos.restricoes_youtube import situacao
    from esteira.instagram_publicacao import agenda as agenda_instagram

    c = _srv()._canal_cortes(canal)
    agora = dt.datetime.now(dt.timezone.utc)
    enviados, fila = [], []
    from esteira.contas_publicacao import projetos_do_canal
    projetos = sorted((p for p in projetos_do_canal(c.id, "youtube") if p.estado != "descartado"),
                      key=lambda p: p.status.get("criado_em", ""))
    for p in projetos:
        e, f = _shorts_do_projeto(p, agora)
        enviados += e
        fila += f
    ocupados = []
    for s in enviados:
        try:
            if s["situacao"] == "agendado":
                ocupados.append(dt.datetime.fromisoformat(s["quando"]))
        except ValueError:
            pass
    for s, quando in zip(fila, _previsoes(c, ocupados, len(fila)) if fila else []):
        s["previsto"] = quando
    enviados.sort(key=lambda s: s.get("quando") or "")
    return {"agendados": [s for s in enviados if s["situacao"] == "agendado"],
            "publicados": [s for s in enviados if s["situacao"] == "publicado"][::-1],
            "retirados": [s for s in enviados if s["situacao"] == "retirado"], "fila": fila,
            "horarios": c.publicacao.get("horarios_shorts", []), "vigilancia": situacao(c), "instagram": agenda_instagram(c),
            "vigia_independente": _vigia_independente(c), "criterios": _criterios()}


def _criterios() -> dict:
    from esteira.revisao_humana import CRITERIOS
    return CRITERIOS


def _vigia_independente(c) -> dict:
    from esteira import util

    dados = util.ler_json(c.pasta / "vigia_agendamento.json", {}) or {}
    if not isinstance(dados, dict):
        dados = {}
    ativa = bool(dados.get("ativo"))
    return {"ativa": ativa, "intervalo_minutos": dados.get("intervalo_minutos", 10),
            "automatica": ativa and dados.get("origem") == "automatica",
            "desligada_pela_pessoa": not ativa and bool(dados.get("desligada_pela_pessoa"))}


class AlternarVigia(BaseModel):
    ativa: StrictBool


@router.post("/api/canais/{canal}/vigia")
def alternar_vigia(canal: str, dados: AlternarVigia):
    """Liga/desliga a conferência dos agendados com o painel fechado (agendador do sistema, a cada 10 min)."""
    from esteira import vigia
    from esteira.trava_publicacao import CanalOcupado

    c = _srv()._canal_cortes(canal)
    try:
        (vigia.ativar if dados.ativa else vigia.pausar)(c.id)
    except CanalOcupado:
        raise HTTPException(409, {"mensagem": "O canal está ocupado com outra operação. Tente de novo em instantes."}) from None
    except ValueError as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None
    except Exception:
        raise HTTPException(502, {"mensagem": "O agendador do sistema não aceitou a mudança. Nada foi alterado na agenda "
                                              "dos Shorts; tente de novo ou peça ajuda ao assistente."}) from None
    return {"ok": True, "vigia_independente": _vigia_independente(c)}


class RetiradaAgenda(BaseModel):
    somente_agendado: StrictBool = False


@router.post("/api/agenda/{canal}/{pasta}/{indice}/retirar")
def retirar(canal: str, pasta: str, indice: int, dados: RetiradaAgenda | None = None):
    """Tira um Short da agenda: fica privado no YouTube (nada é apagado) e o horário dele é liberado."""
    from esteira.modulos import m6_publicacao as m6
    from esteira.modulos import restricoes_youtube as restricoes

    srv = _srv()
    p, c = srv._projeto(canal, pasta), srv._canal_cortes(canal)
    from esteira.contas_publicacao import configurado
    if configurado(p):
        raise HTTPException(409, {"mensagem": "Escolha a conta de destino do envio para retirá-lo da agenda."})
    from esteira.trava_publicacao import ErroPublicacao, trava_publicacao

    try:
        with trava_publicacao(c):
            return _retirar_short(p, c, indice, m6, restricoes, somente_agendado=bool(dados and dados.somente_agendado))
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from exc


@router.post("/api/agenda/{canal}/{pasta}/{indice}/publicar-agora")
def publicar_agora(canal: str, pasta: str, indice: int):
    from esteira.modulos import m6_publicacao as m6
    from esteira.trava_publicacao import ErroPublicacao

    srv = _srv()
    p, c = srv._projeto(canal, pasta), srv._canal_cortes(canal)
    from esteira.contas_publicacao import configurado
    if configurado(p):
        raise HTTPException(409, {"mensagem": "Este projeto usa contas de publicação. Use a agenda e as ações da conta de destino."})
    try:
        return m6.publicar_short_agora(p, c, indice)
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None
    except Exception:
        raise HTTPException(502, {"mensagem": "O YouTube não confirmou a publicação. Atualize a agenda e confira o vídeo antes de tentar novamente."}) from None


@router.post("/api/agenda/{canal}/{pasta}/{indice}/textos")
def corrigir_textos(canal: str, pasta: str, indice: int, corpo: dict = Body(...)):
    """Corrige título, descrição e tags de um Short agendado no mesmo ID (sem reenviar nem mudar a data)."""
    from esteira import textos_publicados
    from esteira.trava_publicacao import ErroPublicacao
    from painel import sessao

    srv = _srv()
    p, c = srv._projeto(canal, pasta), srv._canal_cortes(canal)
    tags = corpo.get("tags")
    try:
        return textos_publicados.atualizar(p, c, indice, corpo.get("titulo"), corpo.get("descricao", ""),
                                           tags if isinstance(tags, list) else None,
                                           versao_previa=corpo.get("versao_previa"),
                                           revisor=(sessao.USUARIO.get() or {}).get("id"))
    except ValueError as exc:
        raise HTTPException(400, {"mensagem": str(exc)}) from None
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None
    except Exception:
        raise HTTPException(502, {"mensagem": "O YouTube não confirmou a correção. Nada mudou aqui; confira o Short "
                                              "no YouTube Studio e tente de novo."}) from None


@router.put("/api/agenda/{canal}/{pasta}/{indice}/conferencia-posterior")
def conferencia_posterior(canal: str, pasta: str, indice: int, corpo: dict = Body(...)):
    """Conferência Short a Short de um vídeo que já foi ao YouTube (piloto de qualidade). Não aprova, não agenda
    e não muda o vídeo; problema num Short agendado só gera a sugestão de tirá-lo da agenda."""
    from esteira import revisao_posterior
    from esteira.trava_publicacao import CanalOcupado, ErroPublicacao
    from painel import sessao

    srv = _srv()
    p, c = srv._projeto(canal, pasta), srv._canal_cortes(canal)
    try:
        return revisao_posterior.registrar(p, c, indice, corpo.get("itens"), corpo.get("motivo", ""),
                                           revisor=(sessao.USUARIO.get() or {}).get("id"))
    except CanalOcupado:
        raise HTTPException(409, {"mensagem": "O canal está ocupado com outra operação. Tente de novo em instantes."}) from None
    except ValueError as exc:
        raise HTTPException(400, {"mensagem": str(exc)}) from None
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None


@router.post("/api/agenda/{canal}/{pasta}/{indice}/agendar-envio")
def agendar_envio(canal: str, pasta: str, indice: int):
    """Dá data a um envio recuperado sem agendamento: mesmo vídeo, próximo horário livre do canal."""
    from esteira import agendar_recuperado
    from esteira.trava_publicacao import ErroPublicacao

    srv = _srv()
    p, c = srv._projeto(canal, pasta), srv._canal_cortes(canal)
    try:
        return agendar_recuperado.agendar(p, c, indice)
    except ErroPublicacao as exc:
        raise HTTPException(409, {"mensagem": str(exc)}) from None
    except Exception:
        raise HTTPException(502, {"mensagem": "O YouTube não confirmou a data. Atualize a agenda e confira o vídeo "
                                              "antes de tentar de novo."}) from None


def _retirar_short(p, c, indice, m6, restricoes, *, somente_agendado=False):
    short = next((s for s in (p.status.get("youtube") or {}).get("shorts", [])
                  if int(s.get("indice", 0)) == indice and s.get("id") and not s.get("restricao")), None)
    if short is None:
        raise HTTPException(404, {"mensagem": "Este Short não está agendado."})
    try:
        youtube = m6.servico(c)
        from esteira.intencoes_publicacao import validar_canal

        validar_canal(p, youtube)
        resposta = youtube.videos().list(part="status", id=short["id"]).execute()
        itens = resposta.get("items")
        if not isinstance(itens, list) or len(itens) != 1 or itens[0].get("id") != short["id"]:
            raise ValueError("Não foi possível confirmar o ID na conta conectada. Conecte o canal original.")
        if somente_agendado:
            status = itens[0].get("status") or {}
            try:
                quando = dt.datetime.fromisoformat(status.get("publishAt") or "")
                agendado = (status.get("privacyStatus") == "private" and quando.tzinfo is not None
                            and quando > dt.datetime.now(dt.timezone.utc))
            except (TypeError, ValueError):
                agendado = False
            if not agendado:
                raise HTTPException(409, {"mensagem": "Este vídeo já foi publicado ou não está mais agendado no YouTube. Foi preservado."})
        restricoes.tornar_privado(youtube, itens[0])
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, {"mensagem": f"O YouTube não respondeu agora: {str(exc)[:200]}"}) from exc
    restricoes.registrar_retirada(p, c, indice, short["id"], MOTIVO_DONO)
    return {"ok": True}
