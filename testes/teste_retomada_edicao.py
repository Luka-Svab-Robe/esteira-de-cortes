"""Retomada e publicação parcial: somente arquivos e renderizador sintéticos."""
import copy
import sys
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from esteira import util
from esteira.projeto import Projeto
from esteira.cortes import orquestrador as orq, edicao


class RetomadaEdicao(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.p = Projeto(root / "canal" / "live")
        self.p.p("fonte").mkdir(parents=True)
        self.p.p("fonte", "fonte.mp4").write_bytes(b"fonte sintetica")
        self.canal = SimpleNamespace(id="canal", pasta=root / "canal_cfg",
            cfg={"cortes": {"gerar_trilhas": False}}, editorial={"chamada_final": ""},
            pasta_trilhas=root / "trilhas")
        self.canal.pasta.mkdir()
        self.p.salvar_status({"estado": "erro", "fonte": {"nome":"Fonte", "url":"https://twitch.tv/teste",
            "plataforma":"twitch", "tipo":"proprio"}, "live":{"titulo":"Teste", "url":"https://twitch.tv/videos/1"},
            "etapas": {}, "youtube": {}})
        self.cortes = [{"indice":n,"inicio":n*100,"fim":n*100+30,"gancho":f"Gancho {n}",
            "titulo":f"Titulo {n}","descricao":"Descricao","tags":[]} for n in range(1,4)]
        self.p.salvar("analise/cortes.json", self.cortes)
        self.calls = []
        self.falhar_indice = 3

    def tearDown(self):
        self.tmp.cleanup()

    def render(self, projeto, canal, corte, *args):
        n = corte["indice"]
        self.calls.append(n)
        if n == self.falhar_indice:
            raise RuntimeError("falha sintetica no terceiro corte")
        arquivo = projeto.p("shorts", f"corte_{n}.mp4")
        arquivo.parent.mkdir(exist_ok=True)
        arquivo.write_bytes(f"resultado {n}: {corte['gancho']}".encode())
        return {**corte,"arquivo":f"shorts/corte_{n}.mp4","duracao":30,"trilha":"nenhuma"}

    def executar(self):
        with patch.object(orq, "Navegador", return_value=nullcontext(None)), \
             patch.object(orq.edicao, "renderizar", side_effect=self.render):
            return orq.editar(self.p, self.canal)

    def test_falha_preserva_concluidos_e_retoma_somente_restante(self):
        with self.assertRaisesRegex(RuntimeError, "terceiro"):
            self.executar()
        self.assertEqual(len(self.p.ler("shorts/shorts.json", [])), 2)
        antes = self.p.p("shorts", "corte_1.mp4").read_bytes()
        self.falhar_indice = None
        self.calls.clear()
        self.executar()
        self.assertEqual(self.calls, [3])
        self.assertEqual(self.p.p("shorts", "corte_1.mp4").read_bytes(), antes)
        self.calls.clear()
        cortes = self.p.ler("analise/cortes.json")
        cortes[1]["gancho"] = "Novo gancho"
        self.p.salvar("analise/cortes.json", cortes)
        self.executar()
        self.assertEqual(self.calls, [2])

    def test_metricas_registram_falha_retomada_e_reaproveitamento(self):
        with self.assertRaisesRegex(RuntimeError, "terceiro"):
            self.executar()
        self.falhar_indice = None
        self.executar()
        from esteira import util

        registros = [util.ler_json(p) for p in self.p.p("metricas").glob("*.json")]
        etapas = [r for r in registros if r["tipo"] == "etapa"]
        self.assertCountEqual([r["estado"] for r in etapas], ["falhou", "concluida"])
        cortes = [r for r in registros if r["tipo"] == "corte"]
        self.assertEqual(len(cortes), 6)
        self.assertEqual(sum(bool(r.get("reaproveitado")) for r in cortes), 2)
        self.assertEqual(sum(r["estado"] == "falhou" for r in cortes), 1)
        self.assertGreater(sum(r.get("saida_bytes", 0) for r in cortes), 0)

    def test_saida_invalida_nao_substitui_video_anterior(self):
        antigo = self.p.p("shorts", "corte_1.mp4")
        antigo.parent.mkdir()
        antigo.write_bytes(b"video anterior")
        novo = antigo.with_suffix(".tmp.mp4")
        novo.write_bytes(b"video incompleto")
        with patch.object(edicao.ffmpeg, "info_midia", return_value={"duracao":1,"tem_audio":True}):
            with self.assertRaises(ValueError):
                edicao.concluir_video(novo, antigo, 30)
        self.assertEqual(antigo.read_bytes(), b"video anterior")

    def test_falha_em_nova_edicao_preserva_manifesto_dos_outros_shorts(self):
        self.falhar_indice = None
        self.executar()
        antes = self.p.p("shorts", "corte_2.mp4").read_bytes()
        cortes = self.p.ler("analise/cortes.json")
        cortes[1]["gancho"] = "Gancho solicitado depois da primeira edição"
        self.p.salvar("analise/cortes.json", cortes)
        self.falhar_indice = 2
        with self.assertRaisesRegex(RuntimeError, "terceiro"):
            self.executar()
        manifesto = {s["indice"]: s for s in self.p.ler("shorts/shorts.json")}
        self.assertEqual(set(manifesto), {1, 2, 3})
        self.assertTrue(manifesto[2]["versao_anterior"])
        self.assertEqual(self.p.p("shorts", "corte_2.mp4").read_bytes(), antes)
        self.assertFalse(manifesto[1]["versao_anterior"])

    def test_opcoes_da_live_e_legenda_manual_invalidam_cache(self):
        self.falhar_indice = None
        self.executar()
        self.calls.clear()
        self.p.atualizar_status(opcoes={"modelo": "centro", "layout": "vertical"})
        self.executar()
        self.assertEqual(self.calls, [1, 2, 3])
        self.calls.clear()
        cortes = self.p.ler("analise/cortes.json")
        cortes[0]["legenda_editada"] = True
        self.p.salvar("analise/cortes.json", cortes)
        self.executar()
        self.assertEqual(self.calls, [1])

    def test_projeto_parcialmente_enviado_nao_pode_ser_refeito(self):
        self.p.atualizar_status(estado="erro_publicacao", youtube={"shorts":[{"indice":1,"id":"id-sintetico"}]})
        with self.assertRaisesRegex(ValueError, "cancele"):
            self.executar()
        self.assertEqual(self.calls, [])

    def test_retraducao_substitui_texto_automatico_pendente(self):
        self.p.salvar("shorts/shorts.json", [{"indice": 1, "editorial": {"traducao_textos": "pendente"}}])
        self.p.salvar("metadados.json", {"shorts": [{"indice": 1, "titulo": "English title", "descricao": "English description"}]})
        resultado = {**self.cortes[0], "arquivo": "shorts/corte_1.mp4", "duracao": 30,
                     "titulo": "Título traduzido", "descricao": "Descrição traduzida", "gancho": "Gancho traduzido",
                     "editorial": {"traducao_textos": "concluida", "pendencias": []}}
        with patch.object(orq.Canal, "carregar", return_value=self.canal), \
             patch.object(orq, "Navegador", return_value=nullcontext(None)), \
             patch.object(orq.edicao, "renderizar", return_value=resultado):
            orq.reeditar_corte(self.p, 1)
        self.assertNotIn(str(self.p.p("logs", "execucao.log").resolve()), orq.log._arquivos)
        titulo = self.p.ler("metadados.json")["shorts"][0]["titulo"]
        self.assertTrue(titulo.startswith("Título traduzido"))
        self.assertNotIn("English", titulo)


if __name__ == "__main__":
    unittest.main()
