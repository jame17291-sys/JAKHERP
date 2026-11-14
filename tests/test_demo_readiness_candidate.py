"""New source must be fully accounted for; historical fixture bytes remain immutable."""
import ast
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
import demo_readiness_candidate as candidate


class DemoReadinessCandidate(unittest.TestCase):
    def test_exact_shared_delta_and_manifest_versions(self):
        paths = subprocess.check_output(['git', 'diff', '--name-only', candidate.PARENT_SOURCE,
                                         '--', 'addons'], cwd=ROOT, text=True).splitlines()
        self.assertEqual(set(candidate.FILES), {p for p in paths if '/tests/' not in p})
        self.assertEqual(len(candidate.FILES), len(set(candidate.FILES)))
        for module, version in candidate.VERSION_CHANGES.items():
            self.assertEqual(ast.literal_eval((ROOT / 'addons' / module / '__manifest__.py').read_text())['version'], version)
        for path in candidate.NEW_FILES:
            result = subprocess.run(['git', 'cat-file', '-e', candidate.PARENT_SOURCE + ':' + path], cwd=ROOT, capture_output=True)
            self.assertNotEqual(result.returncode, 0, 'new runtime files must be absent from the parent')

    def test_frozen_r29_inputs_match_accepted_commit_exactly(self):
        fixtures = ROOT / 'tests/fixtures/r29'
        self.assertTrue(fixtures.is_dir())
        for p in fixtures.rglob('*'):
            if p.is_file():
                path = p.relative_to(fixtures).as_posix()
                if path == 'handbook.json':
                    path = 'addons/jakh_core/data/documentation/handbook.json'
                expected = subprocess.check_output(['git', 'show', candidate.PARENT_SOURCE + ':' + path], cwd=ROOT)
                self.assertEqual(p.read_bytes(), expected, path)


if __name__ == '__main__':
    unittest.main()
