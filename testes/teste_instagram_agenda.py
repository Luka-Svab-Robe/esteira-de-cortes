"""Rotas da agenda com propriedade e arquivos temporários."""
import copy
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from esteira.canal import Canal, PADRAO


class AgendaInstagram(unittest.TestCase):
    def setUp(self):
        from painel import rotas_instagram_agenda as rotas
        self.rotas = rotas
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pasta = Path(self.tmp.name)
        self.canal = Canal("ana", self.pasta, copy.deepcopy(PADRAO))
        self.canal.cfg["editorial"]["tipo_canal"] = "cortes"
        self.arquivo = self.pasta / "identidade.yaml"
        self.arquivo.write_text('nome: Ana\n# manter comentário\npublicacao:\n  horarios_shorts: ["19:00"]\n', encoding="utf-8")
        def obter(nome):
            if nome != "ana":
                raise HTTPException(404, "Canal não encontrado")
            return self.canal
        p = patch.object(rotas, "_srv", return_value=SimpleNamespace(_canal_cortes=obter))
        p.start()
        self.addCleanup(p.stop)
        app = FastAPI()
        app.include_router(rotas.router)
        self.api = TestClient(app)
        self.addCleanup(self.api.close)

    def test_salvar_agenda_nao_altera_youtube_e_preserva_comentarios(self):
        r = self.api.put("/api/canais/ana/instagram/agenda", json={"horarios": ["21:30"], "dias": ["seg", "qua"], "fuso": "America/Sao_Paulo"})
        self.assertEqual(r.status_code, 200, r.text)
        texto = self.arquivo.read_text(encoding="utf-8")
        self.assertIn('# manter comentário', texto)
        import yaml
        dados = yaml.safe_load(texto)
        self.assertEqual(dados["publicacao"]["horarios_shorts"], ["19:00"])
        self.assertEqual(dados["instagram"]["horarios"], ["21:30"])
        self.assertEqual(dados["instagram"]["dias"], ["seg", "qua"])

    def test_agenda_de_outro_usuario_nao_pode_ser_lida_ou_alterada(self):
        self.assertEqual(self.api.get("/api/canais/bia/instagram/agenda").status_code, 404)
        self.assertEqual(self.api.put("/api/canais/bia/instagram/agenda", json={"horarios": ["20:00"], "dias": ["seg"]}).status_code, 404)

    def test_agenda_invalida_nao_muda_arquivo(self):
        antes = self.arquivo.read_bytes()
        for dados in ({"horarios": ["99:00"], "dias": ["seg"]}, {"horarios": ["20:00"], "dias": []},
                      {"horarios": ["20:00"], "dias": ["xxx"]},
                      {"horarios": ["20:00"], "dias": ["seg"], "fuso": "inexistente"}):
            r = self.api.put("/api/canais/ana/instagram/agenda", json=dados)
            self.assertEqual(r.status_code, 400, r.text)
        self.assertEqual(self.arquivo.read_bytes(), antes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
