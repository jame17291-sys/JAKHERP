"""Small, offline refusal tests for the source rebuild tools. No Docker required."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from controls import stage_debian_packages as deb
import metadata
import prepare_aux
import verify

ROOT = Path(__file__).resolve().parent


class Controls(unittest.TestCase):
    def test_signed_snapshot_selection(self):
        for cpu in ('amd64', 'arm64'):
            runtime = deb.read_lock('runtime', cpu)
            headers = deb.read_lock('builder', cpu)
            self.assertEqual(runtime['libpq5']['version'], headers['libpq-dev']['version'])
            self.assertEqual(runtime['chromium']['version'], runtime['chromium-sandbox']['version'])

    def test_reject_changed_archive(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            row = deb.read_lock('runtime', 'amd64')['libpq5']
            (root / row['filename']).write_bytes(b'wrong')
            with self.assertRaises(ValueError):
                deb.stage_file(root, row, None, True)

    def test_locked_flags(self):
        names = json.loads((ROOT / 'auto-order.json').read_bytes())
        self.assertEqual(hashlib.sha256(metadata.serialize(names, 'amd64')).hexdigest(), metadata.EXPECTED)
        self.assertEqual(len(set(names)), len(names))
        self.assertTrue(set(metadata.AUTO) <= set(names))

    def test_retained_paths(self):
        lock = prepare_aux._lock()
        self.assertEqual(len(lock['files']), 3127)
        self.assertEqual(len(lock['directories']), 560)
        for bad in ('../outside', '/opt/foreign', 'duplicate//separator'):
            with self.assertRaises(ValueError):
                prepare_aux._relative(bad)

    def test_config_defaults_and_drift(self):
        cfg = json.loads((ROOT / 'live-reference.json').read_bytes())['config']
        verify.validate_config(dict(cfg, Hostname=verify.hashed(''), Volumes=verify.hashed(None)), cfg)
        for field, changed in [('User', '0:0'), ('Env', []), ('Volumes', {'/data': {}}), ('Unknown', 1)]:
            with self.assertRaises(ValueError):
                verify.validate_config(dict(cfg, **{field: verify.hashed(changed)}), cfg)

    def test_application_metadata_is_part_of_proof(self):
        rows = {'/opt': ('d', 493, 0, 0, 0, '', ())}
        ref = dict(opt_paths=1, opt_tree=verify.flat.manifest_digest(rows))
        self.assertEqual(verify.check_tree(rows, ref), 1)
        rows['/opt'] = ('d', 493, 101, 0, 0, '', ())
        with self.assertRaises(ValueError):
            verify.check_tree(rows, ref)

    def test_walker_incomplete(self):
        with self.assertRaises(verify.flat.Refused):
            verify.flat.parse_manifest(b'')


if __name__ == '__main__':
    unittest.main()
