"""Release controller safety gates, with Docker simulated (no containers are touched)."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_release_controller', ROOT / 'deploy/release/release.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class ReleaseController(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='jakh-release-controller-')
        self.addCleanup(self.temporary.cleanup)
        patcher = mock.patch.object(release, 'RELEASE_ROOT', Path(self.temporary.name) / 'root')
        patcher.start()
        self.addCleanup(patcher.stop)

    def live(self, image=None, running=True):
        image = image or release.PARENT_IMAGE
        return mock.patch.multiple(release, running=mock.Mock(return_value=running),
                                   inspect=mock.Mock(return_value={'Image': image}), exists=mock.Mock(return_value=False))

    def test_stages_refuse_to_run_out_of_order(self):
        for stage in (release.stage_backup, release.stage_rehearse, release.stage_cutover, release.stage_rollback):
            with self.subTest(stage=stage.__name__), self.live(), self.assertRaises(release.Stop):
                stage(None)

    def test_build_refuses_when_live_is_not_the_observed_image(self):
        with self.live(image='sha256:' + 'f' * 64), self.assertRaises(release.Stop) as stopped:
            release.stage_build(None)
        self.assertIn('parent image', str(stopped.exception))

    def test_cutover_requires_a_passed_rehearsal(self):
        release.receipt('build', {'candidate_image_id': 'sha256:' + 'b' * 64})
        release.receipt('rehearse', {'passed': False})
        with self.live(), self.assertRaises(release.Stop) as stopped:
            release.stage_cutover(None)
        self.assertIn('Rehearsal did not pass', str(stopped.exception))

    def test_accepting_a_rehearsal_tolerates_only_known_limitations_and_framework_tables(self):
        good = {'login': True, 'pdf_under_odoo_memory_cap': False,
                'business_counts_changed': {'orm_signaling_registry': [10, 19]}}
        release.receipt('rehearse', {'passed': False, 'results': good})
        with mock.patch.object(release, 'clean_rehearsal'):
            release.stage_accept_rehearsal(None)
        self.assertTrue(release.read_receipt('rehearse')['passed'])
        for bad in ({**good, 'login': False}, {**good, 'business_counts_changed': {'account_move': [30, 31]}}):
            release.receipt('rehearse', {'passed': False, 'results': bad})
            with self.subTest(bad=bad), mock.patch.object(release, 'clean_rehearsal'), self.assertRaises(release.Stop):
                release.stage_accept_rehearsal(None)

    def test_mail_stage_needs_the_cutover_and_a_plausible_key_before_changing_anything(self):
        with self.live(), self.assertRaises(release.Stop):
            release.stage_mail(None)
        release.receipt('cutover', {'results': {}})
        release.receipt('build', {'website_image_id': 'sha256:' + 'c' * 64})
        with self.live(), mock.patch('getpass.getpass', return_value='too-short'), \
                mock.patch.object(release, 'compose') as compose, self.assertRaises(release.Stop) as stopped:
            release.stage_mail(None)
        self.assertIn('nothing was changed', str(stopped.exception))
        compose.assert_not_called()
        self.assertFalse((release.RELEASE_ROOT / 'web').exists())

    def test_expected_delta_matches_the_launcher_file_count(self):
        delta = json.loads((ROOT / 'deploy/release/expected-delta.json').read_text())
        spec = importlib.util.spec_from_file_location('jakh_release_launcher_count', ROOT / 'deploy/release/promoted_launcher.py')
        launcher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(launcher)
        self.assertEqual(len(delta['changed']) + len(delta['new']), launcher.EXPECTED_FILE_COUNT)
        self.assertEqual((delta['release'], launcher.EXPECTED_RELEASE), (release.RELEASE, release.RELEASE))

    def test_receipts_are_private_and_record_the_release(self):
        data = release.receipt('facts-check', {'value': 1})
        path = release.RELEASE_ROOT / 'facts-check.receipt.json'
        self.assertEqual(oct(path.stat().st_mode & 0o777), '0o600')
        self.assertEqual(json.loads(path.read_text())['release'], release.RELEASE)
        self.assertEqual(data['value'], 1)

    def test_business_tables_exclude_framework_bookkeeping_and_the_new_table(self):
        counts = {'account_move': 30, 'ir_ui_view': 900, 'mail_message': 10, 'jakh_website_enquiry': 0, 'project_project': 4}
        self.assertEqual(release.business(counts), {'account_move': 30, 'project_project': 4})

    def test_failed_commands_stop_with_a_short_reason(self):
        with self.assertRaises(release.Stop) as stopped:
            release.run('sh', '-c', 'echo boom >&2; exit 3')
        self.assertIn('boom', str(stopped.exception))


if __name__ == '__main__':
    unittest.main()
