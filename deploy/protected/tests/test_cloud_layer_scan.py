import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from deploy.protected import cloud_scan_fixture as scanner

# Public marker-only test vector; no private-key payload is present.
KEY_HEADER = b'-----BEGIN ' + b'PRIVATE KEY-----'


def packed(files):
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode='w') as archive:
        for name, value in files:
            member = tarfile.TarInfo(name)
            member.size = len(value)
            archive.addfile(member, io.BytesIO(value))
    return output.getvalue()


class CloudLayerScanTests(unittest.TestCase):
    def image(self, layers):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        config = {'config': {'User': '65532:65532', 'Entrypoint': [
            '/usr/local/bin/python3', '-I', '-B', '/opt/protection/launcher.py']}}
        manifest = [{'Config': 'config.json', 'Layers': [str(i)+'.tar' for i in range(len(layers))]}]
        files = [('manifest.json', json.dumps(manifest).encode()),
                 ('config.json', json.dumps(config).encode())]
        files += [(str(i)+'.tar', packed(layer)) for i, layer in enumerate(layers)]
        path = Path(temporary.name)/'image.tar'
        path.write_bytes(packed(files))
        return path

    def test_exact_reviewed_public_library_match_is_reported(self):
        data = b'public test vector: ' + KEY_HEADER
        image = self.image([[(scanner.PUBLIC_LIBRARY, data)]])
        with patch.object(scanner, 'PUBLIC_LIBRARY_SHA256', hashlib.sha256(data).hexdigest()):
            result = scanner.scan(image)
        self.assertEqual(len(result['reviewed_unchanged_public_base_library_matches']), 1)
        self.assertFalse(result['hardware_or_customer_erp_accepted'])

    def test_modified_library_is_not_exempt(self):
        image = self.image([[(scanner.PUBLIC_LIBRARY, KEY_HEADER + b' changed')]])
        with self.assertRaises(SystemExit): scanner.scan(image)

    def test_reviewed_hash_does_not_exempt_other_paths_or_layers(self):
        data = KEY_HEADER
        for layers in [[[("other-file", data)]], [[('public', b'public')], [(scanner.PUBLIC_LIBRARY, data)]]]:
            with self.subTest(layers=len(layers)):
                image = self.image(layers)
                with patch.object(scanner, 'PUBLIC_LIBRARY_SHA256', hashlib.sha256(data).hexdigest()):
                    with self.assertRaises(SystemExit): scanner.scan(image)

    def test_dummy_program_is_never_exempt_even_with_matching_library_hash(self):
        data = b'"""Public synthetic fixture; not JAKH ERP code."""\nVALUE = 47\n'
        image = self.image([[(scanner.PUBLIC_LIBRARY, data)]])
        with patch.object(scanner, 'PUBLIC_LIBRARY_SHA256', hashlib.sha256(data).hexdigest()):
            with self.assertRaises(SystemExit): scanner.scan(image)

    def test_secret_across_chunk_boundary_in_deleted_lower_file_is_detected(self):
        data = b'x'*(1024*1024-9) + KEY_HEADER
        image = self.image([[('old-file', data)], [('.wh.old-file', b'')]])
        with self.assertRaises(SystemExit): scanner.scan(image)

    def test_known_source_path_is_never_exempt(self):
        image = self.image([[('opt/runtime/jakh_operations/models.py', b'public')]])
        with self.assertRaises(SystemExit): scanner.scan(image)
