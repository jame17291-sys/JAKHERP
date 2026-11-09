"""Owner transport validates immutable source and exact payload before root use."""
import hashlib
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'deploy/release/run_demo_r19_rehearsal.sh'


class R19Transport(unittest.TestCase):
    def test_private_preview_transport_pins_every_executable_and_security_payload(self):
        script = SCRIPT.with_name('run_demo_r19_preview.sh')
        subprocess.run(['bash', '-n', str(script)], check=True)
        text = script.read_text()
        for name in ('deploy/release/demo_r19_rehearsal.py', 'deploy/release/demo_restore_check.py',
                     'deploy/release/demo_r19_preview.py', 'deploy/release/inspect_demo_rehearsal.py',
                     'deploy/pdf/chromium-seccomp.json'):
            self.assertIn(name, text)
            self.assertIn(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), text)
        self.assertIn('demo_r19_preview.py" start', text)

    def test_shell_parses_and_both_payload_hashes_match_checked_source(self):
        subprocess.run(['bash', '-n', str(SCRIPT)], check=True)
        text = SCRIPT.read_text()
        for name in ('demo_r19_rehearsal.py', 'demo_restore_check.py'):
            self.assertIn(hashlib.sha256((SCRIPT.parent / name).read_bytes()).hexdigest(), text)

    def test_nonimmutable_or_missing_source_refuses_before_any_transport(self):
        for args in ([], ['main'], ['--other'], ['a'*40, 'extra']):
            with self.subTest(args=args):
                value = subprocess.run(['bash', str(SCRIPT), *args], capture_output=True, text=True)
                self.assertEqual(value.returncode, 2)
                self.assertIn('reviewed source commit', value.stderr)


if __name__ == '__main__':
    unittest.main()
