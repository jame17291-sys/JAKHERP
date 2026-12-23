"""Recovery must never target the live ERP or delete unrelated Docker objects."""
from pinned_server import checked_hostname
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('demo_restore_check', ROOT / 'deploy/release/demo_restore_check.py')
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class RestoreCheck(unittest.TestCase):
    def test_release_specific_hashes_cannot_be_confused_with_the_old_snapshot(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            backup = root / 'parent-backup'
            backup.mkdir(mode=0o700)
            hashes = {}
            for name in ('jakh_prod.dump', 'data.tar'):
                (backup / name).write_bytes(b'new snapshot fixture:' + name.encode())
                hashes[name] = M.digest(backup / name)
            (root / 'parent-backup.private.json').write_text(json.dumps({'backup': {
                'dump_sha256': hashes['jakh_prod.dump'], 'data_sha256': hashes['data.tar']}}))
            self.assertEqual(M.check_archives(root, hashes), backup)
            with self.assertRaisesRegex(RuntimeError, 'pinned verification'):
                M.check_archives(root, M.SNAPSHOTS['r19-20261109']['hashes'])

    def test_new_snapshot_file_count_is_explicit_and_does_not_relax_the_old_check(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [('.owner-enrolled', b'jakh_prod\n', tarfile.REGTYPE)]
            entries += [('filestore/jakh_prod/%s' % i, b'content', tarfile.REGTYPE) for i in range(326)]
            self.archive(root / 'data.tar', entries)
            for name in ('new', 'old'):
                (root / name).mkdir()
            self.assertEqual(M.restore_files(root / 'data.tar', root / 'new', 327), 327)
            with self.assertRaisesRegex(RuntimeError, 'file count'):
                M.restore_files(root / 'data.tar', root / 'old')

    def test_private_inventory_requires_the_completed_correct_parent_and_safe_counts(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            counts = {key: 1 for key in ('res_users', 'res_company', 'account_move', 'account_move_line', 'ir_module_module')}
            receipt = {'parent_app': 'jakh-maintenance-r14-live', 'parent_image':
                'sha256:c27f8cbb186ec99c01ce68e597c7452dd631a5bad5d950daa1c01cdc5e511452',
                'application_restarted': True, 'backup': {'counts': counts}}
            file = root / 'parent-backup.private.json'
            file.write_text(json.dumps(receipt))
            self.assertEqual(M.recorded_table_counts(root), counts)
            for key, value in (('res_users', True), ('bad;sql', 1), ('res_users', -1)):
                with self.subTest(key=key, value=value):
                    changed = dict(counts)
                    changed[key] = value
                    receipt['backup']['counts'] = changed
                    file.write_text(json.dumps(receipt))
                    with self.assertRaisesRegex(RuntimeError, 'parent table inventory'):
                        M.recorded_table_counts(root)
            receipt['application_restarted'] = False
            file.write_text(json.dumps(receipt))
            with self.assertRaisesRegex(RuntimeError, 'completed r14'):
                M.recorded_table_counts(root)

    def test_all_restored_tables_and_counts_must_match_not_only_headline_totals(self):
        expected = {'account_move': 431, 'custom_records': 7}
        with patch.object(M, 'sql', side_effect=[json.dumps(sorted(expected)), json.dumps(expected)]):
            self.assertEqual(M.validate_table_counts('sandbox', expected), 2)
        with patch.object(M, 'sql', side_effect=[json.dumps(sorted(expected)), json.dumps({**expected, 'custom_records': 6})]):
            with self.assertRaisesRegex(RuntimeError, 'table counts differ'):
                M.validate_table_counts('sandbox', expected)
        with patch.object(M, 'sql', return_value='["account_move"]') as query:
            with self.assertRaisesRegex(RuntimeError, 'tables differ'):
                M.validate_table_counts('sandbox', expected)
            self.assertEqual(query.call_count, 1)

    def test_restored_counts_follow_the_fresh_private_inventory(self):
        expected = {'res_users': 44, 'res_company': 2, 'account_move': 432, 'account_move_line': 1018}
        actual = {'users': 44, 'companies': 2, 'journal_entries': 432, 'journal_lines': 1018, 'installed_modules': 142}
        with patch.object(M, 'sql', side_effect=[json.dumps(actual), 'True', '0', '[]']), \
             patch.object(M, 'validate_table_counts', return_value=600) as tables:
            result = M.validate_database('sandbox', Path('/unused'), expected)
            self.assertEqual(result['checked_public_tables'], 600)
            tables.assert_called_once_with('sandbox', expected)

    def test_unknown_snapshot_is_rejected_before_docker(self):
        with patch.object(M.os, 'getuid', return_value=0), \
             patch.object(M.socket, 'gethostname', return_value=checked_hostname(M)), \
             patch.object(M, 'command') as run:
            with self.assertRaisesRegex(RuntimeError, 'Unknown backup snapshot'):
                M.main('unreviewed-backup')
            run.assert_not_called()

    def test_changed_archives_or_unverified_receipt_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            backup = root / 'parent-backup'
            backup.mkdir(mode=0o700)
            hashes = {}
            for name in ('jakh_prod.dump', 'data.tar'):
                (backup / name).write_bytes(name.encode())
                hashes[name] = M.digest(backup / name)
            receipt = root / 'parent-backup.private.json'
            with self.assertRaisesRegex(RuntimeError, 'receipt'):
                M.check_archives(root)
            receipt.write_text(json.dumps({'backup': {'dump_sha256': hashes['jakh_prod.dump'],
                                                      'data_sha256': hashes['data.tar']}}))
            with patch.object(M, 'HASHES', hashes):
                self.assertEqual(M.check_archives(root), backup)
                (backup / 'data.tar').write_bytes(b'changed')
                with self.assertRaisesRegex(RuntimeError, 'pinned verification'):
                    M.check_archives(root)

    def archive(self, path, entries):
        with tarfile.open(path, 'w') as archive:
            for name, content, kind in entries:
                member = tarfile.TarInfo(name)
                member.type = kind
                member.size = len(content)
                archive.addfile(member, io.BytesIO(content) if kind == tarfile.REGTYPE else None)

    def test_sandbox_has_no_live_mounts_or_network_and_limits_resources(self):
        args = M.sandbox_args('unique', 'token', Path('/private/run'), Path('/private/backup'))
        self.assertEqual(args[args.index('--network') + 1], 'none')
        self.assertNotIn('-p', args)
        self.assertIn('768m', args)
        self.assertIn('type=bind,src=/private/backup,dst=/backup,readonly', args)
        self.assertIn('type=bind,src=/private/run/pg,dst=/var/lib/postgresql/data', args)
        self.assertNotIn('jakh-access-presets', ' '.join(args))
        self.assertIn('listen_addresses=', args)

    def test_traversal_links_and_devices_refused_before_extraction(self):
        for name, kind in (('../escape', tarfile.REGTYPE), ('/escape', tarfile.REGTYPE),
                           ('link', tarfile.SYMTYPE), ('hardlink', tarfile.LNKTYPE),
                           ('device', tarfile.CHRTYPE)):
            with self.subTest(name=name, kind=kind), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                self.archive(root / 'data.tar', [(name, b'x', kind)])
                (root / 'data').mkdir()
                with self.assertRaisesRegex(RuntimeError, 'Unsafe'):
                    M.restore_files(root / 'data.tar', root / 'data')

    def test_restored_files_and_marker_verified(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            entries = [('./.owner-enrolled', b'jakh_prod\n', tarfile.REGTYPE)]
            entries += [('filestore/jakh_prod/%s' % i, b'content', tarfile.REGTYPE) for i in range(329)]
            self.archive(root / 'data.tar', entries)
            (root / 'data').mkdir()
            self.assertEqual(M.restore_files(root / 'data.tar', root / 'data'), 330)
            self.assertEqual((root / 'data/filestore/jakh_prod/1').read_bytes(), b'content')

    def test_wrong_marker_or_duplicate_file_refused(self):
        for entries, message in (([('.owner-enrolled', b'other', tarfile.REGTYPE)], 'marker'),
                                 ([('a', b'1', tarfile.REGTYPE), ('./a', b'2', tarfile.REGTYPE)], 'Duplicate')):
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                self.archive(root / 'data.tar', entries)
                (root / 'data').mkdir()
                with self.assertRaisesRegex(RuntimeError, message):
                    M.restore_files(root / 'data.tar', root / 'data')

    def test_counts_and_attachment_checksum_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            file = root / 'filestore/jakh_prod/ab/content'
            file.parent.mkdir(parents=True)
            file.write_bytes(b'attachment')
            checksum = hashlib.sha1(b'attachment').hexdigest()
            answers = [json.dumps(M.EXPECTED_COUNTS), 'True', '0', json.dumps([['ab/content', checksum]])]
            with patch.object(M, 'sql', side_effect=answers):
                self.assertEqual(M.validate_database('sandbox', root)['checked_database_attachments'], 1)
            file.write_bytes(b'wrong content')
            with patch.object(M, 'sql', side_effect=answers), self.assertRaisesRegex(RuntimeError, 'checksum'):
                M.validate_database('sandbox', root)

    def test_wrong_counts_missing_files_and_unsafe_paths_refused(self):
        with patch.object(M, 'sql', return_value='{}'), self.assertRaisesRegex(RuntimeError, 'counts'):
            M.validate_database('sandbox', Path('/unused'))
        for filename, message in (('ab/missing', 'checksum'), ('../escape', 'Unsafe')):
            answers = [json.dumps(M.EXPECTED_COUNTS), 'True', '0', json.dumps([[filename, 'a' * 40]])]
            with patch.object(M, 'sql', side_effect=answers), self.assertRaisesRegex(RuntimeError, message):
                M.validate_database('sandbox', Path('/unused'))

    def test_cleanup_refuses_other_container_even_with_same_name(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'owned'
            path.mkdir()
            response = subprocess.CompletedProcess([], 0, b'other-owner\n', b'')
            with patch.object(M.subprocess, 'run', return_value=response), patch.object(M, 'command') as run:
                with self.assertRaisesRegex(RuntimeError, 'ownership'):
                    M.cleanup('sandbox', 'token', path)
                run.assert_not_called()
                self.assertTrue(path.exists())

    def test_cleanup_removes_only_labelled_sandbox(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'owned'
            path.mkdir()
            response = subprocess.CompletedProcess([], 0, b'token\n', b'')
            with patch.object(M.subprocess, 'run', return_value=response), patch.object(M, 'command') as run:
                M.cleanup('sandbox', 'token', path)
                run.assert_called_once_with('docker', 'rm', '-f', 'sandbox')
                self.assertFalse(path.exists())

    def test_restore_failure_still_cleans_sandbox_without_touching_live_app(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            def command(*args, **kwargs):
                if 'pg_restore' in args:
                    raise M.CommandFailure(args[:3], b'private diagnostic')
                return ''
            with patch.object(M, 'ROOT', root), patch.object(M.os, 'getuid', return_value=0), \
                 patch.object(M.socket, 'gethostname', return_value=checked_hostname(M)), \
                 patch.object(M, 'check_archives', return_value=root / 'backup'), \
                 patch.object(M.shutil, 'disk_usage', return_value=type('Disk', (), {'free': 3 * 1024**3})()), \
                 patch.object(M, 'restore_files', return_value=330), \
                 patch.object(M.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)), \
                 patch.object(M, 'command', side_effect=command) as calls, patch.object(M, 'cleanup') as cleanup:
                with self.assertRaisesRegex(RuntimeError, 'diagnostic retained privately'):
                    M.main()
                cleanup.assert_called_once()
                self.assertNotIn('jakh-maintenance-r14-live', str(calls.call_args_list))
                self.assertEqual(len(list(root.glob('restore-error-*.private.log'))), 1)

    def test_wrong_host_refuses_before_docker_or_filesystem_changes(self):
        with patch.object(M.os, 'getuid', return_value=0), \
             patch.object(M.socket, 'gethostname', return_value='other'), patch.object(M, 'command') as run:
            with self.assertRaisesRegex(RuntimeError, 'recorded VM'):
                M.main()
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
