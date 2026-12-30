"""The customer launcher accepts only facts of its reviewed release and a clean image built from main."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_customer_launcher', ROOT / 'deploy/release/customer_launcher.py')
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)

VERSIONS = {name: '20.0.1.0.0' for name in launcher.JAKH_MODULES}
FACTS = {
    'schema': 3, 'release': launcher.EXPECTED_RELEASE, 'candidate_image_id': 'sha256:' + 'b' * 64,
    'source_revision': 'a' * 40, 'runtime_root': '/opt/jakh-runtime', 'python_executable': '/usr/local/bin/python',
    'import_aliases': [['jakh_erp', 'odoo']], 'data_destination': '/var/lib/jakh-odoo', 'marker_sha256': 'e' * 64,
    'config_sha256': 'f' * 64, 'database': 'jakh_zero', 'db_role': 'jakh_zero_app', 'db_ip': '10.74.0.66', 'owner_uid': 2,
    'owner_login': 'owner@customer.example', 'company_id': 1, 'company_name': 'Zero Contracting Test', 'currency': 'AED',
    'addons_paths': ['/opt/jakh-runtime/vendor/jakh_erp/addons', '/opt/jakh-runtime/addons'], 'launcher_sha256': '1' * 64,
    'required_modules': sorted(launcher.JAKH_MODULES | launcher.STANDARD_MODULES | {'base', 'project'}),
    'runtime_manifest_sha256': '3' * 64, 'module_versions': dict(VERSIONS),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


class CustomerLauncher(unittest.TestCase):
    def test_reviewed_facts_validate(self):
        self.assertEqual(launcher.validate_facts(copy.deepcopy(FACTS))['release'], launcher.EXPECTED_RELEASE)
        self.assertEqual(set(FACTS), launcher.KEYS)

    def test_other_releases_incomplete_modules_and_unsafe_values_are_refused(self):
        r15 = {**{key: value for key, value in FACTS.items() if key != 'source_revision'}, 'schema': 2,
               'release': 'jakh-maintenance-20261030-r15', 'overlay_sha256': 'c' * 64, 'base_receipt_sha256': 'd' * 64,
               'source_manifest_sha256': '2' * 64}
        missing_addon = {name: version for name, version in VERSIONS.items() if name != 'jakh_assistant'}
        for facts in (r15, {**FACTS, 'release': 'jakh-customer-20261101-c0'}, {**FACTS, 'schema': 2},
                      {**FACTS, 'source_revision': 'main'}, {**FACTS, 'module_versions': missing_addon},
                      {**FACTS, 'module_versions': {**VERSIONS, 'jakh_core': '19.0.1.0.0'}},
                      {**FACTS, 'required_modules': sorted(launcher.STANDARD_MODULES)},
                      {**FACTS, 'required_modules': FACTS['required_modules'] + ['base']},
                      {**FACTS, 'db_ip': '127.0.0.1'}, {**FACTS, 'owner_login': ''}, {**FACTS, 'owner_login': 'two words'},
                      {**FACTS, 'addons_paths': ['/opt/jakh-runtime/addons']}, {**FACTS, 'workers': 2}):
            with self.subTest(facts={key: facts[key] for key in facts if facts.get(key) != FACTS.get(key)}), \
                    self.assertRaises(launcher.Hold):
                launcher.validate_facts(copy.deepcopy(facts))

    def runtime(self, overlays=(), included=None, receipt=b'{"schema": 1}\n'):
        """A clean runtime as scripts/build_clean_runtime.py lays it out, and facts that pin it."""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        files = [{'path': launcher.CLEAN_RECEIPT, 'bytes': len(receipt), 'sha256': sha(receipt)}]
        (root / launcher.CLEAN_RECEIPT).write_bytes(receipt)
        for name, version in VERSIONS.items():
            data = repr({'name': name, 'version': version}).encode() + b'\n'
            (root / 'addons' / name).mkdir(parents=True)
            (root / 'addons' / name / '__manifest__.py').write_bytes(data)
            files.append({'path': 'addons/%s/__manifest__.py' % name, 'bytes': len(data), 'sha256': sha(data)})
        manifest = {'files': files, 'includedModules': sorted(included or FACTS['required_modules']),
                    'cleanBuildReceipt': launcher.CLEAN_RECEIPT}
        if overlays:
            manifest['sourceOverlays'] = list(overlays)
        data = json.dumps(manifest).encode()
        (root / 'runtime-manifest.json').write_bytes(data)
        return root, {**FACTS, 'runtime_root': str(root), 'runtime_manifest_sha256': sha(data)}

    def test_a_clean_image_whose_manifest_the_facts_pin_passes(self):
        _root, facts = self.runtime()
        launcher.clean_image(facts)

    def test_an_overlay_image_a_changed_file_or_other_versions_are_refused(self):
        _root, facts = self.runtime(overlays=[{'release': 'jakh-maintenance-20261030-r15'}])
        with self.assertRaisesRegex(launcher.Hold, 'clean build'):
            launcher.clean_image(facts)
        root, facts = self.runtime()
        with self.assertRaisesRegex(launcher.Hold, 'runtime manifest differs'):
            launcher.clean_image({**facts, 'runtime_manifest_sha256': '0' * 64})
        with self.assertRaisesRegex(launcher.Hold, 'version differs'):
            launcher.clean_image({**facts, 'module_versions': {**VERSIONS, 'jakh_core': '20.0.9.9.9'}})
        (root / 'addons/jakh_core/__manifest__.py').write_text(repr({'name': 'jakh_core', 'version': '20.0.1.0.0', 'x': 1}))
        with self.assertRaisesRegex(launcher.Hold, 'jakh_core differs from the runtime manifest'):
            launcher.clean_image(facts)
        root, facts = self.runtime()
        (root / launcher.CLEAN_RECEIPT).write_text('{"schema": 2}\n')
        with self.assertRaisesRegex(launcher.Hold, 'receipt differs'):
            launcher.clean_image(facts)
        _root, facts = self.runtime(included=sorted(launcher.JAKH_MODULES))
        with self.assertRaisesRegex(launcher.Hold, 'not in this image'):
            launcher.clean_image(facts)

    def test_the_release_identity_names_its_folder_and_modules_the_demo_inventory_has(self):
        self.assertEqual(launcher.RELEASE_FOLDER, launcher.EXPECTED_RELEASE[len('jakh-'):])
        inventory = set(json.loads((ROOT / 'deploy/runtime-modules.json').read_text())['installedModules'])
        self.assertTrue(launcher.JAKH_MODULES | launcher.STANDARD_MODULES <= inventory)
        self.assertTrue(all(name.startswith('jakh_') for name in launcher.JAKH_MODULES))

    def test_serving_and_the_start_script_are_those_of_the_r15_launcher(self):
        spec = importlib.util.spec_from_file_location('jakh_fork_entry', ROOT / 'scripts/build_framework_fork.py')
        fork = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fork)
        self.assertEqual(launcher.ENTRY_TEXT, fork.CANONICAL_EXECUTABLE.encode())
        root, facts = self.runtime()
        (root / 'vendor').mkdir()
        (root / 'vendor/jakh-erp').write_bytes(launcher.ENTRY_TEXT)
        multi = launcher.serve_command(facts, SimpleNamespace(config='/run/control/clone.conf', cron_threads=1, workers=3))
        self.assertEqual(multi[1], str(root / 'vendor/jakh-erp'))
        self.assertEqual(multi[multi.index('--gevent-port') + 1], '8072')
        self.assertIn('--proxy-mode', multi)
        # jakh.net's demo runs this launcher too (demo_release.py): its start command stays what the
        # launcher before it gave, whatever server_size.py says about customers' own servers.
        spec = importlib.util.spec_from_file_location('jakh_launcher_before', ROOT / 'deploy/release/promoted_launcher.py')
        before = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(before)
        for workers in (2, 3, 4):
            args = SimpleNamespace(config='/run/control/clone.conf', cron_threads=1, workers=workers)
            self.assertIn(workers, launcher.WORKER_CHOICES)
            with mock.patch.object(before, 'entry_script', launcher.entry_script):
                self.assertEqual(launcher.serve_command(facts, args), before.serve_command(facts, args))
        (root / 'vendor/jakh-erp').write_bytes(launcher.ENTRY_TEXT.replace(b'main()', b'other()'))
        with self.assertRaises(launcher.Hold):
            launcher.serve_command(facts, SimpleNamespace(config='/run/control/clone.conf', cron_threads=1, workers=3))

    def test_the_owner_is_the_records_email_in_its_legal_entity(self):
        facts = {'owner_uid': 2, 'company_id': 1, 'owner_login': 'owner@customer.example'}
        self.assertTrue(launcher.owner_membership_ok((True, 'owner@customer.example', 1, False, [1], 2), facts))
        for row in ((True, 'admin', 1, False, [1], 2), (True, 'owner@customer.example', 1, True, [1], 2),
                    (True, 'owner@customer.example', 7, False, [1], 2), None):
            with self.subTest(row=row):
                self.assertFalse(launcher.owner_membership_ok(row, facts))


if __name__ == '__main__':
    unittest.main()
