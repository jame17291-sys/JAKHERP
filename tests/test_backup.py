"""Off-VM backup script, with Docker and Cloud Storage simulated (nothing runs for real)."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_backup', ROOT / 'deploy/offsite/jakh_backup.py')
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)

CONFIG = {**backup.DEFAULTS, 'bucket': 'gs://jakh-test-backups', 'alert_to': 'owner@example.test'}


class FakeHost:
    """Answers the docker/gcloud commands the script runs and records them."""

    def __init__(self, dump_bytes=5_000_000, entries=400):
        self.calls, self.dump_bytes, self.entries, self.uploaded = [], dump_bytes, entries, {}

    def __call__(self, args, stdout=None, stderr=None, timeout=None):
        args = [str(arg) for arg in args]
        self.calls.append(args)
        text = ''
        if args[:2] == ['docker', 'inspect']:
            text = json.dumps([{'Config': {'Env': ['POSTGRES_USER=jakh_app']}, 'Image': 'sha256:' + 'd' * 64}])
        elif 'pg_dump' in args:
            stdout.write(b'x' * self.dump_bytes)
        elif '--entrypoint' in args and 'tar' in args:
            volume = next(arg for arg in args if arg.endswith(':/backup')).rsplit(':', 1)[0]
            Path(volume, 'data.tar.gz').write_bytes(b'files')
        elif 'pg_restore' in args:
            text = '\n'.join(['; header'] + ['%d; table' % i for i in range(self.entries)])
        elif args[:3] == ['gcloud', 'storage', 'cp']:
            for source in args[3:-1]:
                self.uploaded[Path(source).name] = Path(source).stat().st_size
        elif args[:4] == ['gcloud', 'storage', 'ls', '-l']:
            text = '\n'.join('%9d  2026-10-21T02:30:00Z  %s%s' % (size, args[4], name) for name, size in self.uploaded.items())
        return mock.Mock(returncode=0, stdout=text.encode(), stderr=b'')


class Backup(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='jakh-backup-test-')
        self.addCleanup(temporary.cleanup)
        patcher = mock.patch.object(backup, 'LOCAL', Path(temporary.name) / 'local')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_backup_dumps_first_then_archives_and_uploads_to_a_new_dated_folder(self):
        host = FakeHost()
        with mock.patch.object(backup.subprocess, 'run', host):
            result = backup.backup(CONFIG)
        kinds = [next((word for word in ('pg_dump', 'tar', 'pg_restore', 'cp') if word in call), None) for call in host.calls]
        self.assertLess(kinds.index('pg_dump'), kinds.index('tar'), 'Database first, files second')
        self.assertTrue(result['destination'].startswith('gs://jakh-test-backups/daily/' + result['stamp']))
        self.assertEqual(set(host.uploaded), {'jakh_prod.dump', 'data.tar.gz', 'manifest.json'})
        self.assertFalse(any('rm' in call for call in host.calls if call[:2] == ['gcloud', 'storage']), 'Never deletes remotely')

    def test_a_suspiciously_small_dump_fails_before_uploading(self):
        host = FakeHost(dump_bytes=10, entries=3)
        with mock.patch.object(backup.subprocess, 'run', host), self.assertRaises(backup.Failed):
            backup.backup(CONFIG)
        self.assertFalse(host.uploaded)

    def test_only_the_two_newest_local_copies_are_kept(self):
        host = FakeHost()
        with mock.patch.object(backup.subprocess, 'run', host):
            for second in range(3):
                with mock.patch.object(backup.datetime, 'datetime') as clock:
                    clock.now.return_value.strftime.return_value = '2026-10-2%dT023000Z' % second
                    backup.backup(CONFIG)
        self.assertEqual(sorted(path.name for path in backup.LOCAL.iterdir()), ['2026-10-21T023000Z', '2026-10-22T023000Z'])

    def test_alert_failures_never_mask_the_original_error(self):
        with mock.patch.object(backup, 'ALERT_KEY', Path('/nonexistent/key')):
            backup.alert(CONFIG, 'subject', 'text')

    def test_install_requires_a_bucket(self):
        with self.assertRaises(backup.Failed):
            backup.install('not-a-bucket')


if __name__ == '__main__':
    unittest.main()
