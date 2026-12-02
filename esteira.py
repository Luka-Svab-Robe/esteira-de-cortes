#!/usr/bin/env python3
"""Esteira Canal Dark — linha de comando.

Pensada para ser operada por um agente de IA (Claude Code, Codex CLI…) a partir
de pedidos em linguagem natural; veja AGENTS.md. Ajuda: python esteira.py -h
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


RAIZ = Path(__file__).resolve().parent


def _usar_venv() -> None:
    """Reexecuta dentro de .venv quando ele existe (assim 'python esteira.py' sempre funciona)."""
    if os.environ.get("ESTEIRA_SEM_VENV"):
        return
    venv = RAIZ / ".venv"
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if python.exists() and Path(sys.prefix).resolve() != venv.resolve():
        os.environ["ESTEIRA_SEM_VENV"] = "1"
        if os.name == "nt":
            import subprocess

            sys.exit(subprocess.call([str(python), *sys.argv]))
        os.execv(str(python), [str(python), *sys.argv])

_usar_venv()
sys.path.insert(0, str(RAIZ))

import argparse  # noqa: E402
import json  # noqa: E402

from esteira import log, util  # noqa: E402


SAIDA_DUPLICADO = 3
SAIDA_AGUARDANDO_AGENTE = 4


def _blocos(texto: str | None) -> set[int] | None:
    if not texto:
        return None
    blocos: set[int] = set()
    for parte in texto.replace(" ", "").split(","):
        if "-" in parte:
            ini, fim = parte.split("-", 1)
            blocos.update(range(int(ini), int(fim) + 1))
        elif parte:
            blocos.add(int(parte))
    return blocos


def _projeto(ref: str):
    from esteira.projeto import Projeto

    return Projeto.localizar(ref)


def _imprimir_status(projeto) -> None:
    from esteira.projeto import ESTADOS

    status = projeto.status
    meta = projeto.ler("metadados.json", {}) or {}
    print(f"Projeto : {projeto.id}")
    print(f"Pasta   : {projeto.pasta}")
    print(f"Tema    : {status.get('tema')}")
    print(f"Título  : {meta.get('titulo', '')}")
    print(f"Estado  : {ESTADOS.get(status.get('estado'), status.get('estado'))}"
          + (f" — {status['detalhe_estado']}" if status.get("detalhe_estado") else ""))
    for etapa, dados in status.get("etapas", {}).items():
        print(f"  {'✔' if dados.get('concluida') else '✖'} {etapa:<11} {dados.get('em', '')}"
              + (f"  erro: {dados['erro']}" if dados.get("erro") else ""))
    for alerta in status.get("alertas", []):
        print(f"  ⚠ [{alerta['etapa']}] {alerta['mensagem']}")
    for rep in projeto.reprovacoes_pendentes():
        print(f"  ✖ REPROVADO em {rep['em']}: {rep['motivo']}")
        print(f"      sugestão: {rep['sugestao_agente']}")
    if status.get("youtube"):
        print("  YouTube:", json.dumps(status["youtube"], ensure_ascii=False))

# ------------------------------------------------------------------ comandos
def cmd_diagnostico(args) -> int:
    from esteira import diagnostico

    return 1 if diagnostico.imprimir(diagnostico.verificar(not args.rapido)) else 0


def cmd_canal(args) -> int:
    from esteira.canal import Canal, criar_canal

    if args.acao == "listar":
        canais = Canal.listar()
        if not canais:
            print("Nenhum canal criado. Use: python esteira.py canal criar …")
        for canal_id in canais:
            c = Canal.carregar(canal_id)
            print(f"- {canal_id}: {c.nome} | estilo {c.estilo} | {len(c.fila_listar())} tema(s) na fila | nicho: {c.nicho}")
        return 0
    if args.acao == "mostrar":
        c = Canal.carregar(args.canal)
        print((c.pasta / "identidade.yaml").read_text(encoding="utf-8"))
        return 0
    if args.acao == "criar":
        canal = criar_canal(args.id or args.nome, args.nome, args.nicho, args.tom, args.paleta, args.ritmo,
                            args.estilo, args.handle or "", args.publico or "", args.duracao, args.tipo)
        log.ok(f"Canal criado: {canal.id} (estilo {canal.estilo}) em {canal.pasta}")
        print(f"  Edite a identidade em {canal.pasta / 'identidade.yaml'} e adicione temas em {canal.caminho_fila}")
        print(f"CANAL={canal.id}")
        return 0
    return 2


def cmd_fila(args) -> int:
    from esteira.canal import Canal

    canal = Canal.carregar(args.canal)
    if args.acao == "listar":
        itens = canal.fila_listar()
        print(f"Fila de '{canal.nome}' ({len(itens)} tema(s)):")
        for i, item in enumerate(itens, 1):
            print(f"  {i}. {item}")
    elif args.acao == "adicionar":
        for tema in args.tema:
            canal.fila_adicionar(tema, no_inicio=args.inicio)
            log.ok(f"Adicionado à fila: {tema}")
    elif args.acao == "remover":
        for tema in args.tema:
            print(("✔ removido: " if canal.fila_remover(tema) else "⚠ não encontrado: ") + tema)
    return 0


def cmd_verificar_tema(args) -> int:
    from esteira.canal import Canal
    from esteira.historico import Historico
    from esteira.llm import obter_cliente

    canal = Canal.carregar(args.canal)
    resultado = Historico(canal.caminho_db).verificar_duplicidade(args.tema, llm=None if args.sem_llm else obter_cliente())
    print(("✖ BLOQUEADO: " if resultado.bloqueado else ("⚠ " if resultado.em_duvida else "✔ ")) + resultado.motivo)
    for registro, pontuacao in resultado.similares[:5]:
        print(f"   {pontuacao:.0%}  {registro['tema']}  [{registro['estado']}]")
    return SAIDA_DUPLICADO if resultado.bloqueado else 0


def cmd_produzir(args) -> int:
    from esteira import orquestrador

    roteiro = None
    if args.roteiro_arquivo:
        roteiro = Path(args.roteiro_arquivo).read_text(encoding="utf-8")
    elif args.roteiro_texto:
        roteiro = args.roteiro_texto
    projeto = orquestrador.produzir(args.canal, args.tema, roteiro, forcar=args.forcar, modo_agente=args.modo_agente,
                                    sem_llm=args.sem_llm, abrir_painel=not args.sem_painel, ate=args.ate)
    print(f"\nPROJETO={projeto.id}\nESTADO={projeto.estado}\nPASTA={projeto.pasta}")
    if projeto.estado == "aguardando_roteiro":
        print(f"PEDIDO_ROTEIRO={projeto.p('pesquisa', 'pedido_roteiro.md')}")
        return SAIDA_AGUARDANDO_AGENTE
    return 0


def cmd_importar_roteiro(args) -> int:
    from esteira import orquestrador

    projeto = orquestrador.importar_roteiro(_projeto(args.projeto), Path(args.arquivo), not args.sem_continuar,
                                            not args.sem_painel)
    print(f"\nPROJETO={projeto.id}\nESTADO={projeto.estado}")
    return 0


def cmd_continuar(args) -> int:
    from esteira import orquestrador

    projeto = orquestrador.continuar(_projeto(args.projeto), args.a_partir_de, args.ate, _blocos(args.blocos),
                                     args.forcar, not args.sem_painel, args.sem_llm)
    print(f"\nPROJETO={projeto.id}\nESTADO={projeto.estado}")
    return 0


def cmd_editar_bloco(args) -> int:
    projeto = _projeto(args.projeto)
    roteiro = projeto.roteiro()
    bloco = next((b for b in roteiro["blocos"] if b["id"] == args.bloco), None)
    if not bloco:
        raise SystemExit(f"Bloco {args.bloco} não existe (o roteiro tem {len(roteiro['blocos'])} blocos).")
    etapa = None
    if args.narracao is not None:
        bloco["narracao"], bloco["texto_fonetico"], etapa = args.narracao.strip(), None, "narracao"
    if args.fonetico is not None:
        bloco["texto_fonetico"], etapa = args.fonetico.strip() or None, "narracao"
    for campo, valor in (("modo_visual", args.modo), ("tipo_cartao", args.tipo_cartao), ("busca_visual", args.busca),
                         ("destaque", args.destaque), ("midia_arquivo", args.arquivo_midia)):
        if valor is not None:
            bloco[campo] = valor
            etapa = etapa or "montagem"
    if args.dados_cartao:
        bloco["dados_cartao"] = {**bloco.get("dados_cartao", {}), **json.loads(args.dados_cartao)}
        etapa = etapa or "montagem"
    if args.trocar_midia:
        bloco["midia_variante"] = int(bloco.get("midia_variante", 0)) + 1
        bloco["midia_arquivo"] = None
        etapa = etapa or "montagem"
    if args.short is not None:
        bloco["potencial_short"] = args.short == "sim"
        etapa = etapa or "shorts"
    projeto.salvar_roteiro(roteiro)
    projeto.evento(f"Bloco {args.bloco} editado manualmente")
    log.ok(f"Bloco {args.bloco} atualizado.")
    if etapa:
        print(f"PROXIMO_PASSO=python esteira.py continuar --projeto {projeto.id} --a-partir-de {etapa}")
    return 0


def cmd_projetos(args) -> int:
    from esteira.projeto import Projeto

    projetos = Projeto.listar(args.canal, tuple(args.estado.split(",")) if args.estado else None)
    if not projetos:
        print("Nenhum projeto encontrado.")
    for p in projetos:
        r = p.resumo()
        extra = f" | {r['reprovacoes_pendentes']} reprovação(ões)" if r["reprovacoes_pendentes"] else ""
        print(f"- {r['id']} | {r['estado_texto']}{extra} | {r['titulo']}")
    return 0


def cmd_status(args) -> int:
    _imprimir_status(_projeto(args.projeto))
    return 0


def cmd_espaco(args) -> int:
    from esteira.config import PASTA_PROJETOS
    from esteira.espaco import codigo_limpeza, inventariar, limpar

    if args.limpar:
        r = limpar(PASTA_PROJETOS, args.canal, args.dias, args.limpar)
        if args.json:
            print(json.dumps(r, ensure_ascii=False, indent=2))
            return 0
        print(f"Removidos {r['removidos']} intermediário(s), {r['bytes_removidos'] / 1024**2:.2f} MiB; "
              f"{r['preservados']} mantido(s) após nova conferência.")
        for aviso in r["avisos"]:
            print(f"  ⚠ {aviso}")
        return 0
    dados = inventariar(PASTA_PROJETOS, args.canal, args.dias)
    dados["codigo_limpeza"] = codigo_limpeza(dados)
    if args.json:
        print(json.dumps(dados, ensure_ascii=False, indent=2))
        return 0
    print("Espaço dos projetos — somente consulta; nada será apagado.")
    for p in dados["projetos"]:
        print(f"  {p['projeto']}: {p['total_bytes'] / 1024**2:.2f} MiB · {p['estado']}")
        for categoria, grupo in p["por_categoria"].items():
            print(f"    {categoria}: {grupo['bytes'] / 1024**2:.2f} MiB ({grupo['arquivos']} arquivos)")
        print(f"    Intermediários antigos para conferir ({args.dias}+ dias): {p['candidatos_bytes'] / 1024**2:.2f} MiB")
        for aviso in [*p["protecao"], *p["avisos"]]:
            print(f"    ⚠ {aviso}")
    print(f"Total: {dados['total_bytes'] / 1024**2:.2f} MiB lógicos; "
          f"{dados['bytes_unicos'] / 1024**2:.2f} MiB sem contar hardlinks repetidos.")
    for aviso in dados["avisos"]:
        print(f"  {aviso}")
    if dados["codigo_limpeza"]:
        canal = f" --canal {args.canal}" if args.canal else ""
        print("\nPara apagar só esses intermediários (fontes, vídeos finais e registros ficam):\n"
              f"  python esteira.py espaco{canal} --dias {args.dias} --limpar {dados['codigo_limpeza']}")
    return 0


def _backup_operacional(args) -> int:
    from esteira import backup_operacional as bo
    from esteira.config import RAIZ
    from painel.contas import PASTA_DADOS

    if args.acao == "criar":
        r = bo.criar(RAIZ, Path(args.destino) if args.destino else bo.destino_padrao(RAIZ), PASTA_DADOS)
        mensagem = (f"Cópia criada em {r['destino']}: {r['arquivos']} registros de {r['canais']} canal(is) e "
                    f"{r['projetos']} projeto(s){', com o banco de contas' if r['banco_contas'] else ''}.")
    elif not args.copia:
        raise SystemExit("Informe --copia com a pasta da cópia.")
    elif args.acao == "conferir":
        r = bo.conferir(Path(args.copia))
        mensagem = f"Cópia íntegra: {r['arquivos']} registros conferidos pelo manifesto."
    else:
        if not args.destino:
            raise SystemExit("Informe --destino com uma pasta nova (a instalação ativa nunca é sobrescrita).")
        r = bo.restaurar(Path(args.copia), Path(args.destino))
        mensagem = f"Restaurado em {r['destino']}: {r['arquivos']} registros. Confira antes de usar."
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    log.ok(mensagem)
    if args.acao in ("criar", "restaurar"):
        print("  Ficam de fora: vídeos e mídias, .env, credenciais/tokens e a chave dados/.chave_plataforma.\n"
              "  Guarde a chave separadamente: sem ela as conexões de IA cifradas do banco de contas não abrem.")
    return 0


def cmd_versoes(args) -> int:
    from esteira import versoes_dependencias as vd

    if args.acao == "atualizar" and not args.confirmar:
        raise SystemExit("A atualização instala pacotes novos no .venv. Confirme com --confirmar (com o painel e o "
                         "worker parados). Se os testes falharem, as versões anteriores voltam sozinhas.")
    if args.acao == "registrar":
        r = vd.registrar()
        texto = (f"Conjunto validado registrado: {r['pacotes']} pacotes em instalador/versoes-validadas.txt."
                 if r["registrado"] else r["motivo"])
    elif args.acao == "conferir":
        r = vd.conferir()
        texto = (r["motivo"] if not r["validado"] else "Instalação igual ao conjunto validado." if r["igual"]
                 else f"{len(r['diferencas'])} pacote(s) diferentes do conjunto validado:")
    elif args.acao == "atualizar":
        r = vd.atualizar()
        texto = (f"Atualizado: {len(r['mudancas'])} pacote(s) mudaram e os testes passaram." if r["atualizado"] else
                 f"{r['motivo']} Versões anteriores {'restauradas' if r['revertido'] else 'NÃO restauradas por completo'}.")
    else:
        r = vd.reverter(arquivo=Path(args.arquivo) if args.arquivo else None)
        texto = "Versões validadas reinstaladas." if r["revertido"] else "A reversão não ficou completa."
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(texto)
        for d in r.get("diferencas") or r.get("mudancas") or r.get("restantes") or []:
            print(f"  {d['pacote']}: instalada {d['instalada'] or '—'} · referência {d['validada'] or '—'}")
    falhou = (args.acao == "registrar" and not r["registrado"]) or (args.acao == "atualizar" and not r["atualizado"])         or (args.acao == "reverter" and not r["revertido"])
    return 1 if falhou else 0


def cmd_qualidade(args) -> int:
    from esteira.relatorio_qualidade import gerar

    r = gerar(args.canal)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    t = r["totais"]
    print(f"Qualidade dos Shorts de {args.canal} — {t['shorts']} Short(s) em {len(r['lives'])} live(s)")
    print(f"  Conferidos sem ressalva: {t['conferidos']} · para corrigir: {t['corrigir']} · rejeitados: {t['rejeitados']}"
          f" · sem conferência: {t['sem_conferencia']}")
    if t["conferidos_em_lote"]:
        print(f"  Dos conferidos, {t['conferidos_em_lote']} foram marcados com 'Validar tudo' (não Short a Short).")
    if t.get("conferencias_posteriores"):
        print(f"  Conferidos depois de ir ao YouTube (Short a Short): {t['conferencias_posteriores']}")
    print(f"  Aprovados: {t['aprovados']} · enviados: {t['enviados']} · de lives descartadas: {t['descartados']}")
    if r["taxas"]["aceitos"] is not None:
        print(f"  Aceitos: {r['taxas']['aceitos']:.0%} · rejeitados: {r['taxas']['rejeitados']:.0%} (entre os conferidos)")
    if r["minutos_humanos"] is not None:
        extra = (f" · {r['minutos_por_short_conferido']} min por Short conferido"
                 if r["minutos_por_short_conferido"] is not None else "")
        print(f"  Tempo humano ativo medido: {r['minutos_humanos']} min{extra}")
    problemas = [(c["rotulo"], c["corrigir"] + c["rejeitar"]) for c in r["criterios"].values() if c["corrigir"] + c["rejeitar"]]
    if problemas:
        print("  Onde a revisão encontrou problemas:")
        for rotulo, n in sorted(problemas, key=lambda x: -x[1]):
            print(f"    {rotulo}: {n}")
    for texto, n in r["pendencias_editoriais"].items():
        print(f"  Pendência da edição ({n}x): {texto}")
    for m in r["motivos"]:
        print(f"  • {m['projeto']} Short {m['indice']} ({m['situacao']}): {m['motivo']}")
    for aviso in r["avisos"]:
        print(f"  ⚠ {aviso}")
    return 0


def cmd_backup(args) -> int:
    if args.acao != "ensaiar":
        return _backup_operacional(args)
    from esteira.ensaio_recuperacao import ensaiar

    resultado = ensaiar()
    if args.json:
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
    else:
        print("Ensaio de recuperação — dados fictícios em pastas temporárias.")
        rotulos = {
            "origem_removida": "Recuperação sem a pasta original",
            "bancos_integros": "Bancos SQLite íntegros",
            "registros_preservados": "Configurações, projetos e registros de envio preservados",
            "conexao_recuperada": "Conexão fictícia recuperada com a chave separada",
            "chave_errada_recusada": "Chave incorreta recusada",
            "chave_fora_da_copia": "Chave de cifra fora da cópia",
        }
        for nome, passou in resultado["verificacoes"].items():
            print(f"  {'✔' if passou else '✖'} {rotulos[nome]}")
        print("Os dados temporários foram removidos. Nenhum dado real foi copiado.")
    return 0 if resultado["sucesso"] else 1


def cmd_metricas(args) -> int:
    from esteira.metricas import resumir

    dados = resumir(_projeto(args.projeto))
    if args.json:
        print(json.dumps(dados, ensure_ascii=False, indent=2))
        return 0
    print(f"Medições de {dados['projeto']} (incluem falhas e retomadas):")
    for nome, g in dados["etapas"].items():
        print(f"  {nome}: {g['tentativas']} tentativa(s), {g['falhas']} falha(s), "
              f"{g['incompletas']} incompleta(s), {g['segundos']:.2f}s medidos")
    print(f"  Cortes reaproveitados: {dados['cortes']['reaproveitados']}")
    minutos = dados.get("minutos_humanos")
    print(f"  Tempo humano ativo no painel: {minutos:.1f} min" if minutos is not None
          else "  Tempo humano ativo: sem medição no painel")
    rede = dados.get("rede_bytes")
    if rede:
        print(f"  Rede: {rede['baixados_bytes'] / 1e6:.1f} MB baixados, {rede['enviados_bytes'] / 1e6:.1f} MB enviados"
              + (" (aproximado pelo tamanho dos arquivos)" if rede["aproximado"] else ""))
    else:
        print("  Rede: sem medição")
    for aviso in dados["avisos"]:
        print(f"  ⚠ {aviso}")
    return 0


def cmd_custos(args) -> int:
    from esteira.custos import calcular
    from esteira.projeto import Projeto

    projetos = Projeto.listar(args.canal) if args.canal else [_projeto(args.projeto)]
    precos = util.ler_json(Path(args.precos))
    dados = calcular(projetos, precos, args.aprovados, args.minutos_humanos)
    if args.json:
        print(json.dumps(dados, ensure_ascii=False, indent=2))
    else:
        if dados["subtotal_conhecido"] is None:
            print("Subtotal desconhecido: ainda não há componentes de custo calculáveis.")
        else:
            print(f"Subtotal conhecido: {dados['moeda']} {dados['subtotal_conhecido']:.6f}")
        print(f"Aprovados informados pelo operador: {dados['aprovados_informados']}")
        if dados["minutos_humanos_medidos"] is not None:
            print(f"Tempo humano ativo medido no painel: {dados['minutos_humanos_medidos']:.1f} min")
        rede = dados.get("rede_bytes_medidos")
        if rede:
            print(f"Rede medida: {rede['baixados_bytes'] / 1e9:.2f} GB baixados, {rede['enviados_bytes'] / 1e9:.2f} GB enviados")
        if dados["por_aprovado_subtotal"] is not None:
            print(f"Subtotal por aprovado: {dados['moeda']} {dados['por_aprovado_subtotal']:.6f}")
        print(dados["formula"])
        for pendencia in dados["pendencias"]:
            print(f"  ⚠ {pendencia}")
    return 0


def cmd_pendencias(args) -> int:
    from esteira.projeto import Projeto

    projetos = Projeto.listar(args.canal, ("reprovado", "aguardando_roteiro", "erro", "erro_publicacao"))
    if not projetos:
        print("Nenhuma pendência.")
    for p in projetos:
        print("—" * 70)
        _imprimir_status(p)
    return 0


def cmd_painel(args) -> int:
    from painel.servidor import iniciar

    iniciar(porta=args.porta, abrir_navegador=not args.sem_navegador)
    return 0


def cmd_app(args) -> int:
    from esteira import app_desktop

    if args.acao == "instalar":
        atalho = app_desktop.instalar_atalho()
        log.ok(f"App instalado no menu do sistema: {app_desktop.NOME_APP} ({atalho})")
    elif args.acao == "remover":
        removido = app_desktop.remover_atalho()
        log.ok("Atalho removido do menu." if removido else "Não havia atalho no menu.")
    else:
        app_desktop.abrir_app()
    return 0


def cmd_abrir_painel(args) -> int:
    from esteira import orquestrador

    orquestrador.abrir_painel_web(_projeto(args.projeto) if args.projeto else None)
    return 0


def cmd_aprovar(args) -> int:
    from esteira import orquestrador

    resultado = orquestrador.aprovar(_projeto(args.projeto), publicar=not args.sem_publicar)
    print(json.dumps(resultado, ensure_ascii=False, indent=2, default=str))
    return 0 if "erro" not in resultado else 1


def cmd_reprovar(args) -> int:
    from esteira import orquestrador

    registro = orquestrador.reprovar(_projeto(args.projeto), args.motivo)
    print(f"Reprovado. Sugestão para o agente: {registro['sugestao_agente']}")
    return 0


def cmd_descartar(args) -> int:
    from esteira import orquestrador

    try:
        r = orquestrador.descartar(_projeto(args.projeto))
    except RuntimeError as exc:
        log.erro(str(exc))
        return 1
    log.ok(f"Projeto descartado: {r['removidos']} arquivo(s) apagado(s), {r['bytes'] / 1e9:.1f} GB liberados "
           "(o tema volta a ficar disponível para o canal).")
    if r["envios_guardados"]:
        log.info("Os registros dos envios já feitos (links, datas e textos) continuam guardados.")
    if r["mantidos_em_uso"]:
        log.aviso(f"{r['mantidos_em_uso']} arquivo(s) estavam em uso e ficaram; descarte de novo depois para apagá-los.")
    return 0


def cmd_publicar(args) -> int:
    from esteira.canal import Canal
    from esteira.modulos import m6_publicacao

    projeto = _projeto(args.projeto)
    resultado = m6_publicacao.publicar(projeto, Canal.carregar(projeto.canal_id), simular=args.simular, forcar=args.forcar)
    print(json.dumps(resultado, ensure_ascii=False, indent=2, default=str))
    return 0


def cmd_cancelar_agendamento(args) -> int:
    from esteira.canal import Canal
    from esteira.modulos import m6_publicacao

    projeto = _projeto(args.projeto)
    resultado = m6_publicacao.cancelar_agendamento(projeto, Canal.carregar(projeto.canal_id))
    if resultado.get("pendente"):
        log.aviso(resultado["mensagem"])
    else:
        log.ok(f"{len(resultado['privados'])} envio(s) tirados da agenda (ficaram privados no YouTube)"
               + (f"; {len(resultado['nao_encontrados'])} não encontrados (já apagados?)" if resultado["nao_encontrados"] else ""))
    print(f"PROJETO={projeto.id}\nESTADO={projeto.estado}")
    return 0


def cmd_trilhas(args) -> int:
    from esteira.canal import Canal
    from esteira.cortes import edicao, synthwave

    canal = Canal.carregar(args.canal)
    if args.acao == "gerar":
        criadas = synthwave.gerar_pacote(canal.pasta_trilhas)
        log.ok(f"{len(criadas)} trilha(s) original(is) nova(s)" if criadas else "O canal já tem as trilhas originais.")
    for t in edicao.trilhas_do_canal(canal):
        print(f"  - {t.name}{'  (original da esteira)' if t.name.startswith('synthwave_') else ''}")
    return 0


def cmd_youtube(args) -> int:
    from esteira.canal import Canal
    from esteira.modulos import m6_publicacao

    canal = Canal.carregar(args.canal)
    if args.acao == "sincronizar":  # só lê o YouTube; atualiza o registro da esteira para o que está lá
        from esteira import sincronizar_youtube as sy

        youtube = m6_publicacao.servico(canal)
        if args.projeto:
            mudancas = [{**m, "projeto": _projeto(args.projeto).id}
                        for m in sy.sincronizar_projeto(_projeto(args.projeto), canal, youtube)]
            r = {"projetos": 1, "mudancas": mudancas, "ocupados": []}
        else:
            r = sy.sincronizar_canal(canal, youtube)
        if args.json:
            print(json.dumps(r, ensure_ascii=False, indent=2))
            return 0
        log.ok(f"{r['projetos']} live(s) conferida(s) no YouTube (só leitura); {len(r['mudancas'])} registro(s) atualizado(s).")
        for m in r["mudancas"]:
            print(f"  • {m['projeto']} · Short {m['indice']}: a esteira tinha como {m['antes']}; no YouTube está "
                  f"{sy.ESTADOS[m['agora']]}")
        for pid in r["ocupados"]:
            log.aviso(f"{pid}: canal ocupado, não conferido agora.")
        return 0
    if args.acao == "corrigir-textos":
        from esteira import textos_publicados
        from esteira.versoes_publicacao import versao_previa

        if not (args.projeto and args.indice and args.titulo):
            raise ValueError("Informe --projeto, --indice e --titulo (e, se quiser, --descricao e --tags).")
        projeto = _projeto(args.projeto)
        meta = next((s for s in (projeto.ler("metadados.json", {}) or {}).get("shorts", [])
                     if int(s["indice"]) == int(args.indice)), {})
        tags = [x.strip() for x in args.tags.split(",")] if args.tags is not None else meta.get("tags", [])
        r = textos_publicados.atualizar(projeto, canal, int(args.indice), args.titulo,
                                        args.descricao if args.descricao is not None else meta.get("descricao", ""),
                                        tags, versao_previa=versao_previa(projeto), revisor="terminal")
        log.ok("Textos corrigidos no YouTube (mesmo vídeo e mesma data)." if r["alterado"] else "Nada mudou nos textos.")
        return 0
    if args.acao == "reconciliar":
        from esteira import reconciliacao_publicacao as reconciliacao

        if not args.projeto:
            raise ValueError("Informe o projeto do envio com resultado desconhecido.")
        projeto = _projeto(args.projeto)
        if projeto.canal_id != canal.id:
            raise ValueError("O projeto não pertence ao canal informado.")
        if bool(args.envio) != bool(args.video_id) or (args.confirmar and not args.envio):
            raise ValueError("Para conferir um vídeo, informe --envio e --video-id juntos; confirme só após a consulta.")
        resultado = (reconciliacao.conferir(projeto, canal, args.envio, args.video_id, confirmacao=args.confirmar)
                     if args.envio else reconciliacao.pendencias(projeto))
        if args.json:
            print(json.dumps(resultado, ensure_ascii=False, indent=2))
        elif isinstance(resultado, list):
            print(f"{len(resultado)} envio(s) com resultado desconhecido:")
            for envio in resultado:
                print(f"  - {envio['envio']} | tentativa {envio['tentativa']} | versão {envio['versao']}")
            if resultado:
                print("Confira o vídeo no YouTube Studio e informe o envio e o ID para consultar antes de confirmar.")
        elif resultado["confirmado"]:
            print("ID associado. Confira a revisão ou o cancelamento pendente no painel. Nenhum vídeo foi enviado ou alterado no YouTube.")
        else:
            remoto = resultado["remoto"]
            print(f"Vídeo: {remoto['titulo']} — https://www.youtube.com/watch?v={remoto['id']}")
            print(f"Canal: {remoto['canal_id']} | privacidade: {remoto['privacidade']} | data: {remoto['publicar_em'] or 'sem agendamento'}")
            print(f"Versão da tentativa: {resultado['versao']}")
            print(resultado["aviso"])
            print(f"CONFIRMACAO={resultado['confirmacao']}")
    elif args.acao == "autenticar":
        info = m6_publicacao.autenticar(canal, abrir_navegador=not args.sem_navegador)
        log.ok(f"Canal '{canal.id}' conectado ao YouTube: {info.get('titulo', '?')} ({info.get('id', '?')})")
    elif args.acao == "perfil":
        info = m6_publicacao.atualizar_perfil(canal)
        log.ok(f"Perfil atualizado: {info.get('titulo', '?')} {info.get('handle', '')} | foto: {info.get('avatar', 'não baixada')}")
    elif args.acao == "restricoes":  # Short com restrição no YouTube fica privado e sai da agenda
        from esteira.modulos import restricoes_youtube

        retirados = restricoes_youtube.conferir(canal)
        for r in retirados:
            print(f"  - retirado: Short {r['indice']} de {r['projeto']} — {r['motivo']}")
        print(f"RETIRADOS={len(retirados)}")
    elif args.acao == "reagendar":  # espalha os Shorts já agendados pelos horários atuais do canal
        feitos = m6_publicacao.reagendar_cortes(canal)
        print(f"REAGENDADOS={len(feitos)}")
    elif args.acao == "agenda":
        from zoneinfo import ZoneInfo

        fuso = ZoneInfo(canal.publicacao["fuso_horario"])
        datas = sorted(m6_publicacao.agenda_youtube(m6_publicacao.servico(canal)))
        print(f"{len(datas)} publicação(ões) agendada(s) no YouTube:")
        for d in datas:
            print(f"  - {d.astimezone(fuso):%d/%m/%Y %H:%M}")
    return 0


def cmd_worker(args) -> int:
    from esteira import automacao

    automacao.executar_worker(args.canal, args.quantidade)
    return 0


def cmd_vigia(args) -> int:
    from esteira import vigia

    with log.console_em(sys.stderr if args.json else sys.stdout):
        if args.acao == "executar":
            resultado = vigia.ciclo(args.canal)
        elif args.acao == "status":
            resultado = vigia.status(args.canal)
        else:
            if not args.canal:
                raise ValueError("Informe o canal para ativar ou pausar a vigia.")
            resultado = (vigia.ativar if args.acao == "ativar" else vigia.pausar)(args.canal)
    if args.json:
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
    elif args.acao == "executar":
        for canal in resultado:
            print(f"- {canal['canal']}: {canal['estado']}")
    elif args.acao == "status":
        for canal, dados in resultado.items():
            agendamento, consulta = dados["agendamento"], dados["consulta"]
            print(f"- {canal}: vigia {'configurada a cada 10 min' if agendamento.get('ativo') else 'sem agendamento independente'}"
                  f" | última consulta válida: {consulta.get('ultima_valida_em') or 'não registrada'}"
                  f" | {'consulta atrasada' if consulta['atrasada'] else 'consulta recente'}")
    else:
        print("Vigia independente " + ("configurada a cada 10 minutos. O computador precisa estar ligado e o usuário com sessão ativa."
              if resultado["ativo"] else "pausada. A produção conserva sua configuração."))
    return int(args.acao == "executar" and any(c["estado"] in ("erro", "ocupado") for c in resultado))


def cmd_automacao(args) -> int:
    from esteira import automacao

    if args.acao == "ativar":
        print(automacao.ativar(args.canal, args.horario))
    elif args.acao == "pausar":
        print(automacao.pausar(args.canal))
    else:
        estado = automacao.status()
        if not estado:
            print("Nenhuma automação configurada.")
        for canal_id, dados in estado.items():
            situacao = "ATIVA" if dados.get("ativo") else "pausada"
            print(f"- {canal_id}: {situacao} | {dados.get('horario', '-')} | via {dados.get('metodo', '-')}"
                  + (f" | próxima execução: {dados['proxima_execucao']}" if dados.get("proxima_execucao") else "")
                  + ("" if dados.get("confirmado_no_sistema", True) or not dados.get("ativo")
                     else " (⚠ agendamento não encontrado no sistema)"))
    return 0


def cmd_modelos(args) -> int:
    from esteira import modelos

    if not args.sem_kokoro:
        modelos.baixar_kokoro(args.kokoro)
    if not args.sem_whisper:
        modelos.baixar_whisper(args.whisper)
    return 0

# ------------------------------------------------------------------ parser
def cmd_fontes(args) -> int:
    from esteira.canal import Canal
    from esteira.cortes import fontes

    canal = Canal.carregar(args.canal)
    if args.acao == "listar":
        lista = fontes.carregar(canal)
        if not lista:
            print("Nenhuma fonte cadastrada. Use: python esteira.py fontes adicionar ...")
        for f in lista:
            print(f"- {f.nome} | {f.plataforma} | {f.tipo} | monitorar: {'sim' if f.monitorar else 'não'} | {f.url}"
                  + (f"\n    autorização: {f.autorizacao}" if f.autorizacao else ""))
    elif args.acao == "adicionar":
        if not args.url:
            raise SystemExit("Informe --url do canal (Twitch, Kick ou YouTube).")
        f = fontes.adicionar(canal, args.url, args.tipo, args.nome or "", args.credito or "", args.autorizacao or "",
                             not args.sem_monitorar)
        log.ok(f"Fonte cadastrada: {f.nome} ({f.plataforma}, {f.tipo}) — ids {', '.join(f.ids)}")
    elif args.acao == "remover":
        print("✔ removida" if fontes.remover(canal, args.nome or args.url or "") else "⚠ fonte não encontrada")
    elif args.acao == "verificar":
        lista = fontes.verificar(canal)
        if not lista:
            print("Nenhuma fonte cadastrada.")
        simbolos = {"ok": "✔", "atencao": "⚠", "reconfirmar": "✖"}
        for f, sit in lista:
            print(f"{simbolos[sit['estado']]} {f.nome} | {f.plataforma} | {f.url}"
                  + (f"\n    {sit['mensagem']}" if sit["mensagem"] else ""))
        pendentes = sum(1 for _, s in lista if s["estado"] != "ok")
        if pendentes:
            print(f"\n{pendentes} fonte(s) para conferir: python esteira.py fontes reconfirmar --canal {canal.id} "
                  "--url <link>")
        return 2 if any(s["estado"] == "reconfirmar" for _, s in lista) else 0
    elif args.acao == "reconfirmar":
        if not args.url:
            raise SystemExit("Informe --url da fonte cadastrada.")
        if args.confirmar:
            f = fontes.confirmar_reconfirmacao(canal, args.url, args.confirmar, responsavel=args.responsavel or "")
            log.ok(f"Identidade de {f.nome} atualizada — ids {', '.join(f.ids)} (autorização mantida)")
            return 0
        p = fontes.propor_reconfirmacao(canal, args.url)
        print(f"Fonte: {p['nome_atual']} ({p['plataforma']}, {p['tipo']}) — {p['url']}")
        print(f"Canal lido agora: {p['nome_lido'] or '(sem nome)'}")
        print(f"Identidade atual: {', '.join(p['ids_atuais']) or '(nenhuma)'}")
        print(f"Identidade lida:  {', '.join(p['ids_novos'])}")
        print(f"Autorização registrada (não muda): {p['autorizacao'] or '(fonte própria)'}")
        print("\nSe esse é o mesmo criador que autorizou, confirme com:\n  python esteira.py fontes reconfirmar "
              f"--canal {canal.id} --url {p['url']} --confirmar {p['codigo']}")
    return 0


def _opcoes_json(texto: str | None) -> dict:
    if not texto:
        return {}
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"--opcoes precisa ser JSON válido: {exc}")
    if not isinstance(dados, dict):
        raise SystemExit("--opcoes precisa ser um objeto JSON, ex.: '{\"max_cortes_por_live\": 3}'")
    return dados


def cmd_cortes(args) -> int:
    from esteira.cortes import orquestrador as cortes

    if args.acao == "processar":
        if not (args.canal and args.url):
            raise SystemExit("Informe --canal e --url da live.")
        projeto = cortes.processar(args.canal, args.url, args.trecho, args.modo_agente, args.sem_llm,
                                   not args.sem_painel, args.forcar, ate=args.ate, opcoes=_opcoes_json(args.opcoes),
                                   autorizacao=args.autorizacao)
    elif args.acao == "reeditar":

        projeto = _projeto(args.projeto)
        cortes.reeditar_corte(projeto, args.indice, gancho=args.gancho, inicio=args.inicio, fim=args.fim,
                              trilha=args.trilha, modelo=args.modelo, layout=args.layout)
        print(f"PROJETO={projeto.id}\nESTADO={projeto.estado}")
        return 0
    elif args.acao == "importar":
        projeto = cortes.importar_selecao(_projeto(args.projeto), Path(args.arquivo), not args.sem_painel)
    elif args.acao == "rodada":  # mais Shorts do mesmo trecho: as sugestões que ainda não viraram Short
        projeto = cortes.nova_rodada(_projeto(args.projeto), args.modo_agente, args.sem_llm,
                                     Path(args.arquivo) if args.arquivo else None, not args.sem_painel, ate=args.ate)
        if projeto is None:
            print("\nRODADA=nenhuma (todas as sugestões deste trecho já viraram Shorts)")
            return 0
    elif args.acao == "continuar":
        projeto = cortes.continuar(_projeto(args.projeto), args.a_partir_de, args.modo_agente, args.sem_llm,
                                   not args.sem_painel, ate=args.ate)
    elif args.acao == "otimizar":  # SEO para YouTube de um Short: agente youtube-analyst, sem mexer nos textos do projeto
        from esteira.cortes import youtube_seo

        if args.indice is None:
            raise SystemExit("Informe --indice do Short (ex.: --indice 2).")
        projeto = _projeto(args.projeto)
        try:
            saida = youtube_seo.otimizar(projeto, args.indice)
        except youtube_seo.ErroOtimizacao as erro:
            raise SystemExit(f"✖ {erro}")
        print(f"\nPROJETO={projeto.id}\nSEO_JSON={saida['json']}\nSEO_MD={saida['md']}")
        return 0
    else:
        projeto = cortes.monitorar(args.canal, args.sem_llm)
        if projeto is None:
            return 0
    print(f"\nPROJETO={projeto.id}\nESTADO={projeto.estado}\nPASTA={projeto.pasta}")
    if projeto.estado == "aguardando_roteiro":
        print(f"PEDIDO_CORTES={projeto.p('analise', 'pedido_cortes.md')}")
        return SAIDA_AGUARDANDO_AGENTE
    return 0


def construir_parser() -> argparse.ArgumentParser:
    from esteira.projeto import ETAPAS_PRODUCAO

    p = argparse.ArgumentParser(prog="esteira.py", description="Esteira de produção automática para canais dark do YouTube.")
    sub = p.add_subparsers(dest="comando", required=True)

    s = sub.add_parser("diagnostico", help="verifica dependências, modelos e credenciais")
    s.add_argument("--rapido", action="store_true", help="não testa o navegador headless")
    s.set_defaults(func=cmd_diagnostico)

    s = sub.add_parser("canal", help="gerencia canais (listar | mostrar | criar)")
    s.add_argument("acao", choices=["listar", "mostrar", "criar"])
    s.add_argument("--canal")
    s.add_argument("--id")
    s.add_argument("--nome")
    s.add_argument("--nicho", default="")
    s.add_argument("--tom", default="envolvente")
    s.add_argument("--paleta", default="sombria_vermelha", help="nome, cores hex separadas por vírgula ou descrição")
    s.add_argument("--ritmo", default="medio", help="lento | medio | rapido")
    s.add_argument("--estilo", choices=["explicativo", "documentario", "animacao_2d", "tipografia"])
    s.add_argument("--handle")
    s.add_argument("--publico")
    s.add_argument("--duracao", type=int, default=8, help="duração alvo em minutos")
    s.add_argument("--tipo", default="dark", choices=["dark", "cortes"], help="dark = vídeos do zero; cortes = Shorts de lives")
    s.set_defaults(func=cmd_canal)

    s = sub.add_parser("fila", help="fila de temas do canal (listar | adicionar | remover)")
    s.add_argument("acao", choices=["listar", "adicionar", "remover"])
    s.add_argument("--canal", required=True)
    s.add_argument("--tema", action="append", default=[])
    s.add_argument("--inicio", action="store_true", help="adiciona no começo da fila")
    s.set_defaults(func=cmd_fila)

    s = sub.add_parser("verificar-tema", help="checa se o tema já foi produzido no canal")
    s.add_argument("--canal", required=True)
    s.add_argument("--tema", required=True)
    s.add_argument("--sem-llm", action="store_true")
    s.set_defaults(func=cmd_verificar_tema)

    s = sub.add_parser("produzir", help="produz um vídeo completo a partir de um tema ou roteiro")
    s.add_argument("--canal", required=True)
    s.add_argument("--tema")
    s.add_argument("--roteiro-arquivo")
    s.add_argument("--roteiro-texto")
    s.add_argument("--forcar", action="store_true", help="ignora o bloqueio de duplicidade")
    s.add_argument("--modo-agente", action="store_true", help="o agente de IA escreve o roteiro (sem API de LLM)")
    s.add_argument("--sem-llm", action="store_true", help="usa o gerador heurístico de roteiro")
    s.add_argument("--sem-painel", action="store_true", help="não abre o painel no final")
    s.add_argument("--ate", default="thumbnails", choices=ETAPAS_PRODUCAO)
    s.set_defaults(func=cmd_produzir)

    s = sub.add_parser("importar-roteiro", help="importa o roteiro JSON escrito pelo agente e continua")
    s.add_argument("--projeto", required=True)
    s.add_argument("--arquivo", required=True)
    s.add_argument("--sem-continuar", action="store_true")
    s.add_argument("--sem-painel", action="store_true")
    s.set_defaults(func=cmd_importar_roteiro)

    s = sub.add_parser("continuar", help="reexecuta a partir de uma etapa (só o que mudou é refeito)")
    s.add_argument("--projeto", required=True)
    s.add_argument("--a-partir-de", default="narracao", choices=ETAPAS_PRODUCAO)
    s.add_argument("--ate", default="thumbnails", choices=ETAPAS_PRODUCAO)
    s.add_argument("--blocos", help="força refazer estes blocos, ex.: 4 ou 3,5-7")
    s.add_argument("--forcar", action="store_true", help="refaz todos os blocos, ignorando o cache")
    s.add_argument("--sem-painel", action="store_true")
    s.add_argument("--sem-llm", action="store_true")
    s.set_defaults(func=cmd_continuar)

    s = sub.add_parser("editar-bloco", help="altera um bloco do roteiro (texto, visual, mídia)")
    s.add_argument("--projeto", required=True)
    s.add_argument("--bloco", type=int, required=True)
    s.add_argument("--narracao")
    s.add_argument("--fonetico", help="grafia fonética usada só na voz")
    s.add_argument("--modo", choices=["cartao_animado", "video_banco", "imagem_ia", "ilustracao_2d"])
    s.add_argument("--tipo-cartao", choices=["titulo", "contador", "lista", "grafico", "citacao"])
    s.add_argument("--dados-cartao", help='JSON, ex.: \'{"numero": "73", "unidade": "%"}\'')
    s.add_argument("--busca")
    s.add_argument("--destaque")
    s.add_argument("--trocar-midia", action="store_true", help="usa o próximo resultado do banco de mídia")
    s.add_argument("--arquivo-midia", help="usa um arquivo local (imagem ou vídeo)")
    s.add_argument("--short", choices=["sim", "nao"])
    s.set_defaults(func=cmd_editar_bloco)

    s = sub.add_parser("projetos", help="lista projetos")
    s.add_argument("--canal")
    s.add_argument("--estado", help="filtra por estado(s), ex.: pendente_revisao,reprovado")
    s.set_defaults(func=cmd_projetos)

    s = sub.add_parser("status", help="mostra o estado detalhado de um projeto")
    s.add_argument("--projeto", default="ultimo")
    s.set_defaults(func=cmd_status)

    s = sub.add_parser("espaco", help="relatório de espaço e prévia de retenção; --limpar apaga a prévia confirmada")
    s.add_argument("--canal")
    s.add_argument("--dias", type=int, default=30, help="idade mínima dos intermediários para conferência (padrão: 30)")
    s.add_argument("--json", action="store_true", help="mostra o relatório estruturado")
    s.add_argument("--limpar", metavar="CODIGO", help="apaga os intermediários da prévia com este código (reconfere antes)")
    s.set_defaults(func=cmd_espaco)

    s = sub.add_parser("backup", help="cópia dos registros (criar | conferir | restaurar) ou ensaio com dados fictícios")
    s.add_argument("acao", choices=["ensaiar", "criar", "conferir", "restaurar"])
    s.add_argument("--destino", help="criar/restaurar: pasta nova (criar usa backups/registros-<data> se omitido)")
    s.add_argument("--copia", help="conferir/restaurar: pasta da cópia criada antes")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_backup)

    s = sub.add_parser("qualidade", help="relatório do piloto de qualidade: conferências, rejeições e motivos")
    s.add_argument("--canal", required=True)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_qualidade)

    s = sub.add_parser("versoes", help="dependências validadas (registrar | conferir | atualizar | reverter)")
    s.add_argument("acao", choices=["registrar", "conferir", "atualizar", "reverter"])
    s.add_argument("--confirmar", action="store_true", help="atualizar: confirma a instalação de pacotes novos")
    s.add_argument("--arquivo", help="reverter: arquivo de versões guardado em logs/dependencias (padrão: o validado)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_versoes)

    s = sub.add_parser("metricas", help="duração, falhas e reaproveitamento por etapa do projeto")
    s.add_argument("--projeto", default="ultimo")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_metricas)

    s = sub.add_parser("custos", help="subtotal parcial com preços e quantidade de aprovados informados pelo operador")
    origem = s.add_mutually_exclusive_group(required=True)
    origem.add_argument("--projeto")
    origem.add_argument("--canal", help="inclui todos os projetos do canal, inclusive descartados")
    s.add_argument("--precos", required=True, help="arquivo JSON de tarifas na mesma moeda")
    s.add_argument("--aprovados", type=int, required=True, help="quantidade apurada pelo operador; não aprova vídeos")
    s.add_argument("--minutos-humanos", type=float, help="tempo humano ativo medido, separado da duração das etapas")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_custos)

    s = sub.add_parser("pendencias", help="lista reprovações e erros com a sugestão de correção")
    s.add_argument("--canal")
    s.set_defaults(func=cmd_pendencias)

    s = sub.add_parser("painel", help="inicia o painel web de revisão")
    s.add_argument("--porta", type=int)
    s.add_argument("--sem-navegador", action="store_true")
    s.set_defaults(func=cmd_painel)

    s = sub.add_parser("app", help="app de PC: abrir (padrão) | instalar (atalho no menu) | remover")
    s.add_argument("acao", nargs="?", default="abrir", choices=["abrir", "instalar", "remover"])
    s.set_defaults(func=cmd_app)

    s = sub.add_parser("abrir-painel", help="abre o painel no navegador (inicia se preciso)")
    s.add_argument("--projeto")
    s.set_defaults(func=cmd_abrir_painel)

    for nome, func, ajuda in (("aprovar", cmd_aprovar, "aprova e agenda no YouTube"),
                              ("descartar", cmd_descartar, "descarta o projeto")):
        s = sub.add_parser(nome, help=ajuda)
        s.add_argument("--projeto", required=True)
        if nome == "aprovar":
            s.add_argument("--sem-publicar", action="store_true")
        s.set_defaults(func=func)

    s = sub.add_parser("reprovar", help="reprova com o motivo do ajuste")
    s.add_argument("--projeto", required=True)
    s.add_argument("--motivo", required=True)
    s.set_defaults(func=cmd_reprovar)

    s = sub.add_parser("publicar", help="envia um projeto aprovado ao YouTube")
    s.add_argument("--projeto", required=True)
    s.add_argument("--simular", action="store_true", help="só calcula os horários, sem enviar")
    s.add_argument("--forcar", action="store_true")
    s.set_defaults(func=cmd_publicar)

    s = sub.add_parser("cancelar-agendamento",
                       help="tira do agendamento os vídeos já enviados de um projeto (ficam privados; nada é apagado)")
    s.add_argument("--projeto", required=True)
    s.set_defaults(func=cmd_cancelar_agendamento)

    s = sub.add_parser("trilhas", help="músicas do canal (listar | gerar trilhas synthwave originais)")
    s.add_argument("acao", choices=["listar", "gerar"])
    s.add_argument("--canal", required=True)
    s.set_defaults(func=cmd_trilhas)

    s = sub.add_parser("youtube", help="conexão com o YouTube (autenticar | agenda | perfil | restricoes | sincronizar)")
    s.add_argument("acao", choices=["autenticar", "agenda", "perfil", "restricoes", "reagendar", "reconciliar",
                                    "corrigir-textos", "sincronizar"],
                   help="restricoes: confere os Shorts enviados e tira da agenda (privado) os que tiverem restrição")
    s.add_argument("--canal", required=True)
    s.add_argument("--sem-navegador", action="store_true")
    s.add_argument("--projeto", help="projeto com envio incerto (reconciliar)")
    s.add_argument("--envio", help="tentativa: short_1, short_2 ou video (reconciliar)")
    s.add_argument("--video-id", help="ID encontrado no YouTube Studio (reconciliar)")
    s.add_argument("--confirmar", help="código da consulta após conferência humana do conteúdo e da versão")
    s.add_argument("--json", action="store_true", help="resultado estruturado da reconciliação")
    s.add_argument("--indice", type=int, help="corrigir-textos: número do Short agendado")
    s.add_argument("--titulo", help="corrigir-textos: novo título")
    s.add_argument("--descricao", help="corrigir-textos: nova descrição (sem ela, mantém a atual)")
    s.add_argument("--tags", help="corrigir-textos: tags separadas por vírgula (sem elas, mantém as atuais)")
    s.set_defaults(func=cmd_youtube)

    s = sub.add_parser("vigia", help="confere agendados sem depender do painel nem da produção")
    s.add_argument("acao", choices=["executar", "ativar", "pausar", "status"])
    s.add_argument("--canal", help="canal; executar/status sem canal consultam todos")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_vigia)

    s = sub.add_parser("worker", help="consome o próximo tema da fila (usado pelo agendador)")
    s.add_argument("--canal", required=True)
    s.add_argument("--quantidade", type=int)
    s.set_defaults(func=cmd_worker)

    s = sub.add_parser("automacao", help="ativa/pausa a execução diária do worker")
    s.add_argument("acao", choices=["ativar", "pausar", "status"])
    s.add_argument("--canal")
    s.add_argument("--horario", help="HH:MM")
    s.set_defaults(func=cmd_automacao)

    s = sub.add_parser("fontes", help="canais de lives autorizados para cortes (listar | adicionar | remover | "
                                      "verificar | reconfirmar)")
    s.add_argument("acao", choices=["listar", "adicionar", "remover", "verificar", "reconfirmar"])
    s.add_argument("--canal", required=True)
    s.add_argument("--url", help="link do canal na Twitch (twitch.tv/nome), na Kick (kick.com/nome) ou no YouTube (@nome)")
    s.add_argument("--tipo", default="autorizado", choices=["proprio", "autorizado"])
    s.add_argument("--nome")
    s.add_argument("--credito", help="texto de crédito na tela e na descrição")
    s.add_argument("--autorizacao", help="como a autorização foi dada (obrigatório para canais de terceiros)")
    s.add_argument("--sem-monitorar", action="store_true", help="não procurar lives novas automaticamente")
    s.add_argument("--confirmar", metavar="CODIGO", help="reconfirmar: aplica a identidade consultada (código mostrado)")
    s.add_argument("--responsavel", help="reconfirmar: quem conferiu o canal")
    s.set_defaults(func=cmd_fontes)

    s = sub.add_parser("cortes", help="Shorts a partir de lives (processar | importar | continuar | rodada | monitorar | "
                                      "reeditar | otimizar)")
    s.add_argument("acao", choices=["processar", "importar", "continuar", "rodada", "monitorar", "reeditar", "otimizar"],
                   help="rodada: mais Shorts do mesmo trecho com as sugestões que sobraram (--projeto; --arquivo opcional); "
                        "otimizar: textos de YouTube (título, descrição, tags, gancho) para um Short (--projeto --indice)")
    s.add_argument("--canal")
    s.add_argument("--url", help="link do vídeo da live (twitch.tv/videos/…, kick.com/<canal>/videos/… ou YouTube)")
    s.add_argument("--trecho", help="usa só este pedaço da live, ex.: 00:30:00-01:10:00 (Twitch/Kick baixam só ele; "
                                    "no YouTube o download é da live inteira)")
    s.add_argument("--autorizacao", help="processar: cadastra o canal da live como fonte autorizada com este texto "
                                         "(como o criador permite cortes), se ainda não for uma fonte")
    s.add_argument("--projeto")
    s.add_argument("--arquivo")
    s.add_argument("--a-partir-de", default="analise", choices=["analise", "edicao"])
    s.add_argument("--modo-agente", action="store_true", help="o agente de IA escolhe os momentos (sem API de LLM)")
    s.add_argument("--sem-llm", action="store_true", help="escolhe os momentos só pela pontuação")
    s.add_argument("--sem-painel", action="store_true")
    s.add_argument("--forcar", action="store_true", help="processa de novo uma live já processada")
    s.add_argument("--indice", type=int, help="reeditar: número do Short")
    s.add_argument("--gancho", help="reeditar: novo texto do gancho (use *palavra* para destacar)")
    s.add_argument("--inicio", type=float, help="reeditar: novo início do corte, em segundos da live")
    s.add_argument("--fim", type=float, help="reeditar: novo fim do corte, em segundos da live")
    s.add_argument("--trilha", help="reeditar: nome do arquivo da trilha ou 'nenhuma'")
    s.add_argument("--modelo", choices=["padrao", "direita", "centro"], help="reeditar: modelo visual do Short")
    s.add_argument("--layout", choices=["auto", "dividido", "moldura", "vertical"],
                   help="reeditar: auto (acha a câmera) | dividido (câmera em cima, jogo embaixo) | moldura | vertical")
    s.add_argument("--ate", choices=["ingestao", "analise"],
                   help="para depois desta etapa (para conferir e editar à mão antes de seguir)")
    s.add_argument("--opcoes", help='opções desta live em JSON, ex.: \'{"max_cortes_por_live": 3, "modelo": "centro"}\'')
    s.set_defaults(func=cmd_cortes)

    s = sub.add_parser("modelos", help="baixa os modelos locais (Kokoro e Whisper)")
    s.add_argument("acao", choices=["baixar"])
    s.add_argument("--kokoro", default="int8", choices=["int8", "completo"])
    s.add_argument("--whisper")
    s.add_argument("--sem-kokoro", action="store_true")
    s.add_argument("--sem-whisper", action="store_true")
    s.set_defaults(func=cmd_modelos)
    return p


def main(argv: list[str] | None = None) -> int:
    log.configurar()
    parser = construir_parser()
    args = parser.parse_args(argv)
    if args.comando == "canal" and args.acao == "criar" and not args.nome:
        parser.error("informe --nome para criar o canal")
    if args.comando == "canal" and args.acao == "mostrar" and not args.canal:
        parser.error("informe --canal")
    if args.comando == "automacao" and args.acao != "status" and not args.canal:
        parser.error("informe --canal")
    if args.comando == "produzir" and not (args.tema or args.roteiro_arquivo or args.roteiro_texto):
        parser.error("informe --tema, --roteiro-arquivo ou --roteiro-texto")
    try:
        return args.func(args)
    except KeyboardInterrupt:
        log.aviso("Interrompido pelo usuário.")
        return 130
    except Exception as exc:  # mensagens amigáveis para os erros esperados
        from esteira.modulos.m1_roteiro import TemaDuplicado

        from esteira.cortes.orquestrador import FonteNaoAutorizada, LiveEmAndamento, LiveRepetida

        if isinstance(exc, (FonteNaoAutorizada, LiveRepetida, LiveEmAndamento)):
            log.erro(str(exc))
            return SAIDA_DUPLICADO if isinstance(exc, LiveRepetida) else 5 if isinstance(exc, FonteNaoAutorizada) else 1
        if isinstance(exc, TemaDuplicado):
            log.erro(str(exc))
            print("  → Escolha outro tema ou use --forcar para produzir mesmo assim.")
            return SAIDA_DUPLICADO
        log.erro(f"{type(exc).__name__}: {exc}")
        if os.environ.get("ESTEIRA_DEBUG"):
            raise
        print("  (defina ESTEIRA_DEBUG=1 para ver o rastreamento completo)")
        return 1


if __name__ == "__main__":
    sys.exit(main())
