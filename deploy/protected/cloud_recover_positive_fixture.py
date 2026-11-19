"""Recover only the known stopped v3 dummy VM; never starts a VM or uses SSH."""
import hashlib
import json
from pathlib import Path
import runpy

ROOT = Path.home() / 'jakh-protection-fixture-261119/author'
INSTANCE_ID = '5980524336712471523'
PROJECT = 'jakh-protection-test-261119'
NAME = 'jakh-protection-fixture'
ZONE = 'us-central1-c'


def recover(runner):
    instance = runner['resource']('compute', 'instances', 'describe', NAME,
        '--project=' + PROJECT, '--zone=' + ZONE)
    disks = instance.get('disks', [])
    if (str(instance.get('id')) != INSTANCE_ID
            or instance.get('labels', {}).get('jakh-test') != 'protection-fixture'
            or instance.get('status') != 'TERMINATED'
            or len(disks) != 1 or disks[0].get('boot') is not True
            or disks[0].get('autoDelete') is not True
            or not disks[0].get('source', '').endswith('/disks/' + NAME)):
        raise SystemExit('STOP: server/disk identity differs; nothing deleted.')
    policy = (ROOT/'fixture-policy.cel').read_text()
    if hashlib.sha256(policy.encode()).hexdigest() != '7c3cdd4e71f7c0593e6cd3789e4005dfde08264ba93da3afa9f812331981c0a1':
        raise SystemExit('STOP: corrected policy fingerprint mismatch.')
    enrolled = policy.replace('NOT-ENROLLED', INSTANCE_ID)
    if runner['provider']().get('attributeCondition') != enrolled:
        raise SystemExit('STOP: current enrollment differs from this test server.')
    report = {'instance_id': INSTANCE_ID, 'recovered_after_disconnect': True,
        'synthetic_only': True, 'hardware_fixture_positive': False,
        'customer_erp_accepted': False, 'serial_event_found': False,
        'enrolled_policy_sha256': hashlib.sha256(enrolled.encode()).hexdigest(),
        'verification_disabled_after_test': False, 'test_vm_deleted': False,
        'test_boot_disk_deleted': False}
    target = ROOT/('hardware-positive-recovered-'+INSTANCE_ID+'.json')
    def save():
        temporary = target.with_suffix('.pending')
        if target.is_symlink() or temporary.is_symlink():
            raise RuntimeError('Unexpected evidence-file symbolic link.')
        temporary.write_text(json.dumps(report, indent=2)+'\n')
        temporary.chmod(0o600)
        temporary.replace(target)
    save()
    try:
        cursor = '0'
        for page in range(12):
            logs = runner['gcloud']('compute', 'instances', 'get-serial-port-output', NAME,
                '--project='+PROJECT, '--zone='+ZONE, '--port=1', '--start='+cursor,
                '--format=json', check=False, timeout=30)
            if logs.returncode:
                report['recovery_stage'] = 'serial_read_failed'
                break
            try:
                parsed = json.loads(logs.stdout)
            except ValueError:
                parsed = logs.stdout
            contents = parsed.get('contents', '') if isinstance(parsed, dict) else parsed
            event = runner['find_event'](contents) if isinstance(contents, str) else None
            if event:
                report['serial_event_found'] = True
                if (event.get('event') == 'public_fixture_unlocked'
                        and event.get('synthetic_only') is True and type(event.get('result')) is int
                        and event.get('result') == 47 and event.get('customer_erp_accepted') is False
                        and event.get('payload_sha256') == '72a667a22184badb444a779d0919c14f5ab93c12e5ae7b4eb0c9604f6ad5e334'):
                    report['hardware_fixture_positive'] = True
                    report['result'] = 47
                else:
                    stage = event.get('stage')
                    report['refusal_stage'] = stage if stage in {'federation_refused',
                        'key_decryption_refused', 'launcher_token_unavailable', 'invalid_settings',
                        'unexpected_failure', 'payload_hash_mismatch', 'invalid_federated_token'} else 'other_refusal'
                    if type(event.get('http_status')) is int:
                        report['http_status'] = event['http_status']
                save()  # Persist the result BEFORE any cleanup/network operations.
                break
            next_cursor = str(parsed.get('next', '')) if isinstance(parsed, dict) else ''
            if not next_cursor.isdigit() or int(next_cursor) <= int(cursor):
                break
            cursor = next_cursor
    except Exception as error:
        report['recovery_failure_type'] = type(error).__name__
    finally:
        try:
            state = runner['update_provider'](enrolled, disabled=True)
            report['verification_disabled_after_test'] = state.get('disabled') is True
        except Exception as error:
            report['verification_cleanup_failure_type'] = type(error).__name__
        save()
        try:
            runner['gcloud']('compute', 'instances', 'delete', NAME, '--project='+PROJECT,
                '--zone='+ZONE, '--no-graceful-shutdown', timeout=180)
            report['test_vm_deleted'] = runner['wait_absent']('instances')
            report['test_boot_disk_deleted'] = runner['wait_absent']('disks')
        except Exception as error:
            report['resource_cleanup_failure_type'] = type(error).__name__
        save()
    print(json.dumps(report, indent=2))
    print('Recovered result saved. No new server was started. JAKH ERP acceptance remains pending.')
    return report


def main():
    script = ROOT/'run-positive-v3.py'
    if script.is_symlink() or hashlib.sha256(script.read_bytes()).hexdigest() != 'ca20c5a932b1053c8719bb785ba025bbaf3d8e876a5d2bcf213ab80366b8c071':
        raise SystemExit('STOP: v3 launcher fingerprint mismatch.')
    recover(runpy.run_path(str(script)))


if __name__ == '__main__':
    main()
