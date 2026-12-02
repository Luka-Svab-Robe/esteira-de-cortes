"""Descartar uma live: guarda os registros dos envios já feitos e apaga o resto (vídeos e arquivos de trabalho).

Ficam só os registros em texto (status com os IDs e datas do YouTube, fila do Instagram, intenções de envio,
textos, momentos escolhidos, métricas e conferências). Eles bastam para a anti-duplicidade (um trecho já enviado
não volta ao YouTube por outro projeto da mesma live), para a vigia de restrições e para os relatórios. Os vídeos
(fonte, trechos em HD, Shorts prontos, cenas e renders) são apagados para liberar o disco.

Não descarta enquanto algo ainda vai acontecer sozinho: Short agendado para o futuro, Reel na fila do Instagram,
envio em andamento ou de resultado incerto, ou cancelamento pela metade."""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

GUARDAR = {".json", ".md", ".txt", ".log", ".srt", ".vtt", ".ass", ".csv", ".yaml", ".yml"}
IG_PENDENTES = {"agendado", "enviando", "processando", "publicando", "incerto"}
ESTADOS_PRESOS = {
    "publicando": "o envio ao YouTube está em andamento",
    "publicacao_incerta": "há um envio com resultado desconhecido (confira na etapa Publicar)",
    "cancelamento_pendente": "o cancelamento ainda não terminou",
}


def _data(valor) -> dt.datetime | None:
    try:
        quando = dt.datetime.fromisoformat(str(valor or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return quando if quando.tzinfo else quando.replace(tzinfo=dt.timezone.utc)


def _registros(projeto) -> list:
    """O projeto e, se ele publica em várias contas, o registro de cada conta."""
    from .contas_publicacao import configurado, visoes

    return [projeto, *visoes(projeto)] if configurado(projeto) else [projeto]


def _agendado(envio: dict, agora: dt.datetime) -> bool:
    quando = _data(envio.get("publicar_em"))
    return bool(envio.get("id") and quando and quando > agora
                and not envio.get("publicado_em") and not envio.get("restricao"))


def pendencias(projeto, agora: dt.datetime | None = None) -> list[str]:
    """O que ainda impede o descarte (vazio = pode descartar)."""
    agora = agora or dt.datetime.now(dt.timezone.utc)
    motivos, agendados, fila, incertos, cancelando = [], [], 0, 0, False
    for registro in _registros(projeto):
        if registro.estado in ESTADOS_PRESOS and ESTADOS_PRESOS[registro.estado] not in motivos:
            motivos.append(ESTADOS_PRESOS[registro.estado])
        cancelando = cancelando or bool(registro.ler("cancelamento.json"))
        incertos += sum(1 for i in (registro.ler("publicacao/intencoes.json", {}) or {}).values()
                        if not isinstance(i, dict) or i.get("estado") in ("enviando", "resultado_desconhecido"))
        youtube = registro.status.get("youtube") or {}
        agendados += [_data(e["publicar_em"]) for e in [youtube.get("video") or {}, *youtube.get("shorts", [])]
                      if _agendado(e, agora)]
        fila += sum(1 for i in registro.ler("instagram_fila.json", []) or [] if i.get("estado") in IG_PENDENTES)
    if cancelando and ESTADOS_PRESOS["cancelamento_pendente"] not in motivos:
        motivos.append(ESTADOS_PRESOS["cancelamento_pendente"])
    if incertos:
        motivos.append(f"{incertos} envio(s) em andamento ou com resultado desconhecido")
    if agendados:
        proximo = min(agendados).astimezone().strftime("%d/%m %H:%M")
        motivos.append(f"{len(agendados)} Short(s) ainda agendado(s) no YouTube (o próximo sai em {proximo})")
    if fila:
        motivos.append(f"{fila} Reel(s) ainda na fila do Instagram")
    return motivos


def mensagem_pendencias(motivos: list[str]) -> str:
    return ("Ainda não dá para descartar esta live: " + "; ".join(motivos) +
            ". Espere irem ao ar ou use \"Tirar da agenda\" e descarte depois.")


def houve_envios(projeto) -> bool:
    for registro in _registros(projeto):
        if registro.tem_envios_youtube() or (registro.status.get("youtube_cancelado") or registro.status.get("youtube_cancelamentos")):
            return True
        if any(i.get("media_id") or i.get("estado") in ("publicado", "publicado_sem_link")
               for i in registro.ler("instagram_fila.json", []) or []):
            return True
    return False


def _link(caminho: Path) -> bool:
    return caminho.is_symlink() or getattr(caminho, "is_junction", lambda: False)()


def limpar_arquivos(pasta: Path) -> dict:
    """Apaga da pasta do projeto tudo o que não é registro em texto. Não segue links nem sai da pasta."""
    pasta = Path(pasta)
    resultado = {"removidos": 0, "bytes": 0, "mantidos_em_uso": 0}
    if _link(pasta) or not pasta.is_dir():
        return resultado
    for atual, diretorios, arquivos in os.walk(pasta, topdown=False, followlinks=False):
        base = Path(atual)
        for nome in arquivos:
            arquivo = base / nome
            if arquivo.suffix.lower() in GUARDAR:
                continue
            try:
                tamanho = 0 if _link(arquivo) else arquivo.stat().st_size
                arquivo.unlink()
            except OSError:
                resultado["mantidos_em_uso"] += 1
                continue
            resultado["removidos"] += 1
            resultado["bytes"] += tamanho
        for nome in diretorios:  # pastas que ficaram vazias (cenas/, render/, midia/…)
            sub = base / nome
            try:
                if _link(sub):
                    sub.unlink()
                elif not any(sub.iterdir()):
                    sub.rmdir()
            except OSError:
                pass
    return resultado
