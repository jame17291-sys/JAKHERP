import copy
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

from deploy.protected import cloud_run_durable_fixture as runner
from deploy.protected import cloud_run_positive_fixture as original


class DurableFixtureTests(unittest.TestCase):
    def report(self):
        return {'run_id': '123', 'instance_id': '456', 'started_utc': '2026-11-19T14:00:00Z',
                'absolute_vm_delete_deadline_utc': '2026-11-19T14:30:00Z',
                'synthetic_only': True, 'customer_erp_accepted': False,
                'hardware_fixture_positive': False}

    def audit(self):
        return {'logName': 'projects/'+runner.AUTHOR+'/logs/cloudaudit.googleapis.com%2Fdata_access',
            'timestamp': '2026-11-19T14:05:00Z', 'insertId': 'public-test-id',
            'protoPayload': {'@type': 'type.googleapis.com/google.cloud.audit.AuditLog',
                'serviceName': 'cloudkms.googleapis.com', 'methodName': 'Decrypt',
                'resourceName': runner.KEY, 'authenticationInfo': {
                    'principalSubject': runner.expected_subject('456')},
                'authorizationInfo': [{'permission': 'cloudkms.cryptoKeyVersions.useToDecrypt',
                                       'resource': runner.KEY, 'granted': True}]}}

    def event(self):
        return {'logName': 'projects/'+runner.PROJECT+'/logs/confidential-space-launcher',
            'timestamp': '2026-11-19T14:05:00Z', 'resource': {'type': 'gce_instance',
                'labels': {'project_id': runner.PROJECT, 'zone': runner.ZONE, 'instance_id': '456'}},
            'jsonPayload': {'message': json.dumps({'event': 'public_fixture_unlocked',
                'synthetic_only': True, 'customer_erp_accepted': False, 'result': 47,
                'payload_sha256': runner.PAYLOAD_SHA})}}

    def test_author_requires_exact_subject_key_permission_and_success(self):
        valid = self.audit()
        self.assertTrue(runner.author_decryption(valid, self.report()))
        changes = [lambda e: e.update(logName='projects/'+runner.PROJECT+'/logs/cloudaudit.googleapis.com%2Fdata_access'),
            lambda e: e.update(timestamp='2026-11-19T13:05:00Z'),
            lambda e: e['protoPayload'].update(status={'code': 7}),
            lambda e: e['protoPayload'].update(resourceName=runner.KEY+'-other'),
            lambda e: e['protoPayload']['authenticationInfo'].update(principalSubject=runner.expected_subject('999')),
            lambda e: e['protoPayload']['authenticationInfo'].update(principalSubject=runner.ACCOUNT),
            lambda e: e['protoPayload']['authorizationInfo'][0].update(granted=False),
            lambda e: e['protoPayload'].update(methodName='Encrypt')]
        for change in changes:
            entry = copy.deepcopy(valid)
            change(entry)
            self.assertFalse(runner.author_decryption(entry, self.report()))

    def test_event_requires_exact_vm_and_result(self):
        with patch.object(runner, 'base', original):
            self.assertEqual(runner.workload_event(self.event(), self.report()), {'unlocked': True})
            entry = self.event()
            entry['resource']['labels']['instance_id'] = '999'
            self.assertIsNone(runner.workload_event(entry, self.report()))

    def test_forged_workload_event_alone_is_not_hardware_success(self):
        report = self.report()
        with patch.object(runner, 'base', original), patch.object(runner, 'checkpoint'), \
                patch.object(runner, 'logs', side_effect=[[self.event()], []]):
            runner.collect(report)
        self.assertTrue(report['workload_unlocked'])
        self.assertFalse(report['hardware_fixture_positive'])

    def test_both_sources_accept_and_only_sanitized_author_evidence_is_saved(self):
        report = self.report()
        audit = self.audit()
        audit['protoPayload']['request'] = {'ciphertext': 'DO_NOT_COPY_REQUEST'}
        with patch.object(runner, 'base', original), patch.object(runner, 'checkpoint'), \
                patch.object(runner, 'logs', side_effect=[[self.event()], [audit]]):
            runner.collect(report)
        self.assertTrue(report['hardware_fixture_positive'])
        self.assertNotIn('DO_NOT_COPY_REQUEST', json.dumps(report))

    def test_missing_workload_event_remains_unconfirmed_even_with_key_audit(self):
        report = self.report()
        with patch.object(runner, 'checkpoint'), patch.object(runner, 'logs', side_effect=[[], [self.audit()]]):
            runner.collect(report)
        self.assertFalse(report['hardware_fixture_positive'])

    def test_checkpoint_is_written_before_create_network_request(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(runner, 'ROOT', Path(folder)):
            base = Mock()
            base.IMAGE = original.IMAGE
            def fail(*args, **kwargs):
                saved = json.loads((Path(folder)/'hardware-durable-current.json').read_text())
                self.assertEqual(saved['stage'], 'creating_vm')
                self.assertTrue(saved['create_attempted'])
                raise RuntimeError('Synthetic create timeout')
            base.resource.side_effect = fail
            with patch.object(runner, 'base', base), self.assertRaises(RuntimeError):
                runner.create(self.report())

    def test_cleanup_refuses_foreign_instance_but_disables_verification(self):
        base = Mock()
        base.update_provider.return_value = {'disabled': True}
        base.resource.return_value = [{'id': '456', 'labels': {'jakh-run': 'other'}}]
        report = self.report()
        with patch.object(runner, 'base', base), patch.object(runner, 'checkpoint'):
            runner.cleanup(report)
        self.assertTrue(report['verification_disabled_after_test'])
        self.assertIn('resource_cleanup_failure_type', report)
        base.gcloud.assert_not_called()

    def test_owned_disk_fallback_requires_recorded_id_and_no_attachment(self):
        for actual_id, users, expected_deletes in [('1234', [], 1), ('9999', [], 0), ('1234', ['foreign'], 0)]:
            with self.subTest(actual_id=actual_id, users=users):
                base = Mock()
                base.update_provider.return_value = {'disabled': True}
                base.wait_absent.return_value = True
                base.resource.side_effect = [[], [{'id': actual_id, 'users': users, 'zone': runner.ZONE}]]
                report = {**self.report(), 'boot_disk_id': '1234'}
                with patch.object(runner, 'base', base), patch.object(runner, 'checkpoint'):
                    runner.cleanup(report)
                self.assertEqual(base.gcloud.call_count, expected_deletes)

    def test_recover_never_calls_create_even_when_log_read_fails(self):
        base = Mock()
        base.update_provider.return_value = {'disabled': True}
        base.resource.return_value = []
        base.wait_absent.return_value = True
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'hardware-durable-current.json').write_text(json.dumps(self.report()))
            with patch.object(runner, 'ROOT', root), patch.object(runner, 'base', base), \
                    patch.object(runner, 'collect', side_effect=RuntimeError('Synthetic log read failure')):
                with self.assertRaises(RuntimeError):
                    runner.recover()
            self.assertTrue(json.loads((root/'hardware-durable-current.json').read_text())['test_vm_deleted'])
            self.assertTrue(all('create' not in args for args, kwargs in base.resource.call_args_list))

    def test_dependency_is_hash_checked_without_executing_changed_file(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(runner, 'ROOT', Path(folder)):
            (Path(folder)/'run-positive-v3.py').write_text('raise AssertionError("must not execute")')
            with self.assertRaisesRegex(RuntimeError, 'missing or changed'):
                runner.load_base()

    def test_unwritable_checkpoints_do_not_prevent_cloud_cleanup(self):
        base = Mock()
        base.update_provider.return_value = {'disabled': True}
        base.resource.return_value = []
        base.wait_absent.return_value = True
        report = self.report()
        with patch.object(runner, 'base', base), patch.object(runner, 'checkpoint', side_effect=OSError):
            runner.cleanup(report)
        self.assertTrue(report['verification_disabled_after_test'])
        self.assertTrue(report['test_vm_deleted'])
        self.assertTrue(report['test_boot_disk_deleted'])
        self.assertEqual(report['checkpoint_cleanup_failure_type'], 'OSError')

    def test_readiness_log_query_has_explicit_five_minute_bound_and_newest_first(self):
        base = Mock()
        base.resource.return_value = []
        with patch.object(runner, 'base', base), patch.object(runner, 'utcnow', return_value=
                datetime(2026, 11, 19, 14, 0, tzinfo=timezone.utc)):
            self.assertEqual(runner.logs(runner.PROJECT, 'logName="fixed-public-fixture"', limit=1), [])
        args, kwargs = base.resource.call_args
        self.assertIn('timestamp>="2026-11-19T13:55:00Z"', args[2])
        self.assertIn('--order=desc', args)
        self.assertFalse(any(a.startswith('--freshness') for a in args))
        self.assertEqual(kwargs['timeout'], 40)

    def test_recovery_query_keeps_original_run_time_instead_of_only_recent_logs(self):
        base = Mock()
        base.resource.return_value = []
        query = 'timestamp>="2026-11-19T12:00:00Z" AND resource.labels.instance_id="456"'
        with patch.object(runner, 'base', base):
            runner.logs(runner.PROJECT, query)
        self.assertEqual(base.resource.call_args.args[2], query)
