import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from deploy.protected.bundle import Refused
from deploy.protected.image_audit import audit_docker_save


def tar_bytes(files):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w') as archive:
        for name, value in files:
            member = tarfile.TarInfo(name); member.size = len(value)
            archive.addfile(member, io.BytesIO(value))
    return stream.getvalue()


class ImageAuditTests(unittest.TestCase):
    def image(self, layers, *, environment=()):
        directory = tempfile.TemporaryDirectory(); self.addCleanup(directory.cleanup)
        manifest = [{'Config': 'config.json', 'Layers': [f'{i}/layer.tar' for i in range(len(layers))]}]
        files = [('manifest.json', json.dumps(manifest).encode()),
                 ('config.json', json.dumps({'config': {'Env': list(environment)}}).encode())]
        files += [(f'{i}/layer.tar', tar_bytes(items)) for i, items in enumerate(layers)]
        path = Path(directory.name) / 'image.tar'; path.write_bytes(tar_bytes(files))
        return path

    def test_source_deleted_by_a_later_layer_is_still_reported(self):
        source = 'opt/jakh-runtime/addons/jakh_operations/models/cost.py'
        image = self.image([[(source, b'# synthetic source')],
                            [('opt/jakh-runtime/addons/jakh_operations/models/.wh.cost.py', b'')]])
        result = audit_docker_save(image)
        self.assertFalse(result['known_leak_preflight_passed'])
        self.assertEqual(result['layers_checked'], 2)
        self.assertIn({'layer': 0, 'path': source, 'reason': 'known_jakh_source_or_staging_path'}, result['findings'])

    def test_staging_copy_is_detected_even_if_installed_path_is_gone(self):
        image = self.image([[('opt/jakh-overlay-stage/addon.py', b'# synthetic')]])
        self.assertFalse(audit_docker_save(image)['known_leak_preflight_passed'])

    def test_no_findings_is_not_a_distribution_or_hardware_certificate(self):
        image = self.image([[('public/bootstrap.py', b'# public bootstrap'), ('encrypted/fixture.bundle', b'opaque')]])
        result = audit_docker_save(image)
        self.assertTrue(result['known_leak_preflight_passed'])
        self.assertFalse(result['distribution_or_confidential_hardware_accepted'])

    def test_secret_named_config_is_reported_without_printing_value(self):
        value = 'synthetic-' + 'sensitive-value'
        image = self.image([[('public/bootstrap', b'public')]], environment=['UNLOCK_KEY=' + value])
        result = audit_docker_save(image)
        self.assertFalse(result['known_leak_preflight_passed'])
        self.assertNotIn(value, json.dumps(result))

    def test_traversal_and_unknown_layout_are_refused(self):
        image = self.image([[('../outside.py', b'# synthetic')]])
        with self.assertRaises(Refused): audit_docker_save(image)
        image.write_bytes(tar_bytes([('oci-layout', b'{}')]))
        with self.assertRaises(Refused): audit_docker_save(image)

    def test_duplicate_outer_members_are_refused(self):
        image = self.image([[('public/bootstrap', b'public')]])
        image.write_bytes(tar_bytes([('manifest.json', b'[]'), ('manifest.json', b'[]')]))
        with self.assertRaises(Refused): audit_docker_save(image)


if __name__ == '__main__':
    unittest.main()
