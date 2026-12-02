"""Revisão automatizada e agente de revisão da etapa Revisão.

- Revisão automática (botão): compara gancho, título, descrição e tags de cada Short com a fala do trecho,
  usando a IA que você conectou na Conta. Sem IA, a revisão técnica continua valendo.
- Agente de revisão (mensagens): você pede alterações em português. O agente responde e propõe ações;
  nada muda até você clicar em Aplicar. Ações possíveis: trocar título, descrição ou tags, e refazer o
  gancho ou o tempo de um Short. Aprovar, agendar e publicar ficam fora do alcance dele.
Sem IA conectada, o agente entende comandos diretos, como "short 2 titulo: Novo título".
"""
from __future__ import annotations

import json
import math
import re
import secrets

from fastapi import APIRouter, Body, HTTPException

from esteira import orquestrador, util
from esteira.guarda_edicao import exigir_sem_publicacao, tem_publicacao_ativa
from esteira.llm import ErroLLM
from esteira.trava_publicacao import ErroPublicacao, trava_publicacao
from esteira.versoes_publicacao import versao_previa
from painel import copiloto, sessao
from painel.rotas_etapas import _contexto_do_corte, _erro, _montar_revisao, _ocupado

router = APIRouter()

ACOES = ("texto", "gancho", "tempo")
CAMPOS_TEXTO = {"titulo": 100, "descricao": 4900}  # tags têm tratamento próprio (lista)
GANCHO_MAX = 60
DELTA_MAX = 15.0  # segundos somados ao começo ou ao fim de um Short
MAX_ACOES = 8
MAX_MENSAGEM = 1000
MAX_MENSAGENS = 40
MAX_SHORTS = 10
ARQUIVO_CONVERSA = "revisao/agente.json"
ARQUIVO_ANALISE = "revisao/analise_ia.json"

ESQUEMA_ANALISE = {
    "type": "object",
    "properties": {"shorts": {"type": "array", "items": {
        "type": "object",
        "properties": {"indice": {"type": "integer"},
                       "nivel": {"type": "string", "enum": ["ok", "aviso", "erro"]},
                       "problemas": {"type": "array", "items": {"type": "string"}}},
        "required": ["indice", "nivel", "problemas"], "additionalProperties": False}}},
    "required": ["shorts"], "additionalProperties": False,
}
ESQUEMA_AGENTE = {
    "type": "object",
    "properties": {
        "resposta": {"type": "string"},
        "acoes": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "tipo": {"type": "string", "enum": list(ACOES)},
                "indice": {"type": "integer"},
                "campo": {"type": "string", "enum": ["titulo", "descricao", "tags", ""]},
                "valor": {"type": "string"},
                "inicio": {"type": "number"},
                "fim": {"type": "number"},
            },
            "required": ["tipo", "indice", "campo", "valor", "inicio", "fim"], "additionalProperties": False}},
    },
    "required": ["resposta", "acoes"], "additionalProperties": False,
}
SISTEMA_ANALISE = (
    "Você revisa Shorts de cortes de lives para YouTube, em português do Brasil. Compare o gancho, o título, a "
    "descrição e as tags de cada Short com a fala do trecho. Aponte só problemas reais: fato que não está na fala, "
    "nome ou número trocado, promessa exagerada, título que não corresponde ao que acontece, gancho sem relação "
    "com o trecho, palavra ofensiva. Se estiver tudo certo, use nível ok e lista vazia. Você não aprova nem publica."
)
SISTEMA_AGENTE = (
    "Você é o agente de revisão de Shorts de uma equipe de cortes de lives. O usuário pede alterações em português; "
    "responda em português do Brasil, curto e claro. Proponha ações só destes tipos: "
    "'texto' (campo titulo, descricao ou tags, com o novo valor); "
    "'gancho' (novo gancho curto; refaz o vídeo); "
    "'tempo' (inicio e fim em segundos, entre -15 e 15, somados ao começo e ao fim do corte; refaz o vídeo). "
    "Use só os índices listados. Não invente fatos que não estejam na fala. Não aprove, não agende e não publique. "
    "Se o pedido não estiver claro ou não se aplicar, responda sem ações e faça uma pergunta."
)

_NUM = r"([+-]?\d+(?:[.,]\d+)?)"
_LINHA = re.compile(r"^\s*short\s*(\d+)\s*[:\-–]?\s*(título|titulo|descrição|descricao|tags|gancho|tempo)\b\s*[:=\-–]?\s*(.*)$", re.I)
_TEMPO = re.compile(rf"in[ií]cio\s*{_NUM}.*?\bfim\s*{_NUM}", re.I)
_CAMPO_DO_COMANDO = {"título": "titulo", "titulo": "titulo", "descrição": "descricao", "descricao": "descricao", "tags": "tags"}


# ------------------------------------------------------------------ dados e validação
def _srv():
    from painel import servidor  # import tardio: o servidor inclui este router

    return servidor


def _conversa(p) -> list[dict]:
    dados = p.ler(ARQUIVO_CONVERSA, None) or {}
    return list(dados.get("mensagens", [])) if isinstance(dados, dict) else []


def _gravar(p, mensagens: list[dict]) -> None:
    p.salvar(ARQUIVO_CONVERSA, {"mensagens": mensagens[-MAX_MENSAGENS:]})


def _contexto(canal: str, pasta: str):
    """Projeto e, para cada Short, o que o agente e a análise precisam: textos atuais e a fala do corte."""
    srv = _srv()
    p = srv._projeto(canal, pasta)
    meta = p.ler("metadados.json", {}) or {}
    textos = {int(s["indice"]): s for s in meta.get("shorts", []) if "indice" in s}
    itens = []
    for s in p.ler("shorts/shorts.json", []) or []:
        n = int(s["indice"])
        t = textos.get(n, {})
        fala = str(_contexto_do_corte(canal, pasta, n, None, None).get("fala", "") or "")
        itens.append({"indice": n, "gancho": str(s.get("gancho", "") or ""),
                      "titulo": str(t.get("titulo", "") or ""), "descricao": str(t.get("descricao", "") or "")[:900],
                      "tags": [str(x) for x in (t.get("tags") or [])][:15],
                      "duracao_s": round(float(s.get("duracao") or 0)), "fala": fala[:1500]})
    return p, itens[:MAX_SHORTS]


def _validar(acoes, indices: set[int]) -> tuple[list[dict], list[str]]:
    """Aceita só ações bem formadas sobre Shorts que existem. O resto é recusado com o motivo."""
    validas: list[dict] = []
    recusadas: list[str] = []
    if not isinstance(acoes, list):
        return validas, ["não consegui ler as alterações"]
    for bruta in acoes[:MAX_ACOES]:
        if not isinstance(bruta, dict):
            continue
        tipo = str(bruta.get("tipo", "") or "")
        try:
            indice = int(bruta.get("indice"))
        except (TypeError, ValueError):
            recusadas.append("uma alteração sem número de Short")
            continue
        if indice not in indices:
            recusadas.append(f"o Short {indice} não existe")
            continue
        if tipo == "texto":
            campo = str(bruta.get("campo", "") or "")
            valor = str(bruta.get("valor", "") or "").strip()
            if campo == "tags":
                lista = [t.strip().lower()[:30] for t in valor.split(",") if t.strip()][:15]
                if lista:
                    validas.append({"tipo": "texto", "indice": indice, "campo": "tags", "valor": lista})
                else:
                    recusadas.append(f"tags vazias no Short {indice}")
            elif campo in CAMPOS_TEXTO and valor and len(valor) <= CAMPOS_TEXTO[campo]:
                validas.append({"tipo": "texto", "indice": indice, "campo": campo, "valor": valor})
            else:
                recusadas.append(f"{campo or 'campo'} do Short {indice} vazio ou longo demais")
        elif tipo == "gancho":
            valor = " ".join(str(bruta.get("valor", "") or "").split())
            if valor and len(valor) <= GANCHO_MAX:
                validas.append({"tipo": "gancho", "indice": indice, "valor": valor})
            else:
                recusadas.append(f"gancho do Short {indice} vazio ou longo demais (máx. {GANCHO_MAX} letras)")
        elif tipo == "tempo":
            try:
                inicio = float(bruta.get("inicio", 0) or 0)
                fim = float(bruta.get("fim", 0) or 0)
            except (TypeError, ValueError):
                recusadas.append(f"tempo do Short {indice} inválido")
                continue
            if not (math.isfinite(inicio) and math.isfinite(fim)) or max(abs(inicio), abs(fim)) > DELTA_MAX \
                    or (inicio == 0 and fim == 0):
                recusadas.append(f"tempo do Short {indice} fora do limite de ±{DELTA_MAX:g} s")
                continue
            validas.append({"tipo": "tempo", "indice": indice, "inicio": round(inicio, 2), "fim": round(fim, 2)})
        else:
            recusadas.append(f"não sei fazer '{tipo or 'essa ação'}'")
    return validas, recusadas


def descrever(acao: dict) -> str:
    n = acao["indice"]
    if acao["tipo"] == "texto":
        if acao["campo"] == "titulo":
            return f"Trocar o título do Short {n} para “{acao['valor']}”"
        if acao["campo"] == "descricao":
            return f"Trocar a descrição do Short {n} ({len(acao['valor'])} letras)"
        return f"Trocar as tags do Short {n} para: {', '.join(acao['valor'])}"
    if acao["tipo"] == "gancho":
        return f"Refazer o Short {n} com o gancho “{acao['valor']}” (o vídeo é renderizado de novo)"
    return (f"Refazer o Short {n}: começo {acao['inicio']:+g} s e fim {acao['fim']:+g} s "
            "(o vídeo é renderizado de novo)")


def interpretar_comandos(mensagem: str) -> tuple[list[dict], list[str]]:
    """Sem IA: entende comandos diretos, uma alteração por linha (ou separada por ';')."""
    acoes, ignoradas = [], []
    for linha in re.split(r"[\n;]+", mensagem):
        if not linha.strip():
            continue
        m = _LINHA.match(linha)
        if not m:
            ignoradas.append(linha.strip())
            continue
        n, tipo, resto = int(m.group(1)), m.group(2).lower(), m.group(3).strip()
        if tipo == "tempo":
            t = _TEMPO.search(linha)
            if t:
                acoes.append({"tipo": "tempo", "indice": n, "inicio": float(t.group(1).replace(",", ".")),
                              "fim": float(t.group(2).replace(",", "."))})
            else:
                ignoradas.append(linha.strip())
        elif tipo == "gancho":
            acoes.append({"tipo": "gancho", "indice": n, "valor": resto})
        else:
            acoes.append({"tipo": "texto", "indice": n, "campo": _CAMPO_DO_COMANDO[tipo], "valor": resto})
    return acoes, ignoradas


def _pedido_agente(mensagem: str, itens: list[dict]) -> str:
    return ("Shorts disponíveis (use só estes índices):\n" + json.dumps(itens, ensure_ascii=False, indent=1)
            + f"\n\nPedido do usuário:\n{mensagem}")


def _limpar_analise(dados: dict, indices: set[int]) -> list[dict]:
    saida = []
    for item in (dados.get("shorts") or [])[:MAX_SHORTS]:
        try:
            n = int(item.get("indice"))
        except (TypeError, ValueError, AttributeError):
            continue
        if n not in indices:
            continue
        nivel = item.get("nivel") if item.get("nivel") in ("ok", "aviso", "erro") else "aviso"
        problemas = [str(x)[:300] for x in (item.get("problemas") or []) if str(x).strip()][:6]
        saida.append({"indice": n, "nivel": nivel, "problemas": problemas})
    return saida


# ------------------------------------------------------------------ aplicação (só depois do clique)
def _aplicar(srv, canal: str, p, pendentes: list[dict], versao: str | None) -> list[dict]:
    if versao != versao_previa(p):
        _erro(409, "A prévia mudou desde que o agente propôs estas alterações. Peça de novo ao agente.")
    resultados: list[dict] = [{"ok": False, "motivo": "não processada"} for _ in pendentes]
    textos = [(i, a) for i, a in enumerate(pendentes) if a["tipo"] == "texto"]
    refazer = [(i, a) for i, a in enumerate(pendentes) if a["tipo"] in ("gancho", "tempo")]
    if len({a["indice"] for _, a in refazer}) > 1:
        _erro(409, "Refaça um Short por vez. Nada foi aplicado; peça ao agente uma proposta para apenas um Short.")
    if refazer:
        exigir_sem_publicacao(p)
    if textos:
        por_short: dict[int, dict] = {}
        for _, a in textos:
            por_short.setdefault(a["indice"], {"indice": a["indice"]})[a["campo"]] = a["valor"]
        orquestrador.salvar_edicoes(p, {"shorts": list(por_short.values())})
        for i, _ in textos:
            resultados[i] = {"ok": True}
    if refazer:
        corpo = {}
        for _, a in refazer:
            corpo.update({"gancho": a["valor"]} if a["tipo"] == "gancho"
                         else {"ajuste_inicio": a["inicio"], "ajuste_fim": a["fim"]})
        try:
            resposta = srv._refazer_short(p, canal, refazer[0][1]["indice"], corpo)
            resultado = {"ok": True, "envio": (resposta or {}).get("envio")}
        except HTTPException as exc:
            detalhe = exc.detail.get("mensagem", "") if isinstance(exc.detail, dict) else str(exc.detail)
            resultado = {"ok": False, "motivo": detalhe or "não foi possível refazer"}
        for i, _ in refazer:
            resultados[i] = dict(resultado)
    return resultados


# ------------------------------------------------------------------ rotas
@router.get("/api/projetos/{canal}/{pasta}/revisao/agente")
def ver_conversa(canal: str, pasta: str):
    sessao.usuario_atual()
    p, _ = _contexto(canal, pasta)
    return {"mensagens": _conversa(p)}


@router.post("/api/projetos/{canal}/{pasta}/revisao/agente")
def enviar_mensagem(canal: str, pasta: str, corpo: dict = Body(...)):
    usuario = sessao.usuario_atual()
    sessao.registrar_tentativa(f"agente-revisao|{usuario['id']}", limite=20, janela=60,
                               mensagem="Muitas mensagens ao agente de revisão; espere um minuto.")
    texto = str(corpo.get("mensagem", "") or "").strip()[:MAX_MENSAGEM]
    if not texto:
        _erro(400, "Escreva o que você quer mudar.")
    c = _srv()._canal_cortes(canal)
    try:
        with trava_publicacao(c):
            p, itens = _contexto(canal, pasta)
            versao_contexto = versao_previa(p)
    except ErroPublicacao as exc:
        _erro(409, str(exc))
    if not itens:
        _erro(409, "Não há Shorts prontos para revisar.")
    indices = {i["indice"] for i in itens}
    resposta, acoes, ia, aviso_ia = "", [], False, ""
    cliente = copiloto._cliente_do_usuario(usuario["id"])
    if cliente is not None:
        try:
            dados = cliente.gerar_json(SISTEMA_AGENTE, _pedido_agente(texto, itens), ESQUEMA_AGENTE, max_tokens=4000)
            resposta = str(dados.get("resposta", "") or "")[:1500]
            acoes = dados.get("acoes") or []
            ia = True
        except ErroLLM as exc:
            aviso_ia = f"A IA não respondeu ({exc}). Usei os comandos diretos."
    if not ia:
        acoes, ignoradas = interpretar_comandos(texto)
        if acoes:
            resposta = "Entendi estas alterações. Confira e clique em Aplicar."
        else:
            resposta = ("Sem IA conectada, eu entendo comandos diretos, por exemplo: "
                        "“short 2 titulo: Novo título”. Para pedidos livres, conecte uma IA em Conta → Conexões.")
        if ignoradas:
            resposta += " Não entendi: " + " | ".join(ignoradas[:3])
    validas, recusadas = _validar(acoes, indices)
    if recusadas:
        resposta = (resposta + " " if resposta else "") + "Não apliquei: " + "; ".join(recusadas[:4]) + "."
    if aviso_ia:
        resposta = f"{aviso_ia} {resposta}".strip()
    agora = util.agora_iso()
    mensagens = _conversa(p)
    mensagens.append({"id": secrets.token_hex(6), "papel": "usuario", "texto": texto, "criado_em": agora})
    mensagens.append({"id": secrets.token_hex(6), "papel": "agente", "texto": resposta, "ia": ia,
                      "acoes": [{**a, "estado": "pendente"} for a in validas],
                      "versao_previa": versao_contexto, "criado_em": agora})
    _gravar(p, mensagens)
    return {"mensagens": _conversa(p)}


@router.post("/api/projetos/{canal}/{pasta}/revisao/agente/{mid}/aplicar")
def aplicar_alteracoes(canal: str, pasta: str, mid: str):
    sessao.usuario_atual()
    srv = _srv()
    p = srv._projeto(canal, pasta)
    c = srv._canal_cortes(canal)
    mensagens = _conversa(p)
    msg = next((m for m in mensagens if m.get("id") == mid and m.get("papel") == "agente"), None)
    if msg is None:
        _erro(404, "Mensagem não encontrada.")
    pendentes = [a for a in msg.get("acoes", []) if a.get("estado") == "pendente"]
    if not pendentes:
        _erro(409, "Não há alterações pendentes nesta mensagem.")
    try:
        with trava_publicacao(c):
            if _ocupado(p.id):
                _erro(409, "Aguarde a edição terminar antes de aplicar alterações.")
            if tem_publicacao_ativa(p) or p.estado in ("publicando", "agendado"):
                _erro(409, "Este projeto tem envios ativos: cancele o agendamento antes de mudar os Shorts.")
            resultados = _aplicar(srv, canal, p, pendentes, msg.get("versao_previa"))
    except ErroPublicacao as exc:
        _erro(409, str(exc))
    for acao, resultado in zip(pendentes, resultados):
        acao["estado"] = "aplicada" if resultado["ok"] else "falhou"
        if resultado.get("motivo"):
            acao["motivo"] = resultado["motivo"]
        if resultado.get("envio"):
            acao["envio"] = resultado["envio"]
    aplicadas = sum(1 for a in pendentes if a["estado"] == "aplicada")
    falhas = len(pendentes) - aplicadas
    texto = f"{aplicadas} alteração(ões) aplicada(s)" + (f", {falhas} não aplicada(s)" if falhas else "") + "."
    mensagens.append({"id": secrets.token_hex(6), "papel": "sistema", "texto": texto, "criado_em": util.agora_iso()})
    _gravar(p, mensagens)
    p.evento(f"Agente de revisão: {texto}")
    return {"mensagens": _conversa(p)}


@router.post("/api/projetos/{canal}/{pasta}/revisao/agente/{mid}/descartar")
def descartar_alteracoes(canal: str, pasta: str, mid: str):
    sessao.usuario_atual()
    p = _srv()._projeto(canal, pasta)
    mensagens = _conversa(p)
    msg = next((m for m in mensagens if m.get("id") == mid and m.get("papel") == "agente"), None)
    if msg is None:
        _erro(404, "Mensagem não encontrada.")
    for acao in msg.get("acoes", []):
        if acao.get("estado") == "pendente":
            acao["estado"] = "descartada"
    _gravar(p, mensagens)
    return {"mensagens": _conversa(p)}


@router.get("/api/projetos/{canal}/{pasta}/revisao/automatica")
def ver_analise(canal: str, pasta: str):
    sessao.usuario_atual()
    p = _srv()._projeto(canal, pasta)
    dados = p.ler(ARQUIVO_ANALISE, None) or {"feito_em": None, "analise": [], "ia": {"usada": False, "motivo": ""}}
    dados["desatualizada"] = bool(dados.get("feito_em")) and dados.get("versao_previa") != versao_previa(p)
    return dados


@router.post("/api/projetos/{canal}/{pasta}/revisao/automatica")
def revisar_automaticamente(canal: str, pasta: str):
    """Revisão técnica atualizada + análise de texto por IA (se houver IA conectada). Não aprova nem agenda."""
    usuario = sessao.usuario_atual()
    sessao.registrar_tentativa(f"revisao-automatica|{usuario['id']}", limite=10, janela=120,
                               mensagem="Revisões seguidas demais; espere alguns minutos.")
    srv = _srv()
    p = srv._projeto(canal, pasta)
    c = srv._canal_cortes(canal)
    try:
        with trava_publicacao(c):
            p, itens = _contexto(canal, pasta)
            revisao = _montar_revisao(p, c, srv)
            versao_contexto = versao_previa(p)
    except ErroPublicacao as exc:
        _erro(409, str(exc))
    indices = {i["indice"] for i in itens}
    analise, ia = None, {"usada": False, "motivo": "Conecte uma IA em Conta → Conexões para a análise de texto por IA."}
    cliente = copiloto._cliente_do_usuario(usuario["id"])
    if cliente is not None and itens:
        try:
            dados = cliente.gerar_json(SISTEMA_ANALISE, "Confira estes Shorts:\n" + json.dumps(itens, ensure_ascii=False, indent=1),
                                       ESQUEMA_ANALISE, max_tokens=4000)
            analise = _limpar_analise(dados, indices)
            ia = {"usada": True, "motivo": ""}
        except ErroLLM as exc:
            ia = {"usada": False, "motivo": str(exc)}
    resultado = {"feito_em": util.agora_iso(), "versao_previa": versao_contexto, "ia": ia,
                 "analise": analise or [], "revisao": revisao}
    p.salvar(ARQUIVO_ANALISE, {k: v for k, v in resultado.items() if k != "revisao"})
    return {**resultado, "desatualizada": versao_contexto != versao_previa(srv._projeto(canal, pasta))}
