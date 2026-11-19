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
import urllib.error
import urllib.parse
import urllib.request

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
API_TOKEN = None
REPOSITORY = 'projects/'+PROJECT+'/locations/us-central1/repositories/'+NAME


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


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RuntimeError('Unexpected cleanup API redirect.')


def api(url, method='GET'):
    global API_TOKEN
    prefixes = ('https://artifactregistry.googleapis.com/v1/'+REPOSITORY,
        'https://iam.googleapis.com/v1/projects/862604638262/locations/global/workloadIdentityPools/'+NAME,
        'https://iam.googleapis.com/v1/projects/'+PROJECT+'/serviceAccounts/'+ACCOUNT,
        'https://compute.googleapis.com/compute/v1/projects/'+PROJECT+'/global/networks/'+NAME,
        'https://compute.googleapis.com/compute/v1/projects/'+PROJECT+'/regions/us-central1/subnetworks/'+NAME)
    if method not in ('GET', 'DELETE') or not any(url == p or url.startswith(p+'/') for p in prefixes):
        raise RuntimeError('Cleanup endpoint is outside the disposable resource scope.')
    if method == 'DELETE' and not url.startswith(prefixes[0]):
        raise RuntimeError('Only fixed artifact deletion is supported by this API helper.')
    if API_TOKEN is None:
        API_TOKEN = base.gcloud('auth', 'print-access-token', '--account=jame17291@gmail.com').stdout.strip()
        if not API_TOKEN or any(c.isspace() for c in API_TOKEN):
            raise RuntimeError('Invalid cleanup authentication response.')
    request = urllib.request.Request(url, method=method,
        headers={'Authorization':'Bearer '+API_TOKEN})
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=40) as response:
            value = json.load(response)
        if not isinstance(value, dict):
            raise RuntimeError('Invalid cleanup API response.')
        return value
    except urllib.error.HTTPError as error:
        if error.code == 404 and method == 'GET':
            return None
        raise RuntimeError('Cleanup API returned HTTP '+str(error.code)+'.') from None
    except (urllib.error.URLError, ValueError):
        raise RuntimeError('Cleanup API response could not be verified.') from None


def optional(*args):
    # Typed API status avoids depending on human gcloud error wording. A 403
    # never counts as a missing resource; no error bodies/credentials are read.
    prefix = 'https://'
    if args[:3] == ('iam', 'service-accounts', 'describe') and args[3] == ACCOUNT:
        return api(prefix+'iam.googleapis.com/v1/projects/'+PROJECT+'/serviceAccounts/'+ACCOUNT)
    pool = prefix+'iam.googleapis.com/v1/projects/862604638262/locations/global/workloadIdentityPools/'+NAME
    if args[:3] == ('iam', 'workload-identity-pools', 'describe') and args[3] == NAME:
        return api(pool)
    if args[:4] == ('iam', 'workload-identity-pools', 'providers', 'describe') and args[4] == 'attestation':
        return api(pool+'/providers/attestation')
    compute = prefix+'compute.googleapis.com/compute/v1/projects/'+PROJECT
    if args[:4] == ('compute', 'networks', 'subnets', 'describe') and args[4] == NAME:
        return api(compute+'/regions/us-central1/subnetworks/'+NAME)
    if args[:3] == ('compute', 'networks', 'describe') and args[3] == NAME:
        return api(compute+'/global/networks/'+NAME)
    raise RuntimeError('Unexpected optional cleanup resource; nothing deleted.')


def confirm_deleted(*args, soft=False):
    for attempt in range(8):
        state = optional(*args)
        if state is None or (soft and state.get('state') == 'DELETED'):
            return
        if attempt < 7:
            time.sleep(2)
    raise RuntimeError('Resource deletion read-back has not converged; rerun cleanup to verify.')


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
    url = 'https://artifactregistry.googleapis.com/v1/'+REPOSITORY
    repo = api(url)
    if repo is None:
        receipt.update(exact_dummy_image_deleted=True, empty_repository_deleted=True)
        return
    if repo.get('format') != 'DOCKER':
        raise RuntimeError('Unexpected repository type; repository kept.')
    package_list = api(url+'/packages?pageSize=1000')
    if package_list is None or package_list.get('nextPageToken'):
        raise RuntimeError('Package inventory incomplete; repository kept.')
    expected = REPOSITORY+'/packages/fixture'
    wanted = expected+'/versions/'+IMAGE.split('@')[1]
    version_count = 0
    for package in package_list.get('packages', []):
        if package.get('name') != expected:
            raise RuntimeError('Unexpected package remains; repository kept.')
        version_list = api(url+'/packages/fixture/versions?pageSize=1000')
        if version_list is None or version_list.get('nextPageToken'):
            raise RuntimeError('Version inventory incomplete; repository kept.')
        for version in version_list.get('versions', []):
            if urllib.parse.unquote(version.get('name', '')) != wanted:
                raise RuntimeError('Other artifact versions remain; repository kept.')
            version_count += 1
    # This exact disposable repo may contain only the approved public digest,
    # or its empty package metadata after earlier deletion. No broad force flag.
    print('Direct registry check: approved dummy versions remaining = '+str(version_count), flush=True)
    operation = api(url, method='DELETE')
    if operation is None or operation.get('error'):
        raise RuntimeError('Repository deletion was not accepted.')
    for attempt in range(15):
        if api(url) is None:
            break
        if attempt == 14:
            raise RuntimeError('Repository deletion not yet confirmed; rerun cleanup to verify.')
        time.sleep(2)
    receipt['exact_dummy_image_deleted'] = True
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
    confirm_deleted('iam', 'service-accounts', 'describe', ACCOUNT, '--project='+PROJECT)
    receipt['workload_service_account_deleted'] = True
    pool = optional('iam', 'workload-identity-pools', 'describe', NAME, '--location=global', '--project='+AUTHOR)
    if pool is not None and pool.get('state') != 'DELETED':
        providers = base.resource('iam', 'workload-identity-pools', 'providers', 'list',
            '--workload-identity-pool='+NAME, '--location=global', '--project='+AUTHOR)
        if any(p.get('name', '').split('/')[-1] != 'attestation' for p in providers):
            raise RuntimeError('Unexpected identity provider; pool kept for review.')
        base.gcloud('iam', 'workload-identity-pools', 'delete', NAME, '--location=global', '--project='+AUTHOR)
    confirm_deleted('iam', 'workload-identity-pools', 'describe', NAME,
                    '--location=global', '--project='+AUTHOR, soft=True)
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
    confirm_deleted('compute', 'networks', 'describe', NAME, '--project='+PROJECT)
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
