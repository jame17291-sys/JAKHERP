"""The owner-run OPS update handoff (deploy/release/run_ops_update.sh), checked without any network."""
import importlib.util
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'deploy/release/run_ops_update.sh'


def crm_release_stages():
    spec = importlib.util.spec_from_file_location('jakh_crm_release_for_handoff_test', ROOT / 'deploy/release/crm_release.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.STAGES


class OpsUpdateHandoff(unittest.TestCase):
    def setUp(self):
        self.text = SCRIPT.read_text()

    def test_shell_syntax(self):
        subprocess.run(['bash', '-n', str(SCRIPT)], check=True)

    def test_refuses_anything_but_one_full_commit_before_doing_anything(self):
        for args in ([], ['3ef8ddc'], ['X' * 40], ['a' * 40, 'b' * 40]):
            result = subprocess.run(['bash', str(SCRIPT), *args], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 2, args)
            self.assertIn('full reviewed OPS update commit', result.stderr)
            self.assertEqual(result.stdout, '', 'nothing fetched or shipped')

    def test_runs_the_proven_stage_order_and_every_stage_exists(self):
        match = re.search(r'for JAKH_STAGE in ([a-z -]+); do', self.text)
        self.assertIsNotNone(match)
        stages = match.group(1).split()
        self.assertEqual(stages, ['plan', 'update', 'status', 'backup', 'restore-test'])
        self.assertTrue(set(stages) <= set(crm_release_stages()))
        self.assertNotIn('update-rollback', self.text, 'rollback is never part of the normal run')

    def test_ships_only_a_pushed_commit_into_a_new_release_folder(self):
        self.assertIn('merge-base --is-ancestor "$JAKH_OPS_REF" FETCH_HEAD', self.text)
        self.assertIn("mkdir '$JAKH_REMOTE_RELEASE';", self.text, 'an existing folder stops the run')
        self.assertNotRegex(self.text, r'mkdir -p|rm -rf \S*JAKH_REMOTE|--force|docker ')
        self.assertIn('[ "$(hostname)" = instance-20261015-185136 ]', self.text, 'refuses to run on the VM')


if __name__ == '__main__':
    unittest.main()
