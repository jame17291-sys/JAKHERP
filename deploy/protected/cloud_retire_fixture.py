"""Retire only the completed public fixture, preserving sanitized evidence.

No VM creation, ERP/customer source or customer database. Key version 1 protected
only the fixed public fixture. Its configured 24h destruction delay is billable
until destruction, even after disable/schedule. Keep projects/audit records;
remove only the named disposable objects. Never delete an unexpected resource.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import types

ROOT = Path.home()/'jakh-protection-fixture-261119/author'
PROJECT = 'jakh-protection-test-261119'
AUTHOR = 'jakh-protection-keys-261119'
NAME = 'jakh-protection'
ACCOUNT = 'fixture-workload@'+PROJECT+'.iam.gserviceaccount.com'
INSTANCE = '7613811923054923630'
KEY = 'projects/'+AUTHOR+'/locations/global/keyRings/'+NAME+'/cryptoKeys/fixture'
VERSION = KEY+'/cryptoKeyVersions/1'
IMAGE = 'us-central1-docker.pkg.dev/'+PROJECT+'/'+NAME+'/fixture@sha256:9b2c07a61cf60ff5097bf8bf1f4024b6477e1aae2464d9fb902b9c23a3ed9686'
MEMBER = ('principalSet://iam.googleapis.com/projects/862604638262/locations/global/'
          'workloadIdentityPools/'+NAME+'/attribute.image_digest/'+IMAGE.split('@')[1])
CONDITION = "expression=request.time < timestamp('2026-11-20T10:30:00Z'),title=jakh-fixture-test-window"
base = None


def load_base():
    source = ROOT/'run-positive-v4-1.py'
    if source.is_symlink() or hashlib.sha256(source.read_bytes()).hexdigest() != '9024149f08f9d581f68cef5c2a0f45efc8348461888f4fa9b2b79504c580ed2b':
        raise RuntimeError('Accepted helper source differs; no cleanup started.')
    module = types.ModuleType('accepted_public_fixture')
    exec(compile(source.read_bytes(), str(source), 'exec'), module.__dict__)
    return module.load_base()


def save(name, value):
    target = ROOT/name
    if target.is_symlink():
        raise RuntimeError('Unexpected cleanup evidence path.')
    temporary = ROOT/('.cleanup-'+str(time.time_ns()))
    with temporary.open('x') as stream:
        temporary.chmod(0o600)
        json.dump(value, stream, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, target)


def optional(*args):
    result = base.gcloud(*args, '--format=json', check=False)
    if result.returncode == 0:
        return json.loads(result.stdout) if result.stdout.strip() else {}
    if 'NOT_FOUND' in result.stderr:
        return None
    raise RuntimeError('Cleanup inventory failed: '+' '.join(args[:3]))


def accepted_result(report):
    flags = ('synthetic_only', 'hardware_fixture_positive', 'workload_result_seen',
             'workload_unlocked', 'author_decryption_confirmed',
             'verification_disabled_after_test', 'test_vm_deleted', 'test_boot_disk_deleted')
    return (report.get('instance_id') == INSTANCE and report.get('stage') == 'complete'
            and report.get('started_utc') == '2026-11-19T17:27:24.429236Z'
            and report.get('customer_erp_accepted') is False
            and all(report.get(k) is True for k in flags))


def preflight():
    if base.gcloud('config', 'get-value', 'account').stdout.strip() != 'jame17291@gmail.com':
        raise RuntimeError('Unexpected active account.')
    path = ROOT/'hardware-durable-current.json'
    if path.is_symlink():
        raise RuntimeError('Unexpected result path.')
    report = json.loads(path.read_text())
    if not accepted_result(report):
        raise RuntimeError('The exact accepted dummy result is not present.')
    for project, number in ((PROJECT, '973623904233'), (AUTHOR, '862604638262')):
        actual = base.resource('projects', 'describe', project)
        if actual.get('projectId') != project or str(actual.get('projectNumber')) != number:
            raise RuntimeError('Disposable project identity differs.')
    for kind in ('instances', 'disks'):
        if base.resource('compute', kind, 'list', '--project='+PROJECT):
            raise RuntimeError('A VM or disk still exists; no key or artifact retired.')
    state = optional('iam', 'workload-identity-pools', 'providers', 'describe',
        'attestation', '--workload-identity-pool='+NAME, '--location=global', '--project='+AUTHOR)
    if state is not None:
        condition = state.get('attributeCondition', '')
        if (state.get('disabled') is not True or hashlib.sha256(condition.encode()).hexdigest()
                != report.get('enrolled_policy_sha256')):
            raise RuntimeError('Expected disabled final enrollment differs.')
    versions = base.resource('kms', 'keys', 'versions', 'list', '--key=fixture',
        '--keyring='+NAME, '--location=global', '--project='+AUTHOR)
    if (len(versions) != 1 or versions[0].get('name') != VERSION
            or versions[0].get('protectionLevel') != 'SOFTWARE'
            or versions[0].get('algorithm') != 'GOOGLE_SYMMETRIC_ENCRYPTION'):
        raise RuntimeError('Unexpected key inventory; nothing retired.')
    # The accepted report contains only public fixture metadata. Preserve it
    # before changing the key, registry or identities. Never copy raw log data.
    save('accepted-hardware-positive-'+INSTANCE+'.json', report)
    return report


def retire_key(receipt):
    args = ('--key=fixture', '--keyring='+NAME, '--location=global', '--project='+AUTHOR)
    version = base.resource('kms', 'keys', 'versions', 'describe', '1', *args)
    if version.get('state') == 'ENABLED':
        base.gcloud('kms', 'keys', 'versions', 'disable', '1', *args)
        version = base.resource('kms', 'keys', 'versions', 'describe', '1', *args)
    if version.get('state') == 'DISABLED':
        base.gcloud('kms', 'keys', 'versions', 'destroy', '1', *args)
        version = base.resource('kms', 'keys', 'versions', 'describe', '1', *args)
    if version.get('state') not in ('DESTROY_SCHEDULED', 'DESTROYED'):
        raise RuntimeError('Key retirement has not been confirmed.')
    receipt['key_version_state'] = version['state']
    receipt['key_destroy_time_utc'] = version.get('destroyTime')
    receipt['key_billing_ends_after_actual_destruction'] = True
    policy = base.resource('kms', 'keys', 'get-iam-policy', 'fixture',
        '--keyring='+NAME, '--location=global', '--project='+AUTHOR)
    for binding in policy.get('bindings', []):
        if binding.get('role') == 'roles/cloudkms.cryptoKeyDecrypter' and MEMBER in binding.get('members', []):
            if binding.get('condition', {}).get('expression') != "request.time < timestamp('2026-11-20T10:30:00Z')":
                raise RuntimeError('Key binding differs; key retired, binding needs review.')
            base.gcloud('kms', 'keys', 'remove-iam-policy-binding', 'fixture',
                '--keyring='+NAME, '--location=global', '--project='+AUTHOR,
                '--member='+MEMBER, '--role=roles/cloudkms.cryptoKeyDecrypter', '--condition='+CONDITION)
    receipt['federated_key_grant_removed'] = True


def retire_image(receipt):
    image = optional('artifacts', 'docker', 'images', 'describe', IMAGE, '--project='+PROJECT)
    if image is not None:
        base.gcloud('artifacts', 'docker', 'images', 'delete', IMAGE, '--delete-tags', '--project='+PROJECT)
    if optional('artifacts', 'docker', 'images', 'describe', IMAGE, '--project='+PROJECT) is not None:
        raise RuntimeError('Exact dummy image deletion is not confirmed.')
    receipt['exact_dummy_image_deleted'] = True
    repo = optional('artifacts', 'repositories', 'describe', NAME, '--location=us-central1', '--project='+PROJECT)
    if repo is not None:
        packages = base.resource('artifacts', 'packages', 'list', '--repository='+NAME,
                                '--location=us-central1', '--project='+PROJECT)
        for package in packages:
            expected = 'projects/'+PROJECT+'/locations/us-central1/repositories/'+NAME+'/packages/fixture'
            if package.get('name') != expected:
                raise RuntimeError('Unexpected package remains; repository kept.')
            versions = base.resource('artifacts', 'versions', 'list', '--package=fixture',
                '--repository='+NAME, '--location=us-central1', '--project='+PROJECT)
            if versions:
                raise RuntimeError('Other artifact versions remain; repository kept.')
        base.gcloud('artifacts', 'repositories', 'delete', NAME, '--location=us-central1', '--project='+PROJECT)
    if optional('artifacts', 'repositories', 'describe', NAME, '--location=us-central1', '--project='+PROJECT) is not None:
        raise RuntimeError('Empty repository deletion not confirmed.')
    receipt['empty_repository_deleted'] = True


def retire_access(receipt):
    policy = base.resource('projects', 'get-iam-policy', PROJECT)
    allowed = {'roles/confidentialcomputing.workloadUser': None,
               'roles/logging.logWriter': "request.time < timestamp('2026-11-20T10:30:00Z')"}
    for binding in policy.get('bindings', []):
        if 'serviceAccount:'+ACCOUNT not in binding.get('members', []):
            continue
        role = binding['role']
        expression = binding.get('condition', {}).get('expression')
        if role not in allowed or expression != allowed[role]:
            raise RuntimeError('Unexpected workload account grant; access cleanup needs review.')
        base.gcloud('projects', 'remove-iam-policy-binding', PROJECT, '--member=serviceAccount:'+ACCOUNT,
            '--role='+role, '--condition='+('None' if expression is None else CONDITION))
    sa = optional('iam', 'service-accounts', 'describe', ACCOUNT, '--project='+PROJECT)
    if sa is not None:
        base.gcloud('iam', 'service-accounts', 'delete', ACCOUNT, '--project='+PROJECT)
    if optional('iam', 'service-accounts', 'describe', ACCOUNT, '--project='+PROJECT) is not None:
        raise RuntimeError('Service account deletion not confirmed.')
    receipt['workload_service_account_deleted'] = True
    pool = optional('iam', 'workload-identity-pools', 'describe', NAME, '--location=global', '--project='+AUTHOR)
    if pool is not None and pool.get('state') != 'DELETED':
        providers = base.resource('iam', 'workload-identity-pools', 'providers', 'list',
            '--workload-identity-pool='+NAME, '--location=global', '--project='+AUTHOR)
        if any(p.get('name', '').split('/')[-1] != 'attestation' for p in providers):
            raise RuntimeError('Unexpected identity provider; pool kept for review.')
        base.gcloud('iam', 'workload-identity-pools', 'delete', NAME, '--location=global', '--project='+AUTHOR)
    state = optional('iam', 'workload-identity-pools', 'describe', NAME, '--location=global', '--project='+AUTHOR)
    if state is not None and state.get('state') != 'DELETED':
        raise RuntimeError('Identity pool soft-deletion not confirmed.')
    receipt['test_identity_pool_deleted'] = True


def retire_network(receipt):
    subnet = optional('compute', 'networks', 'subnets', 'describe', NAME,
                      '--region=us-central1', '--project='+PROJECT)
    if subnet is not None:
        if (subnet.get('ipCidrRange') != '10.47.0.0/28'
                or subnet.get('network', '').split('/')[-1] != NAME):
            raise RuntimeError('Unexpected subnet settings; network kept.')
        base.gcloud('compute', 'networks', 'subnets', 'delete', NAME, '--region=us-central1', '--project='+PROJECT)
    network = optional('compute', 'networks', 'describe', NAME, '--project='+PROJECT)
    if network is not None:
        base.gcloud('compute', 'networks', 'delete', NAME, '--project='+PROJECT)
    if optional('compute', 'networks', 'describe', NAME, '--project='+PROJECT) is not None:
        raise RuntimeError('Test network deletion not confirmed.')
    receipt['test_network_deleted'] = True


def main():
    global base
    if subprocess.check_output(['hostname'], text=True).strip() == 'instance-20261015-185136':
        raise RuntimeError('Use Cloud Shell, not the live server.')
    fd = os.open(ROOT/'.durable-test.lock', os.O_RDWR|os.O_NOFOLLOW)
    with os.fdopen(fd, 'w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Controller still running; cleanup not started.') from None
        base = load_base()
        preflight()
        receipt = {'instance_id': INSTANCE, 'synthetic_only': True,
                   'accepted_evidence_preserved': True, 'cleanup_complete': False}
        try:
            for name, action in (('key', retire_key), ('image', retire_image),
                                 ('temporary access', retire_access), ('network', retire_network)):
                print('Retiring dummy-test '+name+'.', flush=True)
                action(receipt)
                save('fixture-retirement.json', receipt)
            receipt['cleanup_actions_complete'] = True
            receipt['key_destruction_pending'] = receipt['key_version_state'] != 'DESTROYED'
            receipt['cleanup_complete'] = not receipt['key_destruction_pending']
        finally:
            save('fixture-retirement.json', receipt)
            print(json.dumps(receipt, indent=2), flush=True)
        print('No server started. Key charges continue until actual scheduled destruction.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('STOP: '+(str(error) if isinstance(error, RuntimeError) else type(error).__name__), flush=True)
        raise SystemExit(1)
