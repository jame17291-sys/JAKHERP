"""Offline controller/serving-adapter scenarios, with service and DB calls simulated.

No ERP, PostgreSQL, network connection or cloud resource starts in these tests.
These scenarios cannot grant hosted reset/rollback acceptance.
"""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from deploy.protected.serving_operations import Operations, Stop
from deploy.protected.serving_ops_cli import run_reset

ROOT = Path(__file__).resolve().parents[3]
SOURCE = 'b' * 40
IMAGE = 'sha256:' + 'a' * 64


def account(login, password):
    return {'login': login, 'secrets': {'password': password}, 'active': True,
            'demo': {'expires_at': None}, 'groups': [1], 'last_login': None}


class OfflineServingReset(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.op = op = Operations.__new__(Operations)
        op.root = Path(self.temp.name)
        op.name = 'jakh-erp-eval-offline-pilot'
        op.record = {'database_role': 'jakh_application', 'hostname': 'offline.synthetic.test'}
        op.config = {'releases': {'r47': {'image': 'registry.invalid/erp@' + IMAGE,
                                         'source_commit': SOURCE}}}
        op.selected = 'r47'
        op.current_release = lambda: 'r47'
        op.health = Mock()
        op.last_result = {'backend_guarded': True, 'release': SOURCE}
        self.running = False
        self.data = {'database': 'jakh_staging_a', 'users': [account('owner@synthetic.test', 'fake-owner-hash')]}
        self.calls = []
        self.fail_copy = False
        op.vm = lambda: {'status': 'RUNNING' if self.running else 'TERMINATED'}
        op.stop = self.stop
        op.database_command = Mock(side_effect=self.database)
        op.run_order = Mock(side_effect=self.order)
        self.module, cfg, release = op.reset_controller(ROOT / 'deploy/release/demo_reset.py')
        folder = self.module.STATE / 'golden' / 'r47'
        op.take_copy(cfg, folder)
        (self.module.STATE / 'golden.json').write_text(json.dumps(
            {'stamp': 'r47', 'erp': {'app': op.name, 'image': IMAGE, 'release': 'r47'}}))
        self.module.warm_assets = Mock(return_value={'errors': [], 'bundles': 2})
        op.reset_controller = Mock(return_value=(self.module, cfg, release))
        self.data['users'].append(account('after-golden@synthetic.test', 'fake-day-hash'))
        self.day = copy.deepcopy(self.data)
        self.running = True
        self.calls.clear()
        op.database_command.reset_mock()

    def stop(self):
        self.calls.append('stop')
        self.running = False

    def database(self, exe, *args, input=None):
        self.calls.append(exe)
        if exe == 'pg_dump':
            if self.fail_copy:
                raise self.fail_copy('synthetic_backup_failure')
            return b'PGDMP' + json.dumps(self.data).encode() + b'\n' + b'x' * 100001
        if exe == 'pg_restore':
            self.data = json.loads(input.split(b'\n', 1)[0][5:])
        return b''

    def order(self, release, action='serve', payload=None):
        self.calls.append(action)
        self.running = True
        if action == 'export_accounts':
            return {'state': copy.deepcopy(self.data)}
        if action == 'apply_accounts':
            state = payload['state']
            if state['database'] != 'jakh_staging_a':
                raise Stop('synthetic_native_database_binding_refusal')
            self.data = copy.deepcopy(state)
            return {'applied': {'unmatched': [], 'created': 1, 'updated': 1}}
        return {'backend_guarded': True, 'release': SOURCE}

    def test_normal_reset_preserves_post_golden_account_and_password(self):
        result = run_reset(self.op, 'unused-loaded-controller')
        self.assertTrue(result['passed'])
        self.assertEqual(self.data, self.day)
        self.assertTrue(self.running)
        self.assertEqual(self.calls.count('pg_restore'), 1)

    def test_apply_refusal_restores_safety_copy_and_restarts(self):
        result = run_reset(self.op, 'unused-loaded-controller', inject_failure=True)
        self.assertTrue(result['injected_fault_detected'])
        self.assertTrue(result['safety_restore_completed'])
        self.assertEqual(self.data, self.day)
        self.assertTrue(self.running)
        self.assertEqual(self.calls.count('pg_restore'), 2)

    def test_backup_failure_restarts_original_before_any_restore(self):
        for error_type in (Stop, OSError):
            with self.subTest(error_type=error_type.__name__):
                self.fail_copy = error_type
                with self.assertRaisesRegex(error_type, 'synthetic_backup_failure'):
                    run_reset(self.op, 'unused-loaded-controller')
                self.assertTrue(self.running, 'A failed safety backup must not strand the original service stopped')
                self.assertEqual(self.data, self.day)
                self.assertNotIn('pg_restore', self.calls)

    def test_wrong_golden_image_refused_before_export_or_stop(self):
        pointer = self.module.STATE / 'golden.json'
        value = json.loads(pointer.read_text())
        value['erp']['image'] = 'sha256:' + 'c' * 64
        pointer.write_text(json.dumps(value))
        with self.assertRaises(self.module.Refused):
            run_reset(self.op, 'unused-loaded-controller')
        self.assertEqual(self.data, self.day)
        self.assertTrue(self.running)
        self.assertNotIn('export_accounts', self.calls)
        self.assertNotIn('stop', self.calls)
