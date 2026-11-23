"""Build and check the disposable actual-code VM scope before key enrollment."""
from dataclasses import dataclass
from datetime import timedelta
import hashlib
import re

from .cloud_host_policy import condition
from .host_evidence import AUTHOR_NUMBER, PROJECT, ZONE, instant

REGION = 'us-central1'
IMAGE_NAME = 'confidential-space-261100'
IMAGE_ID = '2323236689190244499'
IMAGE_PROJECT = 'confidential-space-images'
COMPUTE = 'https://www.googleapis.com/compute/v1/projects/'
AUDIENCE = 'https://sts.googleapis.com'
ISSUER = 'https://confidentialcomputing.googleapis.com'
SUBJECT_MAPPING = {
    'google.subject': "'erp-eval::'+assertion.submods.gce.project_number+'::'+assertion.submods.gce.instance_id",
}


@dataclass(frozen=True)
class HostRunScope:
    suffix: str
    digest: str
    started_utc: str
    deadline_utc: str
    run_label: str

    def __post_init__(self):
        # The same suffix names the pool and disposable operator resources.
        # WIF pool IDs allow at most 32 characters.
        if (not re.fullmatch(r'[a-z][a-z0-9]{2,12}', self.suffix)
                or not re.fullmatch(r'sha256:[0-9a-f]{64}', self.digest)
                or not re.fullmatch(r'[0-9a-f]{32}', self.run_label)):
            raise ValueError('invalid_disposable_erp_scope')
        for stamp in (self.started_utc, self.deadline_utc):
            if not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', stamp):
                raise ValueError('expected_utc_seconds')
        start, end = instant(self.started_utc), instant(self.deadline_utc)
        if not start < end <= start + timedelta(minutes=30):
            raise ValueError('expected_bounded_erp_window')

    @property
    def instance(self):
        return 'jakh-erp-eval-' + self.suffix

    @property
    def ring(self):
        return 'jakh-erp-host-eval-' + self.suffix

    @property
    def account(self):
        return f'erp-eval-{self.suffix}@{PROJECT}.iam.gserviceaccount.com'

    @property
    def image(self):
        return f'{REGION}-docker.pkg.dev/{PROJECT}/{self.instance}/component@{self.digest}'

    @property
    def labels(self):
        return {'jakh-test': 'erp-host-eval', 'jakh-run': self.run_label}

    @property
    def metadata(self):
        return {
            'tee-image-reference': self.image,
            'tee-container-log-redirect': 'cloud_logging',
            'tee-nonroot-container': 'true',
            'tee-restart-policy': 'Never',
            'block-project-ssh-keys': 'true',
        }

    @property
    def kms_expiry(self):
        return f"request.time < timestamp('{self.deadline_utc}')"

    def create_args(self):
        """Use only with prepared isolated networking, identity and registry."""
        return ['compute', 'instances', 'create', self.instance,
            f'--project={PROJECT}', f'--zone={ZONE}', '--machine-type=c3-standard-4',
            '--confidential-compute-type=TDX', '--maintenance-policy=TERMINATE',
            '--shielded-secure-boot', '--shielded-vtpm', '--no-restart-on-failure',
            f'--image={IMAGE_NAME}', f'--image-project={IMAGE_PROJECT}',
            '--boot-disk-size=20GB', '--boot-disk-type=pd-balanced',
            '--boot-disk-interface=NVME', '--boot-disk-auto-delete',
            f'--network-interface=subnet={self.instance},nic-type=GVNIC,stack-type=IPV4_ONLY,no-address',
            f'--service-account={self.account}', '--scopes=cloud-platform',
            f'--termination-time={self.deadline_utc}', '--instance-termination-action=DELETE',
            '--reservation-affinity=none',
            '--labels='+','.join(f'{k}={v}' for k, v in self.labels.items()),
            '--metadata='+','.join(f'{k}={v}' for k, v in self.metadata.items())]

    def verify_compute(self, vm, disk, *, unapproved=False):
        """Check fresh API descriptions before allowing the VM ID into policy."""
        zone = f'{COMPUTE}{PROJECT}/zones/{ZONE}'
        name = self.instance + '-unapproved' if unapproved else self.instance
        instance_id, disk_id = str(vm.get('id', '')), str(disk.get('id', ''))
        metadata = vm.get('metadata', {}).get('items', [])
        scheduling = vm.get('scheduling', {})
        interfaces = vm.get('networkInterfaces', [])
        disks = vm.get('disks', [])
        if (not re.fullmatch(r'[1-9][0-9]{0,24}', instance_id)
                or not re.fullmatch(r'[1-9][0-9]{0,24}', disk_id)
                or vm.get('selfLink') != f'{zone}/instances/{name}'
                or disk.get('selfLink') != f'{zone}/disks/{name}'
                or vm.get('machineType') != f'{zone}/machineTypes/c3-standard-4'
                or vm.get('labels') != self.labels or vm.get('canIpForward', False) is not False
                or len(metadata) != len(self.metadata)
                or {row['key']: row.get('value') for row in metadata} != self.metadata
                or vm.get('confidentialInstanceConfig', {}).get('confidentialInstanceType') != 'TDX'
                or vm.get('shieldedInstanceConfig', {}).get('enableSecureBoot') is not True
                or vm.get('shieldedInstanceConfig', {}).get('enableVtpm') is not True
                or scheduling.get('instanceTerminationAction') != 'DELETE'
                or scheduling.get('onHostMaintenance') != 'TERMINATE'
                or scheduling.get('automaticRestart') is not False
                or instant(scheduling.get('terminationTime', '')) != instant(self.deadline_utc)
                or vm.get('serviceAccounts') != [{'email': self.account, 'scopes': ['https://www.googleapis.com/auth/cloud-platform']}]
                or len(interfaces) != 1 or interfaces[0].get('accessConfigs') or interfaces[0].get('ipv6AccessConfigs')
                or interfaces[0].get('aliasIpRanges')
                or interfaces[0].get('subnetwork') != f'{COMPUTE}{PROJECT}/regions/{REGION}/subnetworks/{self.instance}'
                or interfaces[0].get('network') != f'{COMPUTE}{PROJECT}/global/networks/{self.instance}'
                or interfaces[0].get('nicType') != 'GVNIC' or interfaces[0].get('stackType') != 'IPV4_ONLY'
                or len(disks) != 1 or disks[0].get('autoDelete') is not True or disks[0].get('boot') is not True
                or disks[0].get('interface') != 'NVME' or disks[0].get('source') != disk['selfLink']
                or disk.get('sourceImage') != f'{COMPUTE}{IMAGE_PROJECT}/global/images/{IMAGE_NAME}'
                or str(disk.get('sourceImageId')) != IMAGE_ID or str(disk.get('sizeGb')) != '20'
                or disk.get('type') != f'{zone}/diskTypes/pd-balanced'
                or disk.get('users') != [vm['selfLink']]):
            raise ValueError('actual_code_vm_or_boot_disk_configuration_mismatch')
        return instance_id, disk_id

    def verify_provider(self, provider, image_config, *, instance_id=None, disabled=True):
        policy = condition(image_config, digest=self.digest, instance_name=self.instance,
                           workload_account=self.account, instance_id=instance_id)
        provider_name = (f'projects/{AUTHOR_NUMBER}/locations/global/workloadIdentityPools/'
                         f'{self.ring}/providers/attestation')
        if (not disabled and instance_id is None
                or provider.get('name') != provider_name or provider.get('state') != 'ACTIVE'
                or provider.get('disabled', False) is not disabled
                or provider.get('attributeMapping') != SUBJECT_MAPPING
                or provider.get('oidc') != {'issuerUri': ISSUER, 'allowedAudiences': [AUDIENCE]}
                or provider.get('attributeCondition') != policy):
            raise ValueError('actual_code_provider_configuration_mismatch')
        return hashlib.sha256(policy.encode()).hexdigest()
