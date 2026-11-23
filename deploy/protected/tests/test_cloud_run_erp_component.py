"""The simulated Google API responses cover failure ordering and safe recovery."""
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from deploy.protected import cloud_run_erp_component as controller
from deploy.protected.cloud_host_run_scope import HostRunScope


class ERPComponentRunTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        start = datetime.now(timezone.utc).replace(microsecond=0)
        end = start + timedelta(minutes=30)
        stamp = lambda time: time.isoformat().replace('+00:00', 'Z')
        self.scope = HostRunScope('fixture99', 'sha256:'+'a'*64, stamp(start), stamp(end), 'b'*32)
        self.path = Path(directory.name)/'checkpoint.json'
        spec = {'authority_ring': self.scope.ring, 'expected_result_sha256': 'a'*64,
                'run_nonce': 'b'*64, 'bundle_sha256': 'c'*64}
        manifest = {'target': 'internal-cloud-host-evaluation', 'source_commit': 'd'*40, 'module_count': 417}
        self.runner = controller.Controller(self.scope, {}, spec, manifest, self.path)

    def test_provider_listing_requires_the_full_test_resource_name(self):
        pool = (f'projects/{controller.AUTHOR_NUMBER}/locations/global/workloadIdentityPools/'
                f'{self.scope.ring}')
        expected = {'name': pool+'/providers/attestation', 'state': 'ACTIVE'}
        other = {'name': pool+'/providers/unexpected'}
        with patch.object(controller, 'resource', return_value=[other, expected]) as resource:
            self.assertEqual(self.runner.provider(), expected)
            resource.assert_called_once_with('iam', 'workload-identity-pools', 'providers', 'list',
                                             '--workload-identity-pool='+pool, '--project='+controller.AUTHOR)
        with patch.object(controller, 'resource', return_value=[other]):
            with self.assertRaisesRegex(RuntimeError, 'expected_exact_test_provider'):
                self.runner.provider()

    def test_grant_and_enrollment_require_exact_compute_read_back(self):
        with (patch.object(self.runner, 'preflight'), patch.object(self.runner, 'cleanup'),
              patch.object(HostRunScope, 'verify_compute', side_effect=ValueError('wrong disk')),
              patch.object(controller, 'resource'), patch.object(controller, 'gcloud') as gcloud):
            with self.assertRaises(ValueError):
                self.runner.start()
        gcloud.assert_not_called()
        saved = json.loads(self.path.read_text())
        self.assertTrue(saved['create_returned'])
        self.assertNotIn('grant_attempted', saved)
        self.assertEqual(saved['run_failure_type'], 'ValueError')

    def test_uncertain_create_during_window_cannot_confirm_absence(self):
        with patch.object(self.runner, 'inventory', return_value=[]):
            report = {}
            self.runner.cleanup(report)
        self.assertEqual(report['cleanup_errors'], ['compute_deletion'])
        self.assertNotIn('vm_absent', report)

    def test_recovery_revokes_before_removing_owned_vm(self):
        run = {**asdict(self.runner.evidence), 'instance_id': '123'}
        saved = {'scope': asdict(self.scope), 'instance_id': '123', 'run': run, 'create_returned': True,
                 'grant_attempted': True, 'enrollment_attempted': True}
        controller.save(self.path, saved)
        calls = []

        def gcloud(*args, **kwargs):
            calls.append(args)

        vm = {'labels': self.scope.labels, 'id': '123', 'zone': controller.ZONE}
        with (patch.object(self.runner, 'inventory', side_effect=[[vm], [], [], []]),
              patch.object(self.runner, 'update_provider', side_effect=lambda **kw: calls.append(('disable',)) or 'verified'),
              patch.object(self.runner, 'key_policy', return_value={}),
              patch.object(controller, 'gcloud', side_effect=gcloud),
              patch.object(controller, 'collect', return_value={})):
            report = self.runner.recover()
        self.assertEqual([call[:3] for call in calls], [
            ('disable',), ('kms', 'keys', 'remove-iam-policy-binding'), ('compute', 'instances', 'delete')])
        self.assertTrue(report['vm_absent'] and report['disk_absent'] and report['key_grant_absent'])
        self.assertEqual(report['cleanup_errors'], [])

    def test_recovery_leaves_same_name_replacement_alone(self):
        vm = {'labels': self.scope.labels, 'id': '999', 'zone': controller.ZONE}
        report = {'instance_id': '123', 'create_returned': True}
        with (patch.object(self.runner, 'inventory', return_value=[vm]), patch.object(controller, 'gcloud') as gcloud):
            self.runner.cleanup(report)
        gcloud.assert_not_called()
        self.assertEqual(report['cleanup_errors'], ['compute_deletion'])
