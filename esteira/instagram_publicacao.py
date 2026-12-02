"""Agenda durável de Reels, independente da agenda remota do YouTube."""
from __future__ import annotations

import datetime as dt

from . import instagram_conexao as conexao, util
from .cortes.hashtags import finalizar
from .destinos_publicacao import destinos
from .projeto import Projeto
from .trava_publicacao import ErroPublicacao, exclusiva_por_canal

ARQUIVO = "instagram_fila.json"
ATIVOS = {"agendado", "enviando", "processando", "publicando", "incerto", "bloqueado", "erro"}
PUBLICADOS = {"publicado", "publicado_sem_link"}


def _agora():
    return dt.datetime.now(dt.timezone.utc)


def _data(valor):
    try:
        data = dt.datetime.fromisoformat(valor)
        return data if data.tzinfo else None
    except (TypeError, ValueError):
        return None


def _cliente(canal):
    from .modulos.instagram_api import Meta
    conexao.verificar(canal)
    c = conexao.credenciais(canal)
    return Meta(c["access_token"], c["app_id"], c["app_secret"])


def legenda(short, canal, projeto=None):
    if "instagram_legenda" in short and short["instagram_legenda"] is not None:
        texto = str(short["instagram_legenda"]).strip()
        # Padrões do canal repõem crédito/convite/hashtags na mesma composição da descrição.
        _, texto, _ = finalizar("", texto, [], canal.cfg.get("cortes", {}))
    else:
        titulo, descricao, _ = finalizar(short.get("titulo", ""), short.get("descricao", ""), [], canal.cfg.get("cortes", {}))
        texto = "\n\n".join(t for t in (titulo, descricao) if t).strip()
    if projeto is not None:
        from .cortes.fontes import Fonte
        fonte = projeto.status.get("fonte") or {}
        if fonte.get("tipo") == "autorizado":
            credito = Fonte(**{k: fonte[k] for k in ("nome", "url", "plataforma", "tipo", "credito") if k in fonte}).texto_credito
            if credito and credito.casefold() not in texto.casefold():
                texto = f"{texto}\n\n{credito}".strip()
        resultados = projeto.ler("shorts/shorts.json", []) or []
        trilha = next((r.get("trilha") for r in resultados if r.get("indice") == short.get("indice")), None)
        from .canal import Canal
        origem = getattr(projeto, 'origem', projeto)
        canal_origem = Canal.carregar(origem.canal_id) if origem.canal_id != canal.id else canal
        creditos_musica = util.ler_json(canal_origem.pasta_trilhas / "creditos.json", {}) or {}
        credito_musica = str(creditos_musica.get(trilha) or "").strip()
        if credito_musica and credito_musica.casefold() not in texto.casefold():
            texto = f"{texto}\n\n{credito_musica}".strip()
    if not texto or len(texto) > 2200:
        raise ErroPublicacao("A legenda do Instagram precisa ter entre 1 e 2200 caracteres, incluindo créditos e hashtags.")
    return texto


def _itens(canal):
    return [(p, item) for p in projetos_do_canal(canal.id) for item in ler_fila(p)]


def ler_fila(projeto):
    try:
        fila = projeto.ler(ARQUIVO, [])
        if not isinstance(fila, list) or any(not isinstance(i, dict) or not isinstance(i.get("indice"), int)
                or i.get("estado") not in ATIVOS | PUBLICADOS | {"cancelado"} for i in fila):
            raise ValueError
        return fila
    except (ValueError, OSError):
        raise ErroPublicacao("A fila do Instagram está inválida. Confira o histórico antes de agendar ou reenviar.") from None


def _salvar(projeto, fila):
    projeto.salvar(ARQUIVO, fila)
    projeto.atualizar_status(instagram={"reels": [{k: i.get(k) for k in
        ("indice", "estado", "perfil_id", "username", "publicar_em", "media_id", "url", "erro")} for i in fila]})


def _mesmo_momento(a, b):
    if not a.get("live") or a.get("live") != b.get("live"):
        return False
    inicio_a, fim_a = float(a.get("inicio") or 0), float(a.get("fim") or 0)
    inicio_b, fim_b = float(b.get("inicio") or 0), float(b.get("fim") or 0)
    menor = min(fim_a - inicio_a, fim_b - inicio_b)
    return menor > 0 and max(0, min(fim_a, fim_b) - max(inicio_a, inicio_b)) > menor / 2


def momento(projeto, short):
    from .cortes.orquestrador import _arquivo_inicio, _trecho_na_live
    resultado = next((r for r in projeto.ler("shorts/shorts.json", []) or [] if r.get("indice") == short["indice"]), {})
    intervalo = _trecho_na_live(resultado, _arquivo_inicio(projeto.status))
    if intervalo is None:
        try:
            inicio, fim = float(short["inicio"]), float(short["fim"])
            base = _arquivo_inicio(projeto.status)
            intervalo = {"inicio": base + inicio, "fim": base + fim}
        except (KeyError, TypeError, ValueError):
            raise ErroPublicacao("Confira o início e a duração deste corte antes de agendar no Instagram.") from None
    if intervalo["fim"] <= intervalo["inicio"]:
        raise ErroPublicacao("O intervalo deste Reel está inválido. Refaça o corte antes de agendar.")
    return intervalo


def _horarios(canal, agora, quantidade, ocupados):
    from .modulos.m6_publicacao import proximos_horarios
    cfg = canal.cfg.get("instagram", {})
    return [h.astimezone(dt.timezone.utc) for h in proximos_horarios(cfg.get("horarios") or ["20:00"],
        cfg.get("dias") or ["seg", "ter", "qua", "qui", "sex", "sab", "dom"],
        cfg.get("fuso") or "America/Sao_Paulo", ocupados, agora + dt.timedelta(minutes=5), quantidade, 60)]


@exclusiva_por_canal
def agendar(projeto, canal, agora=None, simular=False):
    from . import versoes_publicacao as versoes
    agora = agora or _agora()
    selecionados = [s for s in (projeto.ler("metadados.json", {}) or {}).get("shorts", [])
                    if s.get("selecionado") and "instagram" in destinos(s)]
    if not selecionados:
        return []
    atuais = versoes.descrever(projeto, canal) if simular else versoes.validar(projeto, canal)
    perfil = conexao.perfil_conectado(canal)
    if not perfil.get("id"):
        raise ErroPublicacao("Conecte e confirme o perfil do Instagram antes de aprovar os Reels.")
    if not simular:
        conexao.credenciais(canal)  # recusa acesso vencido antes de reservar a fila
    fila = ler_fila(projeto)
    registros = _itens(canal)
    ocupados = [_data(i.get("publicar_em")) for _, i in registros if i.get("estado") in ATIVOS | PUBLICADOS]
    ocupados = [d for d in ocupados if d and d > agora]
    horarios = iter(_horarios(canal, agora, len(selecionados), ocupados))
    novos = []
    live = projeto.status.get("live") or {}
    for short in selecionados:
        versao = atuais[str(short["indice"])]
        anterior = next((i for i in fila if i["indice"] == short["indice"] and i.get("estado") != "cancelado"), None)
        if anterior:
            if anterior.get("versao") != versao or anterior.get("perfil_id") != perfil["id"]:
                raise ErroPublicacao("Cancele a agenda antiga do Instagram antes de substituir a versão ou o perfil.")
            novos.append(anterior)
            continue
        item = {"indice": short["indice"], "versao": versao, "perfil_id": perfil["id"],
                "username": perfil.get("username", ""), "legenda": legenda(short, canal, projeto), "estado": "agendado",
                "live": f"{live.get('plataforma', '')}:{live['id']}" if live.get("id") else live.get("url"), **momento(projeto, short),
                "publicar_em": next(horarios).isoformat(), "criado_em": agora.isoformat(), "erro": ""}
        if any(i.get("perfil_id") == perfil["id"] and i.get("estado") in ATIVOS | PUBLICADOS and _mesmo_momento(item, i)
               for _, i in registros):
            raise ErroPublicacao(f"Corte {short['indice']}: repete um trecho já reservado ou publicado neste Instagram.")
        fila.append(item)
        registros.append((projeto, item))
        novos.append(item)
    if not simular:
        _salvar(projeto, fila)
    return novos


def _validar(projeto, canal, item):
    from . import versoes_publicacao as versoes
    if projeto.estado == "descartado" or projeto.ler("cancelamento.json"):
        raise ErroPublicacao("A publicação foi cancelada ou o projeto descartado.")
    versoes_atuais = versoes.validar(projeto, canal)
    perfil = conexao.perfil_conectado(canal)
    short = next((s for s in (projeto.ler("metadados.json", {}) or {}).get("shorts", [])
                  if s["indice"] == item["indice"]), {})
    if (not short.get("selecionado") or "instagram" not in destinos(short)
            or versoes_atuais.get(str(item["indice"])) != item.get("versao")
            or perfil.get("id") != item.get("perfil_id") or legenda(short, canal, projeto) != item.get("legenda")):
        raise ErroPublicacao("O vídeo, a legenda ou o destino mudou. Cancele o item antigo e revise novamente.")
    conexao.credenciais(canal)


def _gravar_resultado(item, meta, resposta):
    ident = resposta.get("id")
    if not ident:
        item.update(estado="incerto", erro="A Meta não confirmou o ID da publicação. Confira no Instagram antes de retomar.")
        return
    # O ID é a evidência principal; falha ao buscar o link não permite republicar.
    item.update(estado="publicado", media_id=ident, publicado_em=_agora().isoformat(), erro="")
    try:
        item["url"] = meta.midia(ident).get("permalink", "")
    except Exception:
        item["url"] = ""


def _processar(projeto, canal, fila, item, meta, agora):
    if item["estado"] in ("incerto", "publicando"):
        # Estado gravado antes da chamada irreversível. Nunca repetir media_publish por timeout/queda.
        if item.get("media_id"):
            _gravar_resultado(item, meta, {"id": item["media_id"]})
        elif item.get("container_id") and meta.status_container(item["container_id"]).get("status_code") == "PUBLISHED":
            item.update(estado="publicado_sem_link", erro="A Meta confirmou a publicação; o link não foi recuperado. Confira no perfil.")
        else:
            item.update(estado="incerto", erro="Resultado do envio ainda desconhecido. Confira o Instagram antes de qualquer nova tentativa.")
        _salvar(projeto, fila)
        return
    _validar(projeto, canal, item)
    # Containers não são criados com dias de antecedência e não sobrevivem indefinidamente.
    if not item.get("container_id"):
        limite = meta.limite(item["perfil_id"])
        total = limite.get("quota_total")
        if total is not None and int(limite.get("quota_usage", 0)) >= int(total):
            ocupados = [_data(i.get("publicar_em")) for _, i in _itens(canal)
                        if i.get("estado") in ATIVOS | PUBLICADOS and _data(i.get("publicar_em"))
                        and _data(i["publicar_em"]) > agora]
            item.update(estado="agendado", publicar_em=_horarios(canal, agora, 1, ocupados)[0].isoformat(),
                        erro="Limite de publicações da Meta atingido; próximo horário reservado.")
            _salvar(projeto, fila)
            return
        resposta = meta.criar_container(item["perfil_id"], item["legenda"])
        if not resposta.get("id") or not resposta.get("uri"):
            raise ErroPublicacao("A Meta não confirmou a preparação do vídeo. Verifique a conexão.")
        item.update(container_id=resposta["id"], upload_uri=resposta["uri"], estado="enviando", container_em=agora.isoformat())
        _salvar(projeto, fila)
    if item["estado"] == "enviando":
        arquivo = projeto.p("shorts", f"corte_{item['indice']}.mp4")
        meta.enviar_arquivo(item["container_id"], item["upload_uri"], arquivo)
        from . import metricas

        metricas.registrar_arquivo(projeto, arquivo, enviado=True, origem="envio_instagram")
        item.update(estado="processando", erro="")
        _salvar(projeto, fila)
    status = meta.status_container(item["container_id"])
    codigo = status.get("status_code")
    if codigo == "PUBLISHED":
        item.update(estado="publicado_sem_link", erro="Publicação confirmada pela Meta; confira o Reel no perfil.")
    elif codigo == "FINISHED":
        _validar(projeto, canal, item)
        item.update(estado="publicando", publicacao_iniciada_em=agora.isoformat(), erro="")
        _salvar(projeto, fila)
        try:
            resposta = meta.publicar_container(item["perfil_id"], item["container_id"])
        except Exception:
            item.update(estado="incerto", erro="A resposta da publicação não chegou. O envio será conferido sem publicar de novo.")
        else:
            if resposta.get("id"):
                item["media_id"] = resposta["id"]
                _salvar(projeto, fila)  # ID durável antes de buscar o link remoto
            _gravar_resultado(item, meta, resposta)
    elif codigo in ("ERROR", "EXPIRED"):
        item.update(estado="erro", erro="A Meta recusou o processamento ou a preparação expirou. Confira o vídeo e refaça o agendamento.")
    else:
        item["estado"] = "processando"
        criado = _data(item.get("container_em"))
        if criado and agora - criado > dt.timedelta(minutes=30):
            item.update(estado="erro", erro="O Instagram demorou para processar. Confira a publicação antes de reagendar.")
    _salvar(projeto, fila)


@exclusiva_por_canal
def executar_fila(canal, agora=None):
    agora = agora or _agora()
    registros = sorted(_itens(canal), key=lambda par: par[1].get("publicar_em", ""))
    vencidos = [(p, i) for p, i in registros if i.get("estado") == "agendado" and _data(i.get("publicar_em"))
                and agora - _data(i["publicar_em"]) > dt.timedelta(minutes=10)]
    ocupados = [_data(i.get("publicar_em")) for _, i in registros if i.get("estado") in ATIVOS | PUBLICADOS
                and _data(i.get("publicar_em")) and _data(i["publicar_em"]) > agora]
    for (p, item), horario in zip(vencidos, _horarios(canal, agora, len(vencidos), ocupados) if vencidos else []):
        fila = ler_fila(p)
        for atual in fila:
            if atual["indice"] == item["indice"] and atual.get("versao") == item.get("versao"):
                atual.update(publicar_em=horario.isoformat(), erro="Horário adiado porque a Esteira estava indisponível.")
        _salvar(p, fila)
    resultados = []
    meta = None
    for p in {p.id: p for p, _ in registros}.values():
        fila = ler_fila(p)
        for item in fila:
            quando = _data(item.get("publicar_em"))
            if item.get("estado") not in ("agendado", "enviando", "processando", "publicando", "incerto") or not quando or quando > agora:
                continue
            try:
                meta = meta or _cliente(canal)
                _processar(p, canal, fila, item, meta, agora)
            except ErroPublicacao as exc:
                estado = ("incerto" if item.get("estado") in ("publicando", "incerto") or item.get("publicacao_iniciada_em")
                          else item["estado"] if getattr(exc, "recuperavel", False) else "bloqueado")
                item.update(estado=estado, erro="Confira a conexão, a conta e a versão aprovada antes de retomar este Reel.")
                _salvar(p, fila)
            except Exception:
                # Erros de rede durante upload/processamento conservam o container para retomada.
                item["erro"] = "A Meta não respondeu agora. A Esteira vai conferir esta mesma tentativa novamente."
                _salvar(p, fila)
            resultados.append({"projeto": p.id, "indice": item["indice"], "estado": item["estado"]})
    return resultados


@exclusiva_por_canal
def publicar_agora(projeto, canal, indice, agora=None):
    """Antecipa um Reel aprovado, reutilizando a mesma tentativa e o mesmo container."""
    agora = agora or _agora()
    fila = ler_fila(projeto)
    item = next((i for i in fila if int(i["indice"]) == int(indice) and i.get("estado") != "cancelado"), None)
    if not item:
        raise ErroPublicacao("Este Reel não está na agenda do Instagram.")
    if item["estado"] in PUBLICADOS:
        return {"ok": True, "estado": item["estado"], "url": item.get("url", "")}
    if item["estado"] not in ("agendado", "enviando", "processando") or item.get("publicacao_iniciada_em"):
        raise ErroPublicacao("Confira ou retome este Reel na agenda antes de publicar agora.")
    _validar(projeto, canal, item)
    meta = _cliente(canal)
    item.update(publicar_em=agora.isoformat(), erro="")
    _salvar(projeto, fila)  # mantém o pedido durável para o worker continuar o processamento
    try:
        _processar(projeto, canal, fila, item, meta, agora)
    except ErroPublicacao as exc:
        estado = ("incerto" if item.get("publicacao_iniciada_em") else
                  item["estado"] if getattr(exc, "recuperavel", False) else "bloqueado")
        item.update(estado=estado, erro="Confira a conexão, a conta e a versão aprovada antes de retomar este Reel.")
        _salvar(projeto, fila)
        raise ErroPublicacao(item["erro"]) from None
    except Exception:
        item["erro"] = "A Meta não respondeu agora. A Esteira vai conferir esta mesma tentativa novamente."
        _salvar(projeto, fila)
        raise ErroPublicacao(item["erro"]) from None
    return {"ok": True, "estado": item["estado"], "url": item.get("url", ""), "erro": item.get("erro", "")}


@exclusiva_por_canal
def cancelar(projeto, canal, indice):
    fila = ler_fila(projeto)
    item = next((i for i in fila if int(i["indice"]) == int(indice) and i.get("estado") != "cancelado"), None)
    if not item:
        raise ErroPublicacao("Este corte não está na agenda do Instagram.")
    if item.get("estado") in PUBLICADOS | {"incerto", "publicando"} or item.get("publicacao_iniciada_em"):
        raise ErroPublicacao("O Reel foi publicado ou o resultado ainda precisa ser conferido. Confira o Instagram antes de cancelar.")
    item.update(estado="cancelado", cancelado_em=_agora().isoformat(), erro="")
    _salvar(projeto, fila)
    if not projeto.tem_envios_youtube() and not any(i.get("estado") in ATIVOS for i in fila):
        projeto.definir_estado("pendente_revisao", "Agendamento do Instagram cancelado. Revise antes de agendar novamente.")
    return {"ok": True, "estado": "cancelado"}


@exclusiva_por_canal
def retomar(projeto, canal, indice, agora=None):
    """Reutiliza a aprovação vigente após reconectar; jamais concede aprovação."""
    agora = agora or _agora()
    fila = ler_fila(projeto)
    item = next((i for i in fila if int(i["indice"]) == int(indice) and i.get("estado") == "bloqueado"), None)
    if not item or item.get("publicacao_iniciada_em"):
        raise ErroPublicacao("Só um Reel bloqueado antes da publicação pode ser retomado. Confira sua situação na agenda.")
    _validar(projeto, canal, item)
    if not _data(item.get("publicar_em")) or _data(item["publicar_em"]) < agora:
        ocupados = [_data(i.get("publicar_em")) for _, i in _itens(canal)
                    if _data(i.get("publicar_em")) and _data(i["publicar_em"]) > agora and i.get("estado") in ATIVOS | PUBLICADOS]
        item["publicar_em"] = _horarios(canal, agora, 1, ocupados)[0].isoformat()
    item.update(estado="enviando" if item.get("container_id") else "agendado", erro="")
    _salvar(projeto, fila)
    return {"ok": True, "estado": item["estado"], "publicar_em": item["publicar_em"]}


def agenda(canal):
    return [{"projeto": p.id, "canal": canal.id, "perfil": i.get("username", ""),
             **({'destino': p.conta['chave'], 'plataforma': 'instagram', 'conta_id': p.conta['conta_id'],
                 'conta_nome': p.conta['nome'], 'canal_destino': p.canal_id, 'canal_origem': p.origem.canal_id}
                if hasattr(p, 'conta') else {}),
             **{k: i.get(k) for k in ("indice", "estado", "publicar_em", "media_id", "url", "erro", "legenda")}}
            for p, i in _itens(canal)]


def projetos_do_canal(canal_id):
    from .contas_publicacao import projetos_do_canal as listar_destinos
    return listar_destinos(canal_id, 'instagram')
