"""demo_reset.py: step C, the golden copy and the nightly reset, with Docker simulated."""
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_demo_reset_tool', ROOT / 'deploy/release/demo_reset.py')
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

CFG = {'db_container': 'jakh-db', 'database': 'jakh_prod', 'data_volume': 'jakh-data', 'app_network': 'deploy_private',
       'app_alias': 'app', 'hostname': 'demo.jakh.net', 'gateway': 'jakh-gateway', 'bucket': 'gs://bucket',
       'alert_to': 'alerts@example.com', 'sender': 'notifications@example.com'}


def account(login, password='hash-1', expires=False, active=True):
    return {'id': 7, 'login': login, 'active': active, 'secrets': {'password': password}, 'groups': ['base.group_user'],
            'demo': {'lead': bool(expires), 'expires_at': expires, 'email_sha256': False}, 'last_login': False}


class DemoReset(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='jakh-demo-reset-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        patches = dict(STATE=self.root / 'state', CONFIG=self.root / 'etc/config.json', CRM_STATE=self.root / 'crm',
                       BACKUP_CONFIG=self.root / 'etc/backup.json')
        for name, value in patches.items():
            patcher = mock.patch.object(tool, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.calls = []

    def golden(self, data=b'golden'):
        folder = tool.STATE / 'golden' / '2026-10-24T000000Z'
        folder.mkdir(parents=True)
        for name in ('database.dump', 'filestore.tar'):
            (folder / name).write_bytes(data + name.encode())
        manifest = {'database': 'jakh_prod', 'owner': 'jakh_app',
                    'files': {name: {'sha256': tool.file_sha(folder / name), 'bytes': 1} for name in ('database.dump', 'filestore.tar')}}
        (folder / 'manifest.json').write_text(json.dumps(manifest))
        (tool.STATE / 'golden.json').write_text(json.dumps({'stamp': folder.name}))
        return folder

    def crm_import(self, ids=('s-1', 's-2'), exported=None):
        exports = tool.CRM_STATE / 'exports'
        exports.mkdir(parents=True)
        path = exports / 'demo-enquiries.private.json'
        path.write_text(json.dumps([{'submission_id': value, 'email': 'private@example.com'} for value in ids]))
        demo = {'exported': len(ids) if exported is None else exported, 'created': 0, 'already_here': len(ids),
                'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
        (tool.CRM_STATE / 'import.receipt.json').write_text(json.dumps({'from': {'demo': demo}}))

    def fake(self, name, result=None):
        def record(*args, **kwargs):
            self.calls.append(name)
            return result(*args, **kwargs) if callable(result) else result
        return record

    def test_step_c_needs_the_crms_receipt_and_its_unchanged_export(self):
        with self.assertRaisesRegex(tool.Stop, 'not imported the enquiries'):
            tool.crm_held_enquiries()
        self.crm_import()
        self.assertEqual(tool.crm_held_enquiries(), ['s-1', 's-2'])
        (tool.CRM_STATE / 'exports/demo-enquiries.private.json').write_text('[]')
        with self.assertRaisesRegex(tool.Stop, 'missing or changed'):
            tool.crm_held_enquiries()

    def test_step_c_stops_on_partial_import(self):
        self.crm_import(exported=3)
        with self.assertRaisesRegex(tool.Stop, 'did not take every exported enquiry'):
            tool.crm_held_enquiries()

    def golden_run(self, step_c, restart=(True, '')):
        self.crm_import()
        release = SimpleNamespace(restart_check=lambda app: restart)
        uploaded = []

        def fake_run(*args, **kwargs):
            uploaded.append(args)
            return SimpleNamespace(returncode=0, stdout=b'', stderr=b'')

        def fake_out(*args, **kwargs):
            return '\n'.join('%d  2026  gs://bucket/demo-golden/x/%s' % (1, name) for name in ('database.dump', 'filestore.tar'))

        def fake_copy(cfg, folder):
            folder.mkdir(parents=True)
            return {'files': {'database.dump': {'bytes': 1}, 'filestore.tar': {'bytes': 1}}}
        with mock.patch.multiple(tool, config_from_record=lambda: dict(CFG), release_module=lambda: release,
                                 demo_app=lambda cfg: 'jakh-erp-live', erp_shell=self.fake('step-c', step_c),
                                 stop_app=self.fake('stop'), start_app=self.fake('start'), take_copy=self.fake('copy', fake_copy),
                                 run=fake_run, out=fake_out), redirect_stdout(io.StringIO()):
            tool.stage_golden(SimpleNamespace(confirm='demo'))
        return uploaded

    def test_golden_deletes_only_crm_held_enquiries_then_copies_with_the_erp_stopped(self):
        uploaded = self.golden_run({'enquiries': 2, 'not_in_crm': 0, 'deleted': 2, 'designations': 18, 'designations_prepared': 18})
        self.assertEqual(self.calls, ['step-c', 'stop', 'copy', 'start'])
        self.assertTrue(any(args[:3] == ('gcloud', 'storage', 'cp') for args in uploaded))
        self.assertEqual(json.loads((tool.STATE / 'golden.json').read_text())['bucket'].split('/demo-golden/')[0], 'gs://bucket')
        self.assertEqual(json.loads(tool.CONFIG.read_text())['hostname'], 'demo.jakh.net')
        done = json.loads((tool.STATE / 'step-c.receipt.json').read_text())
        self.assertEqual((done['deleted'], done['not_in_crm']), (2, 0))
        self.assertNotIn('private@example.com', (tool.STATE / 'golden.receipt.json').read_text())

    def test_golden_refuses_unknown_enquiries_unprepared_designations_or_an_erp_that_would_not_start(self):
        with self.assertRaisesRegex(tool.Stop, 'confirm with --confirm demo'):
            tool.stage_golden(SimpleNamespace(confirm=''))
        cases = [({'enquiries': 3, 'not_in_crm': 1, 'deleted': 0, 'designations': 18, 'designations_prepared': 18}, (True, ''),
                  '1 enquiries in the demo database are not in JAKH CRM'),
                 ({'enquiries': 0, 'not_in_crm': 0, 'deleted': 0, 'designations': 18, 'designations_prepared': 17}, (True, ''),
                  'Prepare every designation'),
                 ({'enquiries': 0, 'not_in_crm': 0, 'deleted': 0, 'designations': 18, 'designations_prepared': 18}, (False, 'guard'),
                  'would refuse to start again')]
        for step_c, restart, message in cases:
            with self.subTest(message=message):
                self.calls.clear()
                for path in (tool.CRM_STATE, tool.STATE):
                    if path.exists():
                        import shutil
                        shutil.rmtree(path)
                with self.assertRaisesRegex(tool.Stop, message):
                    self.golden_run(step_c, restart)
                self.assertNotIn('stop', self.calls, 'the ERP is never stopped')

    def reset_run(self, applied, after=None, golden_data=b'golden'):
        self.golden()
        if golden_data != b'golden':
            (tool.STATE / 'golden/2026-10-24T000000Z/database.dump').write_bytes(golden_data)
        before = {'users': [account('admin'), account('demo.abc', 'hash-lead', '2026-10-27 10:00:00')]}
        answers = {'JAKH_RESET_EXPORT': [before, after or before], 'JAKH_RESET_APPLY': [applied]}
        release = SimpleNamespace(restart_check=lambda app: (True, ''))
        alerts = []

        def shell(cfg, app, script, marker):
            self.calls.append(marker)
            return answers[marker].pop(0)

        def put_back(cfg, folder, manifest):
            self.calls.append('put_back:' + folder.name)
        with mock.patch.multiple(tool, config=lambda: dict(CFG), release_module=lambda: release, demo_app=lambda cfg: 'jakh-erp-live',
                                 erp_shell=shell, stop_app=self.fake('stop'), start_app=self.fake('start'),
                                 take_copy=self.fake('copy', lambda cfg, folder: folder.mkdir(parents=True) or {'owner': 'x'}),
                                 put_back=put_back, run=self.fake('docker', SimpleNamespace(returncode=0, stdout=b'', stderr=b'')),
                                 inspect=lambda name: {'State': {'Running': True}},
                                 alert=lambda cfg, subject, text: alerts.append(subject)), redirect_stdout(io.StringIO()):
            try:
                tool.stage_reset(None)
            finally:
                self.alerts = alerts

    def test_reset_restores_the_golden_copy_and_puts_every_account_back(self):
        self.reset_run({'users': 2, 'created': 1, 'updated': 1, 'unmatched': []})
        self.assertEqual(self.calls, ['JAKH_RESET_EXPORT', 'stop', 'copy', 'put_back:2026-10-24T000000Z', 'start', 'docker',
                                      'JAKH_RESET_APPLY', 'docker', 'JAKH_RESET_EXPORT'])
        done = json.loads((tool.STATE / 'reset.receipt.json').read_text())
        self.assertEqual((done['users'], done['created'], done['updated']), (2, 1, 1))
        self.assertFalse(list((tool.STATE / 'runs').glob('*/accounts.private.json')), 'the account export is deleted')
        self.assertEqual(self.alerts, [])

    def test_a_failed_apply_or_a_changed_account_puts_the_database_back_as_it_was(self):
        with self.assertRaisesRegex(tool.Stop, 'Accounts not kept.*as it was before the reset is back'):
            self.reset_run({'users': 2, 'created': 0, 'updated': 1, 'unmatched': [{'login': 'demo.abc', 'error': 'ValidationError'}]})
        self.assertEqual(self.calls[-3:], ['stop', 'put_back:before', 'start'])
        self.assertEqual(self.alerts, ['JAKH demo reset failed'])
        self.assertIn('reset-failed', [path.name.split('.')[0] for path in tool.STATE.glob('*.receipt.json')])

    def test_a_changed_golden_copy_is_never_restored(self):
        with self.assertRaisesRegex(tool.Stop, 'does not match its recorded hash'):
            self.reset_run({}, golden_data=b'tampered')
        self.assertNotIn('stop', self.calls)

    def test_accounts_must_be_the_same_after_the_reset(self):
        same = {'users': [account('admin'), account('demo.abc', 'hash-lead', '2026-10-27 10:00:00')]}
        changed = {'users': [account('admin'), account('demo.abc', 'other-hash', '2026-10-27 10:00:00')]}
        self.assertEqual(tool.account_keys(same), tool.account_keys(json.loads(json.dumps(same))))
        self.assertNotEqual(sorted(tool.account_keys(same)), sorted(tool.account_keys(changed)))

    def test_scripts_compile_and_the_timer_runs_at_two_in_the_uae(self):
        for script in (tool.EXPORT_SCRIPT, tool.APPLY_SCRIPT, tool.STEP_C_SCRIPT % (['s-1'],)):
            compile(script, 'erp-shell', 'exec')
        self.assertIn('OnCalendar=*-*-* 22:00:00 UTC', tool.UNITS['jakh-demo-reset.timer'])
        self.assertIn('/opt/jakh-demo-reset/demo_reset.py reset', tool.UNITS['jakh-demo-reset.service'])


if __name__ == '__main__':
    unittest.main()
