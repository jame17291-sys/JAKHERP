import hashlib
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from deploy.protected import cloud_retire_fixture as cleanup


class FixtureRetirementTests(unittest.TestCase):
    def report(self):
        return {**{key: True for key in ('synthetic_only', 'hardware_fixture_positive',
            'workload_result_seen', 'workload_unlocked', 'author_decryption_confirmed',
            'verification_disabled_after_test', 'test_vm_deleted', 'test_boot_disk_deleted')},
            'instance_id': cleanup.INSTANCE, 'stage': 'complete',
            'started_utc': '2026-11-19T17:27:24.429236Z', 'customer_erp_accepted': False}

    def test_only_exact_accepted_finished_run_authorizes_retirement(self):
        self.assertTrue(cleanup.accepted_result(self.report()))
        for key, value in (('instance_id', 'other'), ('author_decryption_confirmed', False),
                           ('test_vm_deleted', False), ('customer_erp_accepted', True),
                           ('stage', 'running')):
            self.assertFalse(cleanup.accepted_result({**self.report(), key:value}))

    def test_disable_and_schedule_only_fixed_key_version_without_printing_outputs(self):
        base = Mock()
        base.resource.side_effect = [{'state':'ENABLED'}, {'state':'DISABLED'},
            {'state':'DESTROY_SCHEDULED','destroyTime':'2026-11-20T18:00:00Z'}, {'bindings':[]}]
        receipt = {}
        with patch.object(cleanup, 'base', base):
            cleanup.retire_key(receipt)
        commands = [call.args for call in base.gcloud.call_args_list]
        self.assertEqual([c[:5] for c in commands], [
            ('kms','keys','versions','disable','1'), ('kms','keys','versions','destroy','1')])
        for command in commands:
            self.assertIn('--project='+cleanup.AUTHOR, command)
            self.assertIn('--key=fixture', command)
        self.assertEqual(receipt['key_version_state'], 'DESTROY_SCHEDULED')
        self.assertTrue(receipt['key_billing_ends_after_actual_destruction'])

    def test_already_scheduled_key_is_not_disabled_or_destroyed_again(self):
        base = Mock()
        base.resource.side_effect = [{'state':'DESTROY_SCHEDULED'}, {'bindings':[]}]
        with patch.object(cleanup, 'base', base):
            cleanup.retire_key({})
        base.gcloud.assert_not_called()

    def test_other_package_prevents_repository_deletion(self):
        base = Mock()
        base.resource.return_value = [{'name':'projects/other-package'}]
        with patch.object(cleanup, 'base', base), \
                patch.object(cleanup, 'optional', side_effect=[None, None, {'format':'DOCKER'}]):
            with self.assertRaisesRegex(RuntimeError, 'Unexpected package'):
                cleanup.retire_image({})
        base.gcloud.assert_not_called()

    def test_existing_other_version_prevents_repository_deletion(self):
        base = Mock()
        package = 'projects/'+cleanup.PROJECT+'/locations/us-central1/repositories/'+cleanup.NAME+'/packages/fixture'
        base.resource.side_effect = [[{'name':package}], [{'name':'another-version'}]]
        with patch.object(cleanup, 'base', base), \
                patch.object(cleanup, 'optional', side_effect=[None, None, {'format':'DOCKER'}]):
            with self.assertRaisesRegex(RuntimeError, 'Other artifact versions'):
                cleanup.retire_image({})
        base.gcloud.assert_not_called()

    def test_permission_failure_is_never_treated_as_absence(self):
        base = Mock()
        base.gcloud.return_value = SimpleNamespace(returncode=1, stderr='PERMISSION_DENIED', stdout='')
        with patch.object(cleanup, 'base', base), self.assertRaises(RuntimeError):
            cleanup.optional('artifacts','repositories','describe','fixed-fixture')
