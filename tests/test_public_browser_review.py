import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from historical_transport import source_bytes
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
import update_public_browser_review as release


class BrowserReviewRelease(unittest.TestCase):
    def test_overlay_is_complete_exact_delta_from_accepted_r28(self):
        paths = subprocess.check_output(['git', 'diff', '--name-only',
            release.PARENT_SOURCE, '9f571e7ec0cbecdcdff913309d14bc224881892e', '--', 'addons'], cwd=ROOT, text=True).splitlines()
        self.assertEqual({path for path in paths if '/tests/' not in path}, set(release.FILES))

    def test_shell_transports_archive_on_stdin_without_running_gcloud(self):
        script = ROOT / 'deploy/release/run_public_browser_review.sh'
        paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script.read_text(), re.M))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'git').write_text('#!' + sys.executable + '\nimport json,os,sys\nopen(os.environ["JAKH_ARGS"],"w").write(json.dumps(sys.argv[1:]))\nsys.stdout.buffer.write(b"synthetic-archive")\n')
            (root / 'gcloud').write_text('#!' + sys.executable + '\nimport os,sys\nopen(os.environ["JAKH_STDIN"],"wb").write(sys.stdin.buffer.read())\n')
            for name in ('git', 'gcloud'):
                (root / name).chmod(0o700)
            run = subprocess.run(['bash', str(script), 'b' * 40], capture_output=True, text=True,
                env={**os.environ, 'PATH': str(root) + os.pathsep + os.environ['PATH'],
                     'JAKH_ARGS': str(root / 'args.json'), 'JAKH_STDIN': str(root / 'stdin')})
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(set(json.loads((root / 'args.json').read_text())[4:]), paths)
            self.assertEqual((root / 'stdin').read_bytes(), b'synthetic-archive')
            self.assertEqual(run.stdout, '')

    def test_exact_parent_and_overlay_preserve_every_recovery_gate(self):
        code = '''import json, update_public_browser_review as r
r.configure()
u=r.I.M.U
print(json.dumps({'app':u.APP,'parent':r.I.M.PARENT_APP,'source':r.I.M.PARENT_SOURCE,'files':u.FILES,'versions':u.VERSIONS,'parent_versions':r.I.M.PARENT_VERSIONS,'added':u.ADDED_FILES,'enrich':u.ENRICH_DEMO,'rollback':u.ROLLBACK_PARENTS,'tables':u.R.TABLES,'acceptance':u.AFTER_UPGRADE_CHECK}))'''
        result = json.loads(subprocess.check_output([sys.executable, '-B', '-c', code],
            cwd=ROOT / 'deploy/release', text=True))
        self.assertEqual(result['parent'], 'jakh-demo-r28-live')
        self.assertEqual(result['source'], '36e156ac9feb4495b92d63942079be89209be8a5')
        self.assertEqual(result['app'], 'jakh-demo-r29-live')
        self.assertEqual(set(result['files']), set(release.FILES))
        self.assertEqual(result['added'], [])
        self.assertFalse(result['enrich'])
        self.assertEqual(result['rollback'], ['jakh-demo-r28-live'])
        self.assertEqual(len(result['versions']), 13)
        self.assertEqual(result['parent_versions']['jakh_ai'], '20.0.1.3.0')
        self.assertEqual(result['parent_versions']['jakh_resources'], '20.0.1.20.0')
        self.assertEqual(result['versions']['jakh_resources'], '20.0.1.21.0')
        self.assertTrue(set(release.PRESERVED_TABLES) <= set(result['tables']))
        for term in ('Broad native form coverage', 'Native RTL', 'inspect_arch', 'search_view_id', 'settings.new'):
            self.assertIn(term, result['acceptance'])

    def test_transport_checksums_and_complete_support_closure(self):
        script = (ROOT / 'deploy/release/run_public_browser_review.sh').read_text()
        paths = set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script, re.M))
        hashes = dict((path, sha) for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', script))
        self.assertEqual(paths, set(hashes))
        for path, sha in hashes.items():
            self.assertEqual(hashlib.sha256(source_bytes(path, release='r29')).hexdigest(), sha, path)
        self.assertTrue(set(release.FILES) <= paths)
        self.assertIn('scripts/verify_browser_bindings.py', paths)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            for path in paths:
                destination = target / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(source_bytes(path, release='r29'))
            run = subprocess.run([sys.executable, '-B', str(target / 'deploy/release/update_public_browser_review.py'), '--help'], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn('R29', run.stdout)


if __name__ == '__main__':
    unittest.main()
