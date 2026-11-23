"""Bounded read-only snapshot evaluation of the isolated JAKH component VM."""
import argparse
from datetime import datetime, timedelta, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import socket
import time

from .cloud_host_run_scope import COMPUTE, HostRunScope, REGION
from .cloud_run_erp_component import Controller, OWNER, gcloud, resource, save
from .host_evidence import PROJECT, ZONE, instant

READER_IMAGE = 'debian-12-bookworm-v20261117'
READER_IMAGE_ID = '2250282185721494505'
ROLE = 'roles/compute.instanceAdmin.v1'
PREFIX = 'JAKH_SNAPSHOT_INSPECTION '


class SnapshotEvaluation(Controller):
    def __init__(self, scope, plan, checkpoint):
        super().__init__(scope, plan['image_config'], plan['spec'], plan['manifest'], checkpoint)
        self.reader = scope.instance + '-reader'
        self.snapshot = scope.instance + '-snapshot'
        self.copy = scope.instance + '-copy'
        self.principal = f'erp-reader-{scope.suffix}@{PROJECT}.iam.gserviceaccount.com'
        self.project_args = ['--project=' + PROJECT]
        self.zone_url = f'{COMPUTE}{PROJECT}/zones/{ZONE}'
        self.source_url = self.zone_url + '/disks/' + scope.instance
        self.snapshot_url = f'{COMPUTE}{PROJECT}/global/snapshots/{self.snapshot}'
        self.copy_url = self.zone_url + '/disks/' + self.copy
        self.binding = ['--project='+PROJECT, '--member=serviceAccount:'+self.principal,
                        '--role='+ROLE, '--condition=title=snapshot-'+scope.run_label+
                        ',expression='+scope.kms_expiry]
        self.hashes = plan['hashes_by_size']
        if (not isinstance(self.hashes, dict) or not self.hashes
                or sum(len(values) for values in self.hashes.values()) > 500
                or any(not re.fullmatch(r'[0-9]{1,7}', size)
                       or not isinstance(values, list)
                       or any(not re.fullmatch('[0-9a-f]{64}', val) for val in values)
                       for size, values in self.hashes.items())):
            raise ValueError('invalid_source_fingerprints')

    def rows(self, kind, name):
        return [row for row in resource('compute', kind, 'list', *self.project_args,
                                       '--filter=name='+name) if row.get('name') == name]

    def snapshot_owned(self, snap, report):
        return (snap.get('selfLink') == self.snapshot_url and snap.get('labels') == self.scope.labels
                and snap.get('sourceDisk') == self.source_url
                and str(snap.get('sourceDiskId')) == report.get('disk_id'))

    def copy_owned(self, disk, report):
        return (disk.get('selfLink') == self.copy_url and disk.get('labels') == self.scope.labels
                and disk.get('sourceSnapshot') == self.snapshot_url
                and str(disk.get('sourceSnapshotId')) == report.get('snapshot_id'))

    def take_snapshot(self, report):
        if instant(self.scope.deadline_utc) - datetime.now(timezone.utc) < timedelta(minutes=10):
            raise RuntimeError('insufficient_snapshot_window')
        report['snapshot_started'] = True
        save(self.path, report)
        labels = '--labels=' + ','.join(k+'='+v for k, v in self.scope.labels.items())
        gcloud('compute', 'snapshots', 'create', self.snapshot, *self.project_args,
               '--source-disk='+self.scope.instance, '--source-disk-zone='+ZONE,
               '--storage-location='+REGION, '--snapshot-type=STANDARD', labels, timeout=150)
        snap = resource('compute', 'snapshots', 'describe', self.snapshot, *self.project_args)
        if not self.snapshot_owned(snap, report) or snap.get('status') != 'READY':
            raise RuntimeError('snapshot_source_id_unverified')
        report.update(snapshot_id=str(snap['id']), snapshot_from_exact_boot_disk=True)
        save(self.path, report)
        gcloud('compute', 'disks', 'create', self.copy, *self.vm_args, labels, '--type=pd-balanced',
               '--size=20GB', '--source-snapshot='+self.snapshot_url, timeout=120)
        copy = resource('compute', 'disks', 'describe', self.copy, *self.vm_args)
        if not self.copy_owned(copy, report) or copy.get('status') != 'READY' or copy.get('users'):
            raise RuntimeError('restored_disk_source_id_unverified')
        report.update(restored_disk_id=str(copy['id']), restored_from_exact_snapshot=True)
        save(self.path, report)
        self.read_snapshot(report, labels)

    def read_snapshot(self, report, labels):
        config = dict(reader=self.reader, principal=self.principal, copy_url=self.copy_url,
                      disk_id=report['restored_disk_id'], snapshot_id=report['snapshot_id'],
                      hashes_by_size=self.hashes)
        bootstrap = Path(__file__).with_name('cloud_snapshot_inspect.py').read_text()
        startup = self.path.with_name(self.reader + '-startup.py')
        with startup.open('x') as stream:
            stream.write(bootstrap.replace('CONFIG = None', 'CONFIG = '+repr(config), 1))
        report['reader_binding_attempted'] = True
        save(self.path, report)
        gcloud('projects', 'add-iam-policy-binding', PROJECT, *self.binding)
        gcloud('compute', 'instances', 'create', self.reader, *self.vm_args, labels,
               '--machine-type=e2-small', '--image='+READER_IMAGE, '--image-project=debian-cloud',
               '--subnet='+self.scope.instance, '--no-address', '--no-restart-on-failure',
               '--service-account='+self.principal, '--scopes=cloud-platform',
               '--boot-disk-type=pd-standard', '--boot-disk-size=10GB', '--boot-disk-auto-delete',
               '--disk=name='+self.copy+',device-name=jakh-snapshot-copy,mode=ro,boot=no,auto-delete=no',
               '--metadata=block-project-ssh-keys=true,serial-port-enable=false',
               '--metadata-from-file=startup-script='+str(startup),
               '--termination-time='+self.scope.deadline_utc,
               '--instance-termination-action=DELETE', timeout=120)
        vm = resource('compute', 'instances', 'describe', self.reader, *self.vm_args)
        attachments = [row for row in vm['disks'] if row.get('source') == self.copy_url]
        boot = next(row for row in vm['disks'] if row.get('boot'))
        boot_disk = resource('compute', 'disks', 'describe', boot['source'].split('/')[-1], *self.vm_args)
        if (vm.get('selfLink') != self.zone_url+'/instances/'+self.reader
                or vm.get('labels') != self.scope.labels
                or len(attachments) != 1 or attachments[0].get('mode') != 'READ_ONLY'
                or str(boot_disk.get('sourceImageId')) != READER_IMAGE_ID
                or vm.get('networkInterfaces', [{}])[0].get('accessConfigs')
                or [item['email'] for item in vm.get('serviceAccounts', [])] != [self.principal]):
            raise RuntimeError('inspection_vm_read_back_failed')
        report['reader_instance_id'] = str(vm['id'])
        report['reader_boot_disk_id'] = str(boot_disk['id'])
        save(self.path, report)
        while datetime.now(timezone.utc) < instant(self.scope.deadline_utc) - timedelta(minutes=1):
            output = gcloud('compute', 'instances', 'get-serial-port-output', self.reader,
                            *self.vm_args, '--port=1', check=False, timeout=25)
            for line in output.stdout.splitlines():
                if line.startswith(PREFIX):
                    result = json.loads(line[len(PREFIX):])
                    report['snapshot_inspection'] = result
                    report['snapshot_source_file_scan_passed'] = (
                        result.get('restored_disk_id') == report['restored_disk_id']
                        and result.get('snapshot_id') == report['snapshot_id']
                        and result.get('reader_instance_id') == report['reader_instance_id']
                        and result.get('restored_disk_read_only') is True
                        and result.get('authorized_reader_identity_seen') is True
                        and result.get('public_gpt_control_seen') is True
                        and result.get('file_hashes_checked', 0) > 0
                        and result.get('protected_file_matches') == 0
                    )
                    save(self.path, report)
                    return
            time.sleep(8)
        raise RuntimeError('no_snapshot_inspection_result')

    def clean_snapshot_resources(self, report):
        errors = []
        if report.get('snapshot_started'):
            targets = [
                ('instances', self.reader, self.vm_args, lambda row:
                    row.get('labels') == self.scope.labels and row.get('selfLink') ==
                    self.zone_url + '/instances/' + self.reader
                    and str(row.get('id')) == report.get('reader_instance_id', str(row.get('id')))),
                ('disks', self.copy, self.vm_args, lambda row: self.copy_owned(row, report) and not row.get('users')),
                ('snapshots', self.snapshot, self.project_args, lambda row: self.snapshot_owned(row, report)),
            ]
            for kind, name, args, owned in targets:
                try:
                    rows = self.rows(kind, name)
                    if rows:
                        if len(rows) != 1 or not owned(rows[0]):
                            raise RuntimeError('unexpected_snapshot_test_resource')
                        gcloud('compute', kind, 'delete', name, *args, timeout=120)
                    if self.rows(kind, name):
                        raise RuntimeError('snapshot_test_resource_remains')
                except Exception:
                    errors.append(kind+'/'+name)
            try:
                if self.rows('disks', self.reader):
                    errors.append('reader_boot_disk_remains')
            except Exception:
                errors.append('reader_boot_disk_inventory_failed')
        if report.get('reader_binding_attempted'):
            try:
                gcloud('projects', 'remove-iam-policy-binding', PROJECT, *self.binding, check=False)
                policy = resource('projects', 'get-iam-policy', PROJECT)
                if any('serviceAccount:'+self.principal in b.get('members', []) for b in policy.get('bindings', [])):
                    errors.append('reader_grant_remains')
            except Exception:
                errors.append('reader_grant_cleanup_failed')
        report['snapshot_cleanup_errors'] = errors

    def cleanup(self, report):
        # Revoke the protected component grant even if snapshot cleanup fails.
        try:
            self.clean_snapshot_resources(report)
        finally:
            super().cleanup(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', type=Path)
    parser.add_argument('checkpoint', type=Path)
    parser.add_argument('mode', choices=['check', 'start', 'recover'])
    args = parser.parse_args()
    if socket.gethostname() == 'instance-20261015-185136' or gcloud('config', 'get-value', 'account').stdout.strip() != OWNER:
        raise RuntimeError('expected_test_author_account')
    os.umask(0o077)
    plan = json.loads(args.plan.read_text())
    runner = SnapshotEvaluation(HostRunScope(**plan['scope']), plan, args.checkpoint)
    fd = os.open(args.checkpoint.with_suffix('.lock'), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'r+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.checkpoint.is_symlink():
            raise RuntimeError('unexpected_checkpoint_symlink')
        if args.mode in ('check', 'start'):
            for kind, name in (('instances', runner.reader), ('disks', runner.reader),
                               ('disks', runner.copy), ('snapshots', runner.snapshot)):
                if runner.rows(kind, name):
                    raise RuntimeError('snapshot_test_name_already_in_use')
        if args.mode == 'check':
            runner.preflight()
            return
        if args.mode == 'start':
            if args.checkpoint.exists():
                raise RuntimeError('checkpoint_already_exists_use_recover')
            runner.start(after_evidence=runner.take_snapshot)
        else:
            runner.recover()


if __name__ == '__main__':
    main()
