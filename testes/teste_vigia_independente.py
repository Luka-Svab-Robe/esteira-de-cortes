"""Vigia sem painel: nenhum agendador do sistema nem YouTube real é acionado."""
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch, Mock
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teste_seguranca_publicacao import AmbientePublicacao
from esteira import automacao, util, vigia
from esteira.modulos import restricoes_youtube as r


class VigiaIndependente(AmbientePublicacao):
    def agendar(self):
        p = self.projeto(estado="agendado")
        p.atualizar_status(youtube={"shorts": [{"indice": 1, "id": "falso-1",
                                              "publicar_em": "2099-01-01T12:00:00+00:00"}]})
        return p

    def test_execucao_por_canal_consulta_sem_producao_nem_painel(self):
        self.agendar()
        with patch.object(vigia.Canal, "carregar", return_value=self.canal), \
             patch.object(automacao, "executar_worker", side_effect=AssertionError("vigia não produz")):
            resultados = vigia.ciclo(self.canal.id)
        self.assertEqual(resultados[0]["estado"], "ok")
        self.assertEqual(r.situacao(self.canal)["estado"], "ok")
        self.assertEqual(self.youtube.envios, [])

    def test_sem_agendado_nao_abre_conexao_remota(self):
        with patch.object(vigia.Canal, "carregar", return_value=self.canal), \
             patch.object(r, "conferir", side_effect=AssertionError("não há agendado")):
            self.assertEqual(vigia.ciclo(self.canal.id)[0]["estado"], "sem_agendados")

    def test_erro_local_de_um_canal_nao_esconde_falha_nem_impede_outro(self):
        self.agendar()
        def carregar(canal_id):
            if canal_id == "quebrado":
                raise ValueError("erro privado que não deve aparecer no relatório")
            return self.canal

        with patch.object(vigia.Canal, "listar", return_value=["quebrado", self.canal.id]), \
             patch.object(vigia.Canal, "carregar", side_effect=carregar):
            resultados = vigia.ciclo()
        self.assertEqual([r["estado"] for r in resultados], ["erro", "ok"])
        self.assertNotIn("erro privado", json.dumps(resultados))

    def test_agendamento_separado_em_tres_sistemas_sem_ativar_producao(self):
        automacao._salvar_estado(self.canal.id, ativo=False, horario="03:00")
        antes = automacao._estado()
        for sistema, metodo in (("Windows", "schtasks"), ("Linux", "systemd"), ("Darwin", "launchd")):
            with self.subTest(sistema=sistema), \
                 patch.object(vigia.Canal, "carregar", return_value=self.canal), \
                 patch.object(automacao.platform, "system", return_value=sistema), \
                 patch.object(automacao, "_systemd_usuario_disponivel", return_value=True), \
                 patch.object(automacao, "_systemd_dir", return_value=self.raiz / "systemd"), \
                 patch.object(automacao, "_plist", side_effect=lambda nome: self.raiz / f"{nome}.plist"), \
                 patch.object(automacao.os, "getuid", return_value=1001, create=True), \
                 patch.object(automacao.shutil, "which", return_value=None), \
                 patch.object(automacao.subprocess, "run", return_value=Mock(returncode=0)) as executar:
                resultado = vigia.ativar(self.canal.id)
                self.assertEqual(resultado["metodo"], metodo)
                comandos = [str(c.args[0]) for c in executar.call_args_list]
                self.assertTrue(any(f"vigia@{self.canal.id}" in c for c in comandos))
                script = Path(resultado["script"])
                self.assertIn("vigia executar", script.read_text(encoding="utf-8"))
                self.assertNotIn("worker --canal", script.read_text(encoding="utf-8"))
                if sistema == "Windows":
                    self.assertTrue(any("wscript" in c.lower() for c in comandos))
                    self.assertIn(" 0, True", script.with_suffix(".vbs").read_text(encoding="utf-8"))
                elif sistema == "Linux":
                    timer = (self.raiz / "systemd" / f"esteira-vigia@{self.canal.id}.timer").read_text()
                    self.assertIn("*:0/10", timer)
                    self.assertIn("Persistent=true", timer)
                else:
                    import plistlib
                    dados = plistlib.loads((self.raiz / f"vigia@{self.canal.id}.plist").read_bytes())
                    self.assertEqual(dados["StartInterval"], 600)
                self.assertEqual(automacao._estado(), antes)

    def test_falha_ao_instalar_agendamento_nao_declara_ativo(self):
        with patch.object(vigia.Canal, "carregar", return_value=self.canal), \
             patch.object(automacao.platform, "system", return_value="Windows"), \
             patch.object(automacao.subprocess, "run", side_effect=OSError("agendador indisponível")):
            with self.assertRaises(OSError):
                vigia.ativar(self.canal.id)
        self.assertFalse(util.ler_json(self.canal.pasta / "vigia_agendamento.json", {}).get("ativo"))

    def test_pausa_da_vigia_nao_desliga_producao_e_status_nao_consulta_api(self):
        automacao._salvar_estado(self.canal.id, ativo=True)
        with patch.object(vigia.Canal, "carregar", return_value=self.canal), \
             patch.object(automacao.platform, "system", return_value="Windows"), \
             patch.object(automacao.subprocess, "run", return_value=Mock(returncode=0)) as executar, \
             patch.object(r, "conferir", side_effect=AssertionError("status não consulta API")):
            vigia.ativar(self.canal.id)
            vigia.pausar(self.canal.id)
            resultado = vigia.status(self.canal.id)
        self.assertFalse(resultado[self.canal.id]["agendamento"]["ativo"])
        self.assertTrue(automacao._estado()[self.canal.id]["ativo"])
        self.assertTrue(all("vigia@teste" in str(c.args[0]) for c in executar.call_args_list))

    def test_comando_de_ciclo_retorna_erro_quando_consulta_falha(self):
        import io
        from contextlib import redirect_stdout
        with patch.dict("os.environ", {"ESTEIRA_SEM_VENV": "1"}):
            cli = runpy.run_path(str(Path(__file__).resolve().parents[1] / "esteira.py"))
        with patch.object(vigia, "ciclo", return_value=[{"canal": "teste", "estado": "erro", "erro": "OSError"}]), \
             redirect_stdout(io.StringIO()) as saida:
            codigo = cli["main"](["vigia", "executar", "--canal", "teste", "--json"])
        self.assertEqual(codigo, 1)
        self.assertEqual(json.loads(saida.getvalue())[0]["estado"], "erro")

    def test_json_do_comando_com_consulta_real_falsa_nao_mistura_logs(self):
        import io
        from contextlib import redirect_stdout, redirect_stderr
        self.agendar()
        with patch.dict("os.environ", {"ESTEIRA_SEM_VENV": "1"}):
            cli = runpy.run_path(str(Path(__file__).resolve().parents[1] / "esteira.py"))
        with patch.object(vigia.Canal, "carregar", return_value=self.canal), \
             redirect_stdout(io.StringIO()) as saida, redirect_stderr(io.StringIO()):
            codigo = cli["main"](["vigia", "executar", "--canal", "teste", "--json"])
        self.assertEqual(codigo, 0)
        self.assertEqual(json.loads(saida.getvalue())[0]["estado"], "ok")

    def test_pausar_launchd_remove_arquivo_para_nao_religar_no_login(self):
        plist = self.raiz / "vigia-teste.plist"
        plist.write_bytes(b"agendamento ficticio")
        util.salvar_json(self.canal.pasta / "vigia_agendamento.json", {"ativo": True, "metodo": "launchd", "nome_agendamento": "vigia@teste"})
        with patch.object(vigia.Canal, "carregar", return_value=self.canal), \
             patch.object(automacao, "_plist", return_value=plist), \
             patch.object(automacao.os, "getuid", return_value=1001, create=True), \
             patch.object(automacao.subprocess, "run", return_value=Mock(returncode=0)):
            vigia.pausar(self.canal.id)
        self.assertFalse(plist.exists())

    def test_nome_da_vigia_nao_substitui_worker_de_outro_canal(self):
        from esteira.canal import Canal
        outra_pasta = self.raiz / "canais/vigia-teste"
        outra_pasta.mkdir(parents=True)
        outro = Canal("vigia-teste", outra_pasta, self.canal.cfg)
        def carregar(nome):
            return outro if nome == outro.id else self.canal
        for sistema in ("Windows", "Linux", "Darwin"):
            with self.subTest(sistema=sistema), \
                 patch.object(vigia.Canal, "carregar", side_effect=carregar), \
                 patch.object(automacao.platform, "system", return_value=sistema), \
                 patch.object(automacao, "_systemd_usuario_disponivel", return_value=True), \
                 patch.object(automacao, "_systemd_dir", return_value=self.raiz / "systemd"), \
                 patch.object(automacao, "_plist", side_effect=lambda nome: self.raiz / f"{nome}.plist"), \
                 patch.object(automacao.os, "getuid", return_value=1001, create=True), \
                 patch.object(automacao.shutil, "which", return_value=None), \
                 patch.object(automacao.subprocess, "run", return_value=Mock(returncode=0)) as executar:
                automacao.ativar(outro.id)
                if sistema == "Windows":
                    comando = executar.call_args.args[0]
                    nome_producao = comando[comando.index("/TN") + 1]
                elif sistema == "Linux":
                    arquivo = self.raiz / "systemd" / "esteira-vigia-teste.service"
                    antes = arquivo.read_bytes()
                else:
                    arquivo = self.raiz / "vigia-teste.plist"
                    antes = arquivo.read_bytes()
                vigia.ativar(self.canal.id)
                if sistema == "Windows":
                    comando = executar.call_args.args[0]
                    self.assertNotEqual(nome_producao, comando[comando.index("/TN") + 1])
                else:
                    self.assertEqual(arquivo.read_bytes(), antes, "vigia sobrescreveu o agendamento da produção")

    def test_configuracao_antiga_ambigua_nao_altera_tarefa_do_sistema(self):
        util.salvar_json(self.canal.pasta / "vigia_agendamento.json", {"ativo": True, "metodo": "schtasks"})
        with patch.object(vigia.Canal, "carregar", return_value=self.canal), \
             patch.object(automacao.subprocess, "run", side_effect=AssertionError("tarefa ambígua não pode ser alterada")):
            for operacao in (vigia.ativar, vigia.pausar):
                with self.assertRaisesRegex(ValueError, "antigo|outro canal"):
                    operacao(self.canal.id)
        self.assertTrue(util.ler_json(self.canal.pasta / "vigia_agendamento.json")["ativo"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
