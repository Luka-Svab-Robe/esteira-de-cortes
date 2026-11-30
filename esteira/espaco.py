"""Inventário local de espaço, prévia conservadora de retenção e limpeza confirmada dos intermediários.

`inventariar` só lê. `limpar` apaga apenas os intermediários listados na prévia, depois de a pessoa repetir o
código dela, e reconfere cada projeto e arquivo sob a trava do canal no momento de apagar."""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path
import re
import stat as stat_mod
from types import SimpleNamespace

from . import util
from .projeto import ESTADOS

_SENSIVEIS = {"credenciais", ".env", ".chave_plataforma", "plataforma.db", "plataforma.db-wal", "plataforma.db-shm"}
_TERMINAIS = {"agendado", "descartado"}


def _link(pasta: Path) -> bool:
    return pasta.is_symlink() or getattr(pasta, "is_junction", lambda: False)()


def _controle(pasta: Path, relativo: str, padrao: dict) -> dict:
    arquivo = pasta / relativo
    if any(_link(p) for p in (arquivo, *arquivo.parents) if p.is_relative_to(pasta)):
        raise ValueError("Registro de controle é um link.")
    dados = util.ler_json(arquivo, padrao)
    if not isinstance(dados, dict):
        raise ValueError("Registro de controle inválido.")
    return dados


def _protecao(pasta: Path, raiz: Path) -> tuple[str, list[str], list[str]]:
    avisos, motivos = [], []
    estado = "desconhecido"
    try:
        status = _controle(pasta, "status.json", {})
        valor = status.get("estado")
        estado = valor if isinstance(valor, str) and valor in ESTADOS else "desconhecido"
        intencoes = _controle(pasta, "publicacao/intencoes.json", {})
        if estado not in _TERMINAIS:
            motivos.append("Projeto em trabalho/revisão ou com estado não finalizado.")
        if status.get("edicoes_pendentes"):
            motivos.append("Existe edição solicitada ainda não concluída.")
        if (pasta / "cancelamento.json").exists():
            motivos.append("Cancelamento ainda pendente.")
        if any(not isinstance(i, dict) or i.get("estado") not in ("concluido", "recusado")
               for i in intencoes.values()):
            motivos.append("Existe envio em andamento, incerto ou registro incompatível.")
        if (raiz.parent / "canais" / pasta.parent.name / ".worker.lock").exists():
            motivos.append("Existe marca de worker no canal; conferir se o trabalho terminou.")
    except (OSError, ValueError, TypeError):
        motivos.append("Não foi possível conferir os registros de controle.")
        avisos.append("Controle ilegível/incompatível: nenhum intermediário será sugerido.")
    return estado, motivos, avisos


def _categoria(relativo: Path) -> str:
    primeiro = relativo.parts[0]
    if primeiro == "fonte":
        return "fontes"
    if primeiro in ("shorts", "thumbnails") or relativo.name == "video_final.mp4":
        return "saidas"
    if primeiro in ("render", "cenas", "midia") and relativo.suffix.lower() not in (".json", ".md", ".txt"):
        return "intermediarios"
    if primeiro == "cortes" and relativo.suffix.lower() in (".mp4", ".mkv", ".wav"):
        return "intermediarios"
    return "registros"  # inclui palavras, autorizações, intenções e arquivos desconhecidos


def inventariar(raiz: Path, canal_id: str | None = None, dias: int = 30,
                agora: dt.datetime | None = None) -> dict:
    """Lista tamanhos lógicos; candidatos exigem nova conferência antes de qualquer limpeza futura."""
    if not isinstance(dias, int) or dias < 0:
        raise ValueError("A retenção precisa ser um número inteiro de dias, maior ou igual a zero.")
    if canal_id is not None and not re.fullmatch(r"[\w-]+", canal_id):
        raise ValueError("Identificador de canal inválido.")
    agora = agora or dt.datetime.now(dt.timezone.utc)
    limite = agora.timestamp() - dias * 86400
    raiz = Path(raiz).resolve()
    saida = {"somente_leitura": True, "retencao_dias": dias, "total_bytes": 0, "bytes_unicos": 0,
             "candidatos_bytes": 0, "projetos": [], "avisos": [
                 "Candidatos são uma prévia; nada foi removido. Reconfira trabalho em uso antes de limpar.",
                 "Bytes são tamanhos de arquivos; não medem alocação física nem espaço liberável por hardlinks.",
                 "Fontes, vídeos finais e registros são preservados; credenciais e links não são percorridos."]}
    if not raiz.exists():
        return saida
    canais = [raiz / canal_id] if canal_id else sorted(raiz.iterdir())
    vistos = set()
    for canal in canais:
        if _link(canal) or not canal.is_dir():
            continue
        for pasta in sorted(canal.iterdir()):
            if _link(pasta) or not pasta.is_dir() or not (pasta / "status.json").exists():
                continue
            estado, protecao, avisos = _protecao(pasta, raiz)
            projeto = {"projeto": f"{canal.name}/{pasta.name}", "estado": estado, "total_bytes": 0,
                       "por_categoria": {}, "protecao": protecao, "avisos": avisos,
                       "candidatos": [], "candidatos_bytes": 0}

            def erro_pasta(_):
                avisos.append("Parte dos arquivos não pôde ser medida; inventário incompleto.")

            for atual, diretorios, arquivos in os.walk(pasta, followlinks=False, onerror=erro_pasta):
                diretorios[:] = sorted(d for d in diretorios if d.casefold() not in _SENSIVEIS and not _link(Path(atual) / d))
                for nome in sorted(arquivos):
                    arq = Path(atual) / nome
                    if nome.casefold() in _SENSIVEIS or nome.casefold().startswith(".env.") or _link(arq):
                        continue
                    try:
                        stat = arq.stat()
                    except OSError:
                        avisos.append("Arquivo indisponível durante a medição; inventário incompleto.")
                        continue
                    relativo = arq.relative_to(pasta)
                    categoria = _categoria(relativo)
                    grupo = projeto["por_categoria"].setdefault(categoria, {"bytes": 0, "arquivos": 0})
                    grupo["bytes"] += stat.st_size
                    grupo["arquivos"] += 1
                    projeto["total_bytes"] += stat.st_size
                    identidade = (stat.st_dev, stat.st_ino) if stat.st_ino else str(arq)
                    if identidade not in vistos:
                        vistos.add(identidade)
                        saida["bytes_unicos"] += stat.st_size
                    if not protecao and categoria == "intermediarios" and stat.st_mtime <= limite:
                        projeto["candidatos"].append({"caminho": relativo.as_posix(), "bytes": stat.st_size,
                                                       "compartilhado": stat.st_nlink > 1})
                        projeto["candidatos_bytes"] += stat.st_size
            saida["projetos"].append(projeto)
            saida["total_bytes"] += projeto["total_bytes"]
            saida["candidatos_bytes"] += projeto["candidatos_bytes"]
    return saida


def codigo_limpeza(dados: dict) -> str:
    """Identifica a lista exata de candidatos mostrada na prévia (vazio quando não há nada a limpar)."""
    itens = sorted((p["projeto"], c["caminho"], c["bytes"]) for p in dados["projetos"] for c in p["candidatos"])
    return util.hash_dados(itens)[:12] if itens else ""


def _ainda_candidato(pasta: Path, relativo: str, tamanho: int, limite: float) -> bool:
    arquivo = pasta / relativo
    if any(_link(p) for p in (arquivo, *arquivo.parents) if p.is_relative_to(pasta)):
        return False
    try:
        st = arquivo.lstat()
    except OSError:
        return False
    return (stat_mod.S_ISREG(st.st_mode) and st.st_size == tamanho and st.st_mtime <= limite
            and _categoria(Path(relativo)) == "intermediarios")


def limpar(raiz: Path, canal_id: str | None, dias: int, codigo: str, agora: dt.datetime | None = None) -> dict:
    """Apaga os intermediários da prévia identificada por `codigo`; o resto é sempre preservado."""
    from .trava_publicacao import ErroPublicacao, trava_publicacao

    agora = agora or dt.datetime.now(dt.timezone.utc)
    previa = inventariar(raiz, canal_id, dias, agora)
    esperado = codigo_limpeza(previa)
    resultado = {"removidos": 0, "bytes_removidos": 0, "preservados": 0, "avisos": []}
    if not esperado:
        resultado["avisos"].append("Nenhum intermediário antigo para limpar.")
        return resultado
    if str(codigo or "").strip() != esperado:
        raise ValueError("A lista de candidatos mudou (ou o código não confere). Consulte o espaço de novo e "
                         "confira a lista antes de limpar.")
    raiz = Path(raiz).resolve()
    limite = agora.timestamp() - dias * 86400
    for projeto in previa["projetos"]:
        if not projeto["candidatos"]:
            continue
        nome_canal, nome_pasta = projeto["projeto"].split("/", 1)
        pasta = raiz / nome_canal / nome_pasta
        try:
            with trava_publicacao(SimpleNamespace(pasta=raiz.parent / "canais" / nome_canal)):
                _, protecao, _ = _protecao(pasta, raiz)
                if protecao or _link(pasta):
                    resultado["preservados"] += len(projeto["candidatos"])
                    resultado["avisos"].append(f"{projeto['projeto']}: voltou a ter trabalho ou proteção; nada removido.")
                    continue
                for candidato in projeto["candidatos"]:
                    if not _ainda_candidato(pasta, candidato["caminho"], candidato["bytes"], limite):
                        resultado["preservados"] += 1
                        continue
                    try:
                        (pasta / candidato["caminho"]).unlink()
                    except OSError:
                        resultado["preservados"] += 1
                        resultado["avisos"].append(f"{projeto['projeto']}: um arquivo estava em uso e foi mantido.")
                        continue
                    resultado["removidos"] += 1
                    resultado["bytes_removidos"] += candidato["bytes"]
        except ErroPublicacao:
            resultado["preservados"] += len(projeto["candidatos"])
            resultado["avisos"].append(f"{projeto['projeto']}: o canal está ocupado ou indisponível; nada removido.")
    return resultado
