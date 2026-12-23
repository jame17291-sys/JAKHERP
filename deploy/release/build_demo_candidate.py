#!/usr/bin/env python3
"""Build/export a pinned demo candidate in Cloud Shell; never deploy or run SSH."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

SOURCE = '10fc3c2e4e2044653e1d5a3353b2f6062378c276'
TAG = 'jakh-demo-candidate:20261105-r17'
VERSIONS = {'jakh_core': '20.0.2.24.0', 'jakh_operations': '20.0.6.19.0',
            'jakh_estimate': '20.0.2.5.0', 'jakh_ai': '20.0.1.3.0'}
CHECK = """import ast, json, sys
from pathlib import Path
sys.path.insert(0, '/opt/jakh/scripts')
from build_framework_fork import verify_runtime
root=Path('/opt/jakh-runtime')
manifest, _ = verify_runtime(root)
if len(sys.argv) == 2:
    # The archived R17 image still uses the original runtime inventory.
    assert len(manifest['includedModules']) == 160
else:
    reviewed = set(json.loads(sys.argv[2]))
    declared = set(manifest['inventory']['installedModules'])
    assert reviewed == declared, ('runtime profile mismatch', sorted(reviewed - declared), sorted(declared - reviewed))
    missing = reviewed - set(manifest['includedModules'])
    assert not missing, ('reviewed runtime modules missing', sorted(missing))
expected=json.loads(sys.argv[1])
for name, version in expected.items():
    actual=ast.literal_eval((root/'addons'/name/'__manifest__.py').read_text())['version']
    assert actual == version, (name, actual, version)
from odoo import api, models
from jakh_erp import release
import pypdf
assert release.version == '20.0-20261012'
if len(sys.argv) == 2:  # Archived R17 only, built from its historical lock.
    assert pypdf.__version__ == '6.21.4'
else:
    assert pypdf.__version__ == '7.2.0'
print('Candidate runtime, addon versions, engine and PDF imports verified')
"""


def run(args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def output(args):
    return run(args, capture_output=True, text=True).stdout.strip()


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def extract_source(archive, destination):
    # A Git archive, with no untracked files/configuration or host symlinks.
    with tarfile.open(archive) as source:
        for member in source:
            name = Path(member.name)
            if name.is_absolute() or '..' in name.parts or not (member.isdir() or member.isfile()):
                raise ValueError('Source archive contains an unsafe path or link')
            target = destination / name
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with source.extractfile(member) as reader, target.open('xb') as writer:
                    shutil.copyfileobj(reader, writer)
                target.chmod(0o755 if member.mode & 0o111 else 0o644)


def verify_image(image):
    base = ['docker', 'run', '--rm', '--pull', 'never', '--network', 'none',
            '--user', '101:101', '--entrypoint', 'python', image]
    run(base + ['-m', 'pip', '--disable-pip-version-check', '--no-cache-dir', 'check'])
    run(base + ['-c', CHECK, json.dumps(VERSIONS)])


def export_image(image, destination):
    partial = destination.with_suffix(destination.suffix + '.partial')
    if destination.exists() or partial.exists():
        raise ValueError('Export already exists; choose a new work directory')
    # A failed docker save must never be mistaken for a valid compressed archive.
    with partial.open('xb') as raw, gzip.GzipFile(fileobj=raw, mode='wb', compresslevel=1, mtime=0) as compressed:
        process = subprocess.Popen(['docker', 'image', 'save', image], stdout=subprocess.PIPE)
        try:
            shutil.copyfileobj(process.stdout, compressed)
            if process.wait() != 0:
                raise RuntimeError('Docker image export failed; partial archive retained for diagnosis')
        except BaseException:
            if process.poll() is None:
                process.terminate()
            process.wait()
            raise
        finally:
            process.stdout.close()
    with gzip.open(partial, 'rb') as stream:
        for _ in iter(lambda: stream.read(1024 * 1024), b''):
            pass
    os.link(partial, destination)  # Atomic no-clobber publication on the same filesystem.
    partial.unlink()
    return {'archive': str(destination), 'bytes': destination.stat().st_size,
            'sha256': sha256(destination)}


def build(checkout, parent):
    release_name = TAG.rsplit('-', 1)[-1]
    if not re.fullmatch(r'r[0-9]+', release_name):
        raise ValueError('Candidate tag must end with an explicit release number')
    checkout = checkout.resolve(strict=True)
    parent = parent.resolve(strict=True)
    if output(['git', '-C', str(checkout), 'cat-file', '-t', SOURCE]) != 'commit':
        raise ValueError('Fetch origin main before building the pinned commit')
    # Never reuse or overwrite a prior tag/image.
    found = run(['docker', 'image', 'ls', '--quiet', TAG], capture_output=True, text=True).stdout.strip()
    if found:
        raise ValueError('Candidate tag already exists; retain it and inspect its receipt instead of overwriting')
    docker_root = Path(output(['docker', 'info', '--format', '{{.DockerRootDir}}']))
    if not docker_root.is_dir():
        raise ValueError('Cannot inspect Docker storage on this host; run this helper inside Cloud Shell')
    if shutil.disk_usage(docker_root).free < 8 * 1024**3:
        raise ValueError('Docker build storage has less than 8 GiB free. Retain exported images; clear unused builder cache and retry.')
    if shutil.disk_usage(parent).free < 1024**3:
        raise ValueError('Export storage has less than 1 GiB free; choose a work parent with space')
    os.umask(0o077)
    work = Path(tempfile.mkdtemp(prefix='jakh-demo-' + release_name + '-', dir=parent))
    print('Build folder: ' + str(work), flush=True)
    source_tar = work / 'source.tar'
    run(['git', '-C', str(checkout), 'archive', '--format=tar', '--output=' + str(source_tar), SOURCE])
    context = work / 'source'; context.mkdir()
    extract_source(source_tar, context)
    receipt = {'stage': 'build-started', 'source_commit': SOURCE, 'tag': TAG,
               'work': str(work), 'source_tar_sha256': sha256(source_tar), 'deployed': False}
    receipt_path = work / 'candidate.json'
    receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
    run(['docker', 'build', '--platform', 'linux/amd64', '--label',
         'org.opencontainers.image.revision=' + SOURCE, '-f', str(context / 'deploy/Dockerfile'),
         '-t', TAG, str(context)])
    image = output(['docker', 'image', 'inspect', '--format', '{{.Id}}', TAG])
    if not re.fullmatch(r'sha256:[a-f0-9]{64}', image):
        raise ValueError('Unexpected image identity')
    verify_image(image)  # Immutable identity: never verify/export a moving tag.
    receipt.update(stage='verified-before-export', image=image, addon_versions=VERSIONS)
    receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
    receipt.update(export_image(image, work / ('jakh-demo-candidate-' + release_name + '.tar.gz')))
    receipt['stage'] = 'candidate-export-verified'
    receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2), flush=True)
    print('Candidate only. Keep the archive and receipt; transfer and isolated VM rehearsal come next.')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path, required=True)
    parser.add_argument('--work-parent', type=Path, required=True)
    args = parser.parse_args()
    try:
        build(args.checkout, args.work_parent)
    except (ValueError, RuntimeError, subprocess.CalledProcessError, OSError) as error:
        parser.exit(1, 'CANDIDATE STOPPED: ' + str(error) + '\n')


if __name__ == '__main__':
    main()
