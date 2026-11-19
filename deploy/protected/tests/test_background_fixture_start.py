from contextlib import redirect_stdout
from datetime import datetime, timezone
import fcntl
import hashlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from deploy.protected import cloud_start_durable_fixture as starter


class TestTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 11, 19, 17, 30, tzinfo=timezone.utc)


class BackgroundFixtureStartTests(unittest.TestCase):
    def simulate(self, mode):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = b'# public synthetic controller test fixture\n'
            (root/'run-positive-v4-1.py').write_bytes(source)
            if mode == 'changed_source':
                (root/'run-positive-v4-1.py').write_bytes(source+b'# changed\n')
            with (root/'.durable-test.lock').open('w') as active:
                if mode == 'already_running':
                    fcntl.flock(active, fcntl.LOCK_EX|fcntl.LOCK_NB)
                child = Mock(pid=12345)
                child.poll.return_value = 0
                with patch.object(starter, 'ROOT', root), \
                        patch.object(starter, 'datetime', TestTime), \
                        patch.object(starter, 'EXPECTED', hashlib.sha256(source).hexdigest()), \
                        patch.object(starter.subprocess, 'check_output', return_value='synthetic-cloudshell'), \
                        patch.object(starter.subprocess, 'Popen', return_value=child) as launch, \
                        redirect_stdout(io.StringIO()):
                    if mode in ('changed_source', 'already_running'):
                        with self.assertRaises(RuntimeError):
                            starter.main()
                        launch.assert_not_called()
                        return
                    starter.main()
                args, kwargs = launch.call_args
                self.assertEqual(args[0][0], 'nohup')
                self.assertEqual(args[0][-1], '--start')
                self.assertTrue(kwargs['start_new_session'])
                self.assertEqual(kwargs['stdin'], starter.subprocess.DEVNULL)
                receipt = json.loads((root/'durable-controller-current.json').read_text())
                self.assertEqual(receipt['controller_pid'], 12345)
                self.assertTrue(receipt['synthetic_only'])
                self.assertEqual((root/receipt['controller_log']).stat().st_mode & 0o777, 0o600)

    def test_changed_source_never_starts_a_process(self):
        self.simulate('changed_source')

    def test_active_controller_never_starts_another_process(self):
        self.simulate('already_running')

    def test_background_start_is_detached_and_has_private_recovery_receipt(self):
        self.simulate('start')
