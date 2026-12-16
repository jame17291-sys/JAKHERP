"""Require exactly the installed packages in the recorded image, including transitive packages."""
import json
from pathlib import Path
import re
import subprocess
import sys


def check(kind, arch):
    expected = json.loads((Path(__file__).parent / 'installed.json').read_bytes())[kind]
    if kind == 'debian':
        if arch == 'arm64':
            for name in ('libdrm-intel1:amd64', 'libpciaccess0:amd64'):
                del expected[name]
            expected = {k.replace(':amd64', ':arm64'): v for k, v in expected.items()}
        installed = subprocess.check_output(['dpkg-query', '-W'], text=True)
        actual = dict(line.split('\t') for line in installed.splitlines())
    elif kind == 'python':
        raw = subprocess.check_output([sys.executable, '-B', '-m', 'pip', 'list',
                                       '--no-cache-dir', '--disable-pip-version-check', '--local', '--format=json'])
        actual = {re.sub('[-_.]+', '-', p['name'].lower()): p['version'] for p in json.loads(raw)}
    else:
        raise ValueError(kind)
    if actual != expected:
        changed = {k: [expected.get(k), actual.get(k)] for k in sorted(expected.keys() | actual.keys())
                   if expected.get(k) != actual.get(k)}
        raise SystemExit('Package mismatch ' + json.dumps(changed))
    print(kind, arch, len(actual), 'matched')


if __name__ == '__main__':
    check(*sys.argv[1:])
