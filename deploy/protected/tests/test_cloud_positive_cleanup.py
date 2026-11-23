from contextlib import redirect_stdout
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from deploy.protected import cloud_run_positive_fixture as runner


class CloudPositiveCleanupTests(unittest.TestCase):
    def simulate(self, *, fail_enrollment=False, foreign_cleanup=False, wrong_delete=False, incomplete_create=False):
        state = {'vm': None, 'disk': False, 'disabled': True, 'deletes': 0, 'enrolls': 0}
        def resource(*args, **kwargs):
            if args[:3] == ('compute', 'instances', 'create'):
                self.assertIn('--instance-termination-action=DELETE', args)
                self.assertIn('--no-restart-on-failure', args)
                self.assertTrue(any(a.startswith('--termination-time=') for a in args))
                if incomplete_create:
                    raise RuntimeError('synthetic incomplete operation')
                labels = next(a for a in args if a.startswith('--labels='))
                run_id = labels.split('jakh-run=')[1]
                expires = next(a.split('=', 1)[1] for a in args if a.startswith('--termination-time='))
                state['vm'] = {'id': '123456', 'labels': {'jakh-run': run_id},
                    'confidentialInstanceConfig': {'confidentialInstanceType': 'TDX'},
                    'shieldedInstanceConfig': {'enableSecureBoot': True},
                    'scheduling': {'instanceTerminationAction': 'STOP' if wrong_delete else 'DELETE',
                                   'onHostMaintenance': 'TERMINATE', 'automaticRestart': False,
                                   'terminationTime': expires.replace('Z', '.000+00:00')},
                    'disks': [{'autoDelete': True}]}
                state['disk'] = True
                return [state['vm']]
            if args[:3] == ('compute', 'instances', 'list'):
                if state['vm'] and foreign_cleanup:
                    return [{**state['vm'], 'labels': {'jakh-run': 'different-owner-run'}}]
                return [state['vm']] if state['vm'] else []
            if args[:3] == ('compute', 'disks', 'list'):
                return [{'name': runner.NAME}] if state['disk'] else []
            raise AssertionError(args)
        def update(condition=None, disabled=True):
            if not disabled:
                state['enrolls'] += 1
                if fail_enrollment:
                    raise RuntimeError('synthetic enrollment failure')
                state['policy'] = condition
            state['disabled'] = disabled
            return {'disabled': disabled, 'attributeCondition': state.get('policy')}
        def gcloud(*args, **kwargs):
            if args[:3] == ('compute', 'instances', 'delete'):
                self.assertIn('--no-graceful-shutdown', args)
                self.assertNotIn('--delete-disks=boot', args)
                state.update(vm=None, disk=False, deletes=state['deletes']+1)
                return SimpleNamespace(returncode=0, stdout='')
            if args[:3] == ('compute', 'instances', 'get-serial-port-output'):
                event = {'event': 'public_fixture_unlocked', 'synthetic_only': True,
                    'customer_erp_accepted': False, 'result': 47,
                    'payload_sha256': '72a667a22184badb444a779d0919c14f5ab93c12e5ae7b4eb0c9604f6ad5e334'}
                return SimpleNamespace(returncode=0, stdout=json.dumps({'contents': 'workload: '+json.dumps(event)}))
            raise AssertionError(args)
        with tempfile.TemporaryDirectory() as temporary, \
                patch.object(runner, 'ROOT', Path(temporary)), \
                patch.object(runner, 'resource', side_effect=resource), \
                patch.object(runner, 'gcloud', side_effect=gcloud), \
                patch.object(runner, 'update_provider', side_effect=update), \
                patch.object(runner, 'provider', side_effect=lambda: {
                    'disabled': state['disabled'], 'attributeCondition': state.get('policy')}), \
                redirect_stdout(io.StringIO()):
            result = runner.run_test("assertion.submods.gce.instance_id == 'NOT-ENROLLED'")
            report = json.loads(next(Path(temporary).glob('hardware-positive-*.json')).read_text())
        return result, report, state

    def test_success_disables_verification_and_deletes_only_test_resources(self):
        result, report, state = self.simulate()
        self.assertEqual(result, 0)
        self.assertTrue(report['hardware_fixture_positive'])
        self.assertFalse(report['customer_erp_accepted'])
        self.assertEqual(state['deletes'], 1)
        self.assertTrue(state['disabled'])

    def test_failed_enrollment_still_disables_and_deletes(self):
        result, report, state = self.simulate(fail_enrollment=True)
        self.assertEqual(result, 1)
        self.assertTrue(report['test_vm_deleted'])
        self.assertTrue(state['disabled'])

    def test_mismatched_vm_owner_is_never_deleted(self):
        result, report, state = self.simulate(foreign_cleanup=True)
        self.assertEqual(result, 1)
        self.assertFalse(report['test_vm_deleted'])
        self.assertEqual(state['deletes'], 0)
        self.assertTrue(state['disabled'])

    def test_wrong_deletion_settings_refuse_enrollment_and_clean_up(self):
        result, report, state = self.simulate(wrong_delete=True)
        self.assertEqual(result, 1)
        self.assertEqual(state['enrolls'], 0)
        self.assertTrue(report['test_boot_disk_deleted'])

    def test_unconfirmed_create_is_not_reported_as_confirmed_cleanup(self):
        result, report, state = self.simulate(incomplete_create=True)
        self.assertEqual(result, 1)
        self.assertFalse(report['test_vm_deleted'])
        self.assertTrue(state['disabled'])

    def test_provider_update_waits_for_both_condition_and_disabled_state(self):
        old = {'disabled': True, 'attributeCondition': 'old'}
        new = {'disabled': False, 'attributeCondition': 'new'}
        with patch.object(runner, 'gcloud'), \
                patch.object(runner, 'provider', side_effect=[old, new]) as read, \
                patch.object(runner.time, 'sleep') as sleep:
            self.assertEqual(runner.update_provider('new', disabled=False), new)
        self.assertEqual(read.call_count, 2)
        sleep.assert_called_once_with(2)

    def test_provider_nonconvergence_is_bounded_and_refused(self):
        with patch.object(runner, 'gcloud'), \
                patch.object(runner, 'provider', return_value={'disabled': True}) as read, \
                patch.object(runner.time, 'sleep'):
            with self.assertRaisesRegex(RuntimeError, 'did not converge'):
                runner.update_provider('new', disabled=False)
        self.assertEqual(read.call_count, 15)

    def test_cleanup_inventory_waits_for_confirmed_absence(self):
        with patch.object(runner, 'resource', side_effect=[[{'name': runner.NAME}], []]) as read, \
                patch.object(runner.time, 'sleep') as sleep:
            self.assertTrue(runner.wait_absent('instances'))
        self.assertEqual(read.call_count, 2)
        sleep.assert_called_once_with(2)

    def test_arbitrary_disabled_policy_is_not_reset_or_enrolled(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            policy = "assertion.submods.gce.instance_id == 'NOT-ENROLLED'"
            (root/'fixture-policy.cel').write_text(policy)
            (root/'ordinary-account-denial.json').write_text(json.dumps({
                'specific_kms_use_to_decrypt_iam_denial': True,
                'ordinary_service_account': runner.ACCOUNT}))
            with patch.object(runner, 'ROOT', root), \
                    patch.object(runner, 'WINDOW', datetime.max.replace(tzinfo=timezone.utc)), \
                    patch.object(runner, 'POLICY_SHA', hashlib.sha256(policy.encode()).hexdigest()), \
                    patch.object(runner.subprocess, 'run', return_value=SimpleNamespace(stdout='synthetic-cloudshell')), \
                    patch.object(runner, 'provider', return_value={'disabled': True, 'attributeCondition': 'unapproved'}), \
                    patch.object(runner, 'update_provider') as update, \
                    patch.object(runner, 'resource') as cloud:
                with self.assertRaisesRegex(RuntimeError, 'differs from approved'):
                    runner.preflight()
                update.assert_not_called()
                cloud.assert_not_called()
