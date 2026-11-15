"""Archive-first retirement of the three stopped R38/R39 runs (15 November 2026). Synthetic folders only."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))

import cleanup_failed_r38_r39 as clean  # noqa: E402

R37_IMAGE = 'sha256:' + '3' * 64
CUTOVER = 'public-r38-live-4baba456fd38'
SECOND_CUTOVER = 'public-r38-live-1c1f1c183299'  # Observed on the VM: also reached the cutover and rolled back.


class FailedAttemptCleanup(unittest.TestCase):
    def fixture(self, home):
        passed = home / clean.LIVE_FOLDER
        (passed / 'before').mkdir(parents=True, mode=0o700)
        passed.chmod(0o700)
        (passed / 'state.private.json').write_text(json.dumps({
            'root': clean.LIVE_FOLDER, 'source': clean.R38_SOURCE, 'release': clean.LIVE_RELEASE, 'image': clean.LIVE_IMAGE,
            'committed': True, 'passed': True, 'parent_app': clean.ROLLBACK_APP, 'parent_release': clean.ROLLBACK_RELEASE,
            'parent_image': R37_IMAGE, 'bucket': clean.BUCKET}))
        (passed / 'before/pg.tar').write_text('Synthetic R37 rollback checkpoint')
        copies = []
        for name, expected in clean.ATTEMPTS.items():
            root = home / name
            root.mkdir(mode=0o700)
            cutover = expected['cutover_started']
            state = {'root': name, 'source': expected['source'], 'release': expected['release'],
                     'parent_app': expected['parent_app'], 'parent_release': expected['parent_release'],
                     'parent_image': clean.LIVE_IMAGE if expected['parent_app'] == clean.LIVE_APP else R37_IMAGE,
                     'bucket': clean.BUCKET, 'committed': False, 'rolled_back': True,
                     'original_stopped': cutover, 'database_changed': cutover}
            if cutover:
                state['checkpoint_cloud_verified'] = True
            (root / 'state.private.json').write_text(json.dumps(state))
            (root / 'public-result.private.json').write_text('{}')
            for copy in ('sandbox', 'preflight-before') + (('before',) if cutover else ()):
                (root / copy).mkdir()
                (root / copy / 'synthetic.tar').write_text('Synthetic disposable copy')
                copies.append(root / copy)
        return copies

    def services(self, live_running=True, rollback_running=False, live_image=None):
        def inspect(name):
            if name == clean.LIVE_APP:
                return {'Image': live_image or clean.LIVE_IMAGE, 'State': {'Running': live_running}}
            if name == clean.ROLLBACK_APP:
                return {'Image': R37_IMAGE, 'State': {'Running': rollback_running}}
            raise AssertionError('unexpected container ' + name)
        return patch.object(clean.R, 'inspect', side_effect=inspect)

    def run_cleanup(self, home, archive=None, refs=None):
        with patch.object(clean, 'references', **(refs or {'return_value': ([], '[]')})), \
                patch.object(clean.R, 'WORK', home), patch.object(clean.R, 'phase'), \
                patch.object(clean.H, 'archived_tree', side_effect=archive or (lambda path, work, bucket: {'cloud_readback_verified': True})):
            return clean.cleanup(home, clean.BUCKET)

    def test_success_archives_every_copy_before_removing_only_those(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            copies = self.fixture(home)
            other = home / 'public-r37-live-0123456789ab' / 'before'
            other.mkdir(parents=True)
            archived = []

            def archive(path, work, bucket):
                self.assertTrue(all(copy.exists() for copy in copies), 'nothing is removed before every readback')
                self.assertEqual(bucket, clean.BUCKET + '/release-recovery/' + path.parent.name + '/retired-attempt/')
                archived.append(path)
                return {'cloud_readback_verified': True}
            with self.services():
                result = self.run_cleanup(home, archive)
            self.assertEqual(archived, copies)
            self.assertEqual(len(copies), 8, 'sandbox and preflight-before of three runs, and both superseded R38 cutover checkpoints')
            self.assertEqual(sorted(result['removed_copies']), sorted(str(c.relative_to(home)) for c in copies))
            self.assertTrue(all(not copy.exists() for copy in copies))
            self.assertTrue((home / clean.LIVE_FOLDER / 'before/pg.tar').exists(), 'the R37 rollback checkpoint stays')
            self.assertTrue(other.exists())
            for name in clean.ATTEMPTS:
                self.assertTrue((home / name / 'state.private.json').exists())
                self.assertTrue((home / name / 'public-result.private.json').exists())
            self.assertIn('free_before', result)
            self.assertIn('free_after', result)
            self.assertFalse(result['live_volumes_or_images_removed'])
            self.assertTrue((home / 'cleanup.receipt.json').exists())

    def test_cloud_failure_keeps_every_copy(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            copies = self.fixture(home)
            outcomes = iter([{'cloud_readback_verified': True}, RuntimeError('readback failed')])

            def archive(path, work, bucket):
                outcome = next(outcomes)
                if isinstance(outcome, Exception):
                    raise outcome
                return outcome
            with self.services(), self.assertRaises(RuntimeError):
                self.run_cleanup(home, archive)
            self.assertTrue(all(copy.exists() for copy in copies))

    def test_referenced_copy_is_never_archived_or_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            copies = self.fixture(home)
            with self.services(), patch.object(clean.H, 'archived_tree') as archive, \
                    patch.object(clean, 'references', return_value=([copies[0] / 'synthetic.tar'], '[]')), \
                    patch.object(clean.R, 'WORK', home), patch.object(clean.R, 'phase'):
                with self.assertRaises(RuntimeError):
                    clean.cleanup(home, clean.BUCKET)
                archive.assert_not_called()
            self.assertTrue(all(copy.exists() for copy in copies))

    def test_new_reference_after_readback_keeps_every_copy(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            copies = self.fixture(home)
            with self.services(), self.assertRaises(RuntimeError):
                self.run_cleanup(home, refs={'side_effect': [([], '[]'), ([copies[-1]], '[]')]})
            self.assertTrue(all(copy.exists() for copy in copies))

    def test_any_identity_difference_refuses_before_archiving(self):
        changes = (
            (SECOND_CUTOVER, {'database_changed': False}),
            (SECOND_CUTOVER, {'original_stopped': False}),
            (SECOND_CUTOVER, {'checkpoint_cloud_verified': False}),
            ('public-r39-live-a77275e9ff5b', {'source': clean.R38_SOURCE}),
            ('public-r39-live-a77275e9ff5b', {'committed': True}),
            ('public-r39-live-a77275e9ff5b', {'rolled_back': False}),
            ('public-r39-live-a77275e9ff5b', {'parent_image': R37_IMAGE}),
            (CUTOVER, {'checkpoint_cloud_verified': False}),
            (CUTOVER, {'bucket': 'gs://another-bucket'}),
            (clean.LIVE_FOLDER, {'committed': False}),
        )
        for folder, change in changes:
            with self.subTest(folder=folder, change=change), tempfile.TemporaryDirectory() as directory:
                home = Path(directory).resolve()
                copies = self.fixture(home)
                path = home / folder / 'state.private.json'
                path.write_text(json.dumps({**json.loads(path.read_text()), **change}))
                with self.services(), patch.object(clean.H, 'archived_tree') as archive, \
                        patch.object(clean, 'references', return_value=([], '[]')), \
                        patch.object(clean.R, 'WORK', home), patch.object(clean.R, 'phase'):
                    with self.assertRaises(RuntimeError):
                        clean.cleanup(home, clean.BUCKET)
                    archive.assert_not_called()
                self.assertTrue(all(copy.exists() for copy in copies))

    def test_live_and_rollback_services_must_be_exact(self):
        for services in ({'live_running': False}, {'rollback_running': True}, {'live_image': 'sha256:' + '9' * 64}):
            with self.subTest(services=services), tempfile.TemporaryDirectory() as directory:
                home = Path(directory).resolve()
                copies = self.fixture(home)
                with self.services(**services), patch.object(clean.H, 'archived_tree') as archive, \
                        patch.object(clean, 'references', return_value=([], '[]')), \
                        patch.object(clean.R, 'WORK', home), patch.object(clean.R, 'phase'):
                    with self.assertRaises(RuntimeError):
                        clean.cleanup(home, clean.BUCKET)
                    archive.assert_not_called()
                self.assertTrue(all(copy.exists() for copy in copies))

    def test_missing_r37_rollback_checkpoint_refuses(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            copies = self.fixture(home)
            (home / clean.LIVE_FOLDER / 'before/pg.tar').unlink()
            (home / clean.LIVE_FOLDER / 'before').rmdir()
            with self.services(), self.assertRaises(RuntimeError):
                self.run_cleanup(home)
            self.assertTrue(all(copy.exists() for copy in copies))

    def test_exact_allowlist(self):
        self.assertEqual(set(clean.ATTEMPTS), {'public-r38-live-4baba456fd38', 'public-r38-live-1c1f1c183299',
                                               'public-r39-live-a77275e9ff5b'})
        self.assertNotIn(clean.LIVE_FOLDER, clean.ATTEMPTS)
        self.assertEqual([name for name, item in clean.ATTEMPTS.items() if item['cutover_started']], [CUTOVER, SECOND_CUTOVER])
        self.assertEqual(clean.COPIES, ('sandbox', 'preflight-before', 'before'))

    def test_too_little_free_disk_refuses_before_any_upload(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            copies = self.fixture(home)
            with self.services(), patch.object(clean, 'free_bytes', return_value=clean.RESERVE_BYTES), \
                    patch.object(clean.H, 'archived_tree') as archive, self.assertRaisesRegex(RuntimeError, 'Not enough free disk'):
                self.run_cleanup(home, archive=archive)
            archive.assert_not_called()
            self.assertTrue(all(copy.exists() for copy in copies))

    def test_disk_filling_during_uploads_keeps_every_copy(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            copies = self.fixture(home)
            free = iter([10 << 30, 10 << 30, 10 << 30] + [clean.RESERVE_BYTES] * 20)
            archived = []

            def archive(path, work, bucket):
                archived.append(path)
                return {'cloud_readback_verified': True}
            with self.services(), patch.object(clean, 'free_bytes', side_effect=lambda home: next(free)), \
                    self.assertRaisesRegex(RuntimeError, 'Not enough free disk'):
                self.run_cleanup(home, archive)
            self.assertEqual(len(archived), 1, 'refused before the second copy was packed')
            self.assertTrue(all(copy.exists() for copy in copies))

    def test_copy_size_counts_regular_files_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve() / 'copy'
            (root / 'base').mkdir(parents=True)
            (root / 'base/a').write_bytes(b'x' * 1000)
            (root / 'b').write_bytes(b'y' * 24)
            (root / 'link').symlink_to('b')
            self.assertEqual(clean.tree_bytes(clean.H.signature(root)), 1024)

    def test_transport_pins_every_file_and_runs_only_the_cleanup(self):
        script = (ROOT / 'deploy/release/run_failed_attempt_cleanup.sh').read_text()
        paths = re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script, re.M)
        pairs = re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', script)
        self.assertEqual(paths, [path for _, path in pairs])
        for sha, path in pairs:
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), sha, path)
        program = ('import sys,os,json,modulefinder;root=os.path.abspath(".")+"/";'
                   'f=modulefinder.ModuleFinder(path=[root+"deploy/release",root+"scripts"]+sys.path);'
                   'f.run_script(root+"deploy/release/cleanup_failed_r38_r39.py");'
                   'print(json.dumps(sorted(m.__file__.replace(root,"") for m in f.modules.values() if (m.__file__ or "").startswith(root))))')
        needed = set(json.loads(subprocess.check_output([sys.executable, '-B', '-c', program], cwd=ROOT, text=True)))
        self.assertIn('deploy/release/rehearse_public_r19_recovery.py', needed)
        self.assertLessEqual(needed, set(paths), 'every local module the cleanup imports is pinned')
        self.assertIn('/deploy/release/cleanup_failed_r38_r39.py"', script)
        self.assertNotIn('update_public_', script.split('systemd-run', 1)[1])
        self.assertIn('df -h /', script)
        self.assertEqual(subprocess.run(['bash', '-n'], input=script, text=True).returncode, 0)


if __name__ == '__main__':
    unittest.main()
