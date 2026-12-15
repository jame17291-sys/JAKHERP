"""Every recorded demo ERP release names a source commit that is in Git's history.

10 December 2026: release jakh-demo-20261210-role-centre-fix went live from commit 229cdaa4, which was never pushed;
its source had to be recovered from the payload on the VM (handover/live-role-centre-fix-2026-12-15/README.md) and its
own tests were lost. scripts/make_release_package.py and the owner's Step 1 now refuse a source that is not on GitHub
main; this test keeps the recorded packages honest too. Needs the full history (CI checks out with fetch-depth: 0).
"""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]

# The one known exception. Its six shipped files were recovered into main and rebuild byte for byte into the live ones.
NEVER_PUSHED = {
    '229cdaa4553c872817f4bc00018ff5cc716502ec': 'handover/live-role-centre-fix-2026-12-10/release-controls/payload.json',
}


def git(*args):
    return subprocess.run(['git', '-C', str(ROOT), *args], capture_output=True, text=True)


def in_history(commit):
    return git('merge-base', '--is-ancestor', commit, 'HEAD').returncode == 0


@unittest.skipUnless(shutil.which('git') and (ROOT / '.git').exists(), 'needs the Git history')
@unittest.skipIf(git('rev-parse', '--is-shallow-repository').stdout.strip() == 'true',
                 'shallow checkout: test_ci_workflow already reports it')
class RecordedReleaseSourcesTest(unittest.TestCase):
    def packages(self):
        paths = git('ls-files', '*/release-controls/payload.json').stdout.split()
        self.assertTrue(paths, 'no recorded release packages found')
        return {path: json.loads((ROOT / path).read_text()) for path in paths}

    def test_every_recorded_release_source_and_parent_is_in_git(self):
        for path, payload in self.packages().items():
            for key in ('source_commit', 'parent_commit'):
                commit = payload.get(key)
                if commit is None:
                    continue
                with self.subTest(package=path, key=key):
                    self.assertRegex(commit, r'^[0-9a-f]{40}$')
                    if NEVER_PUSHED.get(commit) == path and key == 'source_commit':
                        continue
                    self.assertTrue(in_history(commit), f'{path}: {key} {commit[:12]} is not in Git history; push the '
                                                        'source before recording or sending a release')

    def test_the_known_exception_is_still_exactly_one_missing_commit(self):
        packages = self.packages()
        for commit, path in NEVER_PUSHED.items():
            with self.subTest(commit=commit):
                self.assertEqual(packages[path]['source_commit'], commit)
                self.assertFalse(in_history(commit), 'it is in Git now: remove it from NEVER_PUSHED')


if __name__ == '__main__':
    unittest.main()
