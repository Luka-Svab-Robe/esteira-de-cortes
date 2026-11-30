"""Aprovação explícita dos bytes e textos de cada Short de cortes."""
from __future__ import annotations

from . import util
from .cortes import hashtags as hashtags_cortes
from .trava_publicacao import ErroPublicacao


def versao_previa(projeto):
    """Precondição leve do que foi mostrado; aprovar calcula os hashes dos bytes."""
    arquivos = []
    for p in sorted(projeto.p("shorts").glob("*.mp4")):
        st = p.stat()
        arquivos.append([p.name, st.st_size, st.st_mtime_ns])
    meta = projeto.ler("metadados.json", {}) or {}
    extras = {}
    from . import contas_publicacao as contas
    if isinstance(projeto, contas.VisaoDestino):
        return util.hash_dados({'origem': versao_previa(projeto.origem), 'destino': projeto.conta['chave']})
    if contas.configurado(projeto):
        extras['contas'] = contas.assinatura(projeto)
    from .destinos_publicacao import destinos
    if not contas.configurado(projeto) and any(s.get("selecionado") and "instagram" in destinos(s) for s in meta.get("shorts", [])):
        from .canal import Canal
        from .instagram_conexao import perfil_conectado
        from .instagram_publicacao import legenda, momento
        canal = Canal.carregar(projeto.canal_id)
        extras["instagram"] = {"perfil": perfil_conectado(canal).get("id"),
            "reels": [{"indice": s["indice"], "legenda": legenda(s, canal, projeto), "momento": momento(projeto, s)}
                      for s in meta.get("shorts", []) if s.get("selecionado") and "instagram" in destinos(s)]}
    return util.hash_dados({**extras, "arquivos": arquivos, "meta": meta,
                           "shorts": projeto.ler("shorts/shorts.json", []),
                           "edicoes_pendentes": projeto.status.get("edicoes_pendentes"),
                           "cortes": projeto.ler("analise/cortes.json", []),
                           "revisao_humana": projeto.ler("revisao_humana.json", {}),
                           "opcoes": projeto.status.get("opcoes"), "desatualizada": projeto.status.get("edicao_desatualizada")})


def descrever(projeto, canal, meta=None) -> dict:
    from . import contas_publicacao as contas
    if isinstance(projeto, contas.VisaoDestino):
        return contas.descrever(projeto, canal)
    meta = meta if meta is not None else (projeto.ler("metadados.json", {}) or {})
    resultados = {int(r["indice"]): r for r in (projeto.ler("shorts/shorts.json", []) or [])}
    saida = {}
    for short in meta.get("shorts", []):
        indice = str(int(short["indice"]))
        arquivo = projeto.p("shorts", f"corte_{indice}.mp4")
        titulo, descricao, tags = hashtags_cortes.finalizar(
            short.get("titulo", ""), short.get("descricao", ""), short.get("tags", []), canal.cfg.get("cortes", {}))
        from .destinos_publicacao import destinos
        extras = {}
        if str(indice) in (projeto.status.get("edicoes_pendentes") or {}):
            extras["edicao_pendente"] = projeto.status["edicoes_pendentes"][str(indice)]
        if projeto.status.get("edicao_desatualizada"):
            extras["edicao_desatualizada"] = True
        redes = ['youtube'] if contas.configurado(projeto) else destinos(short)
        if redes != ["youtube"]:
            extras["destinos"] = redes
        if "instagram" in redes:
            from .instagram_conexao import perfil_conectado
            from .instagram_publicacao import legenda, momento
            extras["instagram"] = {"perfil_id": perfil_conectado(canal).get("id"), "legenda": legenda(short, canal, projeto),
                                    "momento": momento(projeto, short)}
        saida[indice] = util.hash_dados({
            **extras,
            "arquivo": util.hash_arquivo(arquivo) if arquivo.is_file() else None,
            "titulo": titulo, "descricao": descricao, "tags": tags, "categoria": meta.get("categoria", 24),
            "selecionado": bool(short.get("selecionado")), "inicio": short.get("inicio"), "fim": short.get("fim"),
            "editorial": resultados.get(int(indice), {}).get("editorial"),
            "versao_anterior": bool(resultados.get(int(indice), {}).get("versao_anterior")),
        })
    return saida


def sincronizar(projeto, canal, *, aprovar=False, aceitar_avisos_editoriais=False, revisor=None) -> dict:
    from . import contas_publicacao as contas
    if aprovar:
        fonte = projeto.status.get("fonte") or {}
        if projeto.estado == "fonte_nao_autorizada" or (fonte.get("tipo") and fonte["tipo"] not in ("proprio", "autorizado")):
            raise ErroPublicacao("A fonte desta live não está autorizada para cortes.")
        from .destinos_publicacao import destinos
        if not contas.configurado(projeto) and any(s.get("selecionado") and "instagram" in destinos(s)
               for s in (projeto.ler("metadados.json", {}) or {}).get("shorts", [])):
            from .instagram_conexao import credenciais
            credenciais(canal)
        resultados = {int(r["indice"]): r for r in (projeto.ler("shorts/shorts.json", []) or [])}
        for s in (projeto.ler("metadados.json", {}) or {}).get("shorts", []):
            if s.get("selecionado") and str(int(s["indice"])) in (projeto.status.get("edicoes_pendentes") or {}):
                raise ErroPublicacao(f"Short {s['indice']}: existe uma edição pendente; aguarde ou refaça a edição solicitada.")
            pendencias = (resultados.get(int(s["indice"]), {}).get("editorial") or {}).get("pendencias", [])
            if s.get("selecionado") and pendencias and not aceitar_avisos_editoriais:
                raise ErroPublicacao(f"Short {s['indice']}: resolva as pendências editoriais antes de aprovar: {' '.join(pendencias)}")
            if s.get("selecionado") and (projeto.status.get("edicao_desatualizada") or
                                          resultados.get(int(s["indice"]), {}).get("versao_anterior")):
                raise ErroPublicacao(f"Short {s['indice']}: a edição solicitada não terminou; a prévia ainda é da versão anterior.")
            arquivo = projeto.p("shorts", f"corte_{int(s['indice'])}.mp4")
            if s.get("selecionado") and (not arquivo.is_file() or arquivo.stat().st_size == 0):
                raise ErroPublicacao(f"O arquivo do Short {s['indice']} está ausente ou vazio. Refaça o vídeo antes de aprovar.")
    atuais = descrever(projeto, canal)
    if aprovar:
        from .revisao_humana import exigir_conferencias
        exigir_conferencias(projeto, atuais)
    anteriores = projeto.status.get("versoes_shorts", {})
    registros = {}
    for n, versao in atuais.items():
        anterior = anteriores.get(n, {}) if anteriores.get(n, {}).get("editada") == versao else {}
        registro = {"editada": versao, "aprovada": versao if aprovar else anterior.get("aprovada")}
        if aprovar and aceitar_avisos_editoriais:
            registro["aprovacao_humana"] = {"versao": versao, "aprovado_em": util.agora_iso(), "revisor": revisor,
                "avisos_editoriais": (resultados.get(int(n), {}).get("editorial") or {}).get("pendencias", [])}
        elif anterior.get("aprovacao_humana"):
            registro["aprovacao_humana"] = anterior["aprovacao_humana"]
        registros[n] = registro
    projeto.atualizar_status(versoes_shorts=registros)
    if aprovar and contas.configurado(projeto):
        contas.aprovar(projeto, canal)
    if not aprovar and registros != anteriores and projeto.estado in ("aprovado", "erro_publicacao"):
        projeto.definir_estado("pendente_revisao", "Os Shorts mudaram e precisam de nova aprovação.")
    return registros


def solicitar_reedicao(projeto, indice):
    pendentes = projeto.status.get("edicoes_pendentes") or {}
    pendentes[str(int(indice))] = {"solicitada_em": util.agora_iso()}
    projeto.atualizar_status(edicoes_pendentes=pendentes)
    projeto.salvar("shorts/shorts.json", [
        {**s, "versao_anterior": True} if int(s["indice"]) == int(indice) else s
        for s in (projeto.ler("shorts/shorts.json", []) or [])])


def concluir_reedicao(projeto, indices):
    pendentes = projeto.status.get("edicoes_pendentes") or {}
    for indice in indices:
        pendentes.pop(str(int(indice)), None)
    projeto.atualizar_status(edicoes_pendentes=pendentes)


def validar_envios_existentes(projeto, atuais):
    """Uma nova aprovação pode conservar IDs da mesma versão; nunca substituir seus bytes."""
    import copy
    from . import intencoes_publicacao

    intencoes_publicacao.verificar(projeto)
    youtube = intencoes_publicacao.incorporar_ids(projeto, copy.deepcopy(projeto.status.get("youtube") or {}))
    for remoto in youtube.get("shorts", []):
        if remoto.get("id") and remoto.get("versao") != atuais.get(str(remoto["indice"])):
            raise ErroPublicacao("Um envio antigo não corresponde à versão atual. Cancele o agendamento antes de substituir.")


def validar(projeto, canal) -> dict:
    from . import contas_publicacao as contas
    if isinstance(projeto, contas.VisaoDestino):
        return contas.validar(projeto, canal)
    if projeto.estado not in ("aprovado", "erro_publicacao", "publicando", "agendado"):
        raise ErroPublicacao("Os Shorts precisam de aprovação no painel antes do envio.")
    atuais = descrever(projeto, canal)
    from .revisao_humana import exigir_conferencias
    exigir_conferencias(projeto, atuais)
    aprovadas = projeto.status.get("versoes_shorts", {})
    if not aprovadas:
        raise ErroPublicacao("Este projeto não tem versão aprovada dos Shorts. Revise e aprove novamente no painel.")
    if set(atuais) != set(aprovadas) or any(v != aprovadas[n].get("aprovada") for n, v in atuais.items()):
        sincronizar(projeto, canal)
        projeto.definir_estado("pendente_revisao", "A seleção ou versão dos Shorts mudou; revise e aprove o conjunto atualizado.")
        raise ErroPublicacao("A versão dos Shorts mudou após a aprovação. Revise e aprove novamente no painel.")
    validar_envios_existentes(projeto, atuais)
    return atuais
