"""B04 — ligar/desligar a vigia com o painel fechado pela aba Agendados (agendador substituído)."""
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import HTTPException

from esteira import util, vigia
from esteira.trava_publicacao import CanalOcupado
from painel import rotas_agenda


class VigiaPeloPainel(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="vigia_painel_")
        self.addCleanup(tmp.cleanup)
        self.canal = SimpleNamespace(id="teste", pasta=Path(tmp.name))
        p = patch.object(rotas_agenda, "_srv", return_value=SimpleNamespace(_canal_cortes=lambda c: self.canal))
        p.start()
        self.addCleanup(p.stop)

    def test_ativar_e_desligar_refletem_o_registro(self):
        def ativar(canal_id):
            util.salvar_json(self.canal.pasta / "vigia_agendamento.json", {"ativo": True, "intervalo_minutos": 10})

        def pausar(canal_id):
            util.salvar_json(self.canal.pasta / "vigia_agendamento.json", {"ativo": False})

        self.assertFalse(rotas_agenda._vigia_independente(self.canal)["ativa"])
        with patch.object(vigia, "ativar", ativar), patch.object(vigia, "pausar", pausar):
            r = rotas_agenda.alternar_vigia("teste", rotas_agenda.AlternarVigia(ativa=True))
            self.assertTrue(r["vigia_independente"]["ativa"])
            r = rotas_agenda.alternar_vigia("teste", rotas_agenda.AlternarVigia(ativa=False))
            self.assertFalse(r["vigia_independente"]["ativa"])

    def test_erros_viram_mensagens_sem_detalhe_do_sistema(self):
        casos = ((CanalOcupado("ocupado"), 409), (ValueError("Confira o agendador antes de substituí-lo."), 409),
                 (subprocess.CalledProcessError(1, ["schtasks", "segredo-local"]), 502))
        for erro, codigo in casos:
            with self.subTest(type(erro).__name__), patch.object(vigia, "ativar", side_effect=erro):
                with self.assertRaises(HTTPException) as falha:
                    rotas_agenda.alternar_vigia("teste", rotas_agenda.AlternarVigia(ativa=True))
                self.assertEqual(falha.exception.status_code, codigo)
                self.assertNotIn("segredo", str(falha.exception.detail))

    def test_registro_invalido_nao_quebra_a_agenda(self):
        (self.canal.pasta / "vigia_agendamento.json").write_text("[1, 2]", encoding="utf-8")
        self.assertFalse(rotas_agenda._vigia_independente(self.canal)["ativa"])

    def test_exige_booleano_estrito(self):
        from pydantic import ValidationError
        with self.assertRaises(ValidationError):
            rotas_agenda.AlternarVigia(ativa="sim")


if __name__ == "__main__":
    unittest.main()
