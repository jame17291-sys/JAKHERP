"""The matched backup refuses wrong targets and recovers after every stop failure."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('demo_upgrade_backup_test', ROOT / 'deploy/release/demo_upgrade_backup.py')
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class DemoUpgradeBackup(unittest.TestCase):
    def controller(self):
        value = Mock()
        value.psql.return_value = '0'
        value.backup_into.return_value = {'dump_entries': 20, 'dump_bytes': 100, 'data_bytes': 2048}
        return value

    def test_restart_guard_failure_never_stops_the_demo(self):
        value = self.controller()
        value.require_restartable.side_effect = RuntimeError('not restartable')
        with self.assertRaises(RuntimeError):
            M.stop_backup_restart(value, Path('/unused'), 8810)
        value.stop_app.assert_not_called()
        value.start_and_check.assert_not_called()

    def test_every_failure_after_stop_attempt_still_restarts(self):
        for method in ('stop_app', 'psql', 'backup_into'):
            with self.subTest(method=method):
                value = self.controller()
                getattr(value, method).side_effect = RuntimeError('synthetic failure')
                with self.assertRaises(RuntimeError):
                    M.stop_backup_restart(value, Path('/unused'), 8810)
                value.start_and_check.assert_called_once_with(M.EXPECTED_APP, 8810)

    def test_other_database_clients_refuse_backup_and_restart(self):
        value = self.controller()
        value.psql.return_value = '1'
        with self.assertRaisesRegex(RuntimeError, 'Other database clients'):
            M.stop_backup_restart(value, Path('/unused'), 8810)
        value.backup_into.assert_not_called()
        value.start_and_check.assert_called_once()

    def test_invalid_backup_archive_still_restarts(self):
        value = self.controller()
        value.backup_into.return_value['dump_entries'] = 0
        with self.assertRaisesRegex(RuntimeError, 'archive validation'):
            M.stop_backup_restart(value, Path('/unused'), 8810)
        value.start_and_check.assert_called_once()

    def test_wrong_parent_or_pending_operations_refuse(self):
        facts = {'application': {'name': '/' + M.EXPECTED_APP, 'image': M.EXPECTED_IMAGE, 'running': True},
                 'database_inventory': {'demonstration_flag': 'True', 'pending_modules': None}}
        M.validate_observation(facts)
        facts['application']['image'] = 'another-image'
        with self.assertRaises(RuntimeError):
            M.validate_observation(facts)
        facts['application']['image'] = M.EXPECTED_IMAGE
        facts['database_inventory']['pending_modules'] = ['jakh_core']
        with self.assertRaises(RuntimeError):
            M.validate_observation(facts)

    def test_capacity_reserves_space_and_private_receipts_cannot_be_overwritten(self):
        with self.assertRaises(RuntimeError):
            M.require_capacity(M.MIN_RESERVE, 100, 100)
        self.assertEqual(M.require_capacity(M.MIN_RESERVE + 500, 100, 100), M.MIN_RESERVE + 400)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'receipt.json'
            M.private_json(path, {'ok': True})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(RuntimeError):
                M.private_json(path, {'ok': False})

    def test_changed_release_library_is_rejected_before_import(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'release.py'
            path.write_text('raise RuntimeError("unreviewed code executed")\n')
            with patch.object(M, 'HERE', Path(folder)):
                with self.assertRaisesRegex(RuntimeError, 'differs from the reviewed source'):
                    M.load('must_not_import', 'release.py')
