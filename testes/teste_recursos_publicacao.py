"""O upload precisa liberar o arquivo mesmo se a integração falhar."""
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from esteira.modulos import m6_publicacao as m6


class RecursosPublicacao(unittest.TestCase):
    def test_arquivo_liberado_apos_sucesso_e_falha(self):
        for falhar in (False, True):
            with self.subTest(falhar=falhar), tempfile.TemporaryDirectory() as tmp:
                arquivo = Path(tmp) / "sintetico.mp4"
                arquivo.write_bytes(b"video sintetico")
                yt = Mock()
                yt.videos.return_value = yt
                yt.insert.return_value.next_chunk.return_value = (None, {"id": "sintetico"})
                if falhar:
                    yt.insert.side_effect = ValueError("erro deliberado")
                try:
                    if falhar:
                        with self.assertRaisesRegex(ValueError, "deliberado"):
                            m6._enviar_video(yt, arquivo, {}, "Teste")
                    else:
                        self.assertEqual(m6._enviar_video(yt, arquivo, {}, "Teste"), "sintetico")
                    stream = yt.insert.call_args.kwargs["media_body"].stream()
                    self.assertTrue(stream.closed, "arquivo de upload permanece aberto")
                    arquivo.unlink()  # Windows recusa se o arquivo ainda estiver em uso
                finally:
                    yt.insert.call_args.kwargs["media_body"].stream().close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
