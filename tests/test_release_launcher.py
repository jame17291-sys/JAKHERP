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
    'schema': 2, 'release': 'jakh-maintenance-20261030-r15', 'candidate_image_id': 'sha256:' + 'b' * 64,
    'overlay_sha256': 'c' * 64, 'base_receipt_sha256': 'd' * 64, 'runtime_root': '/opt/jakh-runtime',
    'python_executable': '/usr/local/bin/python', 'import_aliases': [['jakh_erp', 'odoo']],
    'data_destination': '/var/lib/jakh-odoo', 'marker_sha256': 'e' * 64, 'config_sha256': 'f' * 64,
    'database': 'jakh_prod', 'db_role': 'jakh_app', 'db_ip': '10.64.0.66', 'owner_uid': 2, 'owner_login': 'admin', 'company_id': 1,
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
        self.assertEqual(launcher.validate_facts(copy.deepcopy(FACTS))['release'], 'jakh-maintenance-20261030-r15')

    def test_old_image_wrong_release_or_versions_are_refused(self):
        for change in ({'candidate_image_id': launcher.EXPECTED_PARENT_IMAGE},
                       {'release': 'jakh-maintenance-20261021-r1'},
                       {'module_versions': {**FACTS['module_versions'], 'jakh_branding': '20.0.1.9.0'}},
                       {'db_ip': '127.0.0.1'}, {'workers': 2}, {'owner_login': ''}, {'owner_login': 'two words'},
                       {'owner_login': None}):
            facts = {**copy.deepcopy(FACTS), **change}
            with self.subTest(change=change), self.assertRaises(launcher.Hold):
                launcher.validate_facts(facts)

    def test_serving_is_single_process_unless_reviewed_workers_are_requested(self):
        import tempfile
        from types import SimpleNamespace
        runtime = tempfile.TemporaryDirectory()
        self.addCleanup(runtime.cleanup)
        (Path(runtime.name) / 'vendor').mkdir()
        entry = Path(runtime.name) / 'vendor/jakh-erp'
        entry.write_bytes(launcher.ENTRY_TEXT)
        facts = {**FACTS, 'runtime_root': runtime.name}
        args = SimpleNamespace(config='/run/control/clone.conf', cron_threads=1, workers=0)
        single = launcher.serve_command(facts, args)
        self.assertEqual(single[1:3], ['-m', 'jakh_erp'])
        self.assertEqual(single[single.index('--workers') + 1], '0')
        self.assertNotIn('--gevent-port', single)
        multi = launcher.serve_command(facts, SimpleNamespace(**{**vars(args), 'workers': 3}))
        # Odoo re-runs argv[0] for its evented process, so it must be the runtime's start script.
        self.assertEqual(multi[1], str(entry))
        entry.write_bytes(launcher.ENTRY_TEXT.replace(b'main()', b'other()'))
        with self.assertRaises(launcher.Hold):
            launcher.serve_command(facts, SimpleNamespace(**{**vars(args), 'workers': 3}))
        entry.write_bytes(launcher.ENTRY_TEXT)
        self.assertEqual(multi[multi.index('--workers') + 1], '3')
        self.assertEqual(multi[multi.index('--gevent-port') + 1], '8072')
        self.assertEqual(multi[multi.index('--max-cron-threads') + 1], '1')
        for option, value in (('--limit-time-cpu', '600'), ('--limit-time-real', '1200'),
                              ('--limit-memory-hard', str(2560 * 1024 * 1024))):
            self.assertEqual(multi[multi.index(option) + 1], value)
        self.assertIn('--proxy-mode', multi)
        self.assertEqual(multi[2], '-c')
        self.assertEqual(launcher.WORKER_CHOICES, (0, 2, 3, 4), 'no unbounded process count from the command line')

    def test_r14_is_the_newest_unchanged_parent(self):
        # r14's build receipt (30 October 2026, 14:49 UTC, from f671a4e; the image that went live).
        self.assertEqual(launcher.PARENTS[-1], ('jakh-maintenance-20261030-r14', '/opt/jakh-maintenance-r14-release',
                                                '06a60a55b68e3b93fe1bb04c7d869789b3f6cfed4f671af29009621fb4a3ce60'))
        self.assertEqual(launcher.PARENTS[-2][0], 'jakh-maintenance-20261026-r13')
        self.assertEqual(launcher.EXPECTED_PARENT_IMAGE, 'sha256:c27f8cbb186ec99c01ce68e597c7452dd631a5bad5d950daa1c01cdc5e511452')
        self.assertEqual(launcher.EXPECTED_PARENT_RUNTIME, '5b0a8eedf8f2ce23c2c3bf35e406f2667660b3b7f2453b396af8aa8456decd0f')
        self.assertIn('jakh_mcp', launcher.REQUIRED_MODULES)

    def test_owner_may_also_belong_to_other_companies_but_keeps_the_retained_one(self):
        facts = {'owner_uid': 2, 'company_id': 1, 'owner_login': 'admin'}
        ok = launcher.owner_membership_ok
        self.assertTrue(ok((True, 'admin', 1, False, [1], 2), facts))
        self.assertTrue(ok((True, 'admin', 12, False, [1, 12], 2), facts), 'after the demo load: retained + demo company')
        for row in ((True, 'admin', 12, False, [12], 2),          # retained legal entity removed
                    (True, 'admin', 7, False, [1, 12], 2),        # works in a company it does not belong to
                    (False, 'admin', 1, False, [1], 2),           # inactive
                    (True, 'owner', 1, False, [1], 2),            # another login
                    (True, 'admin', 1, True, [1], 2),             # portal/share user
                    (True, 'admin', 1, False, [1], 9), None):     # not the native admin record
            with self.subTest(row=row):
                self.assertFalse(ok(row, facts))
        # A fresh customer install: the owner's login is their email, taken from the customer record.
        email = {**facts, 'owner_login': 'owner@customer.example'}
        self.assertTrue(ok((True, 'owner@customer.example', 1, False, [1], 2), email))
        self.assertFalse(ok((True, 'admin', 1, False, [1], 2), email))

    def test_entry_text_is_what_the_framework_fork_writes_into_the_runtime(self):
        spec = importlib.util.spec_from_file_location('jakh_fork_entry', ROOT / 'scripts/build_framework_fork.py')
        fork = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fork)
        self.assertEqual(launcher.ENTRY_TEXT, fork.CANONICAL_EXECUTABLE.encode())

    def test_historical_launcher_keeps_its_accepted_versions(self):
        # This launcher is frozen recovery code, not the current source release.
        # Changing its pins to today's manifests would invalidate old receipts.
        self.assertEqual(launcher.EXPECTED_MODULE_VERSIONS, {
            'jakh_core': '20.0.2.24.0', 'jakh_estimate': '20.0.2.5.0',
            'jakh_operations': '20.0.6.20.0', 'jakh_assurance': '20.0.2.3.0',
            'jakh_workflow': '20.0.2.10.0', 'jakh_migration': '20.0.1.1.0',
            'jakh_branding': '20.0.1.15.0', 'jakh_resources': '20.0.1.18.0',
            'jakh_portal': '20.0.2.0.0', 'jakh_designer': '20.0.1.2.0',
            'jakh_mcp': '20.0.1.0.0',
        })


if __name__ == '__main__':
    unittest.main()
