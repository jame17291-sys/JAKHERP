"""Moving website enquiries from jakh.net's demo database to JAKH's own system (Docker simulated)."""
from contextlib import redirect_stdout
import copy
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_move_enquiries', ROOT / 'deploy/release/move_enquiries.py')
move = importlib.util.module_from_spec(spec)
spec.loader.exec_module(move)
tenant, release, records = move.tenant, move.release, move.records
spec = importlib.util.spec_from_file_location('jakh_tenant_tool_fixture', ROOT / 'tests/test_tenant_tool.py')
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
DEMO = fixture.DEMO
ROW = {'submission_id': 'sub-1', 'kind': 'demo', 'name': 'A Visitor', 'email': 'visitor@example.test', 'company': None,
       'phone': None, 'role': None, 'company_size': None, 'contact_topic': None, 'message': 'Hello', 'language': 'en',
       'received_at': '2026-10-21 16:40:00', 'state': 'contacted', 'follow_up_date': '2026-10-25', 'notes': 'Called back'}


class MoveEnquiries(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='jakh-move-enquiries-')
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        folder = self.home / 'tenants'
        folder.mkdir()
        for record in (DEMO, fixture.atlas_record()):
            (folder / ('%s.json' % record['name'])).write_text(json.dumps(record))
        real_load, real_load_all = records.load, records.load_all
        self.addCleanup(release.apply_tenant, copy.deepcopy(DEMO))
        for patcher in (mock.patch.object(records, 'load', lambda name: real_load(name, folder)),
                        mock.patch.object(records, 'load_all', lambda: real_load_all(folder)),
                        mock.patch.object(tenant, 'TENANTS_ROOT', self.home / '.jakh-tenants')):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.atlas = self.home / '.jakh-tenants/atlas'

    def serving(self):
        self.atlas.mkdir(parents=True)
        tenant.select('atlas')
        tenant.receipt('serve', {})
        (self.atlas / 'state.json').write_text(json.dumps({'app': 'jakh-atlas-live'}))
        move.select('demo', 'atlas')

    def test_only_from_the_website_system_to_a_serving_system_created_by_the_tool(self):
        with self.assertRaisesRegex(release.Stop, 'not set up and serving'):
            move.select('demo', 'atlas')
        with self.assertRaisesRegex(release.Stop, 'created by tenant.py'):
            move.select('atlas', 'demo')
        other = dict(fixture.atlas_record(), website_enquiries=False)
        (self.home / 'tenants/atlas.json').write_text(json.dumps(other))
        with self.assertRaisesRegex(release.Stop, "atlas's record does not receive the website enquiries"):
            move.select('demo', 'atlas')

    def test_the_key_check_is_copied_as_its_hash_only(self):
        self.serving()
        scripts = []
        digest = 'a' * 64
        with mock.patch.object(move, 'source_sql', return_value=digest), \
                mock.patch.object(move, 'target_shell', side_effect=lambda script: scripts.append(script) or {'set': True}), \
                redirect_stdout(io.StringIO()):
            move.stage_key(None)
        self.assertIn(repr(move.KEY_PARAMETER), scripts[0])
        self.assertIn(repr(digest), scripts[0])
        done = release.read_receipt('enquiries-key')
        self.assertEqual(done['key_check_sha256_prefix'], 'aaaaaaaa')
        self.assertNotIn(digest, json.dumps(done))
        with mock.patch.object(move, 'source_sql', return_value=''), self.assertRaisesRegex(release.Stop, 'no intake key'):
            move.stage_key(None)

    def test_export_waits_for_the_route_and_writes_a_private_file_with_odoo_dates(self):
        self.serving()
        with self.assertRaisesRegex(release.Stop, 'route'):
            move.stage_export(None)
        tenant.receipt('route', {})
        queries = []
        with mock.patch.object(move, 'source_sql', side_effect=lambda query: queries.append(query) or json.dumps([ROW])), \
                redirect_stdout(io.StringIO()):
            move.stage_export(None)
        self.assertIn("to_char(received_at, 'YYYY-MM-DD HH24:MI:SS') as received_at", queries[0])
        path = self.atlas / 'enquiries-export.private.json'
        self.assertEqual(json.loads(path.read_text()), [ROW])
        self.assertEqual(oct(path.stat().st_mode & 0o777), '0o600')
        self.assertEqual(release.read_receipt('enquiries-export')['enquiries'], 1)

    def test_import_uses_the_untouched_export_and_verify_finds_every_enquiry(self):
        self.serving()
        tenant.receipt('route', {})
        with mock.patch.object(move, 'source_sql', return_value=json.dumps([ROW])), redirect_stdout(io.StringIO()):
            move.stage_export(None)
        scripts = []
        with mock.patch.object(move, 'target_shell',
                               side_effect=lambda script: scripts.append(script) or {'created': 1, 'skipped': 0, 'total': 3}), \
                redirect_stdout(io.StringIO()):
            move.stage_import(None)
        compile(scripts[0], 'import-script', 'exec')
        self.assertIn('sub-1', scripts[0])
        self.assertIn("if row['submission_id'] in existing", scripts[0], 'already moved enquiries are skipped')
        with mock.patch.object(move, 'target_shell', return_value={'missing': ['sub-1'], 'total': 2}), \
                self.assertRaisesRegex(release.Stop, '1 exported enquiries are missing'):
            move.stage_verify(None)
        with mock.patch.object(move, 'target_shell', return_value={'missing': [], 'total': 3}), redirect_stdout(io.StringIO()):
            move.stage_verify(None)
        self.assertEqual(release.read_receipt('enquiries-verify')['missing'], 0)
        (self.atlas / 'enquiries-export.private.json').write_text('[]')
        with self.assertRaisesRegex(release.Stop, 'changed after it was taken'):
            move.stage_import(None)

    def test_target_shell_runs_in_the_systems_own_erp_and_reads_one_result(self):
        self.serving()
        calls = []

        def fake_run(*args, **kwargs):
            calls.append(args)
            return SimpleNamespace(returncode=0, stdout=b'noise\nMOVE_RESULT {"set": true}\n', stderr=b'')
        with mock.patch.object(release, 'run', side_effect=fake_run):
            self.assertEqual(move.target_shell('print(1)'), {'set': True})
        self.assertEqual(calls[0][:7], ('docker', 'exec', '-i', '--user', '101:101', 'jakh-atlas-live', 'python'))
        self.assertIn('jakh_atlas', calls[0])


if __name__ == '__main__':
    unittest.main()
