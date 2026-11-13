"""Authenticated private recovery, without real credentials or customer records."""
import base64
import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile

SPEC = importlib.util.spec_from_file_location('recovery_archive', Path(__file__).resolve().parents[1] / 'scripts/recovery_archive.py')
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class RecoveryArchive(unittest.TestCase):
    def test_roundtrip_integrity_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'source'
            source.mkdir()
            (source / 'synthetic.txt').write_text('Synthetic recovery fixture')
            archive, key, output = (root / n for n in ['backup.aes', 'recovery.key', 'restored.zip'])
            result = M.seal(source, archive, key)
            self.assertTrue(result['authenticated_readback_verified'])
            M.crypt(archive, output, base64.b64decode(key.read_bytes()), decrypt=True)
            with zipfile.ZipFile(output) as book:
                self.assertEqual(book.read('source/synthetic.txt'), b'Synthetic recovery fixture')
            with self.assertRaises(FileExistsError):
                M.crypt(archive, output, base64.b64decode(key.read_bytes()), decrypt=True)
            self.assertTrue(output.exists())

    def test_tamper_refused_without_leaving_plaintext(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'source'
            source.mkdir()
            (source / 'synthetic.txt').write_text('Synthetic recovery fixture')
            archive, key, output = (root / n for n in ['backup.aes', 'recovery.key', 'restored.zip'])
            M.seal(source, archive, key)
            content = bytearray(archive.read_bytes())
            content[-20] ^= 1
            archive.write_bytes(content)
            from cryptography.exceptions import InvalidTag
            with self.assertRaises(InvalidTag):
                M.crypt(archive, output, base64.b64decode(key.read_bytes()), decrypt=True)
            self.assertFalse(output.exists())
