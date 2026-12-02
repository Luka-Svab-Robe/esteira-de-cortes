"""B01 — diagnóstico e reconfirmação assistida de fontes antigas (offline, dados sintéticos)."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_DADOS = tempfile.TemporaryDirectory(prefix="fontes_dados_")
os.environ.setdefault("PLATAFORMA_DADOS", _DADOS.name)  # o painel importado aqui nunca usa o banco real de contas

from esteira.cortes import fontes


def info_kick(login="criador", identificador="123", nome="Criador"):
    url = f"https://kick.com/{login}"
    return {"channel_id": identificador, "uploader_id": login, "channel": nome, "channel_url": url, "webpage_url": url}


class Reconfirmacao(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="fontes_reconf_")
        self.addCleanup(tmp.cleanup)
        self.canal = SimpleNamespace(pasta=Path(tmp.name), id="teste")

    def salvar(self, *lista):
        fontes.salvar(self.canal, list(lista))

    def situacoes(self):
        return {f.url: s for f, s in fontes.verificar(self.canal)}

    def test_cadastro_novo_fica_ok(self):
        fontes.adicionar(self.canal, "https://kick.com/criador", "autorizado", autorizacao="e-mail", info=info_kick())
        self.assertEqual(self.situacoes()["https://kick.com/criador"]["estado"], "ok")

    def test_legado_so_com_nome_pede_reconfirmacao(self):
        self.salvar(fontes.Fonte("Nome", "https://youtube.com/watch?v=x", "youtube", ids=["nome comum"]))
        sit = self.situacoes()["https://youtube.com/watch?v=x"]
        self.assertEqual((sit["estado"], sit["motivo"]), ("reconfirmar", "sem_identidade"))

    def test_ids_conflitantes_e_duplicadas(self):
        self.salvar(fontes.Fonte("A", "https://kick.com/a", "kick", ids=["111", "222"]),
                    fontes.Fonte("B", "https://kick.com/b", "kick", ids=["kick:id:333"]),
                    fontes.Fonte("C", "https://kick.com/c", "kick", ids=["kick:id:333"]))
        sit = self.situacoes()
        self.assertEqual(sit["https://kick.com/a"]["motivo"], "ids_conflitantes")
        self.assertEqual(sit["https://kick.com/b"]["motivo"], "duplicada")
        self.assertEqual(sit["https://kick.com/c"]["motivo"], "duplicada")

    def test_nomes_ignorados_e_so_endereco_sao_atencao(self):
        self.salvar(fontes.Fonte("A", "https://kick.com/a", "kick", ids=["kick:id:1", "Nome Antigo"]),
                    fontes.Fonte("B", "https://twitch.tv/b", "twitch", ids=[]))
        sit = self.situacoes()
        self.assertEqual((sit["https://kick.com/a"]["estado"], sit["https://kick.com/a"]["motivo"]),
                         ("atencao", "nomes_ignorados"))
        self.assertEqual(sit["https://twitch.tv/b"]["motivo"], "so_endereco")

    def test_proposta_nao_grava_e_confirmacao_preserva_autorizacao(self):
        antiga = fontes.Fonte("Criador", "https://kick.com/criador", "kick", tipo="autorizado",
                              autorizacao="Programa oficial", credito="Live do Criador", monitorar=False,
                              ids=["111", "222"])
        self.salvar(antiga)
        antes = (self.canal.pasta / "fontes.yaml").read_bytes()
        proposta = fontes.propor_reconfirmacao(self.canal, "kick.com/criador", info=info_kick())
        self.assertEqual((self.canal.pasta / "fontes.yaml").read_bytes(), antes)
        self.assertIn("kick:id:123", proposta["ids_novos"])
        f = fontes.confirmar_reconfirmacao(self.canal, "kick.com/criador", proposta["codigo"],
                                           responsavel="editor", info=info_kick())
        self.assertEqual((f.autorizacao, f.tipo, f.credito, f.monitorar),
                         ("Programa oficial", "autorizado", "Live do Criador", False))
        self.assertEqual(f.reconfirmacao["ids_anteriores"], ["111", "222"])
        self.assertEqual(f.reconfirmacao["por"], "editor")
        recarregada = fontes.carregar(self.canal)[0]
        self.assertEqual(recarregada.ids, proposta["ids_novos"])
        self.assertIsNotNone(fontes.localizar(self.canal, {
            "channel_id": "123", "webpage_url": "https://kick.com/criador/videos/abc"}))
        self.assertEqual(self.situacoes()["https://kick.com/criador"]["estado"], "ok")

    def test_canal_mudou_entre_consulta_e_confirmacao(self):
        self.salvar(fontes.Fonte("Criador", "https://kick.com/criador", "kick", ids=["nome"]))
        proposta = fontes.propor_reconfirmacao(self.canal, "https://kick.com/criador", info=info_kick())
        antes = (self.canal.pasta / "fontes.yaml").read_bytes()
        with self.assertRaisesRegex(ValueError, "mudaram"):
            fontes.confirmar_reconfirmacao(self.canal, "https://kick.com/criador", proposta["codigo"],
                                           info=info_kick(identificador="999", nome="Outra pessoa"))
        with self.assertRaisesRegex(ValueError, "mudaram"):
            fontes.confirmar_reconfirmacao(self.canal, "https://kick.com/criador", "", info=info_kick())
        self.assertEqual((self.canal.pasta / "fontes.yaml").read_bytes(), antes)

    def test_recusa_identidade_de_outra_fonte_e_outra_plataforma(self):
        self.salvar(fontes.Fonte("Antiga", "https://kick.com/antiga", "kick", ids=["nome"]),
                    fontes.Fonte("Outra", "https://kick.com/criador", "kick", ids=["kick:id:123"]))
        with self.assertRaisesRegex(ValueError, "já está cadastrado"):
            fontes.propor_reconfirmacao(self.canal, "https://kick.com/antiga", info=info_kick())
        with self.assertRaisesRegex(ValueError, "plataforma"):
            fontes.propor_reconfirmacao(self.canal, "https://kick.com/antiga", info={
                "channel_id": "5", "webpage_url": "https://twitch.tv/x"})
        with self.assertRaisesRegex(ValueError, "não está cadastrada"):
            fontes.propor_reconfirmacao(self.canal, "https://kick.com/nenhuma", info=info_kick())

    def test_yaml_antigo_sem_campo_novo_carrega(self):
        (self.canal.pasta / "fontes.yaml").write_text(
            "fontes:\n- nome: X\n  url: https://kick.com/x\n  plataforma: kick\n  ids: ['7']\n", encoding="utf-8")
        f = fontes.carregar(self.canal)[0]
        self.assertEqual(f.reconfirmacao, {})


class RotasPainel(unittest.TestCase):
    """As rotas da aba Canais: situação no painel, consulta sem gravar e confirmação explícita."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="fontes_rotas_")
        self.addCleanup(tmp.cleanup)
        self.canal = SimpleNamespace(pasta=Path(tmp.name), id="teste")
        fontes.salvar(self.canal, [fontes.Fonte("Criador", "https://kick.com/criador", "kick",
                                               autorizacao="e-mail", ids=["nome antigo"])])
        from unittest.mock import patch

        from painel import servidor
        self.servidor = servidor
        for alvo in (patch.object(servidor, "_canal_cortes", return_value=self.canal),
                     patch("esteira.cortes.ingestao.info_canal", return_value=info_kick())):
            alvo.start()
            self.addCleanup(alvo.stop)

    def test_consulta_nao_grava_e_confirmacao_exige_marcar_mesmo_criador(self):
        from fastapi import HTTPException

        antes = (self.canal.pasta / "fontes.yaml").read_bytes()
        r = self.servidor.consultar_reconfirmacao({"canal": "teste", "url": "https://kick.com/criador"})
        self.assertNotIn("autorizacao", r["proposta"])
        self.assertEqual((self.canal.pasta / "fontes.yaml").read_bytes(), antes)
        with self.assertRaises(HTTPException) as erro:
            self.servidor.confirmar_reconfirmacao({"canal": "teste", "url": "https://kick.com/criador",
                                                   "codigo": r["proposta"]["codigo"]})
        self.assertEqual(erro.exception.status_code, 400)
        self.assertEqual((self.canal.pasta / "fontes.yaml").read_bytes(), antes)
        with self.assertRaises(HTTPException):
            self.servidor.confirmar_reconfirmacao({"canal": "teste", "url": "https://kick.com/criador",
                                                   "codigo": "errado", "mesmo_criador": True})
        ok = self.servidor.confirmar_reconfirmacao({"canal": "teste", "url": "https://kick.com/criador",
                                                    "codigo": r["proposta"]["codigo"], "mesmo_criador": True})
        self.assertTrue(ok["ok"])
        f = fontes.carregar(self.canal)[0]
        self.assertEqual((f.autorizacao, f.ids), ("e-mail", r["proposta"]["ids_novos"]))

    def test_erro_de_leitura_vira_mensagem(self):
        from unittest.mock import patch

        from fastapi import HTTPException
        with patch("esteira.cortes.ingestao.info_canal", return_value={"channel": "Só nome"}):
            with self.assertRaises(HTTPException) as erro:
                self.servidor.consultar_reconfirmacao({"canal": "teste", "url": "https://kick.com/criador"})
        self.assertIn("mensagem", erro.exception.detail)


if __name__ == "__main__":
    unittest.main()
