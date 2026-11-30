"""Conexão privada por canal e confirmação explícita do destino Instagram.

O token de usuário gerado na ferramenta oficial da Meta é recebido por POST
privado, validado e trocado quando necessário. Nunca é devolvido ao navegador.
O importador de retorno desktop permanece apenas para compatibilidade.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import secrets
import tempfile
import time
from urllib.parse import parse_qs, urlencode, urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml

from .modulos.instagram_api import Meta, ErroInstagram, PERMISSOES, VERSAO
from .trava_publicacao import exclusiva_por_canal, trava_publicacao

REDIRECT_URI = "https://www.facebook.com/connect/login_success.html"
VALIDADE_TENTATIVA = 600
VALIDADE_CANDIDATO = 900
DIAS = ["seg", "ter", "qua", "qui", "sex", "sab", "dom"]


def _arquivo(canal):
    return Path(canal.pasta_credenciais) / "instagram_conexao.json"


def _ler(canal):
    arquivo = _arquivo(canal)
    if not arquivo.exists():
        return {}
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        if not isinstance(dados, dict):
            raise ValueError
        return dados
    except (OSError, ValueError, TypeError):
        raise ErroInstagram("Não consegui ler a conexão privada do Instagram. Reconfigure a conexão neste canal.") from None


def _atomico(arquivo, texto, *, privado=False):
    arquivo = Path(arquivo)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    nome = None
    try:
        descritor, nome = tempfile.mkstemp(dir=arquivo.parent, prefix=".instagram-", suffix=".tmp")
        with os.fdopen(descritor, "w", encoding="utf-8") as fluxo:
            if privado:
                os.chmod(nome, 0o600)
            fluxo.write(texto)
            fluxo.flush()
            os.fsync(fluxo.fileno())
        os.replace(nome, arquivo)
        if privado:
            os.chmod(arquivo, 0o600)
    except OSError:
        raise ErroInstagram("Não consegui guardar a configuração do Instagram neste canal.") from None
    finally:
        if nome:
            Path(nome).unlink(missing_ok=True)


def _salvar(canal, dados):
    _atomico(_arquivo(canal), json.dumps(dados, ensure_ascii=False), privado=True)


def _perfil(dados):
    return {"id": str(dados.get("id") or ""), "username": str(dados.get("username") or "")[:100],
            "nome": str(dados.get("nome") or dados.get("name") or "")[:200]}


def _agenda(canal):
    cfg = canal.cfg.get("instagram") or {}
    return {"horarios": list(cfg.get("horarios") or ["20:00"]), "dias": list(cfg.get("dias") or DIAS),
            "fuso": cfg.get("fuso") or "America/Sao_Paulo"}


def _pendente(dados):
    pendente = dados.get("pendente") or {}
    return pendente if pendente.get("expires_at", 0) > time.time() else {}


def _ativo_valido(dados):
    ativo = dados.get("ativo") or {}
    prazo = ativo.get("expires_at")
    return bool(ativo.get("access_token") and ativo.get("perfil", {}).get("id")
                and (prazo is None or prazo > time.time()))


def situacao(canal):
    """Projeção pública por lista permitida: nunca inclui tokens ou segredo do app."""
    dados = _ler(canal)
    config, ativo, pendente = dados.get("config") or {}, dados.get("ativo") or {}, _pendente(dados)
    tentativa = dados.get("tentativa") or {}
    if tentativa.get("expires_at", 0) <= time.time() or tentativa.get("usado"):
        tentativa = {}
    valido = _ativo_valido(dados)
    return {"configurado": bool(config.get("app_id") and config.get("app_secret")),
            "app_id": config.get("app_id", ""), "config_id": config.get("config_id", ""),
            "conectado": valido, "verificado": bool(valido and ativo.get("verificado")),
            "perfil": _perfil(ativo.get("perfil") or {}) if ativo else {},
            "perfis": [_perfil(p) for p in pendente.get("perfis", [])],
            "tentativa": pendente.get("tentativa") or tentativa.get("id") or "",
            "pendente": bool(pendente), "expires_at": ativo.get("expires_at"),
            "erro": ("A autorização do Instagram venceu. Conecte novamente pela Meta."
                     if ativo and not valido else dados.get("erro", "")), **_agenda(canal)}


def perfil_conectado(canal):
    """Identidade pública confirmada, inclusive quando for necessário reconectar."""
    ativo = _ler(canal).get("ativo") or {}
    return _perfil(ativo["perfil"]) if ativo.get("perfil") else {}


def credenciais(canal):
    """PRIVADO: somente o executor de publicação deve receber este dicionário."""
    dados = _ler(canal)
    ativo, config = dados.get("ativo") or {}, dados.get("config") or {}
    if not _ativo_valido(dados) or not ativo.get("verificado"):
        raise ErroInstagram("Conecte e confira o perfil do Instagram antes de publicar.")
    return {"access_token": ativo["access_token"], "app_id": config["app_id"], "app_secret": config["app_secret"],
            "perfil": _perfil(ativo["perfil"]), "expires_at": ativo.get("expires_at")}


def _tem_fila(canal):
    from .projeto import Projeto
    for projeto in projetos_do_canal(canal.id):
        fila = projeto.ler("instagram_fila.json", []) or []
        if isinstance(fila, dict):
            fila = fila.get("itens", [])
        if not isinstance(fila, list):
            # Arquivo desconhecido não autoriza uma troca de destino.
            return True
        if any(not isinstance(item, dict) or item.get("estado") != "cancelado" for item in fila):
            return True
    return False


def _exigir_perfil_exclusivo(canal, perfil_id):
    """Uma agenda por conta remota evita concorrência e repetição entre canais locais."""
    for pasta in Path(canal.pasta).parent.iterdir():
        if not pasta.is_dir() or pasta.resolve() == Path(canal.pasta).resolve():
            continue
        arquivo = pasta / "credenciais" / "instagram_conexao.json"
        if not arquivo.is_file():
            continue
        try:
            registro = json.loads(arquivo.read_text(encoding="utf-8"))
            outro_id = str(((registro.get("ativo") or {}).get("perfil") or {}).get("id") or "")
        except (OSError, ValueError, AttributeError):
            raise ErroInstagram("Há uma conexão do Instagram inválida nesta instalação. Confira as conexões antes de vincular esse perfil.") from None
        if outro_id == str(perfil_id):
            raise ErroInstagram("Este perfil do Instagram já está conectado a outro canal da Esteira. Use o canal existente para manter uma única agenda e evitar cortes repetidos.")


def _validar_config(dados, anterior, agenda):
    if not isinstance(dados, dict) or set(dados) - {"app_id", "app_secret", "config_id", "horarios", "dias", "fuso"}:
        raise ErroInstagram("Informe apenas os dados do aplicativo Meta e da agenda do Instagram.")
    config = {"app_id": dados.get("app_id", anterior.get("app_id", "")),
              "app_secret": dados.get("app_secret") or anterior.get("app_secret", ""),
              "config_id": dados.get("config_id", anterior.get("config_id", "")) or ""}
    if not isinstance(config["app_id"], str) or not re.fullmatch(r"[0-9]{1,64}", config["app_id"]):
        raise ErroInstagram("Informe o ID numérico do aplicativo Meta.")
    if (not isinstance(config["app_secret"], str) or not re.fullmatch(r"[A-Za-z0-9_.|\-]{8,512}", config["app_secret"])
            or (config["app_id"] != anterior.get("app_id") and not dados.get("app_secret"))):
        raise ErroInstagram("Informe o segredo do aplicativo Meta correspondente a esse ID.")
    if not isinstance(config["config_id"], str) or (config["config_id"] and not re.fullmatch(r"[0-9]{1,64}", config["config_id"])):
        raise ErroInstagram("O identificador de configuração do Facebook Login for Business deve ser numérico.")
    agenda = {**agenda, **{k: dados[k] for k in ("horarios", "dias", "fuso") if k in dados}}
    horarios, dias, fuso = agenda["horarios"], agenda["dias"], agenda["fuso"]
    if (not isinstance(horarios, list) or not 1 <= len(horarios) <= 24
            or any(not isinstance(h, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", h) for h in horarios)):
        raise ErroInstagram("Escolha horários válidos para os Reels, como 20:00.")
    if not isinstance(dias, list) or not dias or any(not isinstance(d, str) or d not in DIAS for d in dias):
        raise ErroInstagram("Escolha ao menos um dia da semana para os Reels.")
    try:
        if not isinstance(fuso, str):
            raise ValueError
        ZoneInfo(fuso)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        raise ErroInstagram("Escolha um fuso horário válido, como America/Sao_Paulo.") from None
    return config, {"horarios": sorted(set(horarios)), "dias": [d for d in DIAS if d in dias], "fuso": fuso}


@exclusiva_por_canal
def configurar(canal, dados):
    estado = _ler(canal)
    anterior = estado.get("config") or {}
    config, agenda = _validar_config(dados, anterior, _agenda(canal))
    mudou = anterior != config
    if mudou and anterior and _tem_fila(canal):
        raise ErroInstagram("Este canal possui uma fila ou envios no Instagram. Preserve o aplicativo e o destino ou cadastre outro canal.")
    if "app_id" in dados or "app_secret" in dados:
        try:
            Meta("", config["app_id"], config["app_secret"]).verificar_aplicativo()
        except ErroInstagram as exc:
            raise ErroInstagram("Acesso do aplicativo não confirmado: " + str(exc), recuperavel=exc.recuperavel) from None
        except Exception:
            raise ErroInstagram("Não consegui conferir a Chave Secreta do Aplicativo na Meta. Os dados anteriores foram mantidos; tente salvar novamente.") from None
    if mudou:
        estado = {"config": config}
    identidade = Path(canal.pasta) / "identidade.yaml"
    try:
        documento = yaml.safe_load(identidade.read_text(encoding="utf-8")) if identidade.exists() else {}
        if documento is None:
            documento = {}
        if not isinstance(documento, dict):
            raise ValueError
    except (OSError, ValueError, yaml.YAMLError):
        raise ErroInstagram("Não consegui ler a identidade do canal para guardar a agenda do Instagram.") from None
    documento["instagram"] = {**(documento.get("instagram") or {}), **agenda}
    # A identidade contém só a agenda; segredo e tokens ficam no arquivo privado.
    if any(k in dados for k in ("horarios", "dias", "fuso")):
        from painel.rotas_etapas import gravar_na_secao
        texto = identidade.read_text(encoding="utf-8") if identidade.exists() else ""
        if not re.search(r"(?m)^instagram:\s*(?:#.*)?$", texto):
            texto = texto.rstrip() + "\n\ninstagram:\n"
        _atomico(identidade, gravar_na_secao(texto, "instagram", agenda))
    canal.cfg["instagram"] = documento["instagram"]
    estado["erro"] = ""
    _salvar(canal, estado)
    return situacao(canal)


@exclusiva_por_canal
def iniciar(canal):
    dados = _ler(canal)
    config = dados.get("config") or {}
    if not config.get("app_id") or not config.get("app_secret"):
        raise ErroInstagram("Configure seu aplicativo Meta antes de conectar o Instagram.")
    tentativa = secrets.token_urlsafe(32)
    dados["tentativa"] = {"id": tentativa, "expires_at": time.time() + VALIDADE_TENTATIVA, "usado": False}
    dados.pop("pendente", None)
    dados["erro"] = ""
    _salvar(canal, dados)
    parametros = {"client_id": config["app_id"], "redirect_uri": REDIRECT_URI, "response_type": "token",
                  "state": tentativa, "scope": ",".join(sorted(PERMISSOES))}
    if config.get("config_id"):
        parametros["config_id"] = config["config_id"]
    return {"url": "https://www.facebook.com/" + VERSAO + "/dialog/oauth?" + urlencode(parametros), "tentativa": tentativa}


def _extrair_retorno(url, tentativa):
    try:
        if not isinstance(url, str) or not 1 <= len(url) <= 16384 or any(ord(c) < 32 for c in url):
            raise ValueError
        partes = urlsplit(url)
        if (partes.scheme + "://" + partes.netloc + partes.path != REDIRECT_URI or partes.query
                or not partes.fragment or not tentativa or tentativa.get("usado")
                or tentativa.get("expires_at", 0) <= time.time()):
            raise ValueError
        fragmento = parse_qs(partes.fragment, keep_blank_values=True, strict_parsing=True)
        if any(len(v) != 1 for v in fragmento.values()) or "error" in fragmento:
            raise ValueError
        state = fragmento.get("state", [""])[0]
        token = fragmento.get("access_token", [""])[0]
        if (not state or not secrets.compare_digest(state, tentativa["id"]) or not token
                or not re.fullmatch(r"[A-Za-z0-9_.|\-]+", token)):
            raise ValueError
        return token
    except (ValueError, KeyError, TypeError):
        raise ErroInstagram("Esse retorno da Meta não é válido ou já venceu. Inicie a conexão novamente e cole o endereço final completo.") from None


def _validar_token(meta, config, *, login=False, page_id=None):
    dados = meta.inspecionar_token()
    agora = time.time()
    if not isinstance(dados, dict) or dados.get("is_valid") is not True:
        raise ErroInstagram("A Meta informou que o token é inválido ou foi revogado. Gere um novo token de usuário.")
    if str(dados.get("app_id")) != config["app_id"]:
        raise ErroInstagram("O token pertence a outro aplicativo. Selecione no Explorador da Graph API o mesmo ID de aplicativo cadastrado na Esteira e gere um novo token.")
    if dados.get("type") not in (("USER",) if login else ("USER", "PAGE")):
        raise ErroInstagram("Use um token de usuário em Usuário ou Página no Explorador da Graph API e gere o acesso novamente.")
    escopos = dados.get("scopes")
    if not isinstance(escopos, list) or any(not isinstance(p, str) for p in escopos):
        raise ErroInstagram("A Meta não informou as permissões desse token. Gere um novo token de usuário.")
    faltam = PERMISSOES.difference(escopos)
    if faltam:
        raise ErroInstagram("O token não recebeu estas permissões: " + ", ".join(sorted(faltam))
                            + ". Selecione-as e clique em Generate Access Token novamente; marcar a lista não atualiza um token já gerado.")
    if login and not dados.get("user_id"):
        raise ErroInstagram("A Meta não identificou o usuário dessa autorização.")
    if page_id and dados.get("type") == "PAGE" and str(dados.get("profile_id")) != str(page_id):
        raise ErroInstagram("A autorização não corresponde à Página do perfil escolhido.")
    prazos = []
    for chave in ("expires_at", "data_access_expires_at"):
        valor = dados.get(chave)
        if chave == "expires_at" and valor is None:
            raise ErroInstagram("A Meta não informou a validade da autorização. Conecte novamente.")
        if valor is None:
            continue
        if isinstance(valor, bool) or not isinstance(valor, (int, float)) or valor < 0 or (valor and valor <= agora):
            raise ErroInstagram("A autorização da Meta venceu. Conecte novamente.")
        if valor:
            prazos.append(valor)
    return min(prazos) if prazos else None


@exclusiva_por_canal
def receber_retorno(canal, url):
    dados = _ler(canal)
    tentativa = dados.get("tentativa") or {}
    token = _extrair_retorno(url, tentativa)
    # Consumir antes da consulta remota: retorno com token recusado também não
    # pode ser reutilizado. A URL recebida nunca é escrita em disco.
    tentativa["usado"] = True
    _salvar(canal, dados)
    return _receber_token(canal, dados, token)


@exclusiva_por_canal
def receber_token(canal, token):
    dados = _ler(canal)
    config = dados.get("config") or {}
    if not config.get("app_id") or not config.get("app_secret"):
        raise ErroInstagram("Configure seu aplicativo Meta antes de conectar o Instagram.")
    if (not isinstance(token, str) or not 1 <= len(token) <= 16384
            or not re.fullmatch(r"[A-Za-z0-9_.|\-]+", token)):
        raise ErroInstagram("Cole somente o token de usuário gerado na ferramenta oficial da Meta.")
    dados["tentativa"] = {"id": secrets.token_urlsafe(32),
                          "expires_at": time.time() + VALIDADE_TENTATIVA, "usado": True}
    dados.pop("pendente", None)
    _salvar(canal, dados)
    return _receber_token(canal, dados, token)


def _receber_token(canal, dados, token):
    config = dados["config"]
    tentativa = dados["tentativa"]
    etapa = "Conferência do token"
    try:
        meta = Meta(token, config["app_id"], config["app_secret"])
        expires_at = _validar_token(meta, config, login=True)
        if expires_at and expires_at - time.time() < 2 * 86400:
            etapa = "Troca do token por acesso duradouro"
            troca = meta.trocar_token()
            token = troca["access_token"]
            meta = Meta(token, config["app_id"], config["app_secret"])
            etapa = "Conferência do token duradouro"
            expires_at = _validar_token(meta, config, login=True)
        etapa = "Busca das Páginas e perfis Instagram"
        perfis = meta.listar_perfis()
        if not isinstance(perfis, list) or not perfis:
            raise ErroInstagram("Não foi encontrado um Instagram profissional com Página vinculada e acesso para publicar. Confira a Página autorizada no login da Meta.")
        # Credenciais candidatas vêm apenas da listagem autenticada de Páginas.
        candidatos = []
        for p in perfis:
            if (not isinstance(p, dict) or not re.fullmatch(r"[0-9]{1,64}", str(p.get("id") or ""))
                    or not p.get("access_token") or not p.get("page_id")):
                raise ValueError
            candidatos.append({**_perfil(p), "access_token": p["access_token"], "page_id": p["page_id"]})
        dados["pendente"] = {"tentativa": tentativa["id"], "expires_at": time.time() + VALIDADE_CANDIDATO,
                             "token_expires_at": expires_at, "perfis": candidatos}
        dados["erro"] = ""
        _salvar(canal, dados)
    except Exception as exc:
        # Somente ErroInstagram contém mensagens controladas para exibição.
        # Exceções HTTP ou de programação podem conter tokens e não são copiadas.
        mensagem = str(exc) if isinstance(exc, ErroInstagram) else "Não consegui concluir esta etapa. Confira o ID e o segredo do aplicativo na Esteira e tente novamente."
        dados["erro"] = etapa + ": " + mensagem
        dados.pop("pendente", None)
        _salvar(canal, dados)
        raise ErroInstagram(dados["erro"], recuperavel=isinstance(exc, ErroInstagram) and exc.recuperavel) from None
    return situacao(canal)


@exclusiva_por_canal
def confirmar(canal, tentativa, perfil_id):
    dados = _ler(canal)
    ativo = dados.get("ativo") or {}
    # Repetir exatamente a confirmação aceita é seguro após perda de resposta.
    if (tentativa and ativo.get("tentativa") == tentativa and str(ativo.get("perfil", {}).get("id")) == perfil_id
            and _ativo_valido(dados) and ativo.get("verificado")):
        return _perfil(ativo["perfil"])
    pendente = _pendente(dados)
    if not pendente or not tentativa or tentativa != pendente.get("tentativa"):
        raise ErroInstagram("Essa confirmação não está mais disponível. Conecte novamente e confira o perfil.")
    # Uma tentativa já confirmada jamais pode selecionar outro candidato.
    if ativo.get("tentativa") == tentativa:
        raise ErroInstagram("Essa tentativa já confirmou outro perfil. Inicie uma nova conexão para trocar o destino.")
    perfil = next((p for p in pendente.get("perfis", []) if p["id"] == perfil_id), None)
    if not perfil:
        raise ErroInstagram("Escolha um dos perfis profissionais encontrados nessa tentativa de conexão.")
    if (perfil_conectado(canal).get("id") != perfil_id and _tem_fila(canal)):
        raise ErroInstagram("Este canal já possui fila ou envios para outro destino Instagram. Cadastre outro canal para preservar o histórico.")
    config = dados["config"]
    try:
        meta = Meta(perfil["access_token"], config["app_id"], config["app_secret"])
        prazo = _validar_token(meta, config, page_id=perfil["page_id"])
        remoto = _perfil(meta.perfil(perfil_id))
        if remoto["id"] != perfil_id:
            raise ValueError
    except Exception:
        raise ErroInstagram("Não consegui conferir o perfil escolhido na Meta. Conecte novamente antes de confirmar.") from None
    prazos = [p for p in (prazo, pendente.get("token_expires_at")) if p is not None]
    dados["ativo"] = {"access_token": perfil["access_token"], "perfil": remoto, "page_id": perfil["page_id"],
                       "expires_at": min(prazos) if prazos else None, "verificado": True, "tentativa": tentativa}
    dados.pop("pendente", None)
    dados["erro"] = ""
    from types import SimpleNamespace
    with trava_publicacao(SimpleNamespace(pasta=Path(canal.pasta).parent), nome_arquivo=".instagram_destinos.lock"):
        _exigir_perfil_exclusivo(canal, perfil_id)
        _salvar(canal, dados)
    return remoto


@exclusiva_por_canal
def verificar(canal):
    dados = _ler(canal)
    ativo, config = dados.get("ativo") or {}, dados.get("config") or {}
    if not _ativo_valido(dados):
        raise ErroInstagram("Conecte novamente seu perfil do Instagram pela Meta.")
    try:
        meta = Meta(ativo["access_token"], config["app_id"], config["app_secret"])
        prazo = _validar_token(meta, config, page_id=ativo.get("page_id"))
        perfil = _perfil(meta.perfil(ativo["perfil"]["id"]))
        if perfil["id"] != ativo["perfil"]["id"]:
            raise ValueError
        ativo.update(perfil=perfil, verificado=True)
        # Uma consulta não estende silenciosamente a validade da autorização.
        prazos = [p for p in (prazo, ativo.get("expires_at")) if p is not None]
        ativo["expires_at"] = min(prazos) if prazos else None
        dados["erro"] = ""
        _salvar(canal, dados)
        return perfil
    except Exception as exc:
        if isinstance(exc, ErroInstagram) and exc.recuperavel:
            dados["erro"] = "A conexão com a Meta está temporariamente indisponível. A fila será conferida novamente."
            _salvar(canal, dados)
            raise exc
        ativo["verificado"] = False
        dados["erro"] = "Não consegui conferir a conexão do Instagram. Autorize novamente pela Meta antes de publicar."
        _salvar(canal, dados)
        raise ErroInstagram(dados["erro"]) from None


def projetos_do_canal(canal_id):
    from .contas_publicacao import projetos_do_canal as listar_destinos
    return listar_destinos(canal_id, 'instagram')
