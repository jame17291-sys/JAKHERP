"""Owner-operated disposable positive TDX test; public dummy code only.

Uses the owner's existing Cloud SDK session, never SSH or printed credentials.
The fixed absolute VM deletion deadline survives loss of the Cloud Shell process.
Positive fixture success is not acceptance of JAKH ERP or hostile-owner resistance.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import signal
import subprocess
import time

PROJECT = 'jakh-protection-test-261119'
AUTHOR = 'jakh-protection-keys-261119'
ZONE = 'us-central1-c'
NAME = 'jakh-protection-fixture'
ACCOUNT = 'fixture-workload@' + PROJECT + '.iam.gserviceaccount.com'
IMAGE = 'us-central1-docker.pkg.dev/' + PROJECT + '/jakh-protection/fixture@sha256:9b2c07a61cf60ff5097bf8bf1f4024b6477e1aae2464d9fb902b9c23a3ed9686'
POLICY_SHA = 'd6f950c97832c90f5c7a341d9aff5b9511e125ba21c43671d5a6e217d1c17a10'
ROOT = Path.home() / 'jakh-protection-fixture-261119' / 'author'
WINDOW = datetime(2026, 11, 20, 10, 30, tzinfo=timezone.utc)


def gcloud(*args, check=True, timeout=90):
    result = subprocess.run(['gcloud', *args, '--quiet'], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, timeout=timeout)
    if check and result.returncode:
        hints = [code for code in ('QUOTA_EXCEEDED', 'ZONE_RESOURCE_POOL_EXHAUSTED',
            'PERMISSION_DENIED', 'INVALID_ARGUMENT', 'NOT_FOUND', 'RESOURCE_NOT_READY')
            if code in result.stderr]
        raise RuntimeError('Google command failed: ' + ' '.join(args[:3]) +
                           ('; ' + ','.join(hints) if hints else '; diagnostic required'))
    return result


def resource(*args, timeout=90):
    return json.loads(gcloud(*args, '--format=json', timeout=timeout).stdout)


def provider():
    return resource('iam', 'workload-identity-pools', 'providers', 'describe',
        'attestation', '--workload-identity-pool=jakh-protection',
        '--location=global', '--project=' + AUTHOR)


def update_provider(condition=None, disabled=True):
    args = ['iam', 'workload-identity-pools', 'providers', 'update-oidc',
        'attestation', '--workload-identity-pool=jakh-protection', '--location=global',
        '--project=' + AUTHOR, '--disabled' if disabled else '--no-disabled', '--format=none']
    if condition is not None:
        args.append('--attribute-condition=' + condition)
    gcloud(*args)
    # IAM updates can acknowledge success before reads reflect the change.
    # A stale read is not evidence that enrollment failed or that revocation
    # took effect. Return only a matching configuration, or fail closed.
    for attempt in range(15):
        state = provider()
        if (state.get('disabled', False) is disabled
                and (condition is None or state.get('attributeCondition') == condition)):
            return state
        if attempt < 14:
            time.sleep(2)
    raise RuntimeError('Verification update did not converge within the bounded read-back check.')


def wait_absent(kind):
    for attempt in range(10):
        rows = resource('compute', kind, 'list', '--project=' + PROJECT, '--filter=name=' + NAME)
        if not isinstance(rows, list):
            raise RuntimeError('Unexpected cleanup inventory format.')
        if not rows:
            return True
        if attempt < 9:
            time.sleep(2)
    return False


def preflight():
    if subprocess.run(['hostname'], check=True, stdout=subprocess.PIPE,
                      text=True).stdout.strip() == 'instance-20261015-185136':
        raise RuntimeError('Use Cloud Shell, not the live server.')
    if datetime.now(timezone.utc) + timedelta(minutes=35) >= WINDOW:
        raise RuntimeError('Test window expired or too short; review cleanup first.')
    policy_path = ROOT / 'fixture-policy.cel'
    if policy_path.is_symlink():
        raise RuntimeError('Unexpected policy-file symbolic link.')
    policy = policy_path.read_text()
    if hashlib.sha256(policy.encode()).hexdigest() != POLICY_SHA or policy.count('NOT-ENROLLED') != 1:
        raise RuntimeError('Policy fingerprint changed.')
    negative = json.loads((ROOT / 'ordinary-account-denial.json').read_text())
    if negative.get('specific_kms_use_to_decrypt_iam_denial') is not True or negative.get('ordinary_service_account') != ACCOUNT:
        raise RuntimeError('Ordinary-account denial evidence missing.')
    current = provider()
    if (current.get('disabled') is True and current.get('attributeCondition') != policy
            and hashlib.sha256(current.get('attributeCondition', '').encode()).hexdigest()
                == 'ddda89e31769cb7e42f2b99bed7d009b9ba4f767eec3a1f196c044476298d994'):
        # Only the independently verified rule for the deleted first attempt
        # is eligible for recovery. Never reset an arbitrary live policy.
        if resource('compute', 'instances', 'list', '--project=' + PROJECT):
            raise RuntimeError('A server exists; previous enrollment was not reset.')
        current = update_provider(policy, disabled=True)
    mapping = {'google.subject': "'fixture::'+assertion.submods.gce.project_number+'::'+assertion.submods.gce.instance_id",
               'attribute.image_digest': 'assertion.submods.container.image_digest'}
    if (current.get('disabled') is not True or current.get('attributeCondition') != policy
            or current.get('attributeMapping') != mapping
            or current.get('oidc', {}).get('issuerUri') != 'https://confidentialcomputing.googleapis.com'
            or current.get('oidc', {}).get('allowedAudiences') != ['https://sts.googleapis.com']):
        raise RuntimeError('Verification provider differs from approved disabled configuration.')
    os_image = resource('compute', 'images', 'describe', 'confidential-space-261100',
                        '--project=confidential-space-images')
    if (str(os_image.get('id')) != '2323236689190244499' or os_image.get('status') != 'READY'
            or 'TDX_CAPABLE' not in {f['type'] for f in os_image.get('guestOsFeatures', [])}
            or int(os_image.get('diskSizeGb', 1000)) > 20):
        raise RuntimeError('Protected OS image differs or exceeds the disk allowance.')
    for kind in ('instances', 'disks'):
        if resource('compute', kind, 'list', '--project=' + PROJECT, '--filter=name=' + NAME):
            raise RuntimeError('Test VM/disk name is already occupied; nothing overwritten.')
    return policy


def find_event(contents):
    decoder = json.JSONDecoder()
    for line in contents.splitlines():
        start = line.find('{')
        if start < 0:
            continue
        try:
            value, end = decoder.raw_decode(line[start:])
        except ValueError:
            continue
        if isinstance(value, dict) and value.get('event') in {'public_fixture_unlocked', 'public_fixture_refused'}:
            return value
    return None


def run_test(policy):
    run_id = str(time.time_ns())
    expires = (datetime.now(timezone.utc) + timedelta(minutes=30)).strftime('%Y-%m-%dT%H:%M:%SZ')
    report = {'synthetic_only': True, 'hardware_fixture_positive': False,
              'customer_erp_accepted': False, 'absolute_vm_delete_deadline_utc': expires,
              'verification_disabled_after_test': False, 'test_vm_deleted': False,
              'test_boot_disk_deleted': False}
    attempted = created_confirmed = False
    try:
        print('Starting one protected dummy server. Auto-delete deadline: ' + expires, flush=True)
        attempted = True
        created = resource('compute', 'instances', 'create', NAME,
            '--project=' + PROJECT, '--zone=' + ZONE, '--machine-type=c3-standard-4',
            '--confidential-compute-type=TDX', '--maintenance-policy=TERMINATE',
            '--shielded-secure-boot', '--shielded-vtpm', '--no-restart-on-failure',
            '--image=confidential-space-261100', '--image-project=confidential-space-images',
            '--boot-disk-size=20GB', '--boot-disk-type=pd-balanced',
            '--boot-disk-interface=NVME', '--boot-disk-auto-delete',
            '--network-interface=subnet=jakh-protection,nic-type=GVNIC,stack-type=IPV4_ONLY',
            '--service-account=' + ACCOUNT, '--scopes=cloud-platform',
            '--termination-time=' + expires, '--instance-termination-action=DELETE',
            '--reservation-affinity=none', '--labels=jakh-test=protection-fixture,jakh-run=' + run_id,
            '--metadata=^~^tee-image-reference=' + IMAGE + '~tee-container-log-redirect=serial'
            '~tee-nonroot-container=true~tee-restart-policy=Never~block-project-ssh-keys=true', timeout=180)
        instance = created[0]
        created_confirmed = True
        instance_id = str(instance['id'])
        scheduling = instance.get('scheduling', {})
        if (not instance_id.isdigit() or instance.get('labels', {}).get('jakh-run') != run_id
                or instance.get('confidentialInstanceConfig', {}).get('confidentialInstanceType') != 'TDX'
                or instance.get('shieldedInstanceConfig', {}).get('enableSecureBoot') is not True
                or scheduling.get('instanceTerminationAction') != 'DELETE'
                or scheduling.get('onHostMaintenance') != 'TERMINATE'
                or scheduling.get('automaticRestart', False) is not False
                or datetime.fromisoformat(str(scheduling.get('terminationTime', '')).replace('Z', '+00:00'))
                    != datetime.fromisoformat(expires.replace('Z', '+00:00'))
                or not all(d.get('autoDelete') is True for d in instance.get('disks', []))):
            raise RuntimeError('Created VM security/deletion settings did not match.')
        report['instance_id'] = instance_id
        enrolled = policy.replace('NOT-ENROLLED', instance_id)
        approved = update_provider(enrolled, disabled=False)
        if approved.get('disabled', False) or approved.get('attributeCondition') != enrolled:
            raise RuntimeError('Exact instance enrollment read-back failed.')
        report['enrolled_policy_sha256'] = hashlib.sha256(enrolled.encode()).hexdigest()
        print('Only this server ID is enrolled: ' + instance_id, flush=True)
        deadline = time.monotonic() + 900
        cursor = '0'
        for attempt in range(90):
            if time.monotonic() >= deadline:
                break
            logs = gcloud('compute', 'instances', 'get-serial-port-output', NAME,
                '--project=' + PROJECT, '--zone=' + ZONE, '--port=1', '--start=' + cursor,
                '--format=json', check=False, timeout=30)
            if logs.returncode == 0:
                try:
                    response = json.loads(logs.stdout)
                    contents = response.get('contents', '')
                    if str(response.get('next', '')).isdigit():
                        cursor = str(response['next'])
                except ValueError:
                    contents = logs.stdout
                event = find_event(contents)
                if event:
                    if (event.get('event') == 'public_fixture_unlocked'
                            and event.get('synthetic_only') is True and type(event.get('result')) is int
                            and event.get('result') == 47 and event.get('customer_erp_accepted') is False
                            and event.get('payload_sha256') == '72a667a22184badb444a779d0919c14f5ab93c12e5ae7b4eb0c9604f6ad5e334'):
                        report['hardware_fixture_positive'] = True
                        print('PASS: protected server unlocked the public dummy program; result 47.', flush=True)
                    else:
                        report['refusal_stage'] = event.get('stage') if event.get('stage') in {
                            'federation_refused', 'key_decryption_refused', 'launcher_token_unavailable',
                            'invalid_settings', 'unexpected_failure'} else 'other_refusal'
                        print('Test did not unlock; stage: ' + report['refusal_stage'], flush=True)
                    break
            if attempt % 6 == 0:
                print('Waiting for protected startup; raw logs and credentials stay hidden.', flush=True)
            time.sleep(10)
        if not report['hardware_fixture_positive'] and 'refusal_stage' not in report:
            report['refusal_stage'] = 'no_sanitized_result_before_timeout'
    except (RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired, KeyboardInterrupt) as error:
        report['failure_type'] = type(error).__name__
        print(str(error) if isinstance(error, RuntimeError) else 'Test interrupted or response invalid; cleaning up.', flush=True)
    finally:
        try:
            cleanup_condition = policy.replace('NOT-ENROLLED', report['instance_id']) if report.get('instance_id') else policy
            disabled_state = update_provider(cleanup_condition, disabled=True)
            report['verification_disabled_after_test'] = disabled_state.get('disabled') is True
        except Exception as error:
            report['verification_cleanup_failure_type'] = type(error).__name__
            print('ATTENTION: verification-disable confirmation needs checking.', flush=True)
        if attempted:
            try:
                candidates = resource('compute', 'instances', 'list', '--project=' + PROJECT,
                                      '--filter=name=' + NAME)
                if candidates:
                    if len(candidates) != 1 or candidates[0].get('labels', {}).get('jakh-run') != run_id:
                        raise RuntimeError('Cleanup found an unexpected VM; not deleted.')
                    gcloud('compute', 'instances', 'delete', NAME, '--project=' + PROJECT,
                           '--zone=' + ZONE, '--no-graceful-shutdown', timeout=180)
                report['test_vm_deleted'] = created_confirmed and wait_absent('instances')
                report['test_boot_disk_deleted'] = created_confirmed and wait_absent('disks')
            except Exception as error:
                report['resource_cleanup_failure_type'] = type(error).__name__
                if isinstance(error, RuntimeError):
                    report['resource_cleanup_failure_stage'] = str(error)
                print('ATTENTION: deletion confirmation needs checking; fixed VM deadline remains set.', flush=True)
            if not created_confirmed:
                print('ATTENTION: create completion was not confirmed. Check pending resources; any requested VM has the fixed deletion deadline.', flush=True)
    target = ROOT / ('hardware-positive-' + run_id + '.json')
    with target.open('x') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    target.chmod(0o600)
    print(json.dumps(report, indent=2), flush=True)
    print('This tests the public fixture only. JAKH ERP protection is not accepted.', flush=True)
    return 0 if all(report.get(k) is True for k in ('hardware_fixture_positive',
        'verification_disabled_after_test', 'test_vm_deleted', 'test_boot_disk_deleted')) else 1


def main():
    for signum in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, lambda *args: (_ for _ in ()).throw(KeyboardInterrupt()))
    return run_test(preflight())


if __name__ == '__main__':
    raise SystemExit(main())
