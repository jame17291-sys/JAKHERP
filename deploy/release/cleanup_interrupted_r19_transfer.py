"""Remove only a proven redundant partial R19 upload; never a release or backup.

The complete retained archive must match the accepted release checksum, and the
partial upload must match its prefix byte for byte. Default is report-only.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import pwd
import stat
import subprocess

EXPECTED = 'c80e5ed064a0e267c46ec5ca57283dd9bb2607dda34201475c0360c1be6517f1'


def regular(path):
    if path.resolve(strict=True) != path.absolute():
        raise RuntimeError('Linked paths are not eligible for cleanup')
    value = path.lstat()
    if not stat.S_ISREG(value.st_mode) or value.st_nlink != 1:
        raise RuntimeError('Only an ordinary single-link archive is eligible')
    return value


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def remove_partial(complete, partial, expected, mounts, apply=False):
    original = regular(complete)
    before = regular(partial)
    for mount in mounts:
        source = Path(mount).resolve()
        if source == partial or source in partial.parents:
            raise RuntimeError('Partial archive is inside a container mount; retained')
    if not 0 < before.st_size < original.st_size:
        raise RuntimeError('Archive is not a shorter partial upload; retained')
    if digest(complete) != expected:
        raise RuntimeError('Complete recovery archive checksum differs; nothing removed')
    with complete.open('rb') as full, partial.open('rb') as short:
        for block in iter(lambda: short.read(1024 * 1024), b''):
            if block != full.read(len(block)):
                raise RuntimeError('Partial bytes differ from retained archive; nothing removed')
    def identity(value):
        return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns
    if identity(regular(complete)) != identity(original) or identity(regular(partial)) != identity(before):
        raise RuntimeError('Archive changed during verification; nothing removed')
    if apply:
        partial.unlink()
    return {'eligible_bytes': before.st_size, 'removed_bytes': before.st_size if apply else 0,
            'complete_archive_verified': True, 'partial_matches_retained_prefix': True,
            'complete_archive_retained': True, 'services_changed': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if os.getuid() != 0 or socket.gethostname() != 'instance-20261015-185136':
        raise RuntimeError('Run as root on the exact hosted ERP VM')
    root = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases'
    complete = root / 'demo-r19-transfer-dqq2iT/candidate.tar.gz'
    partial = root / 'demo-20261105-r19/candidate.tar.gz'
    if not partial.exists() and not partial.is_symlink():
        print(json.dumps({'removed_bytes': 0, 'reason': 'Partial upload already absent', 'services_changed': False}))
        return
    ids = subprocess.check_output(['docker', 'ps', '-aq'], text=True).split()
    mounts = []
    # Include stopped containers: retained rollback references still count.
    if ids:
        infos = json.loads(subprocess.check_output(['docker', 'inspect', *ids], text=True))
        mounts = [m['Source'] for c in infos for m in c.get('Mounts', []) if m.get('Source')]
    report = remove_partial(complete, partial, EXPECTED, mounts, args.apply)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        raise SystemExit('CLEANUP STOPPED: ' + str(error))
