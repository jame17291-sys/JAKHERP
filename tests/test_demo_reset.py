"""demo_reset.py: step C, the golden copy and the nightly reset, with Docker simulated."""
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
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
RUNNING, R9, R8 = 'jakh-erp-live', 'jakh-maintenance-20261025-r9', 'jakh-maintenance-20261024-r8'
IMAGE_R9, IMAGE_R8 = 'sha256:' + '9' * 64, 'sha256:' + '8' * 64
# The running ERP's identity; the golden copy below is taken from it unless a test says otherwise.
MATCH = {'app': RUNNING, 'image': IMAGE_R9, 'release': R9}
STAMP = '2026-10-24T000000Z'


class ShellEnv:
    """env as the ERP shell gives a script: env['jakh.demo.reset'] and env.cr."""
    def __init__(self, model, cursor):
        self.model, self.cr = model, cursor

    def __getitem__(self, name):
        assert name == 'jakh.demo.reset', name
        return self.model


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

    def golden(self, data=b'golden', erp=MATCH):
        folder = tool.STATE / 'golden' / STAMP
        folder.mkdir(parents=True)
        for name in ('database.dump', 'filestore.tar'):
            (folder / name).write_bytes(data + name.encode())
        manifest = {'database': 'jakh_prod', 'owner': 'jakh_app',
                    'files': {name: {'sha256': tool.file_sha(folder / name), 'bytes': 1} for name in ('database.dump', 'filestore.tar')}}
        (folder / 'manifest.json').write_text(json.dumps(manifest))
        (tool.STATE / 'golden.json').write_text(json.dumps({'stamp': folder.name, **({'erp': erp} if erp else {})}))
        return folder

    def container(self, image=IMAGE_R9, release=R9, created='2026-10-23T09:00:00.123456789Z', pinned=True):
        """docker inspect of a launcher-started ERP: its facts bound read-only, their SHA-256 in the command."""
        facts = self.root / 'releases' / 'launcher-facts.private.json'
        facts.parent.mkdir(exist_ok=True)
        facts.write_text(json.dumps({'schema': 2, 'release': release, 'owner_login': 'owner-private@example.com'}))
        pin = tool.file_sha(facts) if pinned else '0' * 64
        return {'Image': image, 'Created': created, 'State': {'Running': True},
                'Config': {'Cmd': ['-B', '/run/control/promoted_launcher.py', 'serve', '--facts', '/run/control/facts.json',
                                   '--facts-sha256', pin, '--config', '/run/control/clone.conf']},
                'Mounts': [{'Type': 'bind', 'Source': str(facts), 'Destination': '/run/control/facts.json'},
                           {'Type': 'volume', 'Name': 'jakh-data', 'Destination': '/var/lib/jakh-odoo'}]}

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
                                 demo_app=lambda cfg: RUNNING, inspect=lambda name: self.container(),
                                 erp_shell=self.fake('step-c', step_c),
                                 stop_app=self.fake('stop'), start_app=self.fake('start'), take_copy=self.fake('copy', fake_copy),
                                 warm_assets=self.fake('warm', {'bundles': 9, 'slowest_seconds': 10.4, 'errors': []}),
                                 run=fake_run, out=fake_out), redirect_stdout(io.StringIO()):
            tool.stage_golden(SimpleNamespace(confirm='demo'))
        return uploaded

    def test_golden_deletes_only_crm_held_enquiries_then_copies_with_the_erp_stopped(self):
        uploaded = self.golden_run({'enquiries': 2, 'not_in_crm': 0, 'deleted': 2, 'designations': 18, 'designations_prepared': 18})
        self.assertEqual(self.calls, ['step-c', 'warm', 'stop', 'copy', 'start'], 'compiled bundles go into the copy')
        self.assertTrue(any(args[:3] == ('gcloud', 'storage', 'cp') for args in uploaded))
        self.assertEqual(json.loads((tool.STATE / 'golden.json').read_text())['bucket'].split('/demo-golden/')[0], 'gs://bucket')
        self.assertEqual(json.loads(tool.CONFIG.read_text())['hostname'], 'demo.jakh.net')
        done = json.loads((tool.STATE / 'step-c.receipt.json').read_text())
        self.assertEqual((done['deleted'], done['not_in_crm']), (2, 0))
        self.assertNotIn('private@example.com', (tool.STATE / 'golden.receipt.json').read_text())
        # The ERP it copied: the reset compares it with the running one.
        self.assertEqual(json.loads((tool.STATE / 'golden.json').read_text())['erp'], MATCH)
        self.assertEqual(json.loads((tool.STATE / 'golden.receipt.json').read_text())['erp'], MATCH)

    def test_capture_leaves_every_golden_for_archive_first_retention(self):
        parent = tool.STATE / 'golden'
        for name in ('2026-10-01T000000Z', 'z-old-2026-10-02T000000Z', 'a-new-2026-10-03T000000Z'):
            (parent / name).mkdir(parents=True)
            (parent / name / 'marker').write_text(name)
        before = {p: p.read_bytes() for p in parent.glob('*/marker')}
        self.golden_run({'enquiries': 0, 'not_in_crm': 0, 'deleted': 0, 'designations': 18,
                         'designations_prepared': 18})
        self.assertTrue(tool.golden_folder().is_dir())
        self.assertEqual({p: p.read_bytes() for p in parent.glob('*/marker')}, before)

    def test_expire_only_valid_reset_runs_keep_three_newest_and_ignore_links(self):
        parent = tool.STATE / 'runs'
        names = ['2026-12-%02dT235959Z' % day for day in (5, 2, 1, 4, 3)]
        others = ['2026-02-30T000000Z', '2026-02-01T260000Z', 'unknown', '1999-01-01T012Z']
        for name in names + others:
            (parent / name).mkdir(parents=True)
        protected = tool.STATE / 'golden' / STAMP
        protected.mkdir(parents=True)
        link = parent / '2026-12-31T000000Z'
        link.symlink_to(protected, target_is_directory=True)
        tool.prune_reset_runs()
        self.assertEqual({p.name for p in parent.iterdir()}, set(sorted(names)[-3:] + others + [link.name]))
        self.assertTrue(protected.is_dir())

    def test_reset_runs_link_cannot_redirect_expiration_to_goldens(self):
        parent = tool.STATE / 'golden'
        for day in range(1, 6):
            (parent / ('2026-10-%02dT000000Z' % day)).mkdir(parents=True)
        (tool.STATE / 'runs').symlink_to(parent, target_is_directory=True)
        tool.prune_reset_runs()
        self.assertEqual(len(list(parent.iterdir())), 5)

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

    def reset_run(self, applied, after=None, golden_data=b'golden', golden_erp=MATCH, copy_error=None):
        self.golden(erp=golden_erp)
        if golden_data != b'golden':
            (tool.STATE / 'golden' / STAMP / 'database.dump').write_bytes(golden_data)
        before = {'users': [account('admin'), account('demo.abc', 'hash-lead', '2026-10-27 10:00:00')]}
        answers = {'JAKH_RESET_EXPORT': [before, after or before], 'JAKH_RESET_APPLY': [applied]}
        release = SimpleNamespace(restart_check=lambda app: (True, ''))
        alerts = []
        self.before, self.scripts, self.commands = before, {}, []

        def shell(cfg, app, script, marker):
            self.calls.append(marker)
            self.scripts[marker] = script
            return answers[marker].pop(0)

        def put_back(cfg, folder, manifest):
            self.calls.append('put_back:' + folder.name)

        def safety_copy(cfg, folder):
            if copy_error is not None:
                raise copy_error
            folder.mkdir(parents=True)
            return {'owner': 'x'}

        def docker(*args, **kwargs):
            self.calls.append('docker')
            self.commands.append(args)
            return SimpleNamespace(returncode=0, stdout=b'', stderr=b'')
        with mock.patch.multiple(tool, config=lambda: dict(CFG), release_module=lambda: release, demo_app=lambda cfg: RUNNING,
                                 erp_shell=shell, stop_app=self.fake('stop'), start_app=self.fake('start'),
                                 take_copy=self.fake('copy', safety_copy),
                                 put_back=put_back, run=docker, warm_assets=self.fake('warm', {'bundles': 9, 'slowest_seconds': 0.4, 'errors': []}),
                                 inspect=lambda name: self.container(),
                                 alert=lambda cfg, subject, text: alerts.append((subject, text))), redirect_stdout(io.StringIO()):
            try:
                tool.stage_reset(None)
            finally:
                self.alerts = [subject for subject, _text in alerts]
                self.alert_texts = [text for _subject, text in alerts]

    def test_warming_asks_for_both_languages_and_every_bundle_and_never_stops(self):
        pages = {'/web/login?lang=en_US': '<link href="/web/assets/aa/web.assets_frontend.min.css"/><script src="/web/assets/bb/web.assets_frontend_lazy.min.js"></script>',
                 '/web/login?lang=ar_001': '<link href="/web/assets/cc/web.assets_frontend.rtl.min.css"/>'}
        asked = []

        def get(cfg, release, path, timeout=300):
            asked.append(path)
            if path in pages:
                return 200, pages[path].encode()
            return (500, b'') if path.endswith('.min.js') and '/0/' in path else (200, b'body')
        with mock.patch.object(tool, 'local_get', get):
            result = tool.warm_assets(dict(CFG), SimpleNamespace())
        self.assertEqual(asked[:2], ['/web/login?lang=en_US', '/web/login?lang=ar_001'])
        self.assertIn('/web/assets/cc/web.assets_frontend.rtl.min.css', asked)
        self.assertIn('/web/assets/0/web.assets_web.rtl.min.css', asked)
        self.assertEqual(result['bundles'], 5)
        self.assertEqual(result['errors'], ['web.assets_web.min.js 500'])
        with mock.patch.object(tool, 'local_get', side_effect=OSError('refused')):
            self.assertEqual(tool.warm_assets(dict(CFG), SimpleNamespace())['errors'], ['OSError: refused'])

    def test_storage_failure_before_restore_restarts_unchanged_app_and_reports_failure(self):
        with self.assertRaisesRegex(OSError, 'storage unavailable'):
            self.reset_run({}, copy_error=OSError('storage unavailable'))
        self.assertEqual(self.calls, ['JAKH_RESET_EXPORT', 'stop', 'copy', 'start'])
        self.assertEqual(self.alerts, ['JAKH demo reset failed'])
        self.assertTrue((tool.STATE / 'reset-failed.receipt.json').is_file())
        self.assertFalse((tool.STATE / 'reset.receipt.json').exists())

    def test_reset_restores_the_golden_copy_and_puts_every_account_back(self):
        self.reset_run({'users': 2, 'created': 1, 'updated': 1, 'unmatched': []})
        self.assertEqual(self.calls, ['JAKH_RESET_EXPORT', 'stop', 'copy', 'put_back:' + STAMP, 'start',
                                      'JAKH_RESET_APPLY', 'JAKH_RESET_EXPORT', 'warm'])
        done = json.loads((tool.STATE / 'reset.receipt.json').read_text())
        self.assertEqual((done['users'], done['created'], done['updated']), (2, 1, 1))
        self.assertEqual(done['erp'], MATCH, 'the golden copy was taken from the running image')
        self.assertEqual(self.alerts, [])

    def test_the_accounts_reach_the_read_only_erp_with_the_apply_script_only(self):
        """24 October 2026: docker cp into the ERP container failed ("container rootfs is marked
        read-only"). The accounts now travel inside the apply script, nothing is copied into the
        container and no account file is left on the VM."""
        self.reset_run({'users': 2, 'created': 1, 'updated': 1, 'unmatched': []})
        self.assertEqual(self.commands, [], 'no docker cp, no docker exec rm: the reset runs no command of its own here')
        self.assertIn('hash-lead', self.scripts['JAKH_RESET_APPLY'])
        self.assertEqual(self.applied_state(self.scripts['JAKH_RESET_APPLY']), self.before)
        self.assertFalse([path for path in tool.STATE.rglob('*') if path.is_file() and 'hash-lead' in path.read_text(errors='replace')],
                         'no file on the VM holds the account export')

    def applied_state(self, script):
        """Run the apply script as the ERP shell does (exec of its input) with a stand-in model."""
        seen = []
        model = SimpleNamespace(_apply_state=lambda state: seen.append(state) or {'unmatched': []})
        cursor = SimpleNamespace(commit=lambda: None)
        with redirect_stdout(io.StringIO()) as printed:
            exec(compile(script, 'erp-shell', 'exec'), {'env': ShellEnv(model, cursor)})
        self.assertTrue(printed.getvalue().startswith('JAKH_RESET_APPLY '))
        return seen[0]

    def test_the_apply_script_carries_any_account_text_unchanged(self):
        """Quotes, backslashes, new lines, Arabic and a script-ending triple quote survive the trip."""
        state = {'users': [{**account('o\'brien"x'), 'name': 'سارة \\ line\nnext \'\'\' """ %s %(x)s'}]}
        self.assertEqual(self.applied_state(tool.APPLY_SCRIPT % (json.dumps(state),)), state)

    def test_erp_shell_sends_the_script_on_input_not_on_the_command_line(self):
        calls = []

        def fake_run(*args, input=None, **kwargs):
            calls.append((args, input))
            return SimpleNamespace(returncode=0, stdout=b'noise\nJAKH_RESET_APPLY {"unmatched": []}\n', stderr=b'')
        script = tool.APPLY_SCRIPT % (json.dumps({'users': [account('demo.abc', 'hash-lead')]}),)
        with mock.patch.object(tool, 'run', fake_run):
            self.assertEqual(tool.erp_shell(CFG, RUNNING, script, 'JAKH_RESET_APPLY'), {'unmatched': []})
        (args, sent), = calls
        self.assertEqual(args[:6], ('docker', 'exec', '-i', '--user', tool.ERP_UID, RUNNING))
        self.assertNotIn('hash-lead', ' '.join(map(str, args)))
        self.assertEqual(sent, script.encode())

    def test_any_failure_once_the_golden_copy_is_back_puts_the_days_data_back(self):
        with self.assertRaisesRegex(tool.Stop, "KeyError: 'unmatched'; the database as it was before the reset is back"):
            self.reset_run({'users': 2})   # an answer without its fields: not one of the reset's own errors
        self.assertEqual(self.calls[-3:], ['stop', 'put_back:before', 'start'])
        self.assertEqual(self.alerts, ['JAKH demo reset failed'])

    def assert_refused(self, message):
        """Nothing exported, stopped or restored; a reset-refused receipt and the alert email say what to do."""
        self.assertEqual(self.calls, [], 'the ERP is not touched')
        refused = json.loads((tool.STATE / 'reset-refused.receipt.json').read_text())
        self.assertIn(message, refused['error'])
        self.assertIn('retake the golden copy (demo_reset.py golden --confirm demo)', refused['error'])
        self.assertIn('retake the golden copy (demo_reset.py golden --confirm demo)', refused['next'])
        self.assertEqual(refused['running_erp'], MATCH)
        self.assertEqual(self.alerts, ['JAKH demo reset refused'])
        self.assertIn('golden --confirm demo', self.alert_texts[0])
        self.assertFalse((tool.STATE / 'reset-failed.receipt.json').exists())
        self.assertFalse((tool.STATE / 'reset.receipt.json').exists())
        return refused

    def test_a_golden_copy_from_another_release_is_never_restored(self):
        """r9 adds a table and screens r8's golden copy lacks, with unchanged versions: restoring
        it would quietly remove them every night."""
        older = {'app': 'jakh-maintenance-r8-live', 'image': IMAGE_R8, 'release': R8}
        with self.assertRaisesRegex(tool.Refused, 'was taken from jakh-maintenance-r8-live .release %s' % R8):
            self.reset_run({}, golden_erp=older)
        refused = self.assert_refused('the running ERP is %s (release %s' % (RUNNING, R9))
        self.assertEqual(refused['golden'], {'stamp': STAMP, 'erp': older})

    def test_a_golden_copy_without_a_recorded_erp_is_never_restored(self):
        with self.assertRaisesRegex(tool.Refused, 'has no recorded ERP image'):
            self.reset_run({}, golden_erp=None)
        self.assertEqual(self.assert_refused('the golden copy %s has no recorded ERP image' % STAMP)['golden'],
                         {'stamp': STAMP, 'erp': None})

    def test_only_the_image_decides_not_the_container_name_or_release_label(self):
        """A container recreated from the same image (another name) still matches; the same name on
        another image does not."""
        self.reset_run({'users': 2, 'created': 1, 'updated': 1, 'unmatched': []},
                       golden_erp={'app': 'jakh-maintenance-r9-live', 'image': IMAGE_R9, 'release': None})
        self.assertTrue((tool.STATE / 'reset.receipt.json').is_file())
        golden = {'stamp': STAMP, 'erp': {**MATCH, 'image': IMAGE_R8}}
        self.assertIn('was taken from', tool.golden_mismatch(golden, MATCH))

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

    def test_the_identity_is_the_image_and_the_release_of_the_pinned_facts_only(self):
        with mock.patch.object(tool, 'inspect', lambda name: self.container()):
            identity = tool.erp_identity(RUNNING)
        self.assertEqual(identity, MATCH)
        self.assertNotIn('owner-private', json.dumps(identity), 'nothing else of the private facts is read out')
        changed = self.container(pinned=False)   # the facts file is not the one the command pins
        no_facts = {**self.container(), 'Mounts': []}
        odd_release = self.container(release='r9; rm -rf /')
        for info in (changed, no_facts, odd_release):
            with mock.patch.object(tool, 'inspect', lambda name, info=info: info):
                self.assertEqual(tool.erp_identity(RUNNING), {**MATCH, 'release': None})
        with mock.patch.object(tool, 'inspect', lambda name: {'Image': 'jakh-erp:latest'}), \
                self.assertRaisesRegex(tool.Stop, 'No image ID'):
            tool.erp_identity(RUNNING)

    def install_run(self, golden_erp=None, golden_app=RUNNING, created='2026-10-23T09:00:00.123456789Z', image=IMAGE_R9):
        """install against a golden copy whose receipt names golden_app, the running container
        created at `created` from `image`."""
        self.golden(erp=golden_erp)
        (tool.STATE / 'golden.receipt.json').write_text(json.dumps({'stamp': STAMP, 'app': golden_app}))
        tool.CONFIG.parent.mkdir(parents=True)
        tool.CONFIG.write_text(json.dumps(CFG))
        self.systemd, self.opt = self.root / 'systemd', self.root / 'opt'
        self.systemd.mkdir()
        printed = io.StringIO()
        with mock.patch.multiple(tool, INSTALL_DIR=self.opt, SYSTEMD=self.systemd, demo_app=lambda cfg: RUNNING,
                                 inspect=lambda name: self.container(image=image, created=created),
                                 run=self.fake('systemctl', SimpleNamespace(returncode=0, stdout=b'', stderr=b'')),
                                 out=lambda *args, **kwargs: 'active'), redirect_stdout(printed):
            try:
                tool.stage_install(None)
            finally:
                self.assertEqual(sorted(path.name for path in self.systemd.iterdir()), sorted(tool.UNITS), 'installed either way')
                self.assertTrue((self.opt / 'demo_reset.py').is_file())
        return json.loads((tool.STATE / 'install.receipt.json').read_text())

    def test_install_records_the_running_erp_for_a_golden_copy_taken_from_that_container(self):
        """The first install after this change: r9's golden copy predates the check, so the first
        nightly reset must not refuse it."""
        done = self.install_run()
        self.assertTrue(done['golden_matches_running_erp'])
        self.assertIn('recorded by install', done['golden']['identity'])
        self.assertEqual(json.loads((tool.STATE / 'golden.json').read_text())['erp'], {**MATCH, 'recorded_by': 'install'})
        self.assertIsNone(tool.golden_mismatch(tool.golden_pointer(), MATCH), 'the next reset restores it')

    def test_install_never_records_an_erp_the_golden_copy_was_not_taken_from(self):
        cases = [({'golden_app': 'jakh-maintenance-r8-live'}, 'taken from jakh-maintenance-r8-live, the running ERP is'),
                 ({'created': '2026-10-24T05:00:00.000000001Z'}, 'was created after the golden copy')]
        for kwargs, why in cases:
            with self.subTest(why=why):
                shutil.rmtree(tool.STATE, ignore_errors=True)
                shutil.rmtree(self.root / 'etc', ignore_errors=True)
                shutil.rmtree(self.root / 'systemd', ignore_errors=True)
                with self.assertRaisesRegex(tool.Stop, 'Installed, but the nightly reset will refuse: the golden copy %s has no '
                                            'recorded ERP image; retake the golden copy' % STAMP):
                    self.install_run(**kwargs)
                done = json.loads((tool.STATE / 'install.receipt.json').read_text())
                self.assertFalse(done['golden_matches_running_erp'])
                self.assertIn(why, done['golden']['identity'])
                self.assertNotIn('erp', json.loads((tool.STATE / 'golden.json').read_text()))

    def test_install_after_golden_keeps_its_identity_and_warns_on_another_image(self):
        self.assertTrue(self.install_run(golden_erp=MATCH)['golden_matches_running_erp'])
        for path in (tool.STATE, self.root / 'etc', self.root / 'systemd'):
            shutil.rmtree(path)
        with self.assertRaisesRegex(tool.Stop, 'nightly reset will refuse: the golden copy %s was taken from' % STAMP):
            self.install_run(golden_erp=MATCH, image=IMAGE_R8)

    def test_status_shows_the_golden_copys_erp_beside_the_running_one(self):
        self.golden(erp={'app': 'jakh-maintenance-r8-live', 'image': IMAGE_R8, 'release': R8})
        printed = io.StringIO()
        with mock.patch.multiple(tool, config=lambda: dict(CFG), demo_app=lambda cfg: RUNNING,
                                 inspect=lambda name: self.container()), redirect_stdout(printed):
            tool.stage_status(None)
        shown = json.loads(printed.getvalue())
        self.assertIn('reset-refused', shown)
        self.assertEqual((shown['erp']['golden']['image'], shown['erp']['running']['image'], shown['erp']['match']),
                         (IMAGE_R8, IMAGE_R9, False))
        self.assertIn('golden --confirm demo', shown['erp']['next'])
        (tool.STATE / 'golden.json').write_text(json.dumps({'stamp': STAMP, 'erp': MATCH}))
        with mock.patch.multiple(tool, config=lambda: dict(CFG), demo_app=lambda cfg: RUNNING, inspect=lambda name: self.container()):
            self.assertEqual(tool.identity_status(), {'golden': MATCH, 'running': MATCH, 'match': True})

        def no_erp(cfg):
            raise tool.Stop('Expected one running ERP')
        with mock.patch.multiple(tool, config=lambda: dict(CFG), demo_app=no_erp):
            self.assertEqual(tool.identity_status()['error'], 'Expected one running ERP')

    def test_scripts_compile_and_the_timer_runs_at_two_in_the_uae(self):
        for script in (tool.EXPORT_SCRIPT, tool.APPLY_SCRIPT % (json.dumps({'users': []}),), tool.STEP_C_SCRIPT % (['s-1'],)):
            compile(script, 'erp-shell', 'exec')
        self.assertIn('OnCalendar=*-*-* 22:00:00 UTC', tool.UNITS['jakh-demo-reset.timer'])
        self.assertIn('/opt/jakh-demo-reset/demo_reset.py reset', tool.UNITS['jakh-demo-reset.service'])


if __name__ == '__main__':
    unittest.main()
