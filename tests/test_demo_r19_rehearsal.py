"""R19 rehearsal plans may mutate only an owned, disconnected backup copy."""
from pinned_server import checked_hostname
import ast
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('r19_rehearsal', ROOT / 'deploy/release/demo_r19_rehearsal.py')
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class R19Rehearsal(unittest.TestCase):
    def test_expected_ui_transform_matches_the_shipped_migration_sql(self):
        source=(ROOT/'addons/jakh_branding/migrations/20.0.1.12.0/post-migrate.py').read_text()
        calls=[node for node in ast.walk(ast.parse(source)) if isinstance(node,ast.Call)]
        self.assertEqual(len(calls),1)
        self.assertEqual(calls[0].func.attr,'execute')
        self.assertEqual(ast.literal_eval(calls[0].args[0]),'UPDATE res_users SET tour_enabled = FALSE WHERE tour_enabled')

    def test_reviewed_tour_backfill_requires_the_actual_migration_version_boundary(self):
        self.assertTrue(M.tour_backfill_due({'jakh_branding':'20.0.1.11.0'}, {'jakh_branding':'20.0.1.14.0'}, ['id','tour_enabled']))
        for old, new, cols in [('20.0.1.12.0','20.0.1.14.0',['tour_enabled']),
                               ('20.0.1.11.0','20.0.1.11.0',['tour_enabled']),
                               ('20.0.1.11.0','20.0.1.14.0',['id']), (None,'20.0.1.14.0',['tour_enabled'])]:
            with self.subTest(old=old,new=new,cols=cols):
                self.assertFalse(M.tour_backfill_due({'jakh_branding':old}, {'jakh_branding':new}, cols))

    def test_user_diff_reports_only_field_counts_and_account_additions_or_removals(self):
        before = {'2': {'id':'a','login':'b','tour_enabled':'c'}, '3': {'id':'d'}}
        after = {'2': {'id':'a','login':'b','tour_enabled':'e'}, '4': {'id':'f'}}
        self.assertEqual(M.summarize_user_changes(before, after), {'added_users':1,'removed_users':1,
            'changed_existing_users':1,'changed_columns':{'tour_enabled':1}})
        self.assertEqual(M.summarize_user_changes(before,before)['changed_columns'], {})

    def test_user_expected_fingerprint_applies_only_the_exact_true_to_false_ui_expression(self):
        base=Mock();base.sql.return_value='1:expected'
        M.fingerprints(base,'sandbox',{'res_users':['id','login','active','tour_enabled']},expected_tour_backfill=True)
        sql=base.sql.call_args.args[1]
        self.assertIn('CASE WHEN "tour_enabled" THEN FALSE ELSE "tour_enabled" END AS "tour_enabled"',sql)
        self.assertIn('SELECT "id","login","active",',sql)
        self.assertNotIn('UPDATE',sql)

    def test_failed_inventory_probe_does_not_create_a_database_sandbox(self):
        class Failure(Exception):
            diagnostic = b'FileNotFoundError: synthetic missing temporary directory'
        base = Mock()
        base.CommandFailure = Failure
        base.command.side_effect = [json.dumps([{'Id': M.IMAGE, 'Config': {'Labels': {
            'org.opencontainers.image.revision': M.SOURCE}}}]), '[]']
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / '.jakh-releases/demo-20261109-r19-preparation'
            root.mkdir(parents=True)
            old = root / ('upgrade-' + M.PREVIOUS_FAILURE + '.private.log')
            old.write_text("groups_satisfying\nKeyError: 'jakh_material_request_id'\nstock_move_views.xml:4")
            with patch.object(M.os, 'getuid', return_value=0), patch.object(M.os, 'umask'), \
                 patch.object(M.socket, 'gethostname', return_value=checked_hostname(M)), \
                 patch.object(M, 'load_base', return_value=base), patch.object(M.pwd, 'getpwnam', return_value=SimpleNamespace(pw_dir=temp)), \
                 patch.object(M.Path, 'lstat', return_value=SimpleNamespace(st_uid=0, st_mode=0o100600, st_size=100)), \
                 patch.object(M.shutil, 'disk_usage', return_value=SimpleNamespace(free=4*1024**3)), \
                 patch.object(M, 'candidate_runtime', side_effect=Failure()), patch.object(M.tempfile, 'mkdtemp') as create, \
                 patch.object(M, 'phase'):
                base.SNAPSHOTS = {'r19-20261109': {'preparation': root.name, 'hashes': {}}}
                with self.assertRaisesRegex(RuntimeError, 'no database sandbox created'):
                    M.run()
                create.assert_not_called()
            self.assertEqual(len(list(root.glob('rehearsal-error-*.private.log'))), 1)
            self.assertEqual(base.command.call_count, 2)

    def test_metadata_probe_has_private_writable_temp_without_root_or_network(self):
        args = M.runtime_probe_args(M.IMAGE)
        self.assertEqual(args[args.index('--user')+1], '101:101')
        self.assertEqual(args[args.index('--network')+1], 'none')
        self.assertIn('--read-only', args)
        self.assertIn('no-new-privileges', args)
        self.assertIn('/tmp:rw,noexec,nosuid,mode=1777,size=64m', args)
        self.assertNotIn('--mount', args)
        with self.assertRaises(ValueError):
            M.runtime_probe_args('jakh:latest')
        compile(M.RUNTIME_PROBE, '<metadata-only-probe>', 'exec')

    def test_metadata_receipt_requires_all_versions_and_the_jakh_subset(self):
        value = {'modules': ['base', 'web', 'jakh_core'],
                 'versions': {'base': '20.0.1.0', 'web': '20.0.1.0', 'jakh_core': '20.0.2.24.0'},
                 'jakh_versions': {'jakh_core': '20.0.2.24.0'}}
        base = Mock()
        base.command.return_value = json.dumps(value)
        self.assertEqual(M.candidate_runtime(base, M.IMAGE), value)
        value['versions'].pop('web')
        base.command.return_value = json.dumps(value)
        with self.assertRaisesRegex(RuntimeError, 'Incomplete candidate'):
            M.candidate_runtime(base, M.IMAGE)

    def test_update_scope_excludes_unchanged_native_modules_but_preserves_jakh_updates(self):
        installed = {'base': '20.0.1.0', 'stock': '20.0.1.0', 'jakh_core': '20.0.2.19.0', 'jakh_operations': '20.0.6.15.0'}
        candidate = {**installed, 'jakh_core': '20.0.2.24.0', 'jakh_operations': '20.0.6.19.0'}
        self.assertEqual(M.scoped_update_plan(installed, candidate), ['jakh_core', 'jakh_operations'])
        with self.assertRaisesRegex(RuntimeError, 'separate core upgrade plan'):
            M.scoped_update_plan(installed, {**candidate, 'stock': '20.0.2.0'})
        with self.assertRaisesRegex(RuntimeError, 'absent'):
            M.scoped_update_plan({**installed, 'retained_module': '20.0.1.0'}, candidate)

    def test_prior_failure_signature_is_required_and_unknown_errors_cannot_trigger_retry(self):
        M.require_known_failure("groups_satisfying\nKeyError: 'jakh_material_request_id'\nstock_move_views.xml:4")
        for raw in ("KeyError: 'another_field'\nstock_move_views.xml", 'MemoryError:',
                    "KeyError: 'jakh_material_request_id'\nother_views.xml", ''):
            with self.subTest(raw=raw), self.assertRaisesRegex(RuntimeError, 'no retry started'):
                M.require_known_failure(raw)

    def test_module_plan_refuses_removal_and_installs_only_the_pinned_inventory(self):
        self.assertEqual(M.module_plan(['base', 'web', 'jakh_core'], ['base', 'web', 'jakh_core', 'hr_expense']), ['hr_expense'])
        with self.assertRaisesRegex(RuntimeError, 'Installed modules absent'):
            M.module_plan(['base', 'web', 'jakh_core', 'retained_custom_app'], ['base', 'web', 'jakh_core'])
        with self.assertRaisesRegex(RuntimeError, 'inventory differs'):
            M.module_plan(['base'], ['base', 'web', 'jakh_core', 'base'])
        with self.assertRaisesRegex(RuntimeError, 'identifier'):
            M.module_plan(['base', 'bad;sql'], ['base', 'web', 'jakh_core'])

    def test_identifiers_cannot_inject_sql_or_paths(self):
        for name in ('../other', '"table"', 'table;DROP DATABASE', '', None, 'res_users\n'):
            with self.subTest(name=name), self.assertRaises(RuntimeError):
                M.identifier(name)

    def test_application_cannot_reach_network_or_mount_live_data(self):
        args = M.app_args(M.IMAGE, 'owned', 'token', Path('/private/owned-sandbox'))
        self.assertEqual(args[args.index('--network') + 1], 'none')
        self.assertEqual(args[args.index('--user') + 1], '101:101')
        self.assertIn('--read-only', args)
        self.assertEqual(args[args.index('--cap-drop') + 1], 'ALL')
        self.assertNotIn('-p', args)
        mounts = [args[i+1] for i, value in enumerate(args) if value == '--mount']
        self.assertTrue(all('src=/private/owned-sandbox/' in value for value in mounts))
        self.assertTrue(mounts[-1].endswith(',readonly'))
        self.assertNotIn('jakh-access-presets', ' '.join(args))

    def test_library_hash_is_checked_against_the_actual_reviewed_companion(self):
        base = M.load_base()
        self.assertEqual(base.SNAPSHOTS['r19-20261109']['data_files'], 327)
        with patch.object(M, 'BASE_SHA', '0' * 64):
            with self.assertRaisesRegex(RuntimeError, 'differs from reviewed'):
                M.load_base()

    def test_cleanup_does_not_remove_a_container_with_different_ownership(self):
        base = Mock()
        with patch.object(M.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, b'another-token\n', b'')):
            with self.assertRaisesRegex(RuntimeError, 'ownership differs'):
                M.remove_owned(base, 'collision', 'own-token')
        base.command.assert_not_called()

    def test_owned_container_is_removed_and_ambiguous_absence_is_not_assumed(self):
        base = Mock()
        with patch.object(M.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, b'own-token\n', b'')):
            M.remove_owned(base, 'owned', 'own-token')
        base.command.assert_called_once_with('docker', 'rm', '-f', 'owned')
        base = Mock()
        base.command.return_value = 'owned\n'
        with patch.object(M.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, b'', b'error')):
            with self.assertRaisesRegex(RuntimeError, 'absence'):
                M.remove_owned(base, 'owned', 'own-token')
        self.assertEqual(base.command.call_count, 1)

    def test_financial_and_customization_fingerprints_keep_original_columns(self):
        base = Mock()
        base.sql.return_value = json.dumps(['id', 'amount_total', 'write_uid', 'write_date'])
        result = M.protected_columns(base, 'sandbox', {'account_move': 2, 'x_custom_screen': 1,
            'jakh_designer_design': 1, 'ir_metadata': 8})
        self.assertEqual(set(result), {'account_move', 'x_custom_screen', 'jakh_designer_design'})
        self.assertEqual(result['account_move'], ['id', 'amount_total'])
        base.sql.return_value = '2:stable-fingerprint'
        self.assertEqual(M.fingerprints(base, 'sandbox', {'account_move': ['id', 'amount_total']}),
                         {'account_move': '2:stable-fingerprint'})
        query = base.sql.call_args.args[1]
        self.assertIn('SELECT "id","amount_total" FROM "account_move"', query)
        self.assertNotIn('write_date', query)
        with self.assertRaisesRegex(RuntimeError, 'identifier'):
            M.fingerprints(base, 'sandbox', {'account_move;drop': ['id']})

    def test_wrong_host_refuses_before_any_docker_or_copy(self):
        with patch.object(M.os, 'getuid', return_value=0), patch.object(M.socket, 'gethostname', return_value='other'), \
             patch.object(M, 'load_base') as load:
            with self.assertRaisesRegex(RuntimeError, 'recorded VM'):
                M.run()
            load.assert_not_called()

    def test_native_launch_payload_compiles_without_host_execution(self):
        compile(M.LAUNCH, '<candidate-only-payload>', 'exec')

    def test_long_operation_closes_stdin_and_reports_a_safe_heartbeat(self):
        process = Mock()
        process.wait.side_effect = [subprocess.TimeoutExpired(['fixture'], 20), 0]
        process.poll.return_value = 0
        with tempfile.TemporaryDirectory() as temp, patch.object(M.subprocess, 'Popen', return_value=process) as start, \
             patch.object(M.time, 'monotonic', side_effect=[0, 21]), patch.object(M, 'phase') as phase:
            M.logged(['fixture'], Path(temp) / 'private.log', timeout=100)
            self.assertEqual(start.call_args.kwargs['stdin'], subprocess.DEVNULL)
            phase.assert_called_once_with('operation running (21s)')
            process.terminate.assert_not_called()

    def test_failed_operation_keeps_private_diagnostic_and_never_retries_mutation(self):
        process = Mock()
        process.wait.return_value = 1
        process.poll.return_value = 1
        with tempfile.TemporaryDirectory() as temp, patch.object(M.subprocess, 'Popen', return_value=process) as start:
            log = Path(temp) / 'private.log'
            with self.assertRaisesRegex(RuntimeError, 'diagnostic retained privately'):
                M.logged(['fixture'], log)
            self.assertTrue(log.is_file())
            self.assertEqual(start.call_count, 1)


if __name__ == '__main__':
    unittest.main()
