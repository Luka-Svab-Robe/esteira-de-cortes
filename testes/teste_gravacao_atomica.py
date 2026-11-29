"""Gravação atômica sob bloqueios temporários do Windows, sem dados reais."""
import ctypes
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from esteira import util


class GravacaoAtomica(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pasta = Path(self.tmp.name)
        self.arquivo = self.pasta / "status.json"
        self.arquivo.write_text('{"estado": "anterior"}', encoding="utf-8")

    @unittest.skipUnless(os.name == "nt", "Bloqueio real de arquivo no Windows")
    def test_leitura_temporaria_nao_interrompe_salvamento(self):
        # Simula o painel lendo sem FILE_SHARE_DELETE durante a substituição.
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                      wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        kernel.CreateFileW.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.CloseHandle.restype = wintypes.BOOL
        handle = kernel.CreateFileW(str(self.arquivo), 0x80000000, 3, None, 3, 0x80, None)
        if handle == wintypes.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        liberar = threading.Timer(0.12, kernel.CloseHandle, args=(handle,))
        liberar.start()
        try:
            util.salvar_json(self.arquivo, {"estado": "concluído"})
        finally:
            liberar.join()
        self.assertEqual(json.loads(self.arquivo.read_text(encoding="utf-8")), {"estado": "concluído"})
        self.assertEqual(list(self.pasta.glob(".tmp_*")), [])

    def test_bloqueio_persistente_preserva_original_e_remove_temporario(self):
        erro = PermissionError("arquivo bloqueado")
        erro.winerror = 5
        with patch.object(util.os, "replace", side_effect=erro), patch("time.sleep"):
            with self.assertRaises(PermissionError) as capturado:
                util.salvar_json(self.arquivo, {"estado": "novo"})
        self.assertIs(capturado.exception, erro)
        self.assertEqual(json.loads(self.arquivo.read_text(encoding="utf-8")), {"estado": "anterior"})
        self.assertEqual(list(self.pasta.glob(".tmp_*")), [])

    def test_sem_espaco_nao_repete_e_preserva_original(self):
        erro = OSError(28, "sem espaço")
        with patch.object(util.os, "replace", side_effect=erro), patch("time.sleep") as pausa:
            with self.assertRaises(OSError) as capturado:
                util.salvar_json(self.arquivo, {"estado": "novo"})
        self.assertIs(capturado.exception, erro)
        pausa.assert_not_called()
        self.assertEqual(json.loads(self.arquivo.read_text(encoding="utf-8")), {"estado": "anterior"})
        self.assertEqual(list(self.pasta.glob(".tmp_*")), [])


if __name__ == "__main__":
    unittest.main()
