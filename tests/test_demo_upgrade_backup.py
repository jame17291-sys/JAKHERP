"""The matched backup refuses wrong targets and recovers after every stop failure."""
import importlib.util
import argparse
import io
from contextlib import nullcontext, redirect_stdout
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('demo_upgrade_backup_test', ROOT / 'deploy/release/demo_upgrade_backup.py')
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class DemoUpgradeBackup(unittest.TestCase):
    def test_preparation_name_cannot_escape_or_target_an_arbitrary_folder(self):
        self.assertEqual(M.preparation_name('demo-20261109-r19-preparation'), 'demo-20261109-r19-preparation')
        for value in ('../demo-20261109-r19-preparation', '/tmp/demo-20261109-r19-preparation',
                      'demo-20261109-r19-preparation/child', 'customer-live', '', 'demo-20261109-r19-preparation\n'):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                M.preparation_name(value)

    def test_release_specific_verify_uses_new_folder_without_changing_default(self):
        controller = self.controller()
        with tempfile.TemporaryDirectory() as folder:
            controller.RELEASES = Path(folder)
            name = 'demo-20261109-r19-preparation'
            with patch('sys.argv', ['backup-tool', 'verify', '--preparation', name]), \
                 patch.object(M, 'prepare', return_value=(controller, {}, {})), \
                 patch.object(M, 'reset_lock', return_value=nullcontext()), \
                 patch.object(M, 'verify_existing', return_value={'verified': True}) as verify, \
                 patch.object(M, 'stop_backup_restart') as stop, \
                 patch.object(M.os, 'umask'), redirect_stdout(io.StringIO()):
                M.main()
            verify.assert_called_once_with(controller, {}, Path(folder) / name)
            stop.assert_not_called()
            self.assertEqual(M.PREPARATION, 'demo-20261104-r16-preparation')

    def test_release_specific_backup_never_overwrites_an_existing_intent(self):
        controller = self.controller()
        with tempfile.TemporaryDirectory() as folder:
            controller.RELEASES = Path(folder)
            name = 'demo-20261109-r19-preparation'
            root = Path(folder) / name
            root.mkdir()
            intent = root / 'backup-intent.private.json'
            intent.write_text('original private evidence')
            with patch('sys.argv', ['backup-tool', 'backup', '--preparation', name]), \
                 patch.object(M, 'prepare', return_value=(controller, {}, {})), \
                 patch.object(M, 'stop_backup_restart') as stop, patch.object(M.os, 'umask'):
                with self.assertRaisesRegex(RuntimeError, 'already exists'):
                    M.main()
            self.assertEqual(intent.read_text(), 'original private evidence')
            stop.assert_not_called()

    def test_new_release_backup_preserves_the_old_archive_and_uses_new_target(self):
        controller = self.controller()
        with tempfile.TemporaryDirectory() as folder:
            controller.RELEASES = Path(folder)
            old = Path(folder) / M.PREPARATION / 'parent-backup'
            old.mkdir(parents=True)
            retained = old / 'jakh_prod.dump'
            retained.write_bytes(b'earlier matched backup')
            facts = {'application': {'id': 'same-parent'}, 'database': {}, 'website': {}, 'gateway': {}}
            controller.inspect.return_value = {'Id': 'same-parent'}
            name = 'demo-20261109-r19-preparation'
            def create_backup(_controller, target, _port):
                target.mkdir()
                (target / 'jakh_prod.dump').write_bytes(b'fresh matched backup')
                return {'dump_entries': 20, 'dump_bytes': 100, 'data_bytes': 2048}
            with patch('sys.argv', ['backup-tool', 'backup', '--preparation', name]), \
                 patch.object(M, 'prepare', return_value=(controller, facts, {})), \
                 patch.object(M, 'reset_lock', return_value=nullcontext()), \
                 patch.object(M, 'stop_backup_restart', side_effect=create_backup) as stop, \
                 patch.object(M.os, 'umask'), redirect_stdout(io.StringIO()):
                M.main()
            self.assertEqual(stop.call_args.args[1], Path(folder) / name / 'parent-backup')
            self.assertEqual(retained.read_bytes(), b'earlier matched backup')
            self.assertTrue((Path(folder) / name / 'parent-backup.private.json').is_file())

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

    def test_catalogue_uses_database_container_client_and_surfaces_failure(self):
        controller = self.controller()
        controller.LIVE_DB = 'observed-postgres'
        with tempfile.TemporaryDirectory() as folder:
            dump = Path(folder) / 'database.dump'
            dump.write_bytes(b'custom-format-fixture')
            result = subprocess.CompletedProcess([], 0, b'; archive header\n1; object\n2; another\n', b'')
            with patch.object(M.subprocess, 'run', return_value=result) as run:
                self.assertEqual(M.native_dump_catalogue(controller, dump), 2)
                self.assertEqual(run.call_args.args[0], ['docker', 'exec', '-i', 'observed-postgres', 'pg_restore', '--list'])
            error = subprocess.CompletedProcess([], 1, b'', b'pg_restore: unsupported archive version\n')
            with patch.object(M.subprocess, 'run', return_value=error):
                with self.assertRaisesRegex(RuntimeError, 'unsupported archive version'):
                    M.native_dump_catalogue(controller, dump)

    def test_empty_catalogue_is_never_a_success(self):
        with tempfile.TemporaryDirectory() as folder:
            dump = Path(folder) / 'database.dump'
            dump.write_bytes(b'fixture')
            result = subprocess.CompletedProcess([], 0, b'; header only\n', b'')
            with patch.object(M.subprocess, 'run', return_value=result):
                with self.assertRaisesRegex(RuntimeError, 'empty catalogue'):
                    M.native_dump_catalogue(self.controller(), dump)

    def make_data_archive(self, path, unsafe=None, database='jakh_prod'):
        with tarfile.open(path, 'w:') as archive:
            for name, content in [('./.owner-enrolled', (database + '\n').encode()),
                                  ('./filestore/' + database + '/aa/fixture', b'attachment contents')]:
                member = tarfile.TarInfo(name)
                member.size = len(content)
                archive.addfile(member, io.BytesIO(content))
            if unsafe:
                member = tarfile.TarInfo(unsafe)
                archive.addfile(member)

    def test_data_archive_checks_marker_and_filestore_without_extraction(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'data.tar'
            self.make_data_archive(path)
            result = M.data_archive_contents(path, 'jakh_prod')
            self.assertEqual(result['filestore_files'], 1)
            self.assertTrue(result['enrollment_marker_matches'])
            with self.assertRaisesRegex(RuntimeError, 'matching enrollment marker'):
                M.data_archive_contents(path, 'another_database')

    def test_unsafe_archive_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ('../outside', '/absolute'):
                path = Path(folder) / 'data.tar'
                self.make_data_archive(path, unsafe=name)
                with self.assertRaisesRegex(RuntimeError, 'Unsafe entry'):
                    M.data_archive_contents(path, 'jakh_prod')

    def test_engine_does_not_call_historical_erp_image_catalogue(self):
        controller = Mock()
        with patch.object(M, 'load', return_value=controller), patch.object(M, 'create_matched_archives') as archive:
            configured = M.engine()
            configured.backup_into(Path('/reviewed-target'), image=M.EXPECTED_IMAGE)
            archive.assert_called_once_with(controller, Path('/reviewed-target'))

    def test_existing_backup_is_verified_without_pausing_or_recreating_it(self):
        controller = self.controller()
        facts = {'application': {'id': 'observed-app'}, 'database': {'id': 'observed-db'}}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / 'parent-backup'
            target.mkdir(mode=0o700)
            for name in ('jakh_prod.dump', 'data.tar'):
                (target / name).write_bytes(b'original archive unchanged')
            M.private_json(root / 'backup-intent.private.json', {
                'parent': {'id': 'observed-app', 'image': M.EXPECTED_IMAGE},
                'database': {'id': 'observed-db'}})
            details = {'dump_sha256': 'a' * 64, 'data_sha256': 'b' * 64}
            with patch.object(M, 'validate_archives', return_value=details):
                result = M.verify_existing(controller, facts, root)
                self.assertFalse(result['demo_paused_for_verification'])
                self.assertFalse(result['new_backup_created'])
                self.assertTrue(M.verify_existing(controller, facts, root)['previously_verified'])
            for name in ('jakh_prod.dump', 'data.tar'):
                self.assertEqual((target / name).read_bytes(), b'original archive unchanged')
            controller.stop_app.assert_not_called()
            controller.start_and_check.assert_not_called()
            controller.backup_into.assert_not_called()

    def test_existing_backup_refuses_a_different_parent(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            M.private_json(root / 'backup-intent.private.json', {
                'parent': {'id': 'another-app', 'image': M.EXPECTED_IMAGE},
                'database': {'id': 'observed-db'}})
            with patch.object(M, 'validate_archives') as validate:
                with self.assertRaisesRegex(RuntimeError, 'does not match'):
                    M.verify_existing(self.controller(), {'application': {'id': 'expected'},
                                                        'database': {'id': 'observed-db'}}, root)
                validate.assert_not_called()

    def test_verify_command_never_enters_stop_or_backup_path(self):
        controller = self.controller()
        with tempfile.TemporaryDirectory() as folder:
            controller.RELEASES = Path(folder)
            with patch('sys.argv', ['backup-tool', 'verify']), \
                    patch.object(M, 'prepare', return_value=(controller, {}, {})) as prepare, \
                    patch.object(M, 'reset_lock', return_value=nullcontext()), \
                    patch.object(M, 'verify_existing', return_value={'verified': True}) as verify, \
                    patch.object(M, 'stop_backup_restart') as stop, \
                    patch.object(M.os, 'umask'), redirect_stdout(io.StringIO()):
                M.main()
                prepare.assert_called_once_with(check_capacity=False)
                verify.assert_called_once()
                stop.assert_not_called()
                controller.backup_into.assert_not_called()
