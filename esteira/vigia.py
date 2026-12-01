"""Vigia dos agendados no painel ou no agendador, independente de produzir lives."""
from contextlib import contextmanager
import os
import re
import shlex
import threading
from pathlib import Path

from . import automacao, log, util
from .canal import Canal
from .modulos import restricoes_youtube
from .modulos.m6_publicacao import recuperar_canal
from .trava_publicacao import CanalOcupado, trava_publicacao

INTERVALO_SEGUNDOS = 600


def ciclo(canal_id=None):
    resultados = []
    for canal_id in ([canal_id] if canal_id else Canal.listar()):
        try:
            canal = Canal.carregar(canal_id)
            recuperar_canal(canal)
            if canal.editorial.get("tipo_canal") == "cortes" and restricoes_youtube.proximo_a_publicar(canal):
                retirados = restricoes_youtube.conferir(canal)
                resultados.append({"canal": canal_id, "estado": "ok", "retirados": retirados})
                ligar_se_preciso(canal)  # agendados de antes da vigia automática também ficam cobertos
            else:
                resultados.append({"canal": canal_id, "estado": "sem_agendados"})
                _desligar_sem_agendados(canal)
        except CanalOcupado:
            resultados.append({"canal": canal_id, "estado": "ocupado"})
            log.aviso(f"Vigia de {canal_id}: canal ocupado, consulta adiada.")
        except Exception as exc:
            resultados.append({"canal": canal_id, "estado": "erro", "erro": type(exc).__name__})
            log.aviso(f"Vigia de {canal_id}: consulta pendente ({type(exc).__name__}).")
    return resultados


def _script(canal, sistema):
    automacao.PASTA_AUTOMACAO.mkdir(parents=True, exist_ok=True)
    automacao.PASTA_LOGS.mkdir(parents=True, exist_ok=True)
    nome = f"vigia-{canal.id}"
    arquivo_log = automacao.PASTA_LOGS / f"{nome}.log"
    if sistema == "Windows":
        caminho = automacao.PASTA_AUTOMACAO / f"{nome}.cmd"
        raiz, python, destino = (str(p).replace("%", "%%") for p in (automacao.RAIZ, automacao._python(), arquivo_log))
        caminho.write_text(f'@echo off\ncd /d "{raiz}"\n"{python}" esteira.py vigia executar --canal {canal.id} '
                           f'>> "{destino}" 2>&1\n', encoding="utf-8")
        # WScript aguarda a execução com janela oculta; tarefa não abre um console.
        comando = f'cmd.exe /d /c ""{caminho}""'.replace('"', '""')
        caminho.with_suffix(".vbs").write_text(
            f'WScript.Quit CreateObject("WScript.Shell").Run("{comando}", 0, True)\n', encoding="utf-8")
    else:
        caminho = automacao.PASTA_AUTOMACAO / f"{nome}.sh"
        caminho.write_text(f'#!/bin/sh\ncd {shlex.quote(str(automacao.RAIZ))} && '
                           f'{shlex.quote(automacao._python())} esteira.py vigia executar --canal {canal.id} '
                           f'>> {shlex.quote(str(arquivo_log))} 2>&1\n', encoding="utf-8")
        caminho.chmod(0o755)
    return caminho


def _agendamento(canal) -> dict:
    dados = util.ler_json(canal.pasta / "vigia_agendamento.json", {}) or {}
    return dados if isinstance(dados, dict) else {}


def _canal_desta_instalacao(canal) -> bool:
    """A tarefa do sistema roda `esteira.py` nesta pasta: só vale para canais guardados aqui."""
    try:
        return Path(canal.pasta).resolve().parent == (Path(automacao.RAIZ) / "canais").resolve()
    except OSError:
        return False


def _automatica_permitida(canal) -> bool:
    """`ESTEIRA_VIGIA_AUTOMATICA=0` (ensaios, cópias) ou `vigia.automatica: false` no canal desligam o automático."""
    if os.environ.get("ESTEIRA_VIGIA_AUTOMATICA", "1") == "0":
        return False
    return (canal.cfg.get("vigia") or {}).get("automatica") is not False


def ligar_se_preciso(canal) -> dict | None:
    """Liga a vigia com o painel fechado quando o canal passa a ter Shorts agendados.

    Não liga se a pessoa a desligou, se o canal desativou (`vigia.automatica: false`) ou se o
    canal não é desta instalação. Nunca interrompe a publicação: falha vira só um aviso.
    """
    try:
        if not _automatica_permitida(canal):
            return None
        if canal.editorial.get("tipo_canal") != "cortes" or not _canal_desta_instalacao(canal):
            return None
        dados = _agendamento(canal)
        if dados.get("ativo") or dados.get("desligada_pela_pessoa"):
            return None
        if not restricoes_youtube.proximo_a_publicar(canal):
            return None
        resultado = ativar(canal.id, origem="automatica")
        log.ok("Vigia dos agendados ligada: confere o YouTube a cada 10 min, mesmo com o painel fechado "
               "(para desligar: aba Agendados).")
        return resultado
    except Exception as exc:
        log.aviso(f"Não consegui ligar a vigia dos agendados sozinho ({type(exc).__name__}); "
                  "ligue na aba Agendados.")
        return None


def _desligar_sem_agendados(canal) -> None:
    """A vigia ligada sozinha se desliga quando não há mais Shorts agendados."""
    try:
        if not _automatica_permitida(canal) or not _canal_desta_instalacao(canal):
            return
        dados = _agendamento(canal)
        if dados.get("ativo") and dados.get("origem") == "automatica":
            pausar(canal.id, origem="automatica")
            log.ok(f"Vigia de {canal.id} desligada: não há mais Shorts agendados.")
    except Exception as exc:
        log.aviso(f"Vigia de {canal.id}: não consegui desligar a tarefa sem agendados ({type(exc).__name__}).")


def ativar(canal_id, origem="pessoa"):
    canal = Canal.carregar(canal_id)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", canal.id) or canal.editorial.get("tipo_canal") != "cortes":
        raise ValueError("A vigia independente é para um canal de cortes cadastrado.")
    with trava_publicacao(canal):
        anterior = util.ler_json(canal.pasta / "vigia_agendamento.json", {}) or {}
        if anterior.get("ativo") and not anterior.get("nome_agendamento"):
            raise ValueError("O agendamento antigo da vigia pode coincidir com outro canal. Confira o agendador antes de substituí-lo.")
        sistema = automacao.platform.system()
        script = _script(canal, sistema)
        # @ não é permitido no identificador de canal: nunca coincide com um worker.
        nome = f"vigia@{canal.id}"
        if sistema == "Windows":
            automacao.subprocess.run(["schtasks", "/Create", "/F", "/SC", "MINUTE", "/MO", "10",
                                     "/TN", automacao._tarefa(nome), "/TR", f'wscript.exe "{script.with_suffix(".vbs")}"'],
                                    check=True, capture_output=True)
            metodo = "schtasks"
        elif sistema == "Darwin":
            metodo = automacao._ativar_macos(nome, 0, 0, script, 10)
        else:
            metodo = automacao._ativar_linux(nome, 0, 0, script, 10)
        dados = {"ativo": True, "metodo": metodo, "script": str(script), "intervalo_minutos": 10,
                 "nome_agendamento": nome, "origem": "automatica" if origem == "automatica" else "pessoa",
                 "desligada_pela_pessoa": False, "atualizado_em": util.agora_iso()}
        util.salvar_json(canal.pasta / "vigia_agendamento.json", dados)
        return dados


def pausar(canal_id, origem="pessoa"):
    canal = Canal.carregar(canal_id)
    with trava_publicacao(canal):
        dados = util.ler_json(canal.pasta / "vigia_agendamento.json", {}) or {}
        nome = dados.get("nome_agendamento") or f"vigia@{canal.id}"
        if dados.get("ativo") and nome != dados.get("nome_agendamento"):
            raise ValueError("O agendamento antigo da vigia pode pertencer a outro canal. Confira o agendador antes de pausar.")
        if nome != f"vigia@{canal.id}":
            raise ValueError("O identificador do agendamento não corresponde à vigia deste canal.")
        metodo = dados.get("metodo")
        if metodo == "schtasks":
            automacao.subprocess.run(["schtasks", "/Delete", "/F", "/TN", automacao._tarefa(nome)],
                                    check=True, capture_output=True)
        elif metodo == "systemd":
            automacao.subprocess.run(["systemctl", "--user", "disable", "--now", f"esteira-{nome}.timer"], check=True, capture_output=True)
        elif metodo == "cron":
            etiqueta = f"# {automacao.MARCA}:{nome}"
            resposta = automacao.subprocess.run(["crontab", "-l"], capture_output=True, text=True, check=True)
            automacao._crontab_gravar([l for l in resposta.stdout.splitlines() if not l.endswith(etiqueta)])
        elif metodo == "launchd":
            automacao.subprocess.run(["launchctl", "bootout", f"gui/{automacao.os.getuid()}", str(automacao._plist(nome))],
                                    check=True, capture_output=True)
            automacao._plist(nome).unlink(missing_ok=True)
        elif dados.get("ativo"):
            raise ValueError("Não foi possível identificar o agendamento da vigia; confira o sistema antes de pausar.")
        # Desligada pela pessoa, não volta a ligar sozinha; desligada por falta de agendados, volta no próximo lote.
        dados.update(ativo=False, desligada_pela_pessoa=origem != "automatica", atualizado_em=util.agora_iso())
        util.salvar_json(canal.pasta / "vigia_agendamento.json", dados)
        return dados


def status(canal_id=None):
    resultado = {}
    for nome in ([canal_id] if canal_id else Canal.listar()):
        canal = Canal.carregar(nome)
        resultado[nome] = {"agendamento": util.ler_json(canal.pasta / "vigia_agendamento.json", {}) or {},
                           "consulta": restricoes_youtube.situacao(canal)}
    return resultado


@contextmanager
def em_segundo_plano():
    parar = threading.Event()

    def executar():
        while not parar.is_set():
            ciclo()
            parar.wait(INTERVALO_SEGUNDOS)

    thread = threading.Thread(target=executar, daemon=True, name="vigia-agendados")
    thread.start()
    try:
        yield
    finally:
        parar.set()
        thread.join(timeout=2)


def ciclo_instagram(canal_id=None):
    """A fila local precisa de consulta curta, independente das restrições do YouTube."""
    from .instagram_publicacao import executar_fila
    resultados = []
    for nome in ([canal_id] if canal_id else Canal.listar()):
        try:
            resultados.extend(executar_fila(Canal.carregar(nome)))
        except CanalOcupado:
            pass  # outra operação termina antes da próxima consulta
        except Exception:
            log.aviso(f"Agenda do Instagram de {nome}: consulta adiada.")
    return resultados


@contextmanager
def instagram_em_segundo_plano():
    parar = threading.Event()

    def executar():
        while not parar.is_set():
            ciclo_instagram()
            parar.wait(30)

    thread = threading.Thread(target=executar, daemon=True, name="agenda-instagram")
    thread.start()
    try:
        yield
    finally:
        parar.set()
        thread.join(timeout=2)
