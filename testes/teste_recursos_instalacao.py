"""Regressões offline para recursos no Windows e falhas de instalação.

Uso: .venv/Scripts/python.exe testes/teste_recursos_instalacao.py
Somente bancos/logs temporários; preparação e comandos externos são simulados.
"""
from __future__ import annotations

import io
import sqlite3
import sys
import tempfile
import threading
import unittest
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import instalar
from esteira import log
from esteira.historico import Historico
from painel import contas


class Recursos(unittest.TestCase):
    def test_contas_fecha_conexao_se_configuracao_do_banco_falha(self):
        class FalhaPragma(sqlite3.Connection):
            def execute(self, sql, *args, **kwargs):
                if sql == "PRAGMA foreign_keys=ON":
                    raise sqlite3.OperationalError("configuração falhou")
                return super().execute(sql, *args, **kwargs)

        con = sqlite3.connect(":memory:", factory=FalhaPragma)
        with tempfile.TemporaryDirectory() as tmp, patch.object(contas, "PASTA_DADOS", Path(tmp)), \
                patch.object(contas.sqlite3, "connect", return_value=con):
            with self.assertRaisesRegex(sqlite3.OperationalError, "configuração falhou"):
                with contas._con():
                    self.fail("não deveria chegar ao uso do banco")
            with self.assertRaises(sqlite3.ProgrammingError):
                con.execute("SELECT 1")

    def test_contas_fecha_conexao_ao_sair_inclusive_com_erro(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(contas, "PASTA_DADOS", Path(tmp)), \
                patch.object(contas, "BANCO", Path(tmp) / "contas.db"):
            for falhar in (False, True):
                with self.subTest(falhar=falhar):
                    try:
                        with contas._con() as con:
                            con.execute("CREATE TABLE IF NOT EXISTS teste (n INTEGER)")
                            if falhar:
                                raise ValueError("erro original")
                    except ValueError as exc:
                        self.assertEqual(str(exc), "erro original")
                    with self.assertRaises(sqlite3.ProgrammingError):
                        con.execute("SELECT 1")

    def test_historico_fecha_conexao_e_preserva_commit_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            historico = Historico(Path(tmp) / "historico.db")
            historico.registrar("Teste", "projeto")
            self.assertEqual(len(historico.listar()), 1)
            try:
                with historico._con() as con:
                    con.execute("DELETE FROM videos")
                    raise ValueError("desfazer")
            except ValueError:
                pass
            self.assertEqual(len(historico.listar()), 1)
            with self.assertRaises(sqlite3.ProgrammingError):
                con.execute("SELECT 1")

    def test_log_libera_arquivo_e_troca_projeto_sem_acumular(self):
        with tempfile.TemporaryDirectory() as tmp:
            primeiro, segundo = Path(tmp) / "p1.log", Path(tmp) / "p2.log"
            try:
                log.anexar_arquivo(primeiro)
                log.info("somente primeiro")
                primeiro.rename(Path(tmp) / "primeiro_encerrado.log")
                log.anexar_arquivo(segundo)
                log.info("somente segundo")
                self.assertFalse(primeiro.exists(), "log encerrado não deve receber novas mensagens")
                self.assertIn("somente segundo", segundo.read_text(encoding="utf-8"))
                caminhos = {str(primeiro.resolve()), str(segundo.resolve())}
                self.assertEqual(sum(chave in caminhos for chave in log._arquivos), 1)
            finally:
                log.remover_arquivo(primeiro)
                log.remover_arquivo(segundo)

    def test_log_threads_preservam_arquivo_do_job_ativo(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho = Path(tmp) / "compartilhado.log"
            pronto, continuar = threading.Event(), threading.Event()
            erros = []

            def job():
                try:
                    log.anexar_arquivo(caminho)
                    pronto.set()
                    if not continuar.wait(5):
                        raise AssertionError("thread não liberada")
                    log.info("job ainda ativo")
                except BaseException as exc:
                    erros.append(exc)
                finally:
                    log.remover_arquivo(caminho)

            thread = threading.Thread(target=job)
            thread.start()
            try:
                self.assertTrue(pronto.wait(5))
                log.anexar_arquivo(caminho)
                log.remover_arquivo(caminho)
            finally:
                continuar.set()
                thread.join(5)
            self.assertFalse(thread.is_alive())
            self.assertEqual(erros, [])
            self.assertIn("job ainda ativo", caminho.read_text(encoding="utf-8"))

    def test_logs_de_threads_diferentes_nao_misturam_projetos(self):
        with tempfile.TemporaryDirectory() as tmp:
            principal, secundario = Path(tmp) / "principal.log", Path(tmp) / "secundario.log"
            barreira = threading.Barrier(2, timeout=5)
            erros = []

            def job():
                try:
                    log.anexar_arquivo(secundario)
                    barreira.wait()
                    log.info("mensagem do secundario")
                    barreira.wait()
                except BaseException as exc:
                    erros.append(exc)
                finally:
                    log.remover_arquivo(secundario)

            log.anexar_arquivo(principal)
            thread = threading.Thread(target=job)
            thread.start()
            try:
                barreira.wait()
                log.info("mensagem do principal")
                barreira.wait()
                thread.join(5)
                self.assertEqual(erros, [])
                self.assertNotIn("mensagem do secundario", principal.read_text(encoding="utf-8"))
                self.assertNotIn("mensagem do principal", secundario.read_text(encoding="utf-8"))
            finally:
                thread.join(5)
                log.remover_arquivo(principal)

    def test_log_remove_assinatura_de_thread_encerrada_ao_iniciar_proximo_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            antigo, atual = Path(tmp) / "encerrado.log", Path(tmp) / "atual.log"
            thread = threading.Thread(target=log.anexar_arquivo, args=(antigo,))
            thread.start()
            thread.join(5)
            self.assertFalse(thread.is_alive())
            try:
                log.anexar_arquivo(atual)
                self.assertNotIn(str(antigo.resolve()), log._arquivos)
                log.info("novo job")
                self.assertIn("novo job", atual.read_text(encoding="utf-8"))
            finally:
                log.remover_arquivo(atual)


class Instalacao(unittest.TestCase):
    def _instalar_simulado(self, resultado):
        saida = io.StringIO()
        with ExitStack() as pilha:
            pilha.enter_context(patch.object(sys, "argv", ["instalar.py", "--sem-modelos"]))
            for nome in ("garantir_python_compativel", "criar_venv", "instalar_dependencias",
                         "garantir_ffmpeg", "baixar_fontes", "criar_env", "baixar_modelos"):
                pilha.enter_context(patch.object(instalar, nome))
            pilha.enter_context(patch.object(instalar, "rodar", return_value=resultado))
            with redirect_stdout(saida):
                try:
                    retorno = instalar.main()
                except SystemExit as exc:
                    retorno = exc.code
        return retorno, saida.getvalue()

    def test_diagnostico_critico_impede_mensagem_de_sucesso(self):
        codigo, saida = self._instalar_simulado(2)
        self.assertIsInstance(codigo, int)
        self.assertNotEqual(codigo, 0)
        self.assertNotIn("Pronto!", saida)

    def test_instalacao_sem_falha_retorna_zero(self):
        codigo, saida = self._instalar_simulado(0)
        self.assertEqual(codigo, 0)
        self.assertIn("Pronto!", saida)

    def test_nsis_preparo_falhou_aborta_antes_dos_atalhos(self):
        # Executor limitado do fluxo NSIS posterior ao preparo: segue saltos reais
        # e observa se o instalador chega a criar atalhos ou termina com Abort.
        texto = (RAIZ / "instalador/windows/esteira.nsi").read_text(encoding="utf-8")
        secao = texto.split('Section "Programa"', 1)[1].split("SectionEnd", 1)[0]
        linhas = [l.strip() for l in secao.splitlines() if l.strip() and not l.strip().startswith(";")]
        rotulos = {l[:-1]: i for i, l in enumerate(linhas) if l.endswith(":")}

        def executar(codigo):
            i = linhas.index("Pop $0") + 1
            operacoes = []
            for _ in range(len(linhas) * 2):
                if i >= len(linhas):
                    break
                linha = linhas[i]
                operacoes.append(linha.split()[0])
                if linha.startswith('StrCmp $0 "0" '):
                    if codigo == "0":
                        i = rotulos[linha.split()[3]]
                        continue
                if linha.startswith("Abort"):
                    break
                i += 1
            return operacoes

        falha = executar("1")
        self.assertIn("Abort", falha)
        self.assertIn("SetErrorLevel", falha)
        self.assertNotIn("CreateShortcut", falha)
        self.assertIn("CreateShortcut", executar("0"))



class FFmpegDoWinget(unittest.TestCase):
    """Logo depois do winget, o PATH do terminal ainda não tem o FFmpeg: o atalho dele precisa ser achado."""

    def test_acha_o_atalho_do_winget_fora_do_path(self):
        from esteira import config, ffmpeg

        with tempfile.TemporaryDirectory() as tmp, patch.object(config, "RAIZ", Path(tmp) / "esteira"):
            links = Path(tmp) / "Microsoft" / "WinGet" / "Links"
            links.mkdir(parents=True)
            (links / "ffmpeg.exe").write_bytes(b"")
            with patch.object(ffmpeg.platform, "system", return_value="Windows"),                  patch.dict("os.environ", {"LOCALAPPDATA": tmp}):
                self.assertEqual(ffmpeg._portatil("ffmpeg"), str(links / "ffmpeg.exe"))
                self.assertIsNone(ffmpeg._portatil("ffprobe"))
            with patch.object(ffmpeg.platform, "system", return_value="Linux"),                  patch.dict("os.environ", {"LOCALAPPDATA": tmp}):
                self.assertIsNone(ffmpeg._portatil("ffmpeg"))

    def test_instalador_poe_o_atalho_no_path_do_diagnostico(self):
        import os
        import instalar

        with tempfile.TemporaryDirectory() as tmp:
            links = Path(tmp) / "Microsoft" / "WinGet" / "Links"
            links.mkdir(parents=True)
            (links / "ffmpeg.exe").write_bytes(b"")
            chamadas = []
            with patch.object(instalar, "SISTEMA", "Windows"),                  patch.object(instalar.shutil, "which", side_effect=lambda n: "winget" if n == "winget" else None),                  patch.object(instalar, "rodar", side_effect=lambda c, **k: chamadas.append(c) or 0),                  patch.dict("os.environ", {"LOCALAPPDATA": tmp, "PATH": "C:\antigo"}),                  redirect_stdout(io.StringIO()) as saida:
                instalar.garantir_ffmpeg()
                self.assertTrue(os.environ["PATH"].startswith(str(links)))
            self.assertEqual(chamadas[0][:4], ["winget", "install", "--id", "Gyan.FFmpeg"])
            self.assertNotIn("Feche e reabra", saida.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
