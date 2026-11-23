import hashlib
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import urllib.error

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
        with patch.object(cleanup, 'api', side_effect=[{'format':'DOCKER'},
                {'packages':[{'name':'projects/other-package'}]}]) as api:
            with self.assertRaisesRegex(RuntimeError, 'Unexpected package'):
                cleanup.retire_image({})
        self.assertTrue(all(call.kwargs.get('method', 'GET') == 'GET' for call in api.call_args_list))

    def test_existing_other_version_prevents_repository_deletion(self):
        package = 'projects/'+cleanup.PROJECT+'/locations/us-central1/repositories/'+cleanup.NAME+'/packages/fixture'
        with patch.object(cleanup, 'api', side_effect=[{'format':'DOCKER'},
                {'packages':[{'name':package}]}, {'versions':[{'name':'another-version'}]}]) as api:
            with self.assertRaisesRegex(RuntimeError, 'Other artifact versions'):
                cleanup.retire_image({})
        self.assertTrue(all(call.kwargs.get('method', 'GET') == 'GET' for call in api.call_args_list))

    def test_permission_failure_is_never_treated_as_absence(self):
        opener = Mock()
        opener.open.side_effect = urllib.error.HTTPError('synthetic',403,'not-to-be-displayed',None,None)
        with patch.object(cleanup, 'API_TOKEN', 'synthetic'), \
                patch.object(cleanup.urllib.request, 'build_opener', return_value=opener), \
                self.assertRaisesRegex(RuntimeError, 'HTTP 403'):
            cleanup.api('https://artifactregistry.googleapis.com/v1/'+cleanup.REPOSITORY)

    def test_typed_get_404_is_absent_without_reading_error_body(self):
        opener = Mock()
        opener.open.side_effect = urllib.error.HTTPError('synthetic',404,'not-to-be-displayed',None,None)
        with patch.object(cleanup, 'API_TOKEN', 'synthetic'), \
                patch.object(cleanup.urllib.request, 'build_opener', return_value=opener):
            self.assertIsNone(cleanup.api('https://artifactregistry.googleapis.com/v1/'+cleanup.REPOSITORY))

    def test_already_deleted_repository_is_a_successful_idempotent_check(self):
        receipt = {}
        with patch.object(cleanup, 'api', return_value=None) as api:
            cleanup.retire_image(receipt)
        self.assertTrue(receipt['exact_dummy_image_deleted'])
        self.assertTrue(receipt['empty_repository_deleted'])
        api.assert_called_once()

    def test_only_the_known_public_digest_allows_repository_cleanup(self):
        receipt = {}
        package = cleanup.REPOSITORY+'/packages/fixture'
        version = package+'/versions/'+cleanup.IMAGE.split('@')[1]
        with patch.object(cleanup, 'api', side_effect=[{'format':'DOCKER'},
                {'packages':[{'name':package}]}, {'versions':[{'name':version}]},
                {'name':'synthetic-operation'}, None]) as api:
            cleanup.retire_image(receipt)
        self.assertTrue(receipt['empty_repository_deleted'])
        deletes = [c for c in api.call_args_list if c.kwargs.get('method') == 'DELETE']
        self.assertEqual(len(deletes), 1)
        self.assertEqual(deletes[0].args[0], 'https://artifactregistry.googleapis.com/v1/'+cleanup.REPOSITORY)

    def test_another_project_or_sibling_repository_is_refused_before_auth(self):
        with patch.object(cleanup, 'base') as base:
            for url in ('https://artifactregistry.googleapis.com/v1/'+cleanup.REPOSITORY+'-other',
                        'https://example.invalid/'+cleanup.REPOSITORY):
                with self.assertRaises(RuntimeError):
                    cleanup.api(url)
            base.gcloud.assert_not_called()

    def test_delete_confirmation_waits_for_known_iam_readback_lag(self):
        with patch.object(cleanup, 'optional', side_effect=[{'state':'ACTIVE'}, {'state':'DELETED'}]) as read, \
                patch.object(cleanup.time, 'sleep') as sleep:
            cleanup.confirm_deleted('iam', 'workload-identity-pools', 'describe', cleanup.NAME, soft=True)
        self.assertEqual(read.call_count, 2)
        sleep.assert_called_once_with(2)
