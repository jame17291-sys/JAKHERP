"""Run or recover one actual-code component test after separate cloud preparation.

The private bundle key stays with the author. The VM has a Compute deletion
schedule, the KMS grant has an independent expiry, and the controller records
ownership before changing the provider. Recovery never creates a VM.
"""
import argparse
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import fcntl
import json
import os
from pathlib import Path
import socket
import tempfile
import time

from .cloud_host_log_receipt import collect, read_gcloud, unapproved_upgrade_denial
from .cloud_host_policy import condition
from .cloud_host_run_scope import HostRunScope, REGION
from .cloud_run_positive_fixture import gcloud, resource
from .host_evidence import AUTHOR, AUTHOR_NUMBER, PROJECT, ZONE, Run, instant

OWNER = 'jame17291@gmail.com'
ROLE = 'roles/cloudkms.cryptoKeyDecrypter'


def save(path, report):
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.actual-code-')
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(report, stream, indent=2)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


class Controller:
    def __init__(self, scope, config, spec, manifest, path):
        self.scope, self.config, self.path = scope, config, path
        self.key_args = ['--keyring='+scope.ring, '--location=global', '--project='+AUTHOR]
        self.authority = ['--workload-identity-pool='+scope.ring, '--location=global', '--project='+AUTHOR]
        self.vm_args = ['--zone='+ZONE, '--project='+PROJECT]
        key = f'projects/{AUTHOR}/locations/global/keyRings/{scope.ring}/cryptoKeys/source-unlock'
        target = manifest['target']
        upgrade = target in ('internal-quarterly-r46-signed-upgrade','internal-quarterly-r47-signed-upgrade')
        if (spec['authority_ring'] != scope.ring
                or target not in ('internal-cloud-host-evaluation', 'internal-quarterly-r46-signed-upgrade','internal-quarterly-r47-signed-upgrade')
                or (upgrade and spec.get('instance_name') != scope.instance)):
            raise ValueError('unexpected_actual_code_image_inputs')
        # Validate scope fields before starting a VM. ID 1 is a placeholder
        # replaced only after reading the new server back from Compute Engine.
        self.evidence = Run('1', scope.ring, key+'/cryptoKeyVersions/1', manifest['source_commit'],
            spec['expected_result_sha256'], manifest['module_count'], scope.started_utc,
            scope.deadline_utc, spec['run_nonce'], spec['bundle_sha256'],
            kind='protected_upgrade' if upgrade else 'component')

    def inventory(self, kind, *, unapproved=False):
        name = self.scope.instance + '-unapproved' if unapproved else self.scope.instance
        query = ['compute', kind, 'list', '--project='+PROJECT, '--filter=name='+name]
        return [row for row in resource(*query) if row.get('name') == name]

    def provider(self):
        pool = f'projects/{AUTHOR_NUMBER}/locations/global/workloadIdentityPools/{self.scope.ring}'
        rows = resource('iam', 'workload-identity-pools', 'providers', 'list',
                        '--workload-identity-pool='+pool, '--project='+AUTHOR)
        matching = [row for row in rows if row.get('name') == pool+'/providers/attestation']
        if len(matching) != 1:
            raise RuntimeError('expected_exact_test_provider')
        return matching[0]

    def update_provider(self, *, disabled, instance_id=None):
        rule = condition(self.config, digest=self.scope.digest, instance_name=self.scope.instance,
                         workload_account=self.scope.account, instance_id=instance_id)
        gcloud('iam', 'workload-identity-pools', 'providers', 'update-oidc', 'attestation',
               *self.authority, '--disabled' if disabled else '--no-disabled', '--attribute-condition='+rule)
        for _ in range(15):
            try:
                return self.scope.verify_provider(self.provider(), self.config, disabled=disabled, instance_id=instance_id)
            except ValueError:
                time.sleep(2)
        raise RuntimeError('actual_code_provider_read_back_failed')

    def key_policy(self):
        return resource('kms', 'keys', 'get-iam-policy', 'source-unlock', *self.key_args)

    def preflight(self):
        now = datetime.now(timezone.utc)
        if not instant(self.scope.started_utc) <= now < instant(self.scope.deadline_utc)-timedelta(minutes=15):
            raise RuntimeError('actual_code_launch_window_unavailable')
        for project, number in ((PROJECT, '973623904233'), (AUTHOR, AUTHOR_NUMBER)):
            row = resource('projects', 'describe', project)
            if row.get('lifecycleState') != 'ACTIVE' or str(row.get('projectNumber')) != number:
                raise RuntimeError('test_project_identity_mismatch')
        if self.inventory('instances') or self.inventory('disks'):
            raise RuntimeError('actual_code_compute_name_already_in_use')
        if self.evidence.kind == 'protected_upgrade':
            if self.inventory('instances', unapproved=True) or self.inventory('disks', unapproved=True):
                raise RuntimeError('unapproved_test_compute_name_already_in_use')
            region = resource('compute', 'regions', 'describe', REGION, '--project='+PROJECT)
            quota = next((row for row in region.get('quotas', []) if row.get('metric') == 'C3_CPUS'), {})
            if quota.get('limit', 0) - quota.get('usage', 0) < 8:
                raise RuntimeError('insufficient_quota_for_pair_of_disposable_test_servers')
        self.scope.verify_provider(self.provider(), self.config)
        key = resource('kms', 'keys', 'versions', 'describe', '1', '--key=source-unlock', *self.key_args)
        if (key.get('name') != self.evidence.key_version or key.get('state') != 'ENABLED'
                or key.get('algorithm') != 'RSA_DECRYPT_OAEP_3072_SHA256'
                or key.get('protectionLevel') != 'SOFTWARE' or self.key_policy().get('bindings')):
            raise RuntimeError('unexpected_fresh_author_key_or_direct_grant')
        policies = resource('projects', 'get-iam-policy', AUTHOR)
        if not any(entry.get('service') in ('allServices', 'cloudkms.googleapis.com')
            and any(cfg.get('logType') == 'DATA_READ' and not cfg.get('exemptedMembers')
                    for cfg in entry.get('auditLogConfigs', [])) for entry in policies.get('auditConfigs', [])):
            raise RuntimeError('author_audit_configuration_missing')
        cutoff = (now-timedelta(minutes=5)).isoformat()
        for project in (PROJECT, AUTHOR):
            read_gcloud(project, f'timestamp>="{cutoff}" AND logName="projects/{project}/logs/jakh-erp-eval-readiness"')
        subnet = resource('compute', 'networks', 'subnets', 'describe', self.scope.instance,
                          '--region='+REGION, '--project='+PROJECT)
        if (subnet.get('privateIpGoogleAccess') is not True
                or not subnet.get('network', '').endswith('/'+PROJECT+'/global/networks/'+self.scope.instance)):
            raise RuntimeError('expected_private_google_access_subnet')
        image = resource('artifacts', 'docker', 'images', 'describe', self.scope.image, '--project='+PROJECT)
        if image.get('image_summary', {}).get('digest') != self.scope.digest:
            raise RuntimeError('exact_component_manifest_missing_from_registry')

    def grant_args(self, run):
        return ['source-unlock', *self.key_args, '--member='+run.subject, '--role='+ROLE,
                '--condition=title=actual-code-'+self.scope.run_label+',expression='+self.scope.kms_expiry]

    def cleanup(self, report):
        errors = []
        try:
            if report.get('enrollment_attempted'):
                report['provider_disabled'] = bool(self.update_provider(disabled=True))
        except Exception:
            errors.append('provider_disable')
        try:
            if report.get('grant_attempted'):
                run = Run(**report['run'])
                gcloud('kms', 'keys', 'remove-iam-policy-binding', *self.grant_args(run), check=False)
                report['key_grant_absent'] = not self.key_policy().get('bindings')
                if not report['key_grant_absent']:
                    errors.append('key_grant_removal')
        except Exception:
            errors.append('key_grant_removal')
        try:
            instances = self.inventory('instances')
            if instances:
                vm = instances[0]
                if (len(instances) != 1 or vm.get('labels') != self.scope.labels
                    or vm.get('zone', '').split('/')[-1] != ZONE
                    or report.get('instance_id', str(vm.get('id'))) != str(vm.get('id'))):
                    raise RuntimeError('foreign_server')
                gcloud('compute', 'instances', 'delete', self.scope.instance, *self.vm_args, timeout=120)
            # A timed-out create can still be in flight. An empty inventory
            # before the reserved deadline cannot establish cleanup in that case.
            if not instances and not report.get('create_returned') and (
                    datetime.now(timezone.utc) < instant(self.scope.deadline_utc)+timedelta(minutes=3)):
                raise RuntimeError('create_result_uncertain_recover_after_deadline')
            report['vm_absent'] = not self.inventory('instances')
            disks = self.inventory('disks')
            if disks:
                disk = disks[0]
                if (len(disks) != 1 or disk.get('users') or str(disk['id']) != report.get('disk_id')
                    or disk.get('zone', '').split('/')[-1] != ZONE):
                    raise RuntimeError('unverified_boot_disk')
                gcloud('compute', 'disks', 'delete', self.scope.instance, *self.vm_args)
            report['disk_absent'] = not self.inventory('disks')
            if not (report['vm_absent'] and report['disk_absent']):
                errors.append('compute_deletion')
        except Exception:
            errors.append('compute_deletion')
        if report.get('unapproved_create_attempted'):
            try:
                self.cleanup_unapproved(report)
            except Exception:
                errors.append('unapproved_compute_deletion')
        report['cleanup_errors'] = errors

    def create_unapproved(self, report, run):
        name = self.scope.instance + '-unapproved'
        args = self.scope.create_args()
        if args[:4] != ['compute', 'instances', 'create', self.scope.instance]:
            raise RuntimeError('unexpected_unapproved_instance_command')
        args[3] = name
        report['unapproved_create_attempted'] = True
        save(self.path, report)
        resource(*args, timeout=180)
        report['unapproved_create_returned'] = True
        vm = resource('compute', 'instances', 'describe', name, *self.vm_args)
        disk = resource('compute', 'disks', 'describe', name, *self.vm_args)
        instance_id, disk_id = self.scope.verify_compute(vm, disk, unapproved=True)
        if instance_id == run.instance_id:
            raise RuntimeError('duplicate_attested_instance')
        report.update(unapproved_instance_id=instance_id, unapproved_disk_id=disk_id)
        save(self.path, report)
        return Run(**{**asdict(run), 'instance_id':instance_id})

    def cleanup_unapproved(self, report):
        name = self.scope.instance + '-unapproved'
        rows = self.inventory('instances', unapproved=True)
        if rows:
            vm = rows[0]
            if (len(rows) != 1 or vm.get('labels') != self.scope.labels
                    or vm.get('zone', '').split('/')[-1] != ZONE
                    or report.get('unapproved_instance_id', str(vm.get('id'))) != str(vm.get('id'))):
                raise RuntimeError('foreign_unapproved_server')
            gcloud('compute', 'instances', 'delete', name, *self.vm_args, timeout=120)
        elif not report.get('unapproved_create_returned') and (
                datetime.now(timezone.utc) < instant(self.scope.deadline_utc)+timedelta(minutes=3)):
            raise RuntimeError('unapproved_creation_uncertain_before_deadline')
        disks = self.inventory('disks', unapproved=True)
        if disks:
            disk = disks[0]
            if (len(disks) != 1 or disk.get('users') or str(disk['id']) != report.get('unapproved_disk_id')
                    or disk.get('zone', '').split('/')[-1] != ZONE):
                raise RuntimeError('unverified_unapproved_disk')
            gcloud('compute', 'disks', 'delete', name, *self.vm_args)
        report['unapproved_vm_absent'] = not self.inventory('instances', unapproved=True)
        report['unapproved_disk_absent'] = not self.inventory('disks', unapproved=True)
        if not (report['unapproved_vm_absent'] and report['unapproved_disk_absent']):
            raise RuntimeError('unapproved_compute_cleanup_unconfirmed')

    def start(self, after_evidence=None):
        self.preflight()
        report = {'scope': asdict(self.scope), 'stage': 'creating_vm'}
        save(self.path, report)
        try:
            resource(*self.scope.create_args(), timeout=180)
            report['create_returned'] = True
            save(self.path, report)
            vm = resource('compute', 'instances', 'describe', self.scope.instance, *self.vm_args)
            disk = resource('compute', 'disks', 'describe', self.scope.instance, *self.vm_args)
            instance_id, disk_id = self.scope.verify_compute(vm, disk)
            run = Run(**{**asdict(self.evidence), 'instance_id': instance_id})
            report.update(instance_id=instance_id, disk_id=disk_id, run=asdict(run),
                          stage='granting_key_access', grant_attempted=True)
            save(self.path, report)
            gcloud('kms', 'keys', 'add-iam-policy-binding', *self.grant_args(run))
            for _ in range(10):
                if self.key_policy().get('bindings') == [{'role': ROLE, 'members': [run.subject],
                    'condition': {'title': 'actual-code-'+self.scope.run_label, 'expression': self.scope.kms_expiry}}]:
                    break
                time.sleep(2)
            else:
                raise RuntimeError('actual_code_key_grant_read_back_failed')
            report.update(stage='enrolling_vm', enrollment_attempted=True)
            save(self.path, report)
            report['enrolled_policy_sha256'] = self.update_provider(disabled=False, instance_id=instance_id)
            unapproved = self.create_unapproved(report, run) if run.kind == 'protected_upgrade' else None
            report['stage'] = 'collecting_evidence'
            save(self.path, report)
            for _ in range(140 if run.kind == 'protected_upgrade' else 36):
                if datetime.now(timezone.utc) >= instant(self.scope.deadline_utc)-timedelta(minutes=3):
                    break
                report['evidence_receipt'] = collect(run)
                negative_passed = True
                if unapproved:
                    report['unapproved_receipt'] = denial = unapproved_upgrade_denial(unapproved)
                    if denial['unapproved_instance_decryption_observed']:
                        raise RuntimeError('unapproved_instance_obtained_key')
                    negative_passed = denial['federation_or_kms_denial_observed']
                if (report['evidence_receipt']['result_proofs']
                        and report['evidence_receipt']['independent_author_decryption_seen'] and negative_passed):
                    save(self.path, report)
                    if after_evidence is not None:
                        after_evidence(report)
                    break
                time.sleep(10)
        except Exception as error:
            report['run_failure_type'] = type(error).__name__
            raise
        finally:
            self.cleanup(report)
            report['stage'] = 'complete'
            save(self.path, report)
        return report

    def recover(self):
        report = json.loads(self.path.read_text())
        if report['scope'] != asdict(self.scope):
            raise RuntimeError('recovery_scope_mismatch')
        try:
            if report.get('run'):
                run = Run(**report['run'])
                report['evidence_receipt'] = collect(run)
                if report.get('unapproved_instance_id') and run.kind == 'protected_upgrade':
                    unapproved = Run(**{**asdict(run),'instance_id':report['unapproved_instance_id']})
                    report['unapproved_receipt'] = unapproved_upgrade_denial(unapproved)
        finally:
            self.cleanup(report)
            report['stage'] = 'complete'
            save(self.path, report)
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', type=Path, help='Author-reviewed scope, Docker config, spec and manifest JSON')
    parser.add_argument('checkpoint', type=Path)
    parser.add_argument('mode', choices=['check', 'start', 'recover'])
    args = parser.parse_args()
    try:
        if (socket.gethostname() == 'instance-20261015-185136'
            or gcloud('config', 'get-value', 'account').stdout.strip() != OWNER):
            raise RuntimeError('expected_test_author_account')
        plan = json.loads(args.plan.read_text())
        runner = Controller(HostRunScope(**plan['scope']), plan['image_config'], plan['spec'], plan['manifest'], args.checkpoint)
        lock = args.checkpoint.parent / ('.'+runner.scope.instance+'.lock')
        fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'r+'):
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if args.checkpoint.is_symlink():
                raise RuntimeError('unexpected_checkpoint_symlink')
            if args.mode == 'check':
                runner.preflight()
                print('PASS: disposable VM prerequisites verified. No server started.')
                return
            if args.mode == 'start' and args.checkpoint.exists():
                raise RuntimeError('checkpoint_already_exists_use_recover')
            report = runner.start() if args.mode == 'start' else runner.recover()
        fields = ('stage', 'instance_id', 'provider_disabled', 'key_grant_absent',
                  'vm_absent', 'disk_absent', 'unapproved_receipt',
                  'unapproved_vm_absent', 'unapproved_disk_absent', 'cleanup_errors')
        print(json.dumps({key: report[key] for key in fields if key in report}, indent=2))
        if report['cleanup_errors']:
            raise RuntimeError('recover_required')
    except Exception as error:
        parser.exit(1, 'STOP: actual-code test controller failed ('+type(error).__name__+'). Check the saved checkpoint.\n')


if __name__ == '__main__':
    main()
