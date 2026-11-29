"""Regressões locais: áudio da ingestão e erros persistentes de edição."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = tempfile.TemporaryDirectory(prefix="falhas_edicao_")
os.environ["PLATAFORMA_DADOS"] = _tmp.name

from esteira.cortes import edicao, ingestao
from painel import progresso


class FalhasEdicao(unittest.TestCase):
    def test_downloader_recebe_ffmpeg_portatil(self):
        with patch("esteira.ffmpeg.ffmpeg_bin", return_value="E:/tools/ffmpeg.exe"), \
             patch.object(ingestao, "_runtime_js", return_value=[]), \
             patch.object(ingestao.subprocess, "run",
                          return_value=SimpleNamespace(returncode=0, stdout=b"{}", stderr=b"")) as run:
            ingestao._ytdlp(["-J", "https://www.youtube.com/watch?v=teste"], "Teste")
        args = run.call_args.args[0]
        self.assertIn("--ffmpeg-location", args)
        self.assertEqual(args[args.index("--ffmpeg-location") + 1], "E:/tools/ffmpeg.exe")

    def test_transcricao_sem_audio_tem_erro_claro_antes_do_modelo(self):
        with patch.object(edicao.ffmpeg, "info_midia", return_value={"tem_audio": False}), \
             patch.object(edicao, "_modelo_whisper", None):
            with self.assertRaisesRegex(ValueError, "sem áudio"):
                edicao.palavras_do_corte(Path("nao_precisa_existir.mp4"))

    def test_sem_audio_tem_orientacao_visivel(self):
        msg = progresso.mensagem_de_erro("edicao: O vídeo deste corte está sem áudio.")
        self.assertIn("áudio", msg)
        self.assertNotEqual(msg, progresso.MENSAGEM_GENERICA)

    def test_detalhe_tecnico_preserva_causa_e_oculta_credenciais(self):
        texto = "edicao: tuple index out of range; API_KEY=ficticia Bearer token-ficticio https://teste.invalid/?token=ficticio"
        detalhe = progresso.detalhes_do_erro(texto)
        self.assertIn("tuple index out of range", detalhe)
        for segredo in ["ficticia", "token-ficticio", "token=ficticio"]:
            self.assertNotIn(segredo, detalhe)
        for texto in ['{"api_key": "valor ficticio"}', "{'token': 'valor ficticio'}",
                      '"password" = "valor ficticio"', 'Authorization: Bearer valor-ficticio']:
            self.assertNotIn("ficticio", progresso.detalhes_do_erro(texto))


if __name__ == "__main__":
    unittest.main()
