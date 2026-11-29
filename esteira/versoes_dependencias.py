"""Conjunto de dependências validado, atualização com reversão automática e reversão manual (B06).

- registrar: roda os testes offline e, só se passarem, grava as versões instaladas (pip freeze) em
  instalador/versoes-validadas.txt — o conjunto que esta instalação comprovou funcionar.
- conferir: compara o que está instalado com o conjunto validado.
- atualizar: guarda as versões atuais, atualiza pelos requirements, roda os testes e, se falharem (ou a instalação
  falhar), reinstala exatamente as versões anteriores.
- reverter: reinstala exatamente o conjunto validado (ou outro arquivo de versões guardado antes).

Só mexe nos pacotes do .venv: canais, projetos, contas e credenciais não são tocados. O código da esteira (git)
fica fora: voltar a uma versão anterior do código é outro procedimento.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path
import re
import subprocess
import sys

from .config import PASTA_LOGS, RAIZ

ARQUIVO_VALIDADO = RAIZ / "instalador" / "versoes-validadas.txt"
PASTA_HISTORICO = PASTA_LOGS / "dependencias"
_LINHA = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s;]+)$")


def _nome(nome: str) -> str:
    return re.sub(r"[-_.]+", "-", nome).lower()


def ler(texto: str) -> dict[str, str]:
    """Versões fixas de um freeze; linhas editáveis, links e comentários são ignorados."""
    versoes = {}
    for linha in texto.splitlines():
        m = _LINHA.match(linha.strip())
        if m:
            versoes[_nome(m.group(1))] = m.group(2)
    return versoes


def _texto(versoes: dict[str, str], cabecalho: str) -> str:
    return cabecalho + "".join(f"{n}=={v}\n" for n, v in sorted(versoes.items()))


def _rodar(comando: list, **kw) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in comando], cwd=RAIZ, **kw)


def instaladas(python=sys.executable, rodar=_rodar) -> dict[str, str]:
    r = rodar([python, "-m", "pip", "freeze", "--exclude-editable"], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("Não consegui listar os pacotes instalados (pip freeze).")
    return ler(r.stdout)


def testes_offline(python=sys.executable, rodar=_rodar) -> bool:
    return rodar([python, "-X", "utf8", "-m", "unittest", "discover", "-s", "testes", "-p", "teste_*.py"],
                 capture_output=True, text=True).returncode == 0


def diferencas(atuais: dict[str, str], validadas: dict[str, str]) -> list[dict]:
    saida = []
    for nome in sorted(set(atuais) | set(validadas)):
        if atuais.get(nome) != validadas.get(nome):
            saida.append({"pacote": nome, "instalada": atuais.get(nome), "validada": validadas.get(nome)})
    return saida


def _guardar(versoes: dict[str, str], motivo: str, agora: dt.datetime) -> Path:
    PASTA_HISTORICO.mkdir(parents=True, exist_ok=True)
    caminho = PASTA_HISTORICO / f"{agora:%Y-%m-%d_%H%M%S}-{motivo}.txt"
    caminho.write_text(_texto(versoes, f"# versões guardadas antes de: {motivo} ({agora:%d/%m/%Y %H:%M})\n"),
                       encoding="utf-8")
    return caminho


def _instalar_exatas(python, arquivo: Path, rodar) -> bool:
    return rodar([python, "-m", "pip", "install", "--disable-pip-version-check", "-r", arquivo]).returncode == 0


def registrar(python=sys.executable, rodar=_rodar, executar_testes=testes_offline, agora=None) -> dict:
    agora = agora or dt.datetime.now()
    if not executar_testes(python, rodar):
        return {"registrado": False, "motivo": "Os testes offline falharam; o conjunto atual não foi registrado."}
    versoes = instaladas(python, rodar)
    ARQUIVO_VALIDADO.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO_VALIDADO.write_text(_texto(versoes, f"# Conjunto validado pelos testes offline em {agora:%d/%m/%Y %H:%M} "
                                                f"(Python {sys.version_info.major}.{sys.version_info.minor}).\n"
                                                "# Gerado por: python esteira.py versoes registrar\n"), encoding="utf-8")
    return {"registrado": True, "pacotes": len(versoes), "arquivo": str(ARQUIVO_VALIDADO)}


def conferir(python=sys.executable, rodar=_rodar) -> dict:
    if not ARQUIVO_VALIDADO.exists():
        return {"validado": False, "diferencas": [], "motivo": "Ainda não há conjunto validado registrado."}
    difs = diferencas(instaladas(python, rodar), ler(ARQUIVO_VALIDADO.read_text(encoding="utf-8")))
    return {"validado": True, "igual": not difs, "diferencas": difs}


def atualizar(python=sys.executable, rodar=_rodar, executar_testes=testes_offline, agora=None) -> dict:
    """Atualiza pelos requirements; se a instalação ou os testes falharem, volta às versões de antes."""
    agora = agora or dt.datetime.now()
    antes = instaladas(python, rodar)
    guardado = _guardar(antes, "atualizacao", agora)
    instalou = rodar([python, "-m", "pip", "install", "--disable-pip-version-check", "--upgrade",
                      "-r", RAIZ / "requirements.txt"]).returncode == 0
    if instalou and executar_testes(python, rodar):
        return {"atualizado": True, "revertido": False, "mudancas": diferencas(instaladas(python, rodar), antes),
                "anterior": str(guardado)}
    voltou = _instalar_exatas(python, guardado, rodar)
    restantes = [d for d in diferencas(instaladas(python, rodar), antes) if d["validada"]] if voltou else []
    return {"atualizado": False, "revertido": voltou and not restantes, "anterior": str(guardado),
            "motivo": "A instalação falhou." if not instalou else "Os testes offline falharam com as versões novas.",
            "restantes": restantes}


def reverter(python=sys.executable, rodar=_rodar, arquivo: Path | None = None, agora=None) -> dict:
    alvo = Path(arquivo) if arquivo else ARQUIVO_VALIDADO
    if not alvo.is_file():
        raise ValueError("Não há conjunto validado registrado para reverter.")
    esperado = ler(alvo.read_text(encoding="utf-8"))
    if not esperado:
        raise ValueError("O arquivo de versões não tem nenhuma versão fixa.")
    guardado = _guardar(instaladas(python, rodar), "reversao", agora or dt.datetime.now())
    if not _instalar_exatas(python, alvo, rodar):
        return {"revertido": False, "anterior": str(guardado), "motivo": "A reinstalação falhou."}
    restantes = [d for d in diferencas(instaladas(python, rodar), esperado) if d["validada"]]
    return {"revertido": not restantes, "anterior": str(guardado), "restantes": restantes}
