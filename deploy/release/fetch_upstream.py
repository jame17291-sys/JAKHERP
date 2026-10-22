#!/usr/bin/env python3
"""Fetch the reviewed upstream addons a release adds (vendor_new in
expected-delta.json) and pack them with the reviewed checkout for the VM.
Nothing here connects to the VM; it prints the command that ships the result.

  digests  locally, from an upstream tree already verified and unpacked with
           scripts/prepare_source.py: print the vendor_tree entries for
           expected-delta.json and the overlay builder's checks, with
           deploy/runtime-modules.json (minus vendor_new) standing in for the
           live runtime
  fetch    in Google Cloud Shell, from a clean clone of the reviewed commit:
           download the archive pinned in vendor.lock.json, verify its size and
           SHA-256, extract only the vendor_new addon folders plus every addon
           manifest (for the auto-install check), compare them with
           vendor_tree, and write ship.tar.gz holding source/ (the checkout)
           and upstream/ (the addons and a receipt) for ~/.jakh-releases/<folder>/.
           A release without vendor_new (r5, r6) ships source/ only; the same
           checkout checks apply and nothing is downloaded
"""
import argparse
import ast
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import urllib.parse
import urllib.request

CHECKOUT = Path(__file__).resolve().parents[2]
# Recorded production identities (deploy/CURRENT-RELEASE.md); observe them fresh before shipping.
VM, ZONE, PROJECT = 'jame17291@instance-20261015-185136', 'us-central1-a', 'project-ac4b53c4-ae4e-44ca-a52'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def reviewed_plan(checkout):
    delta = json.loads((checkout / 'deploy/release/expected-delta.json').read_text())
    lock = json.loads((checkout / 'vendor.lock.json').read_text())['odoo']
    return delta, delta.get('vendor_new') or [], lock


def jakh_new(delta):
    return {PurePosixPath(name).parts[1] for name in delta['new']
            if len(PurePosixPath(name).parts) == 3 and PurePosixPath(name).name == '__manifest__.py'}


def closure(names, manifests):
    selected, pending = set(), list(names)
    while pending:
        name = pending.pop()
        if name not in selected and name in manifests:
            selected.add(name)
            pending.extend(manifests[name].get('depends', []))
    return selected


def digests(args):
    checkout = args.checkout.resolve()
    overlay = load('jakh_release_overlay', checkout / 'deploy/release/build_overlay.py')
    delta, names, _ = reviewed_plan(checkout)
    names = args.names.split(',') if args.names else names
    if not names:
        raise SystemExit('No vendor_new addons in expected-delta.json; pass --names to prepare them')
    tree = args.source.resolve()
    manifests = {}
    for base in (tree / overlay.UPSTREAM_ADDONS, checkout / 'addons'):
        for path in sorted(base.glob('*/__manifest__.py')):
            manifests[path.parent.name] = ast.literal_eval(path.read_text())
    profile = json.loads((checkout / 'deploy/runtime-modules.json').read_text())['installedModules']
    added = jakh_new(delta)
    present = closure(profile, manifests) - set(names) - added
    trees = {name: overlay.vendor_tree(tree, name)[1] for name in names
             if (tree / overlay.UPSTREAM_ADDONS / name / '__manifest__.py').is_file()}
    _, problems = overlay.vendor_review(tree, {**delta, 'vendor_new': names, 'vendor_tree': trees}, present, added)
    print(json.dumps({'vendor_new': sorted(names), 'vendor_tree': trees,
                      'vendor_files': sum(entry['files'] for entry in trees.values()),
                      'checks': {kind: found for kind, found in problems.items() if found},
                      'checks_basis': 'live runtime approximated by the deploy/runtime-modules.json closure without '
                                      'vendor_new; the build stage repeats these checks against the real runtime'},
                     indent=1, sort_keys=True))


def git(checkout, *args):
    return subprocess.run(['git', '-C', str(checkout), *args], capture_output=True, text=True)


def file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def download(url, target):
    target.parent.mkdir(mode=0o700)
    with urllib.request.urlopen(url, timeout=60) as response, open(target, 'xb') as stream:
        for chunk in iter(lambda: response.read(1 << 20), b''):
            stream.write(chunk)


def wanted(member, root, names):
    """Members of the reviewed addon folders, and every other addon's manifest only."""
    parts = PurePosixPath(member.name).parts
    if len(parts) < 4 or parts[:3] != (root, 'odoo', 'addons'):
        return False
    return parts[3] in names or (len(parts) == 5 and parts[4] == '__manifest__.py' and member.isfile())


def ship_source(checkout, work, head, folder, upstream=None):
    """Pack the clean checkout (with .git, so the VM can verify its commit) and print the ship command."""
    ship = work / 'ship.tar.gz'
    with tarfile.open(ship, mode='w:gz') as out:
        out.add(checkout / '.git', arcname='source/.git')
        for name in filter(None, git(checkout, 'ls-files', '-z').stdout.split('\0')):
            out.add(checkout / name, arcname='source/' + name, recursive=False)
        if upstream is not None:
            out.add(upstream, arcname='upstream')
    return ship


def print_ship(folder, ship):
    print('\nSend it to the VM (creates a NEW ~/.jakh-releases/%s; the owner enters the SSH passphrase):\n' % folder)
    print("gcloud compute ssh %s --zone %s --project %s --command 'umask 077 && mkdir ~/.jakh-releases/%s && "
          "tar -C ~/.jakh-releases/%s -xzf - && ls ~/.jakh-releases/%s' < %s" % (VM, ZONE, PROJECT, folder, folder, folder, ship))


def fetch(args):
    checkout = args.checkout.resolve()
    delta, names, lock = reviewed_plan(checkout)
    if set(delta.get('vendor_tree', {})) != set(names):
        raise SystemExit('expected-delta.json needs a vendor_tree entry for every vendor_new addon (see the digests command)')
    if git(checkout, 'status', '--porcelain').stdout.strip():
        raise SystemExit('The checkout has local changes; ship a clean clone of the reviewed commit')
    if git(checkout, 'merge-base', '--is-ancestor', delta['source_commit'], 'HEAD').returncode != 0:
        raise SystemExit('The checkout does not contain the reviewed source commit')
    if re.search(r'//[^/]*@', git(checkout, 'config', '--get', 'remote.origin.url').stdout):
        raise SystemExit('The clone keeps credentials in its remote URL; clone again without them before shipping .git')
    head = git(checkout, 'rev-parse', 'HEAD').stdout.strip()
    folder = load('jakh_release_controller', checkout / 'deploy/release/release.py').RELEASE_FOLDER
    work = args.work.absolute()
    if work.exists() or work.is_relative_to(checkout):
        raise SystemExit('--work must be a new folder outside the checkout')
    work.mkdir(mode=0o700, parents=True)
    if not names:
        ship = ship_source(checkout, work, head, folder)
        print(json.dumps({'checkout_head': head, 'vendor_new': 0, 'ship': str(ship), 'ship_sha256': file_sha(ship)}, indent=1))
        print_ship(folder, ship)
        return ship
    archive = args.archive
    if archive is None:
        archive = work / 'archive' / PurePosixPath(urllib.parse.urlparse(lock['url']).path).name
        print('Downloading', lock['url'])
        download(lock['url'], archive)
    if archive.stat().st_size != lock['bytes'] or file_sha(archive) != lock['sha256']:
        raise SystemExit('The archive does not match vendor.lock.json (size or SHA-256); nothing was extracted')
    prepare = load('jakh_prepare_source', checkout / 'scripts/prepare_source.py')
    upstream = work / 'upstream'
    with tarfile.open(archive, mode='r:gz') as source:
        members = source.getmembers()
        prepare.validate_members(members, lock['archiveRoot'])
        upstream.mkdir(mode=0o700)
        source.extractall(upstream, members=[m for m in members if wanted(m, lock['archiveRoot'], set(names))], filter='data')
    overlay = load('jakh_release_overlay', checkout / 'deploy/release/build_overlay.py')
    actual = {name: overlay.vendor_tree(upstream / lock['archiveRoot'], name)[1] for name in names}
    differs = sorted(name for name in names if actual[name] != delta['vendor_tree'][name])
    if differs:
        raise SystemExit('Extracted addons differ from the reviewed vendor_tree: ' + ', '.join(differs))
    (upstream / 'upstream-receipt.json').write_text(json.dumps({
        'archive': {key: lock[key] for key in ('version', 'url', 'sha256', 'bytes', 'archiveRoot')},
        'source_commit': delta['source_commit'], 'checkout_head': head, 'vendor_tree': actual,
        'verified_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}, indent=1, sort_keys=True) + '\n')
    ship = ship_source(checkout, work, head, folder, upstream)
    print(json.dumps({'checkout_head': head, 'vendor_new': len(names), 'vendor_files': sum(e['files'] for e in actual.values()),
                      'ship': str(ship), 'ship_sha256': file_sha(ship)}, indent=1))
    print_ship(folder, ship)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    digest_parser = commands.add_parser('digests', help='print vendor_tree entries and checks from a verified tree')
    digest_parser.add_argument('--source', type=Path, required=True, help='Verified upstream root, e.g. work/upstream-source/odoo-20.0.post20261012')
    digest_parser.add_argument('--names', help='Comma-separated addons instead of expected-delta.json vendor_new')
    digest_parser.add_argument('--checkout', type=Path, default=CHECKOUT)
    fetch_parser = commands.add_parser('fetch', help='download, verify, extract and pack for the VM')
    fetch_parser.add_argument('--work', type=Path, required=True, help='NEW folder outside the checkout')
    fetch_parser.add_argument('--archive', type=Path, help='An already downloaded archive (verified the same way)')
    fetch_parser.add_argument('--checkout', type=Path, default=CHECKOUT)
    args = parser.parse_args()
    {'digests': digests, 'fetch': fetch}[args.command](args)


if __name__ == '__main__':
    main()
