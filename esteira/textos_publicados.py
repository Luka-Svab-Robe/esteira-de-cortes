"""Corrigir título, descrição e tags de um Short já enviado ao YouTube, mantendo o mesmo ID e a agenda.

Só os textos mudam: o arquivo de vídeo, o trecho e a seleção precisam ser exatamente os da versão enviada.
A ordem é remoto primeiro (videos.update com part=snippet, idempotente e sem tocar em status/publishAt) e
registro local depois; se o YouTube falhar, nada muda aqui e a pessoa pode tentar de novo.

A conferência humana do Short trata do conteúdo audiovisual (contexto, fala, direitos, legenda, enquadramento e
áudio). Quando ela estava completa para a versão enviada, a mesma conferência é registrada para a nova versão com
`origem: atualizacao_textos` e o vínculo da anterior, sem apagar o histórico. Nada é aprovado para outro Short.
"""
from __future__ import annotations

import copy

from . import metadados, util
from .cortes import hashtags as hashtags_cortes
from .trava_publicacao import ErroPublicacao, exclusiva_por_canal

LIMITE_TITULO, LIMITE_DESCRICAO = 100, 4900


def _textos_validos(titulo, descricao, tags) -> tuple[str, str, list[str]]:
    if not isinstance(titulo, str) or not titulo.strip():
        raise ValueError("Escreva um título.")
    if not isinstance(descricao, str):
        raise ValueError("Escreva uma descrição válida.")
    if not isinstance(tags, list) or any(not isinstance(t, str) for t in tags):
        raise ValueError("As tags precisam ser uma lista de textos.")
    return (titulo.strip()[:LIMITE_TITULO], metadados._limpar_youtube(descricao)[:LIMITE_DESCRICAO],
            metadados.limitar_tags([t.strip() for t in tags if t.strip()]))


def _herdar_conferencia(projeto, indice: int, anterior: str, nova: str, revisor) -> bool:
    from . import revisao_humana

    situacao = revisao_humana.situacao(projeto, indice, anterior)
    if situacao["estado"] != "conferido":
        return False
    dados = projeto.ler(revisao_humana.ARQUIVO, {}) or {}
    ultima = dados[str(indice)][-1]
    dados[str(indice)].append({**{k: v for k, v in ultima.items() if k not in ("estado",)},
                               "versao": nova, "origem": "atualizacao_textos", "herdada_de": anterior,
                               "registrado_em": util.agora_iso(), "revisor_textos": revisor})
    projeto.salvar(revisao_humana.ARQUIVO, dados)
    return True


@exclusiva_por_canal
def atualizar(projeto, canal, indice: int, titulo, descricao, tags, *, versao_previa, revisor=None, youtube=None) -> dict:
    from . import intencoes_publicacao as intencoes
    from . import versoes_publicacao as versoes
    from .destinos_publicacao import destinos
    from .modulos import m6_publicacao as m6

    indice = int(indice)
    titulo, descricao, tags = _textos_validos(titulo, descricao, tags)
    if projeto.canal_id != canal.id:
        raise ErroPublicacao("O projeto não pertence ao canal informado.")
    if projeto.estado != "agendado" or projeto.ler("cancelamento.json"):
        raise ErroPublicacao("Só dá para corrigir os textos de Shorts agendados, sem cancelamento em andamento.")
    meta = projeto.ler("metadados.json", {}) or {}
    short = next((s for s in meta.get("shorts", []) if int(s["indice"]) == indice), None)
    remoto = next((s for s in (projeto.status.get("youtube") or {}).get("shorts", [])
                   if int(s.get("indice", 0)) == indice and s.get("id")), None)
    if not short or not remoto or remoto.get("restricao"):
        raise ErroPublicacao("Este Short não está na agenda do YouTube.")
    if "instagram" in destinos(short):
        raise ErroPublicacao("Este Short também vai para o Instagram: a correção de textos aqui vale só para Shorts "
                             "apenas no YouTube.")
    if not versao_previa or versao_previa != versoes.versao_previa(projeto):
        raise ErroPublicacao("A prévia mudou. Atualize a tela e confira os textos antes de enviar a correção.")
    intencoes.verificar(projeto)
    # local == aprovado == enviado (arquivo, trecho e textos). Sem versoes.validar: ele devolveria o projeto
    # agendado para revisão quando algo diverge, e uma simples tentativa de correção não deve mudar o estado.
    from .revisao_humana import exigir_conferencias
    atuais = versoes.descrever(projeto, canal)
    aprovadas = projeto.status.get("versoes_shorts") or {}
    if set(atuais) != set(aprovadas) or any(v != aprovadas[n].get("aprovada") for n, v in atuais.items()):
        raise ErroPublicacao("Os Shorts mudaram desde a aprovação (arquivo, seleção, hashtags ou convite do canal). "
                             "A correção de textos não pode ser usada; confira a live no Painel.")
    exigir_conferencias(projeto, atuais)
    versoes.validar_envios_existentes(projeto, atuais)
    anterior = atuais[str(indice)]
    if remoto.get("versao") != anterior:
        raise ErroPublicacao("A versão enviada não confere com a local. Atualize a agenda antes de corrigir.")
    novo_meta = copy.deepcopy(meta)
    alvo = next(s for s in novo_meta["shorts"] if int(s["indice"]) == indice)
    if (alvo.get("titulo"), alvo.get("descricao", ""), alvo.get("tags", [])) == (titulo, descricao, tags):
        return {"ok": True, "alterado": False, "versao_previa": versao_previa}
    alvo.update(titulo=titulo, descricao=descricao, tags=tags, editado=True)
    novo_meta["editado_em"] = util.agora_iso()
    novas = versoes.descrever(projeto, canal, novo_meta)
    if {n: v for n, v in novas.items() if n != str(indice)} != {n: v for n, v in atuais.items() if n != str(indice)}:
        raise ErroPublicacao("A correção mudaria outros Shorts (hashtags ou convite do canal mudaram). Revise o lote.")

    youtube = youtube or m6.servico(canal)
    canal_id = intencoes.validar_canal(projeto, youtube) or intencoes.canal_remoto(youtube)
    itens = youtube.videos().list(part="snippet,status", id=remoto["id"]).execute().get("items")
    if not isinstance(itens, list) or len(itens) != 1 or itens[0].get("id") != remoto["id"]:
        raise ErroPublicacao("Não achei este Short no YouTube. Atualize a agenda antes de corrigir os textos.")
    if (itens[0].get("snippet") or {}).get("channelId") != canal_id:
        raise ErroPublicacao("Este Short pertence a outro canal. Conecte o canal original.")
    final_titulo, final_descricao, final_tags = hashtags_cortes.finalizar(titulo, descricao, tags,
                                                                          canal.cfg.get("cortes", {}))
    corpo = m6.snippet(final_titulo, final_descricao, metadados.limitar_tags(final_tags), meta.get("categoria", 24))
    resposta = youtube.videos().update(part="snippet", body={"id": remoto["id"], "snippet": corpo}).execute()
    if resposta.get("id") != remoto["id"] or (resposta.get("snippet") or {}).get("title") != corpo["title"]:
        raise ErroPublicacao("O YouTube não confirmou a correção. Confira o Short no YouTube Studio e tente de novo.")

    nova = novas[str(indice)]
    projeto.salvar("metadados.json", novo_meta)
    status_yt = projeto.status.get("youtube") or {}
    agora = util.agora_iso()
    projeto.atualizar_status(youtube={**status_yt, "shorts": [
        {**s, "versao": nova, "versao_enviada": s.get("versao_enviada") or s.get("versao"), "textos_atualizados_em": agora}
        if s.get("id") == remoto["id"] else s for s in status_yt.get("shorts", [])]})
    registros = projeto.ler(intencoes.ARQUIVO, {}) or {}
    for registro in registros.values():
        if registro.get("id") == remoto["id"]:
            registro.update(versao=nova, versao_enviada=registro.get("versao_enviada") or registro.get("versao"))
    if registros:
        projeto.salvar(intencoes.ARQUIVO, registros)
    herdada = _herdar_conferencia(projeto, indice, anterior, nova, revisor)
    versoes_shorts = copy.deepcopy(projeto.status.get("versoes_shorts") or {})
    registro = versoes_shorts.get(str(indice), {})
    versoes_shorts[str(indice)] = {**registro, "editada": nova, "aprovada": nova, "aprovacao_humana": {
        "versao": nova, "aprovado_em": agora, "revisor": revisor, "origem": "atualizacao_textos",
        "avisos_editoriais": (registro.get("aprovacao_humana") or {}).get("avisos_editoriais", [])}}
    projeto.atualizar_status(versoes_shorts=versoes_shorts)
    projeto.evento(f"Textos do Short {indice} corrigidos no YouTube (mesmo ID)")
    return {"ok": True, "alterado": True, "conferencia_herdada": herdada, "versao_previa": versoes.versao_previa(projeto)}
