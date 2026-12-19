#!/usr/bin/env python3
"""Build the customer image from one commit of main and write its shipment (customer set-up
plan, step 4; deploy/CUSTOMER-SERVER-RUNBOOK.md, step 1).

Owner decision, 19 December 2026: customers run a clean image built from main with the product
Dockerfile, never the demo's image. Run on a Linux Docker host with room for the build (Cloud
Shell, or any machine with Docker), from a clean checkout of the commit to ship, as the
operator (no sudo):
    python3 deploy/release/customer_image.py build
    python3 deploy/release/customer_image.py ship --image sha256:...   (an image build made earlier)

build  the checkout is clean and its addons/ are exactly this customer release's JAKH addons
       (deploy/release/customer_launcher.py, the release identity block); the tracked source at
       HEAD (git archive: nothing untracked) is built with deploy/Dockerfile for linux/amd64,
       labelled with the commit and the release; then ship
ship   the image carries this checkout's commit label; it passes the checks CI's
       customer-onboarding job runs (pip check; addon versions equal this checkout's; every
       reviewed module of deploy/runtime-modules.json is in the runtime); inside it, as UID 101
       with no network and a read-only file system: a clean runtime manifest (no overlays) with
       its build receipt, the reviewed start script, the jakh_erp/odoo import alias and the
       serving addon paths. Writes ~/jakh-ship/<release folder>.json (owner-only): the image's
       identity and the image-level facts tenant.py needs. host.py ship-import reads it on the
       customer server, after the image itself is streamed there (the runbook, step 4).

Nothing is pushed to a registry, nothing reaches a server, and nothing secret is read or written.
"""
import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1]          # the checkout this tool runs from
IMAGE_ID = re.compile(r'sha256:[0-9a-f]{64}')
REVISION = re.compile(r'[0-9a-f]{40}')
PLATFORM = 'linux/amd64'
# The customer server's gateway image, by digest: the nginx pin already reviewed for the private
# R19 gateway (deploy/release/demo_r19_preview.py NGINX_PULL), pulled on the customer server.
GATEWAY_IMAGE = 'docker.io/library/nginx@sha256:bb8f722b4be005fcd7827816a136ab779fd40185d85b5171be915cc7fc0575c7'
SHIPMENT_SCHEMA = 2
RUNTIME_ROOT = '/opt/jakh-runtime'
ADDONS_PATHS = [RUNTIME_ROOT + '/vendor/jakh_erp/addons', RUNTIME_ROOT + '/addons']
IMPORT_ALIASES = [['jakh_erp', 'odoo']]
# Inside the image, as UID 101 with no network: what the launcher will check, read once here.
PROBE = '''import ast, hashlib, importlib, json, sys
from pathlib import Path
root = Path(%r)
data = (root / 'runtime-manifest.json').read_bytes()
manifest = json.loads(data)
names = json.loads(sys.argv[1])
importlib.import_module('jakh_erp.init')
print(json.dumps({
    'runtime_manifest_sha256': hashlib.sha256(data).hexdigest(),
    'overlays': len(manifest.get('sourceOverlays') or []),
    'clean_receipt': manifest.get('cleanBuildReceipt'),
    'included': sorted(manifest.get('includedModules') or []),
    'versions': {name: ast.literal_eval((root / 'addons' / name / '__manifest__.py').read_text())['version'] for name in names},
    'entry_sha256': hashlib.sha256((root / 'vendor/jakh-erp').read_bytes()).hexdigest(),
    'aliases_same': all(importlib.import_module(a) is importlib.import_module(b) for a, b in json.loads(sys.argv[2])),
    'addons_paths': [path for path in json.loads(sys.argv[3]) if Path(path).is_dir()],
}))
''' % RUNTIME_ROOT


class Stop(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Stop(message)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


launcher = load('jakh_customer_launcher_for_image', HERE / 'customer_launcher.py')


def run(*args, **kwargs):
    kwargs.setdefault('check', True)
    return subprocess.run([str(arg) for arg in args], **kwargs)


def out(*args, **kwargs):
    return run(*args, capture_output=True, text=True, **kwargs).stdout.strip()


def shipment_path():
    return Path.home() / 'jakh-ship' / ('%s.json' % launcher.RELEASE_FOLDER)


def checkout():
    """The commit to ship: a clean checkout whose JAKH addons are exactly this release's."""
    require(out('git', '-C', SOURCE, 'status', '--porcelain', '--untracked-files=no') == '',
            'The checkout has uncommitted changes; ship only a commit')
    revision = out('git', '-C', SOURCE, 'rev-parse', 'HEAD')
    require(REVISION.fullmatch(revision), 'No exact commit at HEAD')
    versions = {}
    for manifest in sorted((SOURCE / 'addons').glob('*/__manifest__.py')):
        versions[manifest.parent.name] = ast.literal_eval(manifest.read_text())['version']
    require(set(versions) == launcher.JAKH_MODULES,
            'The addons at this commit (%s) are not the JAKH addons of %s: cut a new customer release '
            '(customer_launcher.py, the release identity block)' % (', '.join(sorted(versions)), launcher.EXPECTED_RELEASE))
    require(all(isinstance(value, str) and launcher.VERSION.fullmatch(value) for value in versions.values()),
            'An addon version is not a JAKH ERP 20.0 version')
    return revision, versions


def required_modules():
    """Every module the demo's reviewed inventory installs, except localisations: each system adds
    its own country's (its record's "localization"), as the demo has the UAE's and Saudi Arabia's."""
    inventory = json.loads((SOURCE / 'deploy/runtime-modules.json').read_text())['installedModules']
    required = sorted(name for name in inventory if not name.startswith('l10n_'))
    missing = (launcher.JAKH_MODULES | launcher.STANDARD_MODULES) - set(required)
    require(not missing, 'deploy/runtime-modules.json lacks %s' % ', '.join(sorted(missing)))
    return required


def image_inspect(image):
    result = run('docker', 'image', 'inspect', image, check=False, capture_output=True, text=True)
    return json.loads(result.stdout)[0] if result.returncode == 0 else None


def build(revision, workdir):
    """docker build of the tracked source at HEAD, nothing else; the exact image ID it made."""
    context = Path(tempfile.mkdtemp(prefix='jakh-customer-build-', dir=workdir))
    archive = context.with_suffix('.tar')
    try:
        run('git', '-C', SOURCE, 'archive', '--format=tar', '--output', archive, revision)
        source = context / 'source'
        source.mkdir()
        run('tar', '-C', source, '-xf', archive)
        identity = context / 'image-id'
        run('docker', 'build', '--platform', PLATFORM, '--label', 'org.opencontainers.image.revision=%s' % revision,
            '--label', 'org.opencontainers.image.version=%s' % launcher.EXPECTED_RELEASE, '--iidfile', identity,
            '-f', source / 'deploy/Dockerfile', '-t', 'jakh-customer:%s' % launcher.RELEASE_FOLDER, source)
        image = identity.read_text().strip()
    finally:
        shutil.rmtree(context, ignore_errors=True)
        archive.unlink(missing_ok=True)
    require(IMAGE_ID.fullmatch(image), 'docker build did not report an exact image ID')
    return image


def probe(image, versions):
    """Run PROBE in the image: UID 101, no network, read-only root, private /tmp."""
    answer = out('docker', 'run', '--rm', '--pull', 'never', '--network', 'none', '--user', '101:101', '--read-only',
                 '--tmpfs', '/tmp:rw,noexec,nosuid,size=64m', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true',
                 '--entrypoint', '/usr/local/bin/python', image, '-B', '-c', PROBE,
                 json.dumps(sorted(versions)), json.dumps(IMPORT_ALIASES), json.dumps(ADDONS_PATHS))
    return json.loads(answer.splitlines()[-1])


def onboarding_checks(image):
    """The same in-image checks as CI's customer-onboarding job (scripts/check_fresh_customer_container.py)."""
    load('jakh_fresh_customer_for_image', SOURCE / 'scripts/check_fresh_customer_container.py').verify_candidate(image)


def facts_for(image, revision, versions, required):
    found = image_inspect(image)
    require(found is not None, 'The image %s is not in this Docker' % image)
    labels = (found.get('Config') or {}).get('Labels') or {}
    require(labels.get('org.opencontainers.image.revision') == revision,
            'The image was built from %s, not this checkout (%s)' % (labels.get('org.opencontainers.image.revision'), revision))
    require(found.get('Architecture') == 'amd64' and found.get('Os') == 'linux', 'The image is not linux/amd64')
    onboarding_checks(image)
    seen = probe(image, versions)
    require(seen['overlays'] == 0 and seen['clean_receipt'] == launcher.CLEAN_RECEIPT,
            'The image is not a clean build (source overlays or no clean build receipt)')
    require(seen['versions'] == versions, 'The image addon versions differ from this checkout')
    require(set(required) <= set(seen['included']), 'The image lacks required modules')
    require(seen['entry_sha256'] == hashlib.sha256(launcher.ENTRY_TEXT).hexdigest(), 'The runtime start script is not the reviewed one')
    require(seen['aliases_same'] is True, 'jakh_erp and odoo are not the same objects in the image')
    require(seen['addons_paths'] == ADDONS_PATHS, 'The serving addon paths are not all in the image')
    require(re.fullmatch(r'[0-9a-f]{64}', seen['runtime_manifest_sha256'] or ''), 'No runtime manifest digest')
    return {'schema': launcher.SCHEMA, 'release': launcher.EXPECTED_RELEASE, 'candidate_image_id': image,
            'source_revision': revision, 'runtime_root': RUNTIME_ROOT, 'python_executable': '/usr/local/bin/python',
            'import_aliases': IMPORT_ALIASES, 'data_destination': '/var/lib/jakh-odoo', 'addons_paths': ADDONS_PATHS,
            'required_modules': required, 'runtime_manifest_sha256': seen['runtime_manifest_sha256'],
            'module_versions': versions}, found['Size']


def ship(image, revision, versions):
    facts, size = facts_for(image, revision, versions, required_modules())
    shipment = {'schema': SHIPMENT_SCHEMA, 'release': launcher.EXPECTED_RELEASE, 'image_id': image, 'image_bytes': size,
                'source_revision': revision, 'facts': facts, 'gateway_image': GATEWAY_IMAGE}
    path = shipment_path()
    path.parent.mkdir(mode=0o700, exist_ok=True)
    text = json.dumps(shipment, indent=1, sort_keys=True) + '\n'
    if path.exists():
        require(path.read_text() == text, 'A different shipment is already at %s; inspect it first' % path)
    else:
        path.write_text(text)
    os.chmod(path, 0o600)
    return {'stage': 'ship', 'release': launcher.EXPECTED_RELEASE, 'image_id': image, 'source_revision': revision,
            'image_gb': round(size / 1e9, 2), 'shipment': str(path), 'shipment_sha256': hashlib.sha256(text.encode()).hexdigest(),
            'next': 'stream the image to the customer server, copy the shipment there, then host.py ship-import'}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=('build', 'ship'))
    parser.add_argument('--image', help='ship: the exact image ID an earlier build made (sha256:...)')
    parser.add_argument('--workdir', default=tempfile.gettempdir(), help='build: where the source is unpacked (default: temp)')
    args = parser.parse_args()
    try:
        revision, versions = checkout()
        if args.stage == 'build':
            require(args.image is None, '--image is for ship')
            image = build(revision, args.workdir)
        else:
            require(args.image and IMAGE_ID.fullmatch(args.image), 'ship needs --image sha256:<64 hex>')
            image = args.image
        print(json.dumps(ship(image, revision, versions), indent=1))
    except Stop as error:
        print('STOPPED: ' + str(error), file=sys.stderr)
        sys.exit(2)
    except subprocess.CalledProcessError as error:
        # A captured command (the in-image probe) says why only in its own output: show its end.
        said = error.stderr if isinstance(error.stderr, str) else (error.stderr or b'').decode(errors='replace')
        tail = '\n'.join(said.strip().splitlines()[-12:])
        print('STOPPED: %s failed (exit %s)%s' % (' '.join(map(str, error.cmd[:3])), error.returncode,
                                                  '\n' + tail if tail else ''), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
