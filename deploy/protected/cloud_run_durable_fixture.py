"""V4.1 public-dummy controller: durable logs, author audit, atomic recovery.

--check creates no VM. --start creates one bounded TDX VM. --recover never
creates a VM. Uses the exact previously installed v3 helper for reviewed Google
commands; old serial-only run_test/main are never called. No raw logs, JWTs,
OAuth credentials, plaintext or Google error bodies are written/displayed.
Cloud Shell/nohup is not a hosted job service; checkpoints and cloud log queries
support recovery if it stops. VM/disk deletion must be confirmed separately.
"""
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import types
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path.home() / 'jakh-protection-fixture-261119/author'
PROJECT = 'jakh-protection-test-261119'
AUTHOR = 'jakh-protection-keys-261119'
NAME = 'jakh-protection-fixture'
ZONE = 'us-central1-c'
ACCOUNT = 'fixture-workload@' + PROJECT + '.iam.gserviceaccount.com'
KEY = 'projects/' + AUTHOR + '/locations/global/keyRings/jakh-protection/cryptoKeys/fixture'
POLICY_SHA = '7c3cdd4e71f7c0593e6cd3789e4005dfde08264ba93da3afa9f812331981c0a1'
BASE_SHA = 'ca20c5a932b1053c8719bb785ba025bbaf3d8e876a5d2bcf213ab80366b8c071'
PAYLOAD_SHA = '72a667a22184badb444a779d0919c14f5ab93c12e5ae7b4eb0c9604f6ad5e334'
EXPIRY = "request.time < timestamp('2026-11-20T10:30:00Z')"
base = None


def utcnow():
    return datetime.now(timezone.utc)


def stamp():
    return utcnow().isoformat().replace('+00:00', 'Z')


def checkpoint(report, stage):
    report['stage'] = stage
    report['updated_utc'] = stamp()
    target = ROOT / ('hardware-durable-' + report['run_id'] + '.json')
    for path, data in ((target, report), (ROOT/'hardware-durable-current.json', report)):
        if path.is_symlink():
            raise RuntimeError('Checkpoint path is a symbolic link.')
        fd, temporary = tempfile.mkstemp(prefix='.durable-', dir=ROOT)
        try:
            with os.fdopen(fd, 'w') as stream:
                json.dump(data, stream, indent=2)
                stream.write('\n')
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)


def load_base():
    path = ROOT/'run-positive-v3.py'
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != BASE_SHA:
        raise RuntimeError('Previously verified v3 helper is missing or changed.')
    module = types.ModuleType('verified_fixture_base')
    exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
    return module


def logs(project, query, limit=100):
    # gcloud --freshness is ignored with ASC ordering. The original readiness
    # query therefore had no time bound. Keep a literal lower bound for empty
    # readiness searches, preserve the run's bound during execution/recovery,
    # and read newest first. No timeouts or evidence requirements are relaxed.
    if 'timestamp>=' not in query:
        since = (utcnow()-timedelta(minutes=5)).isoformat().replace('+00:00', 'Z')
        query += ' AND timestamp>="'+since+'"'
    rows = base.resource('logging', 'read', query, '--project='+project,
                         '--order=desc', '--limit='+str(limit), timeout=40)
    if not isinstance(rows, list):
        raise RuntimeError('Invalid logging response.')
    return rows


def expected_subject(instance_id):
    return ('principal://iam.googleapis.com/projects/862604638262/locations/global/'
            'workloadIdentityPools/jakh-protection/subject/fixture::973623904233::'+instance_id)


def in_run(entry, report):
    try:
        when = datetime.fromisoformat(entry['timestamp'].replace('Z', '+00:00'))
        start = datetime.fromisoformat(report['started_utc'].replace('Z', '+00:00'))
        end = datetime.fromisoformat(report['absolute_vm_delete_deadline_utc'].replace('Z', '+00:00'))
        return start <= when <= end
    except (KeyError, ValueError, TypeError):
        return False


def author_decryption(entry, report):
    payload = entry.get('protoPayload', {})
    return (entry.get('logName') == 'projects/'+AUTHOR+'/logs/cloudaudit.googleapis.com%2Fdata_access'
        and in_run(entry, report)
        and payload.get('@type') == 'type.googleapis.com/google.cloud.audit.AuditLog'
        and payload.get('serviceName') == 'cloudkms.googleapis.com'
        and payload.get('methodName') in ('Decrypt', 'google.cloud.kms.v1.KeyManagementService.Decrypt')
        and payload.get('resourceName') in (KEY, KEY+'/cryptoKeyVersions/1')
        and payload.get('status', {}).get('code', 0) == 0
        and urllib.parse.unquote(payload.get('authenticationInfo', {}).get('principalSubject', ''))
            == expected_subject(report['instance_id'])
        and any(a.get('permission') == 'cloudkms.cryptoKeyVersions.useToDecrypt'
                and a.get('granted') is True and a.get('resource') in (KEY, KEY+'/cryptoKeyVersions/1')
                for a in payload.get('authorizationInfo', [])))


def workload_event(entry, report):
    resource = entry.get('resource', {})
    labels = resource.get('labels', {})
    if (entry.get('logName') != 'projects/'+PROJECT+'/logs/confidential-space-launcher'
            or not in_run(entry, report) or resource.get('type') != 'gce_instance'
            or labels.get('project_id') != PROJECT or labels.get('zone') != ZONE
            or str(labels.get('instance_id')) != report['instance_id']):
        return None
    structured = entry.get('jsonPayload', {})
    candidates = [structured] if isinstance(structured, dict) else []
    texts = [entry.get('textPayload')]
    if isinstance(structured, dict):
        texts.extend(structured.get(k) for k in ('message', 'MESSAGE'))
    for text in texts:
        if isinstance(text, str):
            event = base.find_event(text)
            if event:
                candidates.append(event)
    for event in candidates:
        if event.get('event') == 'public_fixture_unlocked':
            if (event.get('synthetic_only') is True and event.get('customer_erp_accepted') is False
                    and type(event.get('result')) is int and event['result'] == 47
                    and event.get('payload_sha256') == PAYLOAD_SHA):
                return {'unlocked': True}
        if event.get('event') == 'public_fixture_refused':
            stage = event.get('stage')
            return {'unlocked': False, 'stage': stage if stage in {
                'federation_refused', 'key_decryption_refused', 'launcher_token_unavailable',
                'invalid_settings', 'unexpected_failure'} else 'other_refusal'}
    return None


def collect(report):
    since = report['started_utc']
    vm_query = ('resource.type="gce_instance" AND resource.labels.instance_id="'+report['instance_id']
                +'" AND logName="projects/'+PROJECT+'/logs/confidential-space-launcher"'
                +' AND timestamp>="'+since+'"'
                +' AND (textPayload:"public_fixture_" OR jsonPayload.message:"public_fixture_"'
                +' OR jsonPayload.MESSAGE:"public_fixture_" OR jsonPayload.event='
                +'("public_fixture_unlocked" OR "public_fixture_refused"))')
    rows = logs(PROJECT, vm_query)
    report['workload_log_entries_seen'] = len(rows)
    for row in rows:
        event = workload_event(row, report)
        if event:
            report['workload_result_seen'] = True
            report['workload_unlocked'] = event['unlocked']
            if 'stage' in event:
                report['refusal_stage'] = event['stage']
            break
    audit_query = ('logName="projects/'+AUTHOR+'/logs/cloudaudit.googleapis.com%2Fdata_access"'
        +' AND protoPayload.serviceName="cloudkms.googleapis.com"'
        +' AND protoPayload.methodName=("Decrypt" OR "google.cloud.kms.v1.KeyManagementService.Decrypt")'
        +' AND timestamp>="'+since+'"')
    rows = logs(AUTHOR, audit_query)
    report['author_audit_entries_seen'] = len(rows)
    for row in rows:
        if author_decryption(row, report):
            report['author_decryption_confirmed'] = True
            # Store only minimal evidence, never request/response/error bodies.
            report['author_evidence'] = {'timestamp': row['timestamp'],
                'insert_id': row.get('insertId'), 'expected_federated_subject': expected_subject(report['instance_id']),
                'key': KEY, 'permission': 'cloudkms.cryptoKeyVersions.useToDecrypt'}
            break
    report['hardware_fixture_positive'] = (report.get('workload_unlocked') is True
                                          and report.get('author_decryption_confirmed') is True)
    checkpoint(report, 'evidence_checked')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RuntimeError('Unexpected permission-check redirect.')


def require_log_read_permissions():
    token = base.gcloud('auth', 'print-access-token', '--account=jame17291@gmail.com').stdout.strip()
    if not token or any(c.isspace() for c in token):
        raise RuntimeError('Invalid authentication response.')
    for project in (PROJECT, AUTHOR):
        permissions = ['logging.logEntries.list']
        if project == AUTHOR:
            permissions.append('logging.privateLogEntries.list')
        request = urllib.request.Request(
            'https://cloudresourcemanager.googleapis.com/v1/projects/'+project+':testIamPermissions',
            data=json.dumps({'permissions': permissions}).encode(),
            headers={'Authorization': 'Bearer '+token, 'Content-Type': 'application/json'})
        try:
            with urllib.request.build_opener(NoRedirect).open(request, timeout=30) as response:
                verified = json.load(response).get('permissions', [])
        except (urllib.error.URLError, ValueError):
            raise RuntimeError('Log-read permission check failed; no server started.') from None
        if not set(permissions) <= set(verified):
            raise RuntimeError('Owner lacks required log-read access; no server started.')


def preflight():
    if utcnow()+timedelta(minutes=35) >= base.WINDOW:
        raise RuntimeError('Test window expired or too short; review cleanup first.')
    if base.gcloud('config', 'get-value', 'account').stdout.strip() != 'jame17291@gmail.com':
        raise RuntimeError('Unexpected active account.')
    require_log_read_permissions()
    policy = base.resource('projects', 'get-iam-policy', AUTHOR)
    relevant = [a for a in policy.get('auditConfigs', []) if a.get('service') in {
        'cloudkms.googleapis.com', 'allServices'}]
    reads = [c for a in relevant for c in a.get('auditLogConfigs', []) if c.get('logType') == 'DATA_READ']
    if not reads or any(c.get('exemptedMembers') for c in reads):
        raise RuntimeError('Unexempted KMS DATA_READ auditing is not confirmed.')
    operator = base.resource('projects', 'get-iam-policy', PROJECT)
    if not any(b.get('role') == 'roles/logging.logWriter'
               and 'serviceAccount:'+ACCOUNT in b.get('members', [])
               and b.get('condition', {}).get('expression') == EXPIRY
               for b in operator.get('bindings', [])):
        raise RuntimeError('Expiring workload log-write grant not confirmed.')
    for project in (PROJECT, AUTHOR):
        print('Checking recent log access: '+project, flush=True)
        logs(project, 'logName="projects/'+project+'/logs/confidential-space-launcher"', limit=1)
    # Reset only the exact independently recovered third-run rule, while disabled
    # and with no VM or fixture disk. An arbitrary policy is never approved.
    current = base.provider()
    rule = current.get('attributeCondition', '')
    if (current.get('disabled') is True and hashlib.sha256(rule.encode()).hexdigest()
            == 'e55a3fce49b55fc97f759b0883b97ed83da1d62fc0f69c7b41c89c69f9b0cb0b'):
        if base.resource('compute', 'instances', 'list', '--project='+PROJECT):
            raise RuntimeError('Existing server prevents enrollment reset.')
        if base.resource('compute', 'disks', 'list', '--project='+PROJECT, '--filter=name='+NAME):
            raise RuntimeError('Existing fixture disk prevents enrollment reset.')
        template = (ROOT/'fixture-policy.cel').read_text()
        if hashlib.sha256(template.encode()).hexdigest() != POLICY_SHA:
            raise RuntimeError('Corrected policy fingerprint mismatch.')
        base.update_provider(template, disabled=True)
    return base.preflight()


def cleanup(report):
    def save(stage):
        # Loss of local writable storage must not prevent cloud revocation or
        # deletion. The final report still surfaces checkpoint failures.
        try:
            checkpoint(report, stage)
        except (OSError, RuntimeError) as error:
            report['checkpoint_cleanup_failure_type'] = type(error).__name__
    save('cleaning_up')
    try:
        state = base.update_provider(disabled=True)
        report['verification_disabled_after_test'] = state.get('disabled') is True
    except Exception as error:
        report['verification_cleanup_failure_type'] = type(error).__name__
    save('verification_cleanup_checked')
    try:
        rows = base.resource('compute', 'instances', 'list', '--project='+PROJECT, '--filter=name='+NAME)
        if rows:
            vm = rows[0]
            if (len(rows) != 1 or vm.get('labels', {}).get('jakh-run') != report['run_id']
                    or vm.get('labels', {}).get('jakh-test') != 'protection-fixture'
                    or vm.get('zone', '').split('/')[-1] != ZONE
                    or (report.get('instance_id') and str(vm.get('id')) != report['instance_id'])):
                raise RuntimeError('Foreign VM at test name; nothing deleted.')
            report['instance_id'] = str(vm['id'])
            save('owned_vm_confirmed_for_cleanup')
            base.gcloud('compute', 'instances', 'delete', NAME, '--project='+PROJECT,
                        '--zone='+ZONE, '--no-graceful-shutdown', timeout=180)
        report['test_vm_deleted'] = bool(report.get('instance_id')) and base.wait_absent('instances')
        disks = base.resource('compute', 'disks', 'list', '--project='+PROJECT, '--filter=name='+NAME)
        if disks:
            disk = disks[0]
            if (len(disks) != 1 or not report.get('boot_disk_id')
                    or str(disk.get('id')) != report['boot_disk_id'] or disk.get('users')
                    or disk.get('zone', '').split('/')[-1] != ZONE):
                raise RuntimeError('Unverified or attached disk; nothing deleted.')
            base.gcloud('compute', 'disks', 'delete', NAME, '--zone='+ZONE, '--project='+PROJECT)
        report['test_boot_disk_deleted'] = bool(report.get('instance_id')) and base.wait_absent('disks')
    except Exception as error:
        report['resource_cleanup_failure_type'] = type(error).__name__
    save('complete')


def create(report):
    report['create_attempted'] = True
    checkpoint(report, 'creating_vm')
    rows = base.resource('compute', 'instances', 'create', NAME,
        '--project='+PROJECT, '--zone='+ZONE, '--machine-type=c3-standard-4',
        '--confidential-compute-type=TDX', '--maintenance-policy=TERMINATE',
        '--shielded-secure-boot', '--shielded-vtpm', '--no-restart-on-failure',
        '--image=confidential-space-261100', '--image-project=confidential-space-images',
        '--boot-disk-size=20GB', '--boot-disk-type=pd-balanced', '--boot-disk-interface=NVME',
        '--boot-disk-auto-delete',
        '--network-interface=subnet=jakh-protection,nic-type=GVNIC,stack-type=IPV4_ONLY',
        '--service-account='+ACCOUNT, '--scopes=cloud-platform',
        '--termination-time='+report['absolute_vm_delete_deadline_utc'],
        '--instance-termination-action=DELETE', '--reservation-affinity=none',
        '--labels=jakh-test=protection-fixture,jakh-run='+report['run_id'],
        '--metadata=^~^tee-image-reference='+base.IMAGE+'~tee-container-log-redirect=cloud_logging'
        '~tee-nonroot-container=true~tee-restart-policy=Never~block-project-ssh-keys=true', timeout=180)
    if len(rows) != 1:
        raise RuntimeError('Unexpected create response.')
    vm = rows[0]
    report['instance_id'] = str(vm['id'])
    checkpoint(report, 'vm_created')
    scheduling = vm.get('scheduling', {})
    disks = vm.get('disks', [])
    expected_disk = 'https://www.googleapis.com/compute/v1/projects/'+PROJECT+'/zones/'+ZONE+'/disks/'+NAME
    metadata = {a['key']: a.get('value') for a in vm.get('metadata', {}).get('items', [])}
    if (not report['instance_id'].isdigit() or vm.get('labels', {}).get('jakh-run') != report['run_id']
            or vm.get('confidentialInstanceConfig', {}).get('confidentialInstanceType') != 'TDX'
            or vm.get('shieldedInstanceConfig', {}).get('enableSecureBoot') is not True
            or vm.get('shieldedInstanceConfig', {}).get('enableVtpm') is not True
            or scheduling.get('instanceTerminationAction') != 'DELETE'
            or scheduling.get('onHostMaintenance') != 'TERMINATE'
            or scheduling.get('automaticRestart', False) is not False
            or datetime.fromisoformat(scheduling.get('terminationTime', '').replace('Z', '+00:00'))
                != datetime.fromisoformat(report['absolute_vm_delete_deadline_utc'].replace('Z', '+00:00'))
            or len(disks) != 1 or disks[0].get('autoDelete') is not True
            or disks[0].get('source') != expected_disk
            or metadata.get('tee-image-reference') != base.IMAGE
            or metadata.get('tee-container-log-redirect') != 'cloud_logging'):
        raise RuntimeError('Created VM settings differ from the bounded test.')
    disk = base.resource('compute', 'disks', 'describe', NAME, '--zone='+ZONE, '--project='+PROJECT)
    report['boot_disk_id'] = str(disk['id'])
    checkpoint(report, 'vm_and_disk_recorded')


def run_test(policy):
    report = {'run_id': str(time.time_ns()), 'started_utc': stamp(), 'synthetic_only': True,
        'hardware_fixture_positive': False, 'customer_erp_accepted': False,
        'absolute_vm_delete_deadline_utc': (utcnow()+timedelta(minutes=30)).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'verification_disabled_after_test': False, 'test_vm_deleted': False, 'test_boot_disk_deleted': False}
    checkpoint(report, 'prepared')
    try:
        print('Starting one protected dummy server; checkpoint saved.', flush=True)
        create(report)
        enrolled = policy.replace('NOT-ENROLLED', report['instance_id'])
        report['enrolled_policy_sha256'] = hashlib.sha256(enrolled.encode()).hexdigest()
        checkpoint(report, 'enrolling_exact_vm')
        base.update_provider(enrolled, disabled=False)
        checkpoint(report, 'exact_vm_enrolled')
        print('Enrolled only server ID '+report['instance_id']+'. Checking durable evidence.', flush=True)
        deadline = time.monotonic()+900
        while time.monotonic() < deadline:
            collect(report)
            if report.get('workload_result_seen'):
                if report.get('hardware_fixture_positive') or not report.get('workload_unlocked'):
                    break
            time.sleep(10)
        if not report['hardware_fixture_positive'] and 'refusal_stage' not in report:
            report['refusal_stage'] = 'required_evidence_not_confirmed'
    except (Exception, KeyboardInterrupt) as error:
        report['failure_type'] = type(error).__name__
        print('Test interrupted or a check failed; saving progress and cleaning up.', flush=True)
    finally:
        cleanup(report)
    print(json.dumps(report, indent=2), flush=True)
    print('Public fixture only. JAKH ERP protection is not accepted.', flush=True)
    return 0 if all(report.get(k) is True for k in ('hardware_fixture_positive',
        'verification_disabled_after_test', 'test_vm_deleted', 'test_boot_disk_deleted')) else 1


def recover():
    path = ROOT/'hardware-durable-current.json'
    if path.is_symlink():
        raise RuntimeError('Unexpected recovery path.')
    report = json.loads(path.read_text())
    if (report.get('synthetic_only') is not True or report.get('customer_erp_accepted') is not False
            or not str(report.get('run_id', '')).isdigit()
            or (report.get('instance_id') and not report['instance_id'].isdigit())):
        raise RuntimeError('Invalid recovery checkpoint.')
    try:
        if report.get('instance_id'):
            collect(report)
    finally:
        cleanup(report)
    print(json.dumps(report, indent=2), flush=True)
    return 0


def main():
    global base
    if len(sys.argv) != 2 or sys.argv[1] not in ('--check', '--start', '--recover'):
        raise RuntimeError('Choose --check, --start or --recover.')
    if subprocess.check_output(['hostname'], text=True).strip() == 'instance-20261015-185136':
        raise RuntimeError('Use Cloud Shell, not the live server.')
    base = load_base()
    lock_path = ROOT/'.durable-test.lock'
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('A durable controller is already running; no second server started.') from None
        # nohup can ignore SIGHUP. Preserve that for reconnection; SIGTERM still
        # triggers finally cleanup. A killed Cloud Shell VM needs --recover.
        signal.signal(signal.SIGTERM, lambda *args: (_ for _ in ()).throw(KeyboardInterrupt()))
        if sys.argv[1] == '--recover':
            return recover()
        policy = preflight()
        if sys.argv[1] == '--check':
            print('PASS: durable logging, owner read access and disabled policy checked.')
            print('No server started. Ready for a separately started bounded dummy test.')
            return 0
        return run_test(policy)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (Exception, KeyboardInterrupt) as error:
        print('STOP: '+(str(error) if isinstance(error, RuntimeError) else type(error).__name__), flush=True)
        raise SystemExit(1)
