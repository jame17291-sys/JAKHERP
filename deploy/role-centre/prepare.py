"""Prepare a minimal Docker context from Git without sending the checkout to Docker."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

from prepare_aux import prepare

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BASE = 'ad28a04283f1da050c51bd0684fa0d3f13963a85'
OBSERVED = REPO / 'handover/clean-image-2026-12-16/observed-opt'


def git(*args):
    return subprocess.check_output(['git', '--no-replace-objects', '-C', REPO, *args])


def write(path, data, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(data)
    path.chmod(mode)


def prepare_source(dest):
    choices = json.loads((HERE / 'addon-sources.json').read_bytes())
    source = git('archive', BASE, 'LICENSE', 'COPYRIGHT', 'vendor.lock.json', 'addons',
                 'scripts', 'deploy/rtlcss', 'deploy/runtime-modules.json')
    count = 0
    with tarfile.open(fileobj=io.BytesIO(source), mode='r:') as archive:
        for entry in archive:
            if entry.isdir():
                continue
            if not entry.isfile() or entry.name.startswith('/') or '..' in Path(entry.name).parts:
                raise ValueError('Unexpected Git entry')
            n = entry.name
            if n == 'addons/jakh_portal/tests/construction_pdf.py':
                continue
            if n in choices:
                choice = choices.pop(n)
                if choice['ref'] == '20d21b7810e58f7c36d6aee78a10eae03c1ee394':
                    # Preserve the six files from a side branch even in a main-only clone.
                    data = (HERE / 'historical-tests' / n.removeprefix('addons/')).read_bytes()
                else:
                    data = git('show', choice['ref'] + ':' + choice['path'])
                if hashlib.sha256(data).hexdigest() != choice['sha256']:
                    raise ValueError('Unexpected historical source ' + n)
                count += 1
            else:
                data = archive.extractfile(entry).read()
            write(dest / n, data, 0o755 if entry.mode & 0o111 else 0o644)
    if choices or count != 23:
        raise ValueError('Wrong addon source selection')
    for name in ('runtime-manifest.json', 'framework-fork-receipt.json', 'upstream-runtime-manifest.json'):
        write(dest / 'records' / name, (OBSERVED / 'jakh-runtime' / name).read_bytes())
    receipt = 'runtime-source-receipt.json'
    write(dest / 'records' / receipt, (OBSERVED / 'jakh-r47-release' / receipt).read_bytes())
    for name in ('assemble.py', 'prepare_aux.py', 'aux-lock.json', 'bootstrap.lock.txt',
                 'metadata.py', 'auto-order.json'):
        write(dest / 'checks' / name, (HERE / name).read_bytes())
    for name in ('check_packages.py', 'constraints.txt', 'debian-builder.lock.json', 'debian-live.lock.json',
                 'installed.json', 'stage_debian_packages.py'):
        write(dest / 'controls' / name, (HERE / 'controls' / name).read_bytes())
    write(dest / 'Dockerfile', (HERE / 'Dockerfile').read_bytes())
    lock = 'requirements-jakh.lock.txt'
    # Only this historical reconstruction must match the original installed.json.
    snapshot = '62f4d09dab14b3cd206d2900295cae24812d49af'
    write(dest / 'deploy' / lock, git('show', f'{snapshot}:deploy/{lock}'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--context', type=Path, required=True, help='New private directory outside the checkout')
    parser.add_argument('--arch', choices=['amd64', 'arm64'], action='append')
    parser.add_argument('--cache', type=Path, help='Optional directory of SHA-256-verified Debian files')
    parser.add_argument('--offline', action='store_true', help='Only use cached Debian packages')
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12):
        raise SystemExit('Use Python 3.12 for the pinned source transformer')
    dest = args.context.resolve()
    if dest.is_relative_to(REPO) or args.context.is_symlink():
        raise SystemExit('Use a new staging directory outside the repository')
    dest.mkdir(mode=0o700)
    mask = os.umask(0o022)
    try:
        prepare_source(dest)
        print(json.dumps(prepare(REPO, dest / 'auxiliary'), sort_keys=True))
    finally:
        os.umask(mask)
    for arch in args.arch or ['amd64', 'arm64']:
        cmd = [sys.executable, '-B', HERE / 'controls/stage_debian_packages.py',
               '--output', dest / 'debs', '--arch', arch]
        if args.cache:
            cmd.extend(['--cache', args.cache])
        if args.offline:
            cmd.append('--offline')
        subprocess.run(cmd, check=True)
    print('Prepared', dest)


if __name__ == '__main__':
    main()
