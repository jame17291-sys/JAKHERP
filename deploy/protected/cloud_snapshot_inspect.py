#!/usr/bin/python3
"""Inspect a disposable, read-only restored JAKH test disk on a test VM."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import time
import urllib.request

METADATA = 'http://metadata.google.internal/computeMetadata/v1/'
PROJECT = 'jakh-protection-test-261119'
ZONE = 'us-central1-c'
API = 'https://www.googleapis.com/compute/v1/projects/' + PROJECT + '/'
DEVICE = Path('/dev/disk/by-id/google-jakh-snapshot-copy')
CONFIG = None  # Set by the author controller in the inspection startup script.


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('unexpected_redirect')


def fetch(url, headers):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.build_opener(NoRedirect).open(req, timeout=15) as result:
        return result.read(65536)


def metadata(path):
    return fetch(METADATA + path, {'Metadata-Flavor': 'Google'})


def command(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=20).stdout.strip()


def scan(root, entries):
    matches = scanned = 0

    def raise_walk_error(error):
        raise error

    for directory, _, names in os.walk(root, followlinks=False, onerror=raise_walk_error):
        for name in names:
            path = Path(directory, name)
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or str(info.st_size) not in entries:
                continue
            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
                matches += hashlib.file_digest(stream, 'sha256').hexdigest() in entries[str(info.st_size)]
            scanned += 1
    return matches, scanned


def inspect():
    if metadata('project/project-id').decode() != PROJECT:
        raise ValueError('unexpected_project')
    name = metadata('instance/name').decode()
    if name != CONFIG['reader'] or metadata('instance/service-accounts/default/email').decode() != CONFIG['principal']:
        raise ValueError('unexpected_inspection_identity')
    key = json.loads(metadata('instance/service-accounts/default/token'))['access_token']
    headers = {'Authorization': 'Bearer ' + key}
    vm = json.loads(fetch(API + f'zones/{ZONE}/instances/{name}', headers))
    copies = [row for row in vm['disks'] if row.get('deviceName') == 'jakh-snapshot-copy']
    if (len(copies) != 1 or copies[0]['source'] != CONFIG['copy_url']
            or copies[0].get('mode') != 'READ_ONLY' or copies[0].get('boot', False) is not False):
        raise ValueError('wrong_disk_attachment')
    disk_url = CONFIG['copy_url']
    if not disk_url.startswith(API + f'zones/{ZONE}/disks/'):
        raise ValueError('unexpected_disk_url')
    disk = json.loads(fetch(disk_url, headers))
    if (str(disk['id']) != CONFIG['disk_id'] or str(disk['sourceSnapshotId']) != CONFIG['snapshot_id']
            or disk.get('users') != [vm['selfLink']]):
        raise ValueError('unexpected_restored_disk')
    for _ in range(20):
        if DEVICE.is_block_device():
            break
        time.sleep(2)
    if command('blockdev', '--getro', str(DEVICE)) != '1':
        raise ValueError('block_device_not_read_only')
    with DEVICE.open('rb') as stream:
        sectors = (512, 4096)
        header = stream.read(max(sectors)+8)
    if not any(header[offset:offset+8] == b'EFI PART' for offset in sectors):
        raise ValueError('public_gpt_control_missing')
    command('udevadm', 'settle', '--timeout=15')
    # lsblk omits children in JSON unless NAME or --tree is selected.
    block = json.loads(command('lsblk', '--json', '--tree', '-o', 'NAME,PATH,FSTYPE,RO',
                               str(DEVICE)))['blockdevices'][0]
    partitions = block.get('children', [])
    if not partitions:
        raise ValueError('no_restored_partitions_enumerated')
    counts = {'mounted_filesystems': 0, 'uninspected_typed_partitions': 0,
              'unrecognized_partitions': 0, 'partitions_enumerated': len(partitions),
              'file_hashes_checked': 0, 'protected_file_matches': 0}
    for part in partitions:
        kind = part.get('fstype')
        if not kind:
            try:
                kind = command('blkid', '-p', '-o', 'value', '-s', 'TYPE', part['path'])
            except subprocess.CalledProcessError:
                counts['unrecognized_partitions'] += 1
                continue
        if kind not in ('ext4', 'vfat', 'ext2', 'ext3') or part['ro'] is not True:
            counts['uninspected_typed_partitions'] += 1
            continue
        flags = 'ro,nodev,nosuid,noexec' + (',noload' if kind in ('ext3', 'ext4') else '')
        with tempfile.TemporaryDirectory(prefix='jakh-readonly-') as point:
            try:
                command('mount', '-t', kind, '-o', flags, part['path'], point)
            except subprocess.CalledProcessError:
                counts['uninspected_typed_partitions'] += 1
                continue
            try:
                found, checked = scan(point, CONFIG['hashes_by_size'])
                counts['mounted_filesystems'] += 1
                counts['file_hashes_checked'] += checked
                counts['protected_file_matches'] += found
            finally:
                command('umount', point)
    return {**counts, 'public_gpt_control_seen': True, 'restored_disk_read_only': True,
            'authorized_reader_identity_seen': True, 'restored_disk_id': str(disk['id']),
            'snapshot_id': str(disk['sourceSnapshotId']), 'reader_instance_id': str(vm['id'])}


if __name__ == '__main__':
    try:
        report = inspect()
    except Exception as error:
        report = {'failure_type': type(error).__name__}
        if isinstance(error, ValueError) and error.args and str(error).isidentifier():
            report['failure_stage'] = str(error)
    with open('/dev/ttyS0', 'w') as serial:
        serial.write('JAKH_SNAPSHOT_INSPECTION ' + json.dumps(report, separators=(',', ':')) + '\n')
