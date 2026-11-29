"""Conferência editorial por versão; veredito humano não equivale a aprovação."""
from . import util
from .guarda_edicao import exigir_sem_publicacao
from .trava_publicacao import ErroPublicacao, exclusiva_por_canal

ARQUIVO = "revisao_humana.json"
CRITERIOS = {
    "contexto": "Contexto do trecho",
    "fidelidade": "Fidelidade da fala e do gancho",
    "direitos": "Permissão e música",
    "legibilidade": "Legibilidade e sincronismo da legenda",
    "enquadramento": "Enquadramento",
    "audio": "Clareza do áudio",
}
SITUACOES = ("pendente", "ok", "corrigir", "rejeitar")


def _registros(projeto):
    dados = projeto.ler(ARQUIVO, {})
    if not isinstance(dados, dict) or any(not isinstance(itens, list) or any(not isinstance(i, dict) for i in itens)
                                         for itens in dados.values()):
        raise ErroPublicacao("O registro de revisão humana está inválido. Confira-o antes de aprovar.")
    return dados


def situacao(projeto, indice, versao):
    historico = _registros(projeto).get(str(int(indice)), [])
    if not historico:
        return {"estado": "nao_registrada", "itens": {c: "pendente" for c in CRITERIOS}, "motivo": ""}
    ultima = historico[-1]
    itens = ultima.get("itens") or {}
    estado = ("desatualizada" if ultima.get("versao") != versao else
              "rejeitado" if "rejeitar" in itens.values() else
              "corrigir" if "corrigir" in itens.values() else
              "conferido" if set(itens) == set(CRITERIOS) and all(v == "ok" for v in itens.values()) else "pendente")
    return {**ultima, "estado": estado}


def exigir_conferencias(projeto, versoes):
    for s in (projeto.ler("metadados.json", {}) or {}).get("shorts", []):
        if not s.get("selecionado"):
            continue
        indice = int(s["indice"])
        revisao = situacao(projeto, indice, versoes.get(str(indice)))
        if revisao["estado"] not in ("nao_registrada", "conferido"):
            raise ErroPublicacao(f"Short {indice}: a revisão humana está {revisao['estado']}. Corrija o vídeo e registre nova conferência desta versão antes de aprovar.")


@exclusiva_por_canal
def registrar(projeto, canal, indice, itens, motivo, *, versao_previa, versao_conteudo=None, revisor=None):
    from . import versoes_publicacao as versoes

    if projeto.canal_id != canal.id:
        raise ErroPublicacao("O projeto não pertence ao canal informado.")
    exigir_sem_publicacao(projeto)
    if not versao_previa or versao_previa != versoes.versao_previa(projeto):
        raise ErroPublicacao("A prévia mudou. Confira a versão atual antes de salvar a revisão humana.")
    if not isinstance(itens, dict) or set(itens) != set(CRITERIOS) or any(v not in SITUACOES for v in itens.values()):
        raise ValueError("Preencha os seis critérios da revisão com uma situação válida.")
    if not isinstance(motivo, str) or len(motivo) > 2000:
        raise ValueError("Use até 2000 caracteres no motivo da revisão.")
    if any(v in ("corrigir", "rejeitar") for v in itens.values()) and not motivo.strip():
        raise ValueError("Descreva o motivo da correção ou rejeição.")
    atuais = versoes.descrever(projeto, canal)
    chave = str(int(indice))
    if chave not in atuais:
        raise ValueError("Short não encontrado neste projeto.")
    if versao_conteudo != atuais[chave]:
        raise ErroPublicacao("A versão do conteúdo do Short mudou. Confira o vídeo e os textos atuais antes de registrar a revisão.")
    dados = _registros(projeto)
    registro = {"versao": atuais[chave], "itens": dict(itens), "motivo": motivo.strip(),
                "revisor": revisor, "conferido_em": util.agora_iso()}
    dados.setdefault(chave, []).append(registro)
    # Retirar a aprovação antes de salvar: falha no segundo arquivo não mantém permissão de envio.
    projeto.atualizar_status(estado="pendente_revisao", versoes_shorts={
        n: {**v, "aprovada": None} for n, v in (projeto.status.get("versoes_shorts") or {}).items()})
    projeto.salvar(ARQUIVO, dados)
    return situacao(projeto, indice, atuais[chave])


@exclusiva_por_canal
def validar_todos(projeto, canal, *, versao_previa, versoes_conteudo, revisor=None):
    """Registra a conferência do lote exibido sem conceder aprovação de envio."""
    from . import versoes_publicacao as versoes

    if projeto.canal_id != canal.id:
        raise ErroPublicacao("O projeto não pertence ao canal informado.")
    exigir_sem_publicacao(projeto)
    if not versao_previa or versao_previa != versoes.versao_previa(projeto):
        raise ErroPublicacao("A prévia mudou. Reabra a revisão antes de validar todos os vídeos.")
    atuais = versoes.descrever(projeto, canal)
    if not isinstance(versoes_conteudo, dict) or not versoes_conteudo or versoes_conteudo != atuais:
        raise ErroPublicacao("Os vídeos ou seus textos mudaram. Reabra a revisão antes de validar tudo.")
    dados = _registros(projeto)
    conferido_em = util.agora_iso()
    for indice, versao in atuais.items():
        dados.setdefault(indice, []).append({"versao": versao, "itens": {c: "ok" for c in CRITERIOS},
            "motivo": "", "revisor": revisor, "conferido_em": conferido_em, "origem": "lote"})
    projeto.atualizar_status(estado="pendente_revisao", versoes_shorts={
        n: {**v, "aprovada": None} for n, v in (projeto.status.get("versoes_shorts") or {}).items()})
    projeto.salvar(ARQUIVO, dados)
    return {indice: situacao(projeto, int(indice), versao) for indice, versao in atuais.items()}


@exclusiva_por_canal
def aprovar(projeto, canal, *, versao_previa, versoes_conteudo, revisor=None):
    """Decisão expressa sobre a versão exibida e seus avisos; não inicia envio."""
    from . import orquestrador, versoes_publicacao as versoes

    if projeto.canal_id != canal.id:
        raise ErroPublicacao("O projeto não pertence ao canal informado.")
    exigir_sem_publicacao(projeto)
    if projeto.estado not in ("pendente_revisao", "reprovado", "erro_publicacao", "aprovado"):
        raise ErroPublicacao("Conclua a edição antes de aprovar os Shorts.")
    if not versao_previa or versao_previa != versoes.versao_previa(projeto):
        raise ErroPublicacao("A prévia mudou. Reabra a revisão antes de aprovar.")
    atuais = versoes.descrever(projeto, canal)
    if not isinstance(versoes_conteudo, dict) or not versoes_conteudo or versoes_conteudo != atuais:
        raise ErroPublicacao("Os vídeos ou seus textos mudaram. Reabra a revisão antes de aprovar.")
    if not any(s.get("selecionado") for s in (projeto.ler("metadados.json", {}) or {}).get("shorts", [])):
        raise ErroPublicacao("Selecione pelo menos um Short em Textos antes de aprovar.")
    # Antes do estado aprovado: nem uma falha posterior pode liberar envio pelo worker.
    projeto.atualizar_status(aguardando_agendamento_manual=True)
    return orquestrador.aprovar(projeto, publicar=False, versao_previa=versao_previa,
                                aceitar_avisos_editoriais=True, revisor=revisor)
