"""Liberar uma live já publicada para refazer: cancela os agendamentos SÓ na esteira.

`preparar` lê o YouTube (só `videos.list`), sincroniza o registro local e devolve os alertas com um código da
situação mostrada. `cancelar` (com esse código) tira os envios do projeto: os IDs vão para o histórico de
cancelamentos (`local: true`), a agenda local e a fila do Instagram são liberadas, a aprovação é desfeita e o
projeto volta para revisão. Nada é enviado ao YouTube nem ao Instagram: o que está lá continua como está.
"""
from __future__ import annotations

from . import util
from .trava_publicacao import ErroPublicacao, exclusiva_por_canal

FINAIS_INSTAGRAM = ("cancelado", "publicado", "publicado_sem_link")


def _exigir_possivel(projeto) -> None:
    from .contas_publicacao import configurado

    if configurado(projeto):
        raise ErroPublicacao("Esta live publica em várias contas: cancele o agendamento de cada conta na etapa Publicar.")
    if projeto.estado in ("publicando", "publicacao_incerta"):
        raise ErroPublicacao("Há um envio em andamento ou com resultado incerto. Espere terminar ou resolva na etapa "
                             "Publicar antes de refazer.")
    intencoes = projeto.ler("publicacao/intencoes.json", {}) or {}
    if any(i.get("estado") in ("enviando", "resultado_desconhecido") for i in intencoes.values()):
        raise ErroPublicacao("Há um envio com resultado incerto. Confira na etapa Publicar (recuperar envio) antes de refazer.")


def _situacao_local(projeto) -> dict:
    yt = projeto.status.get("youtube") or {}
    return {"estado": projeto.estado,
            "shorts": [[s.get("indice"), s.get("id"), bool(s.get("restricao")), (s.get("youtube_real") or {}).get("estado")]
                       for s in yt.get("shorts", [])],
            "video": (yt.get("video") or {}).get("id"),
            "instagram": [[i.get("indice"), i.get("estado")] for i in projeto.ler("instagram_fila.json", []) or []],
            "cancelamento": bool(projeto.ler("cancelamento.json"))}


def codigo(projeto) -> str:
    return util.hash_dados(_situacao_local(projeto))[:12]


def preparar(projeto, canal, youtube=None) -> dict:
    """Alertas para a tela de confirmação. Consulta o YouTube só para ler; falha na consulta não impede seguir."""
    from .sincronizar_youtube import ESTADOS, sincronizar_projeto

    _exigir_possivel(projeto)
    consulta_ok, mudancas = True, []
    if any(s.get("id") for s in (projeto.status.get("youtube") or {}).get("shorts", [])):
        try:
            if youtube is None:
                from .modulos import m6_publicacao as m6
                youtube = m6.servico(canal)
            mudancas = sincronizar_projeto(projeto, canal, youtube)
        except ErroPublicacao:
            raise
        except Exception:
            consulta_ok = False
    yt = projeto.status.get("youtube") or {}
    shorts = [{"indice": s.get("indice"), "id": s.get("id"), "url": s.get("url", ""),
               "estado": (s.get("youtube_real") or {}).get("estado") or ("privado" if s.get("restricao") else "agendado"),
               "conferido": bool((s.get("youtube_real") or {}).get("conferido_em")) and consulta_ok}
              for s in yt.get("shorts", []) if s.get("id")]
    contagem = {e: sum(1 for s in shorts if s["estado"] == e) for e in ESTADOS}
    fila = projeto.ler("instagram_fila.json", []) or []
    reels_ativos = [i for i in fila if i.get("estado") not in FINAIS_INSTAGRAM]
    reels_publicados = [i for i in fila if i.get("estado") in ("publicado", "publicado_sem_link")]
    alertas = []
    if not consulta_ok:
        alertas.append({"nivel": "aviso", "texto": "Não consegui conferir o YouTube agora. Os estados abaixo são os que a "
                                                   "esteira tinha registrado e podem estar desatualizados."})
    if mudancas:
        alertas.append({"nivel": "info", "texto": f"{len(mudancas)} Short(s) estavam diferentes no YouTube; o registro "
                                                  "da esteira foi atualizado para o que está lá."})
    if contagem["publico"]:
        alertas.append({"nivel": "erro", "texto": f"{contagem['publico']} vídeo(s) estão PÚBLICOS no YouTube e continuam "
                        "lá: a esteira não mexe neles. Se você aprovar a nova versão, sobem vídeos novos com os mesmos "
                        "trechos (o canal fica com os dois). Se quiser, apague ou deixe privados os antigos no YouTube Studio."})
    if contagem["agendado"]:
        alertas.append({"nivel": "erro", "texto": f"{contagem['agendado']} vídeo(s) estão AGENDADOS no YouTube e vão ao ar "
                        "na data marcada mesmo cancelando aqui; a vigia deixa de conferi-los."})
    if contagem["privado"] or contagem["nao_encontrado"]:
        alertas.append({"nivel": "info", "texto": f"{contagem['privado'] + contagem['nao_encontrado']} vídeo(s) estão "
                        "privados ou não existem mais no YouTube e continuam assim."})
    if reels_ativos:
        alertas.append({"nivel": "aviso", "texto": f"{len(reels_ativos)} Reel(s) na fila do Instagram deixam de ser "
                        "publicados pela esteira. Nada é enviado ao Instagram."})
    if reels_publicados:
        alertas.append({"nivel": "info", "texto": f"{len(reels_publicados)} Reel(s) já publicados continuam no Instagram."})
    if projeto.ler("cancelamento.json"):
        alertas.append({"nivel": "aviso", "texto": "O pedido de cancelamento anterior (que deixaria os vídeos privados) "
                                                   "é descartado; nada vai ao YouTube."})
    alertas.append({"nivel": "info", "texto": "Na esteira: os envios vão para o histórico de cancelados, a agenda local é "
                    "liberada, a aprovação é desfeita e a live volta para revisão. Depois o refazer segue normalmente."})
    return {"shorts": shorts, "contagem": contagem, "consulta_ok": consulta_ok, "mudancas": mudancas,
            "alertas": alertas, "codigo": codigo(projeto)}


@exclusiva_por_canal
def cancelar(projeto, canal, codigo_visto: str, revisor=None) -> dict:
    """Cancela os agendamentos só na esteira. O código precisa ser o da situação mostrada na tela."""
    from . import intencoes_publicacao as intencoes
    from .historico import Historico

    _exigir_possivel(projeto)
    if not codigo_visto or codigo_visto != codigo(projeto):
        raise ErroPublicacao("A situação desta live mudou desde a conferência. Abra os alertas de novo antes de seguir.")
    status_yt = intencoes.incorporar_ids(projeto, projeto.status.get("youtube", {}) or {})
    fila = projeto.ler("instagram_fila.json", []) or []
    ids = [s["id"] for s in status_yt.get("shorts", []) if s.get("id")]
    registro = {**status_yt, "cancelado_em": util.agora_iso(), "local": True, "motivo": "refazer",
                "sem_alterar_plataformas": True, "revisor": revisor, "privados": [], "nao_encontrados": [],
                "intencoes": projeto.ler(intencoes.ARQUIVO, {}) or {}, "instagram_fila": fila}
    historico = Historico(canal.caminho_db)
    historico.cancelar_agendamentos(projeto.id)
    historico.atualizar(projeto.id, estado="pendente_revisao")
    versoes = {n: {**v, "aprovada": None} for n, v in (projeto.status.get("versoes_shorts") or {}).items()}
    projeto.atualizar_status(youtube={}, youtube_cancelado=registro, versoes_shorts=versoes,
                             youtube_cancelamentos=[*projeto.status.get("youtube_cancelamentos", []), registro])
    projeto.salvar(intencoes.ARQUIVO, {})
    projeto.salvar("instagram_fila.json", [])
    projeto.p("cancelamento.json").unlink(missing_ok=True)
    projeto.definir_estado("pendente_revisao", "Agendamento cancelado só na esteira para refazer; os vídeos no YouTube "
                                               "e no Instagram não foram alterados.")
    projeto.alertar("publicacao", f"{len(ids)} envio(s) cancelados só na esteira para refazer. O que está no YouTube "
                                  "e no Instagram continua como estava.")
    return {"cancelados": len(ids), "reels": len(fila), "estado": projeto.estado}
