"""crm_release.py import, backup-install and the restore test as the VM runs them: Docker, gcloud and
systemctl are faked; JAKH CRM's own command-line tool and a real SQLite database are not."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_crm_release_stages', ROOT / 'deploy/release/crm_release.py')
crm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(crm)
NODE = shutil.which('node')
CLI = ROOT / 'crm/bin/crm.mjs'
BUCKET = 'gs://jakh-test-bucket'


def enquiry(submission, received, state='new', kind='contact', email='real.person@example.com'):
    return {'submission_id': submission, 'kind': kind, 'name': 'Synthetic Person', 'email': email, 'company': 'Synthetic LLC',
            'phone': None, 'role': None, 'company_size': None, 'contact_topic': None, 'message': 'A synthetic enquiry for the stage test.',
            'language': 'en', 'received_at': received, 'state': state, 'follow_up_date': None, 'notes': None}


@unittest.skipUnless(NODE and subprocess.run([NODE, '-e', "require('node:sqlite')"], capture_output=True).returncode == 0, 'needs Node with node:sqlite')
class CrmStagesDryRun(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='jakh-crm-stages-')
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(temporary.name)
        self.data, self.bucket, self.state = self.tmp / 'data', self.tmp / 'bucket', self.tmp / 'state'
        for folder in (self.data, self.bucket, self.state):
            folder.mkdir()
        tenants = self.tmp / 'home' / '.jakh-tenants' / 'ops'
        tenants.mkdir(parents=True)
        (tenants / 'retire-intent.receipt.json').write_text(json.dumps({'at': '2026-10-23T16:30:50.1+00:00'}))
        (tenants / 'retire-export.receipt.json').write_text('{}')
        (self.state / 'install.receipt.json').write_text('{}')
        (self.tmp / 'backup.json').write_text(json.dumps({'bucket': BUCKET}))
        (self.tmp / 'systemd').mkdir()
        # The two records the import reads (it only needs their names here); they do not depend on
        # deploy/tenants/ops.json, which is removed once the ops ERP is retired for good.
        records = self.tmp / 'source' / 'deploy' / 'tenants'
        records.mkdir(parents=True)
        for name in ('ops', 'demo'):
            (records / ('%s.json' % name)).write_text(json.dumps({'name': name}))
        self.exports = {
            'ops': [enquiry('00000000-0000-4000-8000-000000000001', '2026-10-21 09:00:00', 'contacted'),
                    enquiry('00000000-0000-4000-8000-000000000002', '2026-10-22 10:00:00')],
            'demo': [enquiry('00000000-0000-4000-8000-000000000001', '2026-10-21 09:00:00'),        # the kept copy of a real one
                     enquiry('00000000-0000-4000-8000-000000000003', '2026-10-23 12:00:00', email='visitor@example.com'),   # typed in the demo
                     enquiry('00000000-0000-4000-8000-000000000004', '2026-10-23 16:31:10')],        # arrived during the switch
        }
        patches = [mock.patch.multiple(crm, STATE=self.state, LOCAL_BACKUPS=self.tmp / 'local', BACKUP_CONFIG=self.tmp / 'backup.json',
                                       INSTALL_DIR=self.tmp / 'opt', RESTORE_SCRATCH=self.state / 'restore-test', SYSTEMD=self.tmp / 'systemd',
                                       SOURCE=self.tmp / 'source',
                                       operator_home=lambda: self.tmp / 'home', export_enquiries=lambda record: self.exports[record['name']],
                                       run=self.fake_run),
                   mock.patch.object(crm.os, 'chown')]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)
        self.cli('status')   # the live database, created and migrated as the container does
        # The owner's account, as the owner stage makes it (a backup without an active user is refused).
        made = self.cli('add-user', '--email', 'owner@example.com', '--name', 'Owner', input='-'.join(['synthetic', 'stage', 'login']).encode())
        self.assertEqual(made.returncode, 0, made.stderr)

    def cli(self, *args, db=None, input=None):
        return subprocess.run([NODE, str(CLI), *args], input=input, capture_output=True, timeout=120,
                              env={'PATH': '/usr/bin:/bin', 'CRM_DB': str(db or self.data / 'crm.sqlite')})

    def local_path(self, path):
        return self.data / path[len('/data/'):] if path.startswith('/data/') else Path(path)

    def bucket_path(self, url):
        return self.bucket / url[len(BUCKET) + 1:]

    def fake_run(self, *args, check=True, input=None, timeout=None):
        args = [str(arg) for arg in args]
        done = lambda stdout=b'', code=0: SimpleNamespace(returncode=code, stdout=stdout if isinstance(stdout, bytes) else stdout.encode(), stderr=b'')
        if args[:2] == ['docker', 'container'] and args[2] == 'inspect':
            return done(json.dumps([{'Image': 'sha256:' + 'a' * 64, 'State': {'Running': True}}]))
        if args[:2] == ['docker', 'exec']:
            rest = args[4:] if args[2] == '-i' else args[3:]
            if rest[:2] == ['node', 'bin/crm.mjs']:
                result = self.cli(*[str(self.local_path(arg)) if arg.startswith('/data/') else arg for arg in rest[2:]], input=input)
                return SimpleNamespace(returncode=result.returncode, stdout=result.stdout, stderr=result.stderr)
            if rest[:2] == ['rm', '-rf']:
                shutil.rmtree(self.local_path(rest[2]))
                return done()
        if args[:2] == ['docker', 'cp']:
            shutil.copytree(self.local_path(args[2].split(':', 1)[1].rstrip('.').rstrip('/')), args[3], dirs_exist_ok=True)
            return done()
        if args[:2] == ['docker', 'run'] and args[-3:-1] == ['bin/crm.mjs', 'restore-test']:
            mounted = next(arg.split(':')[0] for arg in args if arg.endswith(':/restore:ro'))
            result = self.cli('restore-test', mounted, db=self.tmp / 'unused.sqlite')
            return SimpleNamespace(returncode=result.returncode, stdout=result.stdout, stderr=result.stderr)
        if args[:3] == ['gcloud', 'storage', 'cp']:
            *sources, destination = args[3:]
            if sources[0].startswith(BUCKET):   # a backup folder, down to the VM
                for item in self.bucket_path(sources[0].rstrip('*').rstrip('/')).iterdir():
                    shutil.copy2(item, destination)
            else:
                target = self.bucket_path(destination.rstrip('/'))
                target.mkdir(parents=True, exist_ok=True)
                for source in sources:
                    shutil.copy2(source, target)
            return done()
        if args[:4] == ['gcloud', 'storage', 'ls', '-l']:
            folder = self.bucket_path(args[4].rstrip('/'))
            return done(''.join('%10d  2026-10-23T16:40:00Z  %s%s\n' % (item.stat().st_size, args[4], item.name) for item in folder.iterdir())
                        + 'TOTAL: 2 objects\n')
        if args[:3] == ['gcloud', 'storage', 'ls']:
            folder = self.bucket_path(args[3].rstrip('/'))
            return done(''.join('%s%s/\n' % (args[3], item.name) for item in sorted(folder.iterdir())) if folder.is_dir() else '')
        if args[0] == 'systemctl':
            return done('active' if args[1] == 'is-active' else '')
        raise AssertionError('unexpected command %s' % args)

    def test_import_takes_the_ops_history_and_only_real_demo_enquiries(self):
        crm.stage_import(None)
        done = json.loads((self.state / 'import.receipt.json').read_text())
        self.assertEqual({key: done['from']['ops'][key] for key in ('exported', 'created', 'already_here')}, {'exported': 2, 'created': 2, 'already_here': 0})
        demo = done['from']['demo']
        self.assertEqual((demo['exported'], demo['created'], demo['already_here'], demo['left_out_demo_records']), (2, 1, 1, 1))
        self.assertEqual(demo['since_utc'], '2026-10-23 16:29:50')
        self.assertEqual(done['crm_records']['enquiries'], 3)
        crm.stage_import(None)   # repeatable
        self.assertEqual(json.loads((self.state / 'import.receipt.json').read_text())['crm_records']['enquiries'], 3)

    def test_demo_reset_step_c_accepts_this_import_receipt(self):
        """The demo ERP's step C (demo_reset.py) deletes only the enquiries this receipt and export say the CRM holds."""
        crm.stage_import(None)
        reset_spec = importlib.util.spec_from_file_location('jakh_demo_reset_for_crm', ROOT / 'deploy/release/demo_reset.py')
        reset = importlib.util.module_from_spec(reset_spec)
        reset_spec.loader.exec_module(reset)
        with mock.patch.object(reset, 'CRM_STATE', self.state):
            self.assertEqual(reset.crm_held_enquiries(), ['00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000004'])

    def test_backup_install_backs_up_to_the_bucket_and_restores_it_as_a_test(self):
        crm.stage_import(None)
        crm.stage_backup_install(None)
        done = json.loads((self.state / 'backup-install.receipt.json').read_text())
        self.assertEqual(done['first_backup']['integrity'], 'ok')
        self.assertTrue(done['first_backup']['destination'].startswith(BUCKET + '/crm/daily/'))
        self.assertEqual(sorted(path.suffix for path in self.bucket.glob('crm/daily/*/*')), ['.json', '.sqlite'])
        tested = done['first_restore_test']
        self.assertEqual((tested['integrity'], tested['foreign_key_problems'], tested['json']), ('ok', 0, 'restored, same records'))
        self.assertEqual(tested['records']['enquiries'], 3)
        self.assertEqual(done['timers'], {timer: 'active' for timer in crm.TIMERS})
        self.assertEqual(sorted(path.name for path in (self.tmp / 'systemd').iterdir()), sorted(crm.UNITS))
        self.assertFalse((self.data / 'backups').exists() and any((self.data / 'backups').iterdir()), 'the copy inside the container is removed')
        self.assertFalse((self.state / 'restore-test').exists(), 'the scratch copy is removed')


if __name__ == '__main__':
    unittest.main()
