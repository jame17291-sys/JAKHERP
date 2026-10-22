"""The maintenance release launcher accepts only the reviewed release facts."""
import copy
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_release_launcher', ROOT / 'deploy/release/promoted_launcher.py')
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)

FACTS = {
    'schema': 2, 'release': 'jakh-maintenance-20261022-r3', 'candidate_image_id': 'sha256:' + 'b' * 64,
    'overlay_sha256': 'c' * 64, 'base_receipt_sha256': 'd' * 64, 'runtime_root': '/opt/jakh-runtime',
    'python_executable': '/usr/local/bin/python', 'import_aliases': [['jakh_erp', 'odoo']],
    'data_destination': '/var/lib/jakh-odoo', 'marker_sha256': 'e' * 64, 'config_sha256': 'f' * 64,
    'database': 'jakh_prod', 'db_role': 'jakh_app', 'db_ip': '10.64.0.66', 'owner_uid': 2, 'company_id': 1,
    'company_name': 'My Company', 'currency': 'USD',
    'addons_paths': ['/opt/jakh-runtime/vendor/jakh_erp/addons', '/opt/jakh-runtime/addons'],
    # The eight JAKH addons first, then the modules later releases installed (cumulative).
    'launcher_sha256': '1' * 64, 'required_modules': ['jakh_core', 'jakh_estimate', 'jakh_operations', 'jakh_assurance',
                                                      'jakh_migration', 'jakh_workflow', 'jakh_branding', 'jakh_designer',
                                                      *launcher.ADDED_REQUIRED_MODULES],
    'source_manifest_sha256': '2' * 64, 'runtime_manifest_sha256': '3' * 64,
    'module_versions': dict(launcher.EXPECTED_MODULE_VERSIONS),
}


class ReleaseLauncher(unittest.TestCase):
    def test_reviewed_facts_validate(self):
        self.assertEqual(launcher.validate_facts(copy.deepcopy(FACTS))['release'], 'jakh-maintenance-20261022-r3')

    def test_old_image_wrong_release_or_versions_are_refused(self):
        for change in ({'candidate_image_id': launcher.EXPECTED_PARENT_IMAGE},
                       {'release': 'jakh-maintenance-20261021-r1'},
                       {'module_versions': {**FACTS['module_versions'], 'jakh_branding': '20.0.1.9.0'}},
                       {'db_ip': '127.0.0.1'}, {'workers': 2}):
            facts = {**copy.deepcopy(FACTS), **change}
            with self.subTest(change=change), self.assertRaises(launcher.Hold):
                launcher.validate_facts(facts)

    def test_expected_versions_match_the_addon_manifests(self):
        for module, version in launcher.EXPECTED_MODULE_VERSIONS.items():
            manifest = (ROOT / 'addons' / module / '__manifest__.py').read_text()
            self.assertIn("'version': '%s'" % version, manifest, module)


if __name__ == '__main__':
    unittest.main()
