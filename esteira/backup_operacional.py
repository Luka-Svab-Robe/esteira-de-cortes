"""Backup operacional dos registros da instalação (sem mídia, segredos nem chave de cifra).

Seleciona configurações dos canais, históricos, o banco de contas e os registros de controle de cada projeto, e
usa `backup.criar_copia` (manifesto SHA-256, SQLite pela API de backup). Durante a cópia, segura a trava de
publicação de todos os canais e recusa quando há produção em andamento: aprovações, envios, cancelamentos e edições
protegidas esperam. A restauração sempre vai para uma pasta nova; nada da instalação ativa é sobrescrito.

Fica de fora: vídeos e mídias (refeitos a partir da live), `.env`, `credenciais/`, tokens dos canais e
`dados/.chave_plataforma`. Sem a chave original, as conexões cifradas do banco de contas não abrem: o administrador
guarda a chave separadamente, em local privado.
"""
from __future__ import annotations

from contextlib import ExitStack
import datetime as dt
from pathlib import Path
import tempfile
from types import SimpleNamespace

from . import backup
from .trava_publicacao import CanalOcupado, ErroPublicacao, trava_publicacao

REGISTROS_CANAL = ("identidade.yaml", "fontes.yaml", "fila.txt", "fila_processados.txt", "shorts_publicados.json",
                   "vigia_agendamento.json", "vigilancia.json", "historico.db")
REGISTROS_PROJETO = ("status.json", "metadados.json", "seo.json", "roteiro.json", "fontes.json", "revisao_humana.json",
                     "cancelamento.json", "instagram_fila.json", "publicacao/intencoes.json", "analise/cortes.json",
                     "analise/candidatos.json", "analise/candidatos_excluidos.json", "shorts/shorts.json")


def _canais(raiz: Path) -> list[Path]:
    pasta = raiz / "canais"
    if not pasta.is_dir():
        return []
    return sorted(p for p in pasta.iterdir() if p.is_dir() and not p.is_symlink() and (p / "identidade.yaml").is_file())


def selecionar(raiz: Path, pasta_dados: Path | None = None) -> dict[str, Path]:
    """Registros que entram na cópia, com o caminho relativo que terão dentro dela."""
    raiz = Path(raiz)
    arquivos: dict[str, Path] = {}
    for canal in _canais(raiz):
        for nome in REGISTROS_CANAL:
            if (canal / nome).is_file():
                arquivos[f"canais/{canal.name}/{nome}"] = canal / nome
        pasta_projetos = raiz / "projetos" / canal.name
        if not pasta_projetos.is_dir():
            continue
        for projeto in sorted(pasta_projetos.iterdir()):
            if projeto.is_symlink() or not (projeto / "status.json").is_file():
                continue
            for nome in REGISTROS_PROJETO:
                if (projeto / nome).is_file():
                    arquivos[f"projetos/{canal.name}/{projeto.name}/{nome}"] = projeto / nome
    banco = Path(pasta_dados or raiz / "dados") / "plataforma.db"
    if banco.is_file():
        arquivos["dados/plataforma.db"] = banco
    return arquivos


def destino_padrao(raiz: Path, agora: dt.datetime | None = None) -> Path:
    agora = agora or dt.datetime.now()
    return Path(raiz) / "backups" / f"registros-{agora:%Y-%m-%d_%H%M%S}"


def criar(raiz: Path, destino: Path, pasta_dados: Path | None = None) -> dict:
    raiz = Path(raiz)
    canais = _canais(raiz)
    ocupados = [c.name for c in canais if (c / ".worker.lock").exists()]
    if ocupados:
        raise ErroPublicacao(f"Há produção em andamento em {', '.join(ocupados)}. Faça o backup quando terminar.")
    with ExitStack() as pilha:
        for canal in canais:
            try:
                pilha.enter_context(trava_publicacao(SimpleNamespace(pasta=canal)))
            except CanalOcupado:
                raise ErroPublicacao(f"O canal {canal.name} está com uma operação em andamento. Tente de novo quando "
                                     "ela terminar.") from None
        arquivos = selecionar(raiz, pasta_dados)
        if not arquivos:
            raise ValueError("Não há registros da instalação para copiar.")
        resultado = backup.criar_copia(arquivos, destino)
    return {**resultado, "destino": str(Path(destino).resolve()), "canais": len(canais),
            "projetos": len({n.rsplit("/", 1)[0] for n in arquivos if n.startswith("projetos/") and n.endswith("/status.json")}),
            "banco_contas": "dados/plataforma.db" in arquivos}


def conferir(copia: Path) -> dict:
    """Restaura numa pasta temporária, confere todos os hashes e apaga a pasta temporária."""
    with tempfile.TemporaryDirectory(prefix="conferir-backup-") as tmp:
        return backup.restaurar_copia(copia, Path(tmp) / "restaurado")


def restaurar(copia: Path, destino: Path) -> dict:
    return {**backup.restaurar_copia(copia, destino), "destino": str(Path(destino).resolve())}
