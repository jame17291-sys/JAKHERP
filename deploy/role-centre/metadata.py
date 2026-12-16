"""Preserve the package manager's auto/manual flags and image log-directory metadata."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

EXPECTED = 'f779e9ae9a9d85dd83a6bc4c2ad430e45a82929a733c385026cc9ad325441eef'
# Supplying .deb filenames to APT marked these dependencies as manually requested.
AUTO = ('libsmartcols1 libmount1 util-linux util-linux-extra mount libblkid1 bsdutils '
        'libcups2 dbus-user-session dbus-daemon libtiff6 libdbus-1-3 dbus-bin libfdisk1 '
        'dbus-session-bus-common chromium-common dbus-system-bus-common dbus').split()


def serialize(names, arch):
    return ''.join(f'Package: {name}\nArchitecture: {arch}\nAuto-Installed: 1\n\n'
                   for name in names).encode()


def restore(arch):
    names = json.loads(Path(__file__).with_name('auto-order.json').read_bytes())
    if arch not in ('amd64', 'arm64') or hashlib.sha256(serialize(names, 'amd64')).hexdigest() != EXPECTED:
        raise ValueError('Unrecognized APT reference')
    if arch == 'arm64':
        names = [k for k in names if k not in ('libdrm-intel1', 'libpciaccess0')]
    subprocess.run(['apt-mark', 'auto', *AUTO], stdout=subprocess.DEVNULL, check=True)
    state = Path('/var/lib/apt/extended_states')
    desired = serialize(names, arch)
    if sorted(state.read_bytes().strip().split(b'\n\n')) != sorted(desired.strip().split(b'\n\n')):
        raise ValueError('Unexpected APT dependency flags')
    state.write_bytes(desired)
    journal = Path('/var/log/journal')
    original = journal.stat()
    if (original.st_mode & 0o7777, original.st_uid, original.st_gid) != (0o2755, 0, 999):
        raise ValueError('Unexpected journal metadata')
    # The old flattened image has mode 02755 and no additional ACL entries.
    for key in os.listxattr(journal):
        if key not in ('system.posix_acl_access', 'system.posix_acl_default'):
            raise ValueError('Unexpected journal attribute')
        os.removexattr(journal, key)
    if journal.stat().st_mode != original.st_mode or os.listxattr(journal):
        raise ValueError('Journal metadata mismatch')
    cache = Path('/root/.cache')
    if cache.exists():
        shutil.rmtree(cache)


if __name__ == '__main__':
    restore(sys.argv[1])
