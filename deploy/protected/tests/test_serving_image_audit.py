"""Layer whiteouts, content swaps and key placement must fail the export audit."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest

from deploy.protected.host_image_settings import LABELS
from deploy.protected.host_image_settings import ARGV as HARDWARE_ARGV
from deploy.protected.prepare_serving import ARGV
from deploy.protected.serving_image_audit import Refused, audit, safe, PUBLIC_ESCAPED_UNITS


def packed(files):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w') as archive:
        for name, data in files:
            item = tarfile.TarInfo(name)
            item.size = len(data)
            archive.addfile(item, io.BytesIO(data))
    return out.getvalue()


class ServingExportAudit(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.private = os.urandom(32)
        self.source = b'def private_business_rule():\n    return "synthetic protected rule never shipped in plaintext"\n'
        self.payload = b'public measured bootstrap'

    def image(self, layers, *, compress=False, bad_diff=False, hardware=False):
        raw_layers = [packed(layer) for layer in layers]
        config = {'os': 'linux', 'architecture': 'amd64',
                  'config': {'User': '65532:65532', 'Entrypoint': ARGV, 'WorkingDir': '/opt/jakh-serving',
                             'ExposedPorts': {'8443/tcp': {}}, 'Labels': LABELS, 'Env': ['LANG=C.UTF-8']},
                  'rootfs': {'type': 'layers', 'diff_ids': ['sha256:' + hashlib.sha256(raw).hexdigest() for raw in raw_layers]}}
        if hardware:
            config['config'].update(Entrypoint=HARDWARE_ARGV,WorkingDir='/opt/jakh-eval')
            del config['config']['ExposedPorts']
        if bad_diff:
            config['rootfs']['diff_ids'][0] = 'sha256:' + '0' * 64
        config_raw = json.dumps(config).encode()
        image_id = 'sha256:' + hashlib.sha256(config_raw).hexdigest()
        registry = json.dumps({'schemaVersion': 2, 'config': {'digest': image_id},
                               'layers': [{'digest': 'sha256:' + hashlib.sha256(raw).hexdigest()} for raw in raw_layers]}).encode()
        path = self.root / 'image.tar'
        manifest = [{'Config': 'config.json', 'Layers': [str(i) + '.tar' for i in range(len(layers))]}]
        path.write_bytes(packed([('config.json', config_raw), ('manifest.json', json.dumps(manifest).encode())] +
                                [(str(i) + '.tar', gzip.compress(raw) if compress else raw) for i, raw in enumerate(raw_layers)]))
        registry_file = self.root / 'registry-manifest.json'
        registry_file.write_bytes(registry)
        kwargs = dict(expected_digest='sha256:' + hashlib.sha256(registry).hexdigest(), expected_image_id=image_id,
                      expected_files={'opt/jakh-serving/launcher.py': hashlib.sha256(self.payload).hexdigest()},
                      protected_sources={'addons/jakh_example/models/rule.py': self.source}, private_keys=[self.private])
        if hardware:
            kwargs['expected_files']={'opt/jakh-eval/launcher.py':hashlib.sha256(self.payload).hexdigest()}
            kwargs['image_profile']='internal-headless-hardware'
        return path, registry_file, kwargs

    def test_headless_hardware_profile_remains_distinct_from_https_serving(self):
        path,manifest,args=self.image([[('opt/jakh-eval/launcher.py',self.payload)]],hardware=True)
        result=audit(path,manifest,**args)
        self.assertTrue(result['passed'])
        self.assertFalse(result['hardware_or_commercial_acceptance'])
        args['image_profile']='serving'
        with self.assertRaisesRegex(Refused,'exported_serving_configuration_refused'):audit(path,manifest,**args)

    def test_headless_profile_checks_hidden_lower_layer_source_too(self):
        path,manifest,args=self.image([[('opt/jakh-eval/launcher.py',self.payload),('tmp/renamed',self.source)],
            [('tmp/.wh.renamed',b'')]],hardware=True)
        with self.assertRaisesRegex(Refused,'original_protected_source_in_layer'):audit(path,manifest,**args)

    def test_all_layers_bound_to_selected_registry_manifest(self):
        for compressed in (False, True):
            path, manifest, args = self.image([[('opt/jakh-serving/launcher.py', self.payload)]], compress=compressed)
            result = audit(path, manifest, **args)
            self.assertTrue(result['all_uncompressed_layer_digests_verified'])
            self.assertFalse(result['hardware_or_commercial_acceptance'])

    def test_plaintext_source_hidden_in_lower_layer_is_not_removed_by_whiteout(self):
        path, manifest, args = self.image([[('opt/jakh-serving/launcher.py', self.payload), ('tmp/renamed', self.source)],
                                          [('tmp/.wh.renamed', b'')]])
        with self.assertRaisesRegex(Refused, 'original_protected_source'):
            audit(path, manifest, **args)

    def test_embedded_raw_private_key_is_rejected_before_later_deletion(self):
        path, manifest, args = self.image([[('opt/jakh-serving/launcher.py', self.payload), ('tmp/cache', b'prefix' + self.private + b'suffix')],
                                          [('tmp/.wh.cache', b'')]])
        with self.assertRaisesRegex(Refused, 'private_key_or_selected_source_fragment'):
            audit(path, manifest, **args)

    def test_wrong_uncompressed_diff_id_is_rejected(self):
        path, manifest, args = self.image([[('opt/jakh-serving/launcher.py', self.payload)]], bad_diff=True)
        with self.assertRaisesRegex(Refused, 'diff_id_mismatch'):
            audit(path, manifest, **args)

    def test_stale_manifest_or_changed_measured_bootstrap_refused(self):
        path, manifest, args = self.image([[('opt/jakh-serving/launcher.py', b'changed payload')]])
        with self.assertRaisesRegex(Refused, 'measured_serving_payload_changed'):
            audit(path, manifest, **args)
        args['expected_digest'] = 'sha256:' + '1' * 64
        with self.assertRaisesRegex(Refused, 'registry_manifest_digest_mismatch'):
            audit(path, manifest, **args)

    def test_unapproved_file_in_measured_payload_refused(self):
        path, manifest, args = self.image([[('opt/jakh-serving/launcher.py', self.payload),
                                          ('opt/jakh-serving/extra-private-config', b'not approved')]])
        with self.assertRaisesRegex(Refused, 'unapproved_serving_payload_file'):
            audit(path, manifest, **args)

    def test_reviewed_posix_systemd_name_still_requires_original_content(self):
        name = next(iter(PUBLIC_ESCAPED_UNITS))
        self.assertEqual(safe(name), name)
        path, manifest, args = self.image([[('opt/jakh-serving/launcher.py', self.payload), (name, b'changed')]])
        with self.assertRaisesRegex(Refused, 'reviewed_public_systemd_unit_changed'):
            audit(path, manifest, **args)
        for unsafe in ('../escape', '/absolute', r'other\name', r'usr\..\escape'):
            with self.assertRaisesRegex(Refused, 'unsafe_image_archive_path'):
                safe(unsafe)

    def test_empty_copy_metadata_cannot_hide_existing_measured_payload(self):
        marker = 'opt/jakh-serving/.wh..wh..opq'
        path, manifest, args = self.image([[(marker, b''), ('opt/jakh-serving/launcher.py', self.payload)]])
        self.assertTrue(audit(path, manifest, **args)['passed'])
        path, manifest, args = self.image([[('opt/jakh-serving/launcher.py', self.payload)], [(marker, b'')]])
        with self.assertRaisesRegex(Refused, 'serving_payload_opaque_marker_refused'):
            audit(path, manifest, **args)
        path, manifest, args = self.image([[(marker, b'not metadata'), ('opt/jakh-serving/launcher.py', self.payload)]])
        with self.assertRaisesRegex(Refused, 'serving_payload_opaque_marker_refused'):
            audit(path, manifest, **args)
