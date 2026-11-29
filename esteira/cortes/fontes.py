"""Cadastro das fontes (canais de lives) que o canal de cortes pode usar.

Só lives de fontes cadastradas são processadas; o dono adiciona quantas quiser (aba Canais do painel ou
`esteira.py fontes adicionar`). O canal do YouTube conectado serve só para postar e não vira fonte sozinho.
Cada fonte é do tipo:
  - proprio:    lives do seu próprio canal (sem crédito a terceiros);
  - autorizado: canal de outra pessoa que permite cortes (crédito obrigatório na tela e na descrição).
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field, replace
from urllib.parse import urlparse

import yaml

from .. import util
from ..canal import Canal

TIPOS = ("proprio", "autorizado")
# domínio -> plataforma (o host do link precisa ser um destes ou um subdomínio deles)
DOMINIOS = {"youtube.com": "youtube", "youtu.be": "youtube", "twitch.tv": "twitch", "kick.com": "kick"}
PLATAFORMAS_HLS = ("twitch", "kick")  # VODs em HLS: dá para baixar só o trecho de cada corte, rápido e em HD


@dataclass
class Fonte:
    nome: str
    url: str
    plataforma: str  # youtube | twitch | kick
    tipo: str = "autorizado"
    credito: str = ""
    autorizacao: str = ""
    monitorar: bool = True
    ids: list = field(default_factory=list)  # identificadores qualificados por plataforma; nunca nomes
    reconfirmacao: dict = field(default_factory=dict)  # quando/quem confirmou a identidade e os ids anteriores

    @property
    def texto_credito(self) -> str:
        """Crédito na tela: lives de outros criadores sempre mostram de quem é (e onde achar, na Twitch/Kick)."""
        if self.credito or self.tipo != "autorizado":
            return self.credito
        if self.plataforma in PLATAFORMAS_HLS:
            return f"Live de {self.nome} · {endereco_curto(self.url)}"
        return f"Corte da live de {self.nome}"


def plataforma_da_url(url: str) -> str:
    """youtube | twitch | kick, olhando o domínio de verdade (um "?x=twitch.tv" no fim não engana).

    Links com usuário@ no endereço, barra invertida ou espaços são recusados: navegadores e Python discordam
    sobre qual é o domínio nesses casos (ex.: "https://evil.com\\@twitch.tv/…")."""
    texto = str(url).strip()
    partes = urlparse(texto)
    if "\\" in texto or any(c.isspace() for c in texto) or "@" in partes.netloc:
        raise ValueError(f"Plataforma não suportada: {url} (link com caracteres inválidos)")
    host = (partes.hostname or "").lower()
    for dominio, plataforma in DOMINIOS.items():
        if host == dominio or host.endswith("." + dominio):
            return plataforma
    raise ValueError(f"Plataforma não suportada: {url} (use links da Twitch, da Kick ou do YouTube)")


def endereco_curto(url: str) -> str:
    """twitch.tv/nome, kick.com/nome (sem https:// nem www.)."""
    partes = urlparse(str(url).strip())
    host = (partes.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    return f"{host}{partes.path}".rstrip("/")


def _caminho(canal: Canal):
    return canal.pasta / "fontes.yaml"


def carregar(canal: Canal) -> list[Fonte]:
    arquivo = _caminho(canal)
    if not arquivo.exists():
        return []
    dados = yaml.safe_load(arquivo.read_text(encoding="utf-8")) or {}
    return [Fonte(**{k: v for k, v in f.items() if k in Fonte.__dataclass_fields__}) for f in dados.get("fontes", [])]


def salvar(canal: Canal, fontes: list[Fonte]) -> None:
    cabecalho = ("# Fontes autorizadas do canal de cortes (gerenciado por: python esteira.py fontes ...)\n"
                 "# tipo: proprio (lives suas) | autorizado (outro canal que permite cortes; crédito obrigatório)\n")
    corpo = yaml.safe_dump({"fontes": [asdict(f) for f in fontes]}, allow_unicode=True, sort_keys=False)
    util.salvar_texto(_caminho(canal), cabecalho + corpo)


def _normalizar_id(valor: str) -> str:
    return str(valor or "").strip().lower().lstrip("@")


def _plataforma_info(info: dict, plataforma: str = "") -> str:
    plataformas = {plataforma} if plataforma else set()
    for campo in ("webpage_url", "original_url", "channel_url", "uploader_url"):
        if info.get(campo):
            try:
                plataformas.add(plataforma_da_url(info[campo]))
            except ValueError:
                continue
    return plataformas.pop() if len(plataformas) == 1 else ""


def _id_forte(valor, plataforma: str) -> str:
    valor = str(valor or "").strip()
    padrao = r"UC[A-Za-z0-9_-]+" if plataforma == "youtube" else r"[0-9]+"
    return f"{plataforma}:id:{valor}" if re.fullmatch(padrao, valor) else ""


def _url_canal(url: str, plataforma: str) -> str:
    """Identidade por endereço do canal, sem confundir links de vídeos ou nomes de exibição."""
    try:
        if plataforma_da_url(url) != plataforma:
            return ""
    except ValueError:
        return ""
    partes = urlparse(str(url).strip())
    host = (partes.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    caminho = partes.path.strip("/").split("/")
    if plataforma == "youtube" and host == "youtube.com":
        if len(caminho) >= 2 and caminho[0] == "channel" and _id_forte(caminho[1], plataforma):
            return f"youtube:url:youtube.com/channel/{caminho[1]}"
        if caminho[0].startswith("@") and re.fullmatch(r"@[\w.-]+", caminho[0]):
            return f"youtube:url:youtube.com/{caminho[0].lower()}"
    elif host == {"twitch": "twitch.tv", "kick": "kick.com"}.get(plataforma):
        login = caminho[0].lower()
        if re.fullmatch(r"[a-z0-9_-]+", login) and login not in {"videos", "directory", "downloads", "settings", "search"}:
            return f"{plataforma}:url:{host}/{login}"
    return ""


def identificadores(info: dict, plataforma: str = "") -> set[str]:
    """Identidade do dono: plataforma + ID estável ou endereço canônico, nunca channel/uploader (nomes)."""
    plataforma = _plataforma_info(info, plataforma)
    if not plataforma:
        return set()
    ids = {_id_forte(info.get("channel_id"), plataforma)}
    # VODs Twitch/Kick trazem o login em uploader_id, mas clips Twitch usam o curador nesse campo.
    url_live = str(info.get("webpage_url") or "")
    clip_twitch = plataforma == "twitch" and ("clips.twitch.tv/" in url_live or "/clip/" in url_live)
    for campo in (("channel_url",) if clip_twitch else ("channel_url", "uploader_url")):
        canal_url = _url_canal(info.get(campo, ""), plataforma)
        ids.add(canal_url)
        if plataforma == "youtube" and "/channel/" in canal_url:
            ids.add(_id_forte(canal_url.rsplit("/", 1)[-1], plataforma))
    if not clip_twitch and plataforma in PLATAFORMAS_HLS:
        login = str(info.get("uploader_id") or "").strip().lower()
        if re.fullmatch(r"[a-z0-9_-]+", login):
            host = "twitch.tv" if plataforma == "twitch" else "kick.com"
            ids.add(_url_canal(f"https://{host}/{login}", plataforma))
    fortes = {i for i in ids if i.startswith(f"{plataforma}:id:")}
    return (ids - {""}) if len(fortes) <= 1 else set()


def _identificadores_fonte(fonte: Fonte) -> set[str]:
    ids = {_url_canal(fonte.url, fonte.plataforma)}
    for valor in fonte.ids:
        texto = str(valor or "").strip()
        if texto.startswith((f"{fonte.plataforma}:id:", f"{fonte.plataforma}:url:")):
            ids.add(texto)
        else:  # legado: só IDs fortes e URLs; os antigos nomes e logins soltos são ignorados
            ids.add(_id_forte(texto, fonte.plataforma))
            ids.add(_url_canal(texto, fonte.plataforma))
    if fonte.plataforma == "youtube":
        for canal_url in list(ids):
            if canal_url.startswith("youtube:url:youtube.com/channel/"):
                ids.add(_id_forte(canal_url.rsplit("/", 1)[-1], fonte.plataforma))
    return ids - {""}


def _mesma_identidade(ids: set[str], outros: set[str], plataforma: str) -> bool:
    fortes = {i for i in ids if i.startswith(f"{plataforma}:id:")}
    outros_fortes = {i for i in outros if i.startswith(f"{plataforma}:id:")}
    if len(fortes) > 1 or len(outros_fortes) > 1:
        return False  # dados contraditórios exigem reconfirmação, sem alterar o cadastro
    if fortes and outros_fortes:
        return bool(fortes & outros_fortes)  # ID divergente nunca é compensado por nome/login/URL
    return bool(ids & outros)


def localizar(canal: Canal, info: dict, plataforma: str = "") -> Fonte | None:
    """Sem plataforma/identidade verificável, mantém a live pendente de autorização."""
    plataforma = _plataforma_info(info, plataforma)
    ids = identificadores(info, plataforma)
    correspondentes = [f for f in carregar(canal)
                      if f.plataforma == plataforma and _mesma_identidade(ids, _identificadores_fonte(f), plataforma)]
    return correspondentes[0] if len(correspondentes) == 1 else None


def adicionar(canal: Canal, url: str, tipo: str, nome: str = "", credito: str = "", autorizacao: str = "",
              monitorar: bool = True, info: dict | None = None) -> Fonte:
    """Cadastra um canal de lives. info = dados (yt-dlp) de uma live dele, quando já lidos: evita ler o canal de
    novo (a página de um canal da Kick fora do ar não abre no yt-dlp)."""
    if tipo not in TIPOS:
        raise ValueError(f"Tipo de fonte inválido: use {' ou '.join(TIPOS)}")
    if tipo == "autorizado" and not autorizacao.strip():
        raise ValueError("Para fontes de terceiros, descreva a autorização (ex.: 'programa de cortes oficial, "
                         "regras em <link>' ou 'autorização por e-mail em 10/11/2026').")
    from . import ingestao

    plataforma = plataforma_da_url(url)
    info = info if info is not None else ingestao.info_canal(url)
    if _plataforma_info(info, plataforma) != plataforma:
        raise ValueError("A plataforma dos dados da live difere do link do canal. Confira a fonte e tente novamente.")
    nome = nome or info.get("channel") or info.get("uploader") or info.get("title") or url
    fonte = Fonte(nome=nome, url=url.rstrip("/"), plataforma=plataforma, tipo=tipo, credito=credito,
                  autorizacao=autorizacao.strip(), monitorar=monitorar, ids=sorted(identificadores(info, plataforma)))
    if not fonte.ids:
        raise ValueError(f"Não consegui identificar o canal de {url}: faltam ID estável ou endereço canônico nos "
                         "dados da live. Confira o link e tente novamente.")
    fontes = [f for f in carregar(canal) if f.plataforma != plataforma or not
              _mesma_identidade(set(fonte.ids), _identificadores_fonte(f), plataforma)]
    fontes.append(fonte)
    salvar(canal, fontes)
    return fonte


def situacao(fonte: Fonte, todas: list[Fonte] | None = None) -> dict:
    """Se o cadastro ainda reconhece as lives do criador com segurança.

    estado: ok | atencao (funciona, mas só por endereço/login, ou nomes antigos foram ignorados) |
    reconfirmar (nenhuma live será reconhecida até a identidade ser conferida de novo)."""
    ids = _identificadores_fonte(fonte)
    fortes = {i for i in ids if i.startswith(f"{fonte.plataforma}:id:")}
    ignorados = [v for v in fonte.ids if not str(v or "").strip().startswith(f"{fonte.plataforma}:")
                 and not _id_forte(v, fonte.plataforma) and not _url_canal(str(v or ""), fonte.plataforma)]
    if not ids:
        return {"estado": "reconfirmar", "motivo": "sem_identidade",
                "mensagem": "Sem ID estável nem endereço do canal: nenhuma live dele é reconhecida."}
    if len(fortes) > 1:
        return {"estado": "reconfirmar", "motivo": "ids_conflitantes",
                "mensagem": "O cadastro tem mais de um ID de canal: as lives ficam pendentes até conferir."}
    for outra in todas or []:
        if outra is fonte or outra.url == fonte.url or outra.plataforma != fonte.plataforma:
            continue
        if _mesma_identidade(ids, _identificadores_fonte(outra), fonte.plataforma):
            return {"estado": "reconfirmar", "motivo": "duplicada", "outra": outra.nome,
                    "mensagem": f"Mesma identidade de '{outra.nome}': nenhuma das duas é usada até remover uma."}
    if ignorados:
        return {"estado": "atencao", "motivo": "nomes_ignorados",
                "mensagem": "Nomes antigos do cadastro não valem como identidade; confirme o canal para atualizar."}
    if not fortes:
        return {"estado": "atencao", "motivo": "so_endereco",
                "mensagem": "Reconhecido só pelo endereço/login, que o criador pode trocar."}
    return {"estado": "ok", "motivo": "", "mensagem": ""}


def verificar(canal: Canal) -> list[tuple[Fonte, dict]]:
    todas = carregar(canal)
    return [(f, situacao(f, todas)) for f in todas]


def _codigo_proposta(url: str, ids: list[str], nome: str) -> str:
    return util.hash_dados({"url": url, "ids": sorted(ids), "nome": nome})[:10]


def propor_reconfirmacao(canal: Canal, url: str, info: dict | None = None) -> dict:
    """Lê de novo o canal cadastrado e mostra a identidade que passaria a valer. Não grava nada.

    A autorização registrada continua a mesma: só a identidade técnica (ID/endereço) é atualizada, e só depois que
    a pessoa confirmar que o canal lido é o criador que autorizou (confirmar_reconfirmacao com o código)."""
    alvo = buscar(canal, url)
    if alvo is None:
        raise ValueError("Essa fonte não está cadastrada neste canal.")
    from . import ingestao

    info = info if info is not None else ingestao.info_canal(alvo.url)
    if _plataforma_info(info, alvo.plataforma) != alvo.plataforma:
        raise ValueError("Os dados lidos são de outra plataforma; confira o link da fonte.")
    novos = sorted(identificadores(info, alvo.plataforma))
    if not novos:
        raise ValueError("O canal não devolveu ID estável nem endereço canônico. Tente de novo mais tarde.")
    for outra in carregar(canal):
        if outra.url != alvo.url and outra.plataforma == alvo.plataforma and \
                _mesma_identidade(set(novos), _identificadores_fonte(outra), alvo.plataforma):
            raise ValueError(f"Esse canal já está cadastrado como '{outra.nome}'. Remova uma das duas fontes antes.")
    nome_lido = str(info.get("channel") or info.get("uploader") or "").strip()
    return {"url": alvo.url, "plataforma": alvo.plataforma, "tipo": alvo.tipo, "nome_atual": alvo.nome,
            "nome_lido": nome_lido, "autorizacao": alvo.autorizacao,
            "ids_atuais": sorted(_identificadores_fonte(alvo)), "ids_novos": novos,
            "codigo": _codigo_proposta(alvo.url, novos, nome_lido)}


def confirmar_reconfirmacao(canal: Canal, url: str, codigo: str, responsavel: str = "",
                            info: dict | None = None) -> Fonte:
    """Aplica a identidade conferida. Lê o canal de novo: se mudou desde a consulta, recusa sem gravar."""
    proposta = propor_reconfirmacao(canal, url, info=info)
    if not codigo or str(codigo).strip() != proposta["codigo"]:
        raise ValueError("Os dados do canal mudaram desde a consulta (ou o código não confere). Consulte de novo e "
                         "confira o canal antes de confirmar.")
    fontes_atuais = carregar(canal)
    alvo = next(f for f in fontes_atuais if f.url == proposta["url"])
    atualizada = replace(alvo, ids=proposta["ids_novos"], reconfirmacao={
        "em": util.agora_iso(), "por": str(responsavel or "")[:120], "nome_lido": proposta["nome_lido"],
        "ids_anteriores": [str(v) for v in alvo.ids]})
    salvar(canal, [atualizada if f.url == alvo.url else f for f in fontes_atuais])
    return atualizada


def remover(canal: Canal, termo: str) -> bool:
    termo = _normalizar_id(termo)
    fontes = carregar(canal)
    restantes = [f for f in fontes if termo not in {_normalizar_id(f.nome), _normalizar_id(f.url)} | set(f.ids)]
    if len(restantes) == len(fontes):
        return False  # nada a tirar: não regrava o arquivo
    salvar(canal, restantes)
    return True


def _sem_prefixo(url: str) -> str:
    """twitch.tv/nome para https://www.twitch.tv/nome/, http://twitch.tv/nome etc. (mesmo canal)."""
    return re.sub(r"^https?://(www\.|m\.)?", "", _normalizar_id(str(url).strip())).rstrip("/")


def buscar(canal: Canal, url: str) -> Fonte | None:
    """A fonte cadastrada com este link (o mesmo que aparece na aba Canais; com ou sem www)."""
    alvo = _sem_prefixo(url)
    return next((f for f in carregar(canal) if _sem_prefixo(f.url) == alvo), None)


def definir_monitorar(canal: Canal, url: str, monitorar: bool) -> Fonte | None:
    """Liga/desliga a vigia automática de uma fonte. Devolve a fonte atualizada (None se o link não está cadastrado)."""
    alvo = buscar(canal, url)
    if alvo is None:
        return None
    atualizada = replace(alvo, monitorar=bool(monitorar))
    salvar(canal, [atualizada if f.url == alvo.url else f for f in carregar(canal)])
    return atualizada


MARGEM_CONTEXTO = 15  # segundos antes do corte ao abrir a live para conferir o contexto


def link_no_tempo(url: str, segundos: float) -> str:
    """Link da live começando em `segundos` (YouTube: &t=; Twitch: ?t=1h2m3s; Kick e outros: o próprio link)."""
    try:
        plataforma = plataforma_da_url(url)
    except ValueError:
        return ""
    s = max(0, int(segundos))
    partes = urlparse(url)
    if plataforma == "youtube":
        return f"{url}{'&' if partes.query else '?'}t={s}s"
    if plataforma == "twitch" and "/videos/" in partes.path:
        h, resto = divmod(s, 3600)
        return f"{url.split('?')[0]}?t={h}h{resto // 60}m{resto % 60}s"
    return url
