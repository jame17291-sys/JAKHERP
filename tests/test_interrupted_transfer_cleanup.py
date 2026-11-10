import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('transfer_cleanup', ROOT / 'deploy/release/cleanup_interrupted_r19_transfer.py')
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class TransferCleanup(unittest.TestCase):
    def fixture(self, directory):
        full = Path(directory).resolve() / 'full'; full.write_bytes(b'complete accepted archive')
        partial = Path(directory).resolve() / 'partial'; partial.write_bytes(b'complete')
        return full, partial, hashlib.sha256(full.read_bytes()).hexdigest()

    def test_report_then_remove_only_redundant_prefix_and_keep_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            full, partial, expected = self.fixture(directory)
            self.assertEqual(M.remove_partial(full, partial, expected, [])['removed_bytes'], 0)
            self.assertTrue(partial.exists())
            self.assertEqual(M.remove_partial(full, partial, expected, [], True)['removed_bytes'], 8)
            self.assertFalse(partial.exists())
            self.assertEqual(full.read_bytes(), b'complete accepted archive')

    def test_bad_complete_or_unrelated_partial_or_full_copy_never_removed(self):
        for mode in ('bad-checksum', 'different-prefix', 'complete-copy'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                full, partial, expected = self.fixture(directory)
                if mode == 'bad-checksum': expected = '0' * 64
                if mode == 'different-prefix': partial.write_bytes(b'unrelated')
                if mode == 'complete-copy': partial.write_bytes(full.read_bytes())
                with self.assertRaises(RuntimeError): M.remove_partial(full, partial, expected, [], True)
                self.assertTrue(full.exists()); self.assertTrue(partial.exists())

    def test_mounted_or_linked_archive_never_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            full, partial, expected = self.fixture(directory)
            with self.assertRaises(RuntimeError): M.remove_partial(full, partial, expected, [directory], True)
            link = Path(directory) / 'link'; link.symlink_to(partial)
            with self.assertRaises(RuntimeError): M.remove_partial(full, link, expected, [], True)
            self.assertTrue(partial.exists())
