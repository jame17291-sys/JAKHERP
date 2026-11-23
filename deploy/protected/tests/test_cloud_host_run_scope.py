import copy
import unittest

from deploy.protected import cloud_host_run_scope as scope
from deploy.protected.cloud_host_policy import condition
from deploy.protected.host_image_settings import ARGV, LABELS


class HostRunScopeTests(unittest.TestCase):
    def setUp(self):
        self.scope = scope.HostRunScope('fixture99', 'sha256:'+'a'*64,
            '2026-11-20T09:00:00Z', '2026-11-20T09:30:00Z', 'b'*32)
        zone = f'{scope.COMPUTE}{scope.PROJECT}/zones/{scope.ZONE}'
        root = scope.COMPUTE+scope.PROJECT
        name = self.scope.instance
        self.disk = {'id': '456', 'selfLink': f'{zone}/disks/{name}',
            'sourceImage': f'{scope.COMPUTE}{scope.IMAGE_PROJECT}/global/images/{scope.IMAGE_NAME}',
            'sourceImageId': scope.IMAGE_ID, 'sizeGb': '20', 'type': f'{zone}/diskTypes/pd-balanced',
            'users': [f'{zone}/instances/{name}']}
        self.vm = {'id': '123', 'selfLink': f'{zone}/instances/{name}', 'labels': self.scope.labels,
            'machineType': f'{zone}/machineTypes/c3-standard-4',
            'metadata': {'items': [{'key': key, 'value': value} for key, value in self.scope.metadata.items()]},
            'confidentialInstanceConfig': {'confidentialInstanceType': 'TDX'},
            'shieldedInstanceConfig': {'enableSecureBoot': True, 'enableVtpm': True},
            'scheduling': {'instanceTerminationAction': 'DELETE', 'automaticRestart': False,
                           'onHostMaintenance': 'TERMINATE', 'terminationTime': self.scope.deadline_utc},
            'serviceAccounts': [{'email': self.scope.account, 'scopes': ['https://www.googleapis.com/auth/cloud-platform']}],
            'networkInterfaces': [{'nicType': 'GVNIC', 'stackType': 'IPV4_ONLY',
                                   'network': f'{root}/global/networks/{name}',
                                   'subnetwork': f'{root}/regions/{scope.REGION}/subnetworks/{name}'}],
            'disks': [{'boot': True, 'autoDelete': True, 'interface': 'NVME', 'source': self.disk['selfLink']}]}

    def test_create_arguments_bind_network_lifetime_and_image(self):
        args = self.scope.create_args()
        self.assertIn('--instance-termination-action=DELETE', args)
        self.assertIn('--termination-time='+self.scope.deadline_utc, args)
        self.assertIn('--boot-disk-auto-delete', args)
        self.assertIn(f'--network-interface=subnet={self.scope.instance},nic-type=GVNIC,stack-type=IPV4_ONLY,no-address', args)
        self.assertIn('tee-image-reference='+self.scope.image, next(arg for arg in args if arg.startswith('--metadata=')))
        self.assertNotIn('--no-address', args)  # Per-interface flag above is required.

    def test_mismatches_refuse_exact_vm_and_disk(self):
        self.assertEqual(self.scope.verify_compute(self.vm, self.disk), ('123', '456'))
        for key, override in (
            ('scheduling', {**self.vm['scheduling'], 'instanceTerminationAction': 'STOP'}),
            ('metadata', {'items': self.vm['metadata']['items']+[{'key': 'startup-script', 'value': 'true'}]}),
            ('networkInterfaces', [{**self.vm['networkInterfaces'][0], 'accessConfigs': [{'type': 'ONE_TO_ONE_NAT'}]}]),
            ('disks', [{**self.vm['disks'][0], 'autoDelete': False}]),
            ('serviceAccounts', []), ('labels', {'jakh-test': 'erp-host-eval'}),
        ):
            with self.subTest(field=key), self.assertRaises(ValueError):
                self.scope.verify_compute({**self.vm, key: override}, self.disk)
        with self.assertRaises(ValueError):
            self.scope.verify_compute(self.vm, {**self.disk, 'sourceImageId': '900'})

    def test_provider_requires_approved_audience_issuer_mapping_and_exact_id(self):
        config = {'User': '65532:65532', 'Entrypoint': ARGV, 'Cmd': [],
                  'WorkingDir': '/opt/jakh-eval', 'Labels': LABELS,
                  'Env': ['PATH=/usr/local/bin:/usr/bin', 'PYTHON_VERSION=3.12.14']}
        provider_name = (f'projects/{scope.AUTHOR_NUMBER}/locations/global/workloadIdentityPools/'
                         f'{self.scope.ring}/providers/attestation')
        options = dict(digest=self.scope.digest, instance_name=self.scope.instance, workload_account=self.scope.account)
        provider = {'name': provider_name, 'state': 'ACTIVE', 'disabled': True,
                    'attributeMapping': scope.SUBJECT_MAPPING, 'attributeCondition': condition(config, **options),
                    'oidc': {'issuerUri': scope.ISSUER, 'allowedAudiences': [scope.AUDIENCE]}}
        self.assertEqual(len(self.scope.verify_provider(provider, config)), 64)
        broad = {**provider, 'attributeCondition': 'true'}
        with self.assertRaises(ValueError):
            self.scope.verify_provider(broad, config)
        enrolled = copy.deepcopy(provider)
        enrolled.pop('disabled')  # Google omits unset proto3 bool values.
        enrolled['attributeCondition'] = condition(config, **options, instance_id='123')
        self.scope.verify_provider(enrolled, config, disabled=False, instance_id='123')
        with self.assertRaises(ValueError):
            self.scope.verify_provider(enrolled, config, disabled=False, instance_id='456')
