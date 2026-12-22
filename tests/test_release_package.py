"""scripts/make_release_package.py rebuilds the 9 December dashboard-order release (which ran on the VM) from Git.

The payload, overlay, Dockerfile and .dockerignore must be byte for byte the ones that ran; the controller may differ
only by the reviewed additions since (progress lines, the combined `rehearse` command, the server's name read at run
time instead of written in the file). Anything else that changes a line of the proven controller fails here and needs
its own review.
"""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PROVEN = ROOT / 'handover/dashboard-box-order-2026-12-09/release-controls'
sys.path.insert(0, str(ROOT / 'scripts'))

ADDED_LINE = re.compile(
    r"^\s*(step\('[^']*'( \+ UPGRADE \+ '[^']*')?\)"            # a progress line
    r"|def step\(text\):|def rehearse\(\):"                       # the two new functions
    r'|"""(Progress for the owner|The read-only check, the off-server backup)[^"]*"""'
    r'|print\(f"JAKH_DASHBOARD_ORDER_STEP \{datetime\.now\(timezone\.utc\):%H:%M:%S\} \{text\}", flush=True\)'
    r"|outside_reset_window\(\)|offsite_backup\(\)|prepare\(\)"
    r"|assert len\(sys\.argv\) == 2 and sys\.argv\[1\] in \('inspect','backup','prepare','rehearse','promote','rollback'\)"
    r"|\{'backup':offsite_backup,'prepare':prepare,'rehearse':rehearse,'promote':promote,'rollback':rollback\}\[sys\.argv\[1\]\]\(\)"
    r"|assert os\.getuid\(\) == 0 and socket\.gethostname\(\) == os\.environ\.get\('JAKH_DEMO_INSTANCE'\), "
    r"'Run as root on the server RUNBOOK\.md names'"
    r"|)\s*$")
REMOVED_LINE = re.compile(
    r"^\s*(assert len\(sys\.argv\) == 2 and sys\.argv\[1\] in \('inspect','backup','prepare','promote','rollback'\)"
    r"|\{'backup':offsite_backup,'prepare':prepare,'promote':promote,'rollback':rollback\}\[sys\.argv\[1\]\]\(\)"
    r"|assert os\.getuid\(\) == 0 and socket\.gethostname\(\) == '[a-z][a-z0-9-]*')\s*$")
# The server's name, project, zone, bucket, login and addresses stay out of the tool and of what it writes.
SERVER_IDENTITY = (r'instance-\d{8}', r'project-[0-9a-f]{8}', r'jakh-erp-backups-\d+', r'us-central1',
                   r'compute ssh [A-Za-z0-9._-]+@')


def body(text):
    """A Python file without its module docstring (the docstrings are written per release)."""
    return text[text.index('"""', 3) + 3:] if text.startswith('"""') else text


@unittest.skipUnless(shutil.which('git') and (ROOT / '.git').exists(), 'needs the Git history')
class ReleasePackageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import make_release_package
        cls.tool = make_release_package
        cls.folder = Path(tempfile.mkdtemp())
        rollout = (PROVEN / 'erp-rollout.py').read_text()
        feature = rollout[rollout.index('# Read-only, after the upgrade:'):rollout.index("''' % {'versions':")]
        (cls.folder / 'feature.py').write_text(feature)
        (cls.folder / 'release.json').write_text(json.dumps({
            'slug': 'dashboard-order', 'date': '20261209', 'title': 'Drag the boxes on every dashboard',
            'label': 'dashboard-order', 'source_commit': '009501005707af16d7519a8c1c184d486c7d3a28',
            'parent_package': 'handover/workspace-report-order-2026-12-08', 'parent_label': 'report-order'}))
        # Reproduce a historical package offline. The build gate is tested separately.
        with patch.object(make_release_package, 'verify_published_source') as verify_source:
            cls.result = make_release_package.build(cls.folder / 'release.json', cls.folder / 'release-controls')
        verify_source.assert_called_once_with('009501005707af16d7519a8c1c184d486c7d3a28')
        cls.built = cls.folder / 'release-controls'

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.folder)

    def test_payload_overlay_and_image_files_are_the_ones_that_ran(self):
        for name in ('payload.json', 'Dockerfile', '.dockerignore'):
            with self.subTest(name=name):
                self.assertEqual((self.built / name).read_bytes(), (PROVEN / name).read_bytes())
        self.assertEqual(sorted(p.name for p in (self.built / 'payload').iterdir()),
                         sorted(p.name for p in (PROVEN / 'payload').iterdir()))
        for path in (PROVEN / 'payload').iterdir():
            self.assertEqual((self.built / 'payload' / path.name).read_bytes(), path.read_bytes())
        self.assertEqual(body((self.built / 'erp-overlay.py').read_text()), body((PROVEN / 'erp-overlay.py').read_text()))

    def test_the_controller_differs_from_the_one_that_ran_only_by_reviewed_additions(self):
        import difflib
        proven = body((PROVEN / 'erp-rollout.py').read_text()).splitlines()
        built = body((self.built / 'erp-rollout.py').read_text()).splitlines()
        removed = [line for line in difflib.ndiff(proven, built) if line.startswith('- ')]
        added = [line for line in difflib.ndiff(proven, built) if line.startswith('+ ')]
        self.assertEqual(len(removed), 3)
        for line in removed:
            self.assertRegex(line[2:], REMOVED_LINE)
        for line in added:
            self.assertRegex(line[2:], ADDED_LINE)
        self.assertGreaterEqual(sum('step(' in line for line in added), 15)
        compile((self.built / 'erp-rollout.py').read_text(), 'erp-rollout.py', 'exec')

    def test_names_and_runbook(self):
        names = self.tool.names('dashboard-followups', '20261209')
        self.assertEqual(names['RELEASE'], 'jakh-demo-20261209-dashboard-followups')
        self.assertEqual(names['APP'], 'jakh-demo-r47-dashboard-followups-live')
        self.assertEqual(names['PREFIX'], 'JAKH_DASHBOARD_FOLLOWUPS')
        self.assertEqual(self.tool.joined(['a', 'b', 'c']), 'a, b and c')
        self.assertEqual(self.tool.literal_set([]), 'set()')
        self.result['controls'] = self.built
        old_root = self.tool.ROOT
        try:
            self.tool.ROOT = self.folder.parent
            text = self.tool.runbook(self.result, 'f' * 40)
        finally:
            self.tool.ROOT = old_root
        self.assertIn('ffffffffffffffffffffffffffffffffffffffff', text)
        self.assertIn('erp-rollout.py rehearse', text)
        self.assertIn('erp-rollout.py promote', text)
        self.assertIn(self.tool.sha256((self.built / 'payload.json').read_bytes()).hexdigest() + '  payload.json', text)
        self.assertIn('jakh-demo-r47-workspace-order-live', text)
        self.assertNotIn('@@', text)
        self.assertIn('/commit/' + 'f' * 40 + '/checks', text)  # green checks, native tests included, before Step 1
        self.assertIn('SOURCE=' + self.result['spec']['source_commit'], text)
        self.assertLess(text.index('for COMMIT in "$REF" "$SOURCE"'), text.index('archive --format=tar.gz'))
        # Every command reads the server from Cloud Shell's private file first and passes the instance to the controller.
        self.assertEqual(text.count('. ~/.jakh-demo-release/server.env && : "${JAKH_DEMO_VM:?}"'), 4)
        self.assertEqual(text.count('gcloud compute ssh "$JAKH_DEMO_VM" --zone "$JAKH_DEMO_ZONE" --project "$JAKH_DEMO_PROJECT"'), 4)
        self.assertEqual(text.count("--setenv=JAKH_DEMO_INSTANCE='\"${JAKH_DEMO_VM#*@}\"'"), 3)
        for pattern in SERVER_IDENTITY:
            self.assertIsNone(re.search(pattern, text), pattern)

    def test_no_server_identity_is_written_in_the_tool_or_what_it_makes(self):
        """The repository is public: the server is named only in Cloud Shell (deploy/release/server.env.example.sh)."""
        files = [ROOT / 'scripts/make_release_package.py', *sorted((ROOT / 'scripts/release_templates').iterdir()),
                 ROOT / 'deploy/tenants/demo.json', ROOT / 'deploy/release/server.env.example.sh',
                 self.built / 'erp-rollout.py', self.built / 'erp-overlay.py', self.built / 'Dockerfile']
        for path in files:
            text = path.read_text()
            for pattern in SERVER_IDENTITY:
                self.assertIsNone(re.search(pattern, text), '%s names %s' % (path.name, pattern))

    def test_the_controller_runs_only_on_the_server_the_runbook_names(self):
        """The guard of the built controller, run with synthetic names: only root on the named machine passes."""
        from types import SimpleNamespace
        rollout = (self.built / 'erp-rollout.py').read_text()
        start = rollout.index('assert ', rollout.index('def preflight('))
        guard = compile(rollout[start:rollout.index('\n', start)].strip(), 'guard', 'exec')
        for uid, host, env, allowed in ((0, 'jakh-sample-vm', 'jakh-sample-vm', True),
                                        (0, 'jakh-sample-vm', None, False),
                                        (0, 'jakh-other-vm', 'jakh-sample-vm', False),
                                        (1000, 'jakh-sample-vm', 'jakh-sample-vm', False)):
            environ = {} if env is None else {'JAKH_DEMO_INSTANCE': env}
            names = {'os': SimpleNamespace(getuid=lambda uid=uid: uid, environ=environ),
                     'socket': SimpleNamespace(gethostname=lambda host=host: host)}
            with self.subTest(uid=uid, host=host, env=env):
                if allowed:
                    exec(guard, names)
                else:
                    with self.assertRaises(AssertionError):
                        exec(guard, names)

    def test_source_must_be_reachable_from_the_fetched_github_main(self):
        source = self.result['spec']['source_commit']
        remote = b'git@github.com:jame17291-sys/JAKHERP.git\n'
        for revision, published in ((source, True), (source + '^', False)):
            with self.subTest(published=published):
                main = self.tool.git('rev-parse', revision).strip()
                with patch.object(self.tool, 'git', side_effect=[remote, main + b'\trefs/heads/main\n', b'']) as git:
                    if published:
                        self.tool.verify_published_source(source)
                    else:
                        with self.assertRaisesRegex(SystemExit, 'is not on GitHub main'):
                            self.tool.verify_published_source(source)
                    git.assert_called_with('fetch', '--no-tags', '--no-write-fetch-head', remote.decode().strip(), main.decode())

    def test_source_check_refuses_an_unavailable_or_unrelated_origin(self):
        source = self.result['spec']['source_commit']
        with patch.object(self.tool, 'git', return_value=b'https://github.com/fork/JAKHERP.git\n'):
            with self.assertRaisesRegex(SystemExit, 'origin must point to'):
                self.tool.verify_published_source(source)
        error = subprocess.CalledProcessError(128, 'git ls-remote')
        with patch.object(self.tool, 'git', side_effect=[b'https://github.com/jame17291-sys/JAKHERP.git\n', error]):
            with self.assertRaisesRegex(SystemExit, 'could not verify GitHub main'):
                self.tool.verify_published_source(source)

    def test_parent_of_a_hand_made_package_is_read_from_its_controller(self):
        parent = self.tool.parent_facts('handover/dashboard-box-order-2026-12-09')
        self.assertEqual(parent['app'], 'jakh-demo-r47-dashboard-order-live')
        self.assertEqual(parent['release'], 'jakh-demo-20261209-dashboard-order')
        self.assertEqual(parent['commit'], '009501005707af16d7519a8c1c184d486c7d3a28')
        self.assertEqual(parent['source'], '3b462f304338cfad6bc76d58c73b8264c3244864e6cbcfc526d0e48702cb0c20')

    def test_a_parent_whose_commit_was_never_pushed_uses_its_checked_equivalent(self):
        """The live role-centre fix was built from 229cdaa, which is not in Git; bbae77a rebuilds its runtime."""
        folder = 'handover/live-role-centre-fix-2026-12-10'
        parent = self.tool.parent_facts(folder)
        self.assertEqual(parent['commit'], 'bbae77ac110066be7e4d3df563b203ccb6452e89')
        self.assertEqual(parent['release'], 'jakh-demo-20261210-role-centre-fix')
        self.assertEqual(parent['app'], 'jakh-demo-r47-role-centre-fix-live')
        # The digest the live receipt names (owner's read-only check, 15 December 2026).
        self.assertTrue(parent['source'].startswith('46751a14205aa3a8'))
        payload = json.loads((ROOT / folder / 'release-controls/payload.json').read_text())
        self.assertEqual(payload['source_commit'], '229cdaa4553c872817f4bc00018ff5cc716502ec')
        # main before the source was brought in: it builds the dashboard follow-ups files, not the live fix.
        with self.assertRaises(SystemExit) as refused:
            self.tool.equivalent_commit(payload, self.tool.git('rev-parse', '6c26ce0').decode().strip())
        self.assertIn('changes [] since', str(refused.exception))
        with self.assertRaises(SystemExit):
            self.tool.equivalent_commit(payload, 'bbae77a')  # abbreviated: refused


if __name__ == '__main__':
    unittest.main()
