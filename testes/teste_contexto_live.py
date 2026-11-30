"""B08 — link para conferir o contexto do corte na live original."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_DADOS = tempfile.TemporaryDirectory(prefix="contexto_dados_")
os.environ.setdefault("PLATAFORMA_DADOS", _DADOS.name)

from esteira.cortes import fontes


class ContextoNaLive(unittest.TestCase):
    def test_link_por_plataforma(self):
        self.assertEqual(fontes.link_no_tempo("https://www.youtube.com/watch?v=abc", 125.7),
                         "https://www.youtube.com/watch?v=abc&t=125s")
        self.assertEqual(fontes.link_no_tempo("https://youtu.be/abc", 5), "https://youtu.be/abc?t=5s")
        self.assertEqual(fontes.link_no_tempo("https://www.twitch.tv/videos/123?filter=all", 3725),
                         "https://www.twitch.tv/videos/123?t=1h2m5s")
        self.assertEqual(fontes.link_no_tempo("https://kick.com/c/videos/x", 90), "https://kick.com/c/videos/x")
        self.assertEqual(fontes.link_no_tempo("https://youtube.com/watch?v=a", -10), "https://youtube.com/watch?v=a&t=0s")
        self.assertEqual(fontes.link_no_tempo("https://exemplo.invalid/x", 10), "")

    def test_resumo_soma_o_inicio_do_arquivo_e_a_margem(self):
        from painel import servidor
        shorts = [{"indice": 1, "inicio": 100.0}, {"indice": 2, "inicio": 5}, {"indice": 3, "inicio": None}]
        servidor._contexto_na_live(shorts, "https://www.youtube.com/watch?v=abc", {"arquivo_inicio": 3600})
        self.assertEqual(shorts[0]["contexto"], {"url": "https://www.youtube.com/watch?v=abc&t=3685s",
                                                 "a_partir_de": 3685.0, "inicio_na_live": 3700.0})
        self.assertEqual(shorts[1]["contexto"]["a_partir_de"], 3590.0)
        self.assertNotIn("contexto", shorts[2])
        sem_url = [{"indice": 1, "inicio": 1.0}]
        servidor._contexto_na_live(sem_url, "", {})
        self.assertNotIn("contexto", sem_url[0])


if __name__ == "__main__":
    unittest.main()
