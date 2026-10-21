"""Build a reviewed source-only overlay for the live canonical JAKH runtime.

Runs inside a throwaway container of the observed live ERP image (no network,
repository mounted read-only). It applies the maintained framework-fork rewrite
(scripts/build_framework_fork.py) to the JAKH addons from the reviewed Git
checkout, compares every file with /opt/jakh-runtime, and writes ONLY the files
that differ. The delta must equal the committed expected list, which proves the
build reproduces production byte for byte everywhere else. Nothing on the live
system is modified.

A release may also add upstream addons the lean runtime left out (`vendor_new`
in the expected list, e.g. hr for r4). Their files come from the pinned
upstream source (--upstream, checked against vendor.lock.json before it reaches
the VM), must match the reviewed per-addon digests (`vendor_tree`), get the same
canonical rewrite and land under vendor/jakh_erp/addons/. Every other vendor
file must still match the parent runtime manifest byte for byte.
"""
import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import re
import sys

# The eight original maintained addons. Any other repository addon that is
# already live, or that the reviewed delta names (a new one such as
# jakh_resources), is compared the same way.
ADDONS = ('jakh_core', 'jakh_estimate', 'jakh_operations', 'jakh_assurance',
          'jakh_migration', 'jakh_workflow', 'jakh_branding', 'jakh_designer')
VENDOR_ADDONS = 'vendor/jakh_erp/addons'
UPSTREAM_ADDONS = 'odoo/addons'
SKIP_PARTS = {'__pycache__'}
SKIP_SUFFIXES = {'.pyc', '.pyo'}
ADDON_NAME = re.compile(r'[a-z][a-z0-9_]*')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_fork(repo):
    spec = importlib.util.spec_from_file_location('jakh_fork_builder', repo / 'scripts/build_framework_fork.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def package_roots(fork, runtime):
    # Same roots as the original build: top-level modules of the framework
    # package, excluding the compatibility __init__ the fork itself added.
    return [name for name in fork.root_module_names(runtime / 'vendor/jakh_erp') if name != '__init__']


def addon_dirs(base):
    return {path.parent.name for path in Path(base).glob('*/__manifest__.py')}


def addon_names(repo, runtime, delta):
    named = set()
    for key in ('changed', 'new', 'removed'):
        for name in delta[key]:
            parts = PurePosixPath(name).parts
            if len(parts) < 3 or parts[0] != 'addons':
                raise SystemExit('Expected JAKH paths must be addons/<addon>/...: ' + name)
            named.add(parts[1])
    return sorted(set(ADDONS) | (addon_dirs(repo / 'addons') & addon_dirs(runtime / 'addons')) | named)


def source_files(repo, names):
    for addon in names:
        for path in sorted((repo / 'addons' / addon).rglob('*')):
            if path.is_file() and not (set(path.parts) & SKIP_PARTS) and path.suffix not in SKIP_SUFFIXES:
                yield path.relative_to(repo).as_posix(), path


def runtime_files(runtime, names):
    for addon in names:
        for path in sorted((runtime / 'addons' / addon).rglob('*')):
            if path.is_file() and not (set(path.parts) & SKIP_PARTS) and path.suffix not in SKIP_SUFFIXES:
                yield path.relative_to(runtime).as_posix()


def upstream_file_kept(relative):
    """Same selection as scripts/build_lean_runtime.py: no caches, Arabic/English catalogs only."""
    parts = relative.parts
    if set(parts) & SKIP_PARTS or relative.suffix in SKIP_SUFFIXES or relative.name == '.DS_Store':
        return False
    if any(part in ('i18n', 'i18n_extra') for part in parts) and relative.suffix in ('.po', '.mo'):
        return re.split(r'[_-]', relative.stem.lower())[0] in ('ar', 'en')
    return True


def vendor_tree(upstream, name):
    """One upstream addon's runtime files (raw bytes) and its reviewed digest:
    the SHA-256 of a sha256sum-style listing of those files."""
    base = Path(upstream) / UPSTREAM_ADDONS / name
    files = {}
    for path in sorted(base.rglob('*')):
        relative = PurePosixPath(path.relative_to(base).as_posix())
        if path.is_symlink():
            raise ValueError('Upstream addon contains a link: %s/%s' % (name, relative))
        if path.is_file() and upstream_file_kept(relative):
            files[relative.as_posix()] = path.read_bytes()
    listing = ''.join('%s  %s\n' % (sha(content), relative) for relative, content in sorted(files.items()))
    return files, {'files': len(files), 'sha256': sha(listing.encode())}


def read_manifest(directory):
    path = directory / '__manifest__.py'
    return ast.literal_eval(path.read_text()) if path.is_file() else None


def auto_install_trigger(value):
    # Odoo's rule: True means every dependency, a list names the triggering ones.
    return set(value.get('depends', [])) if value['auto_install'] is True else set(value['auto_install'])


def vendor_review(upstream, delta, present, jakh_new):
    """Upstream addons this release adds: their files and every reason they cannot be built.

    present: addons the live runtime already has (vendor and JAKH); jakh_new:
    JAKH addons this release adds. Odoo also installs upstream auto_install
    glue whose triggers become available, so each such addon must be added or
    explicitly reviewed as skipped.
    """
    names = delta.get('vendor_new', [])
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        raise SystemExit('vendor_new must be a list of addon names')
    trees = delta.get('vendor_tree', {})
    skipped = set(delta.get('vendor_auto_install_skipped', []))
    root = Path(upstream) / UPSTREAM_ADDONS
    problems = {'already_present': [], 'missing_upstream': [], 'tree_differs': [],
                'missing_dependencies': [], 'auto_install_not_added': []}
    files = {}
    available = present | jakh_new | set(names)
    for name in names:
        if not ADDON_NAME.fullmatch(name) or names.count(name) > 1:
            problems['missing_upstream'].append('%s (not a single addon name)' % name)
            continue
        if name in present:
            problems['already_present'].append(name)
            continue
        value = read_manifest(root / name)
        if value is None or not value.get('installable', True):
            problems['missing_upstream'].append(name if value is None else name + ' (not installable)')
            continue
        files[name], actual = vendor_tree(upstream, name)
        if trees.get(name) != actual:
            problems['tree_differs'].append('%s (actual %d files, sha256 %s)' % (name, actual['files'], actual['sha256']))
        problems['missing_dependencies'] += ['%s needs %s' % (name, dependency)
                                             for dependency in value.get('depends', []) if dependency not in available]
    problems['tree_differs'] += ['%s (no such vendor_new addon)' % name for name in sorted(set(trees) - set(names))]
    installing = jakh_new | set(names)
    for directory in sorted(root.iterdir()) if root.is_dir() else ():
        value = read_manifest(directory)
        if (directory.name in available or directory.name in skipped or value is None
                or not value.get('installable', True) or not value.get('auto_install')):
            continue
        trigger = auto_install_trigger(value)
        if trigger <= available and trigger & installing:
            countries = value.get('countries')
            problems['auto_install_not_added'].append(directory.name + (' (only for companies in %s)' % ', '.join(countries)
                                                                        if countries else ''))
    return files, problems


def vendor_drift(runtime, parent):
    """Live vendor files that differ from the parent runtime manifest."""
    recorded = {entry['path']: entry for entry in parent['files'] if entry['path'].startswith('vendor/')}
    actual = {}
    for path in sorted((runtime / 'vendor').rglob('*')):
        relative = path.relative_to(runtime)
        if not (set(relative.parts) & SKIP_PARTS) and path.suffix not in SKIP_SUFFIXES and (path.is_file() or path.is_symlink()):
            actual[relative.as_posix()] = path
    changed = []
    for name in sorted(set(recorded) & set(actual)):
        path, entry = actual[name], recorded[name]
        if path.is_symlink() or path.stat().st_size != entry['bytes'] or sha(path.read_bytes()) != entry['sha256']:
            changed.append(name)
    return {'changed': changed, 'missing': sorted(set(recorded) - set(actual)),
            'unlisted': sorted(set(actual) - set(recorded))}


def build(repo, runtime, expected, output, release, parent_image, upstream=None):
    fork = load_fork(repo)
    roots = package_roots(fork, runtime)
    expected_delta = json.loads(expected.read_text())
    parent_raw = (runtime / 'runtime-manifest.json').read_bytes()
    names = addon_names(repo, runtime, expected_delta)
    vendor_new = expected_delta.get('vendor_new', [])
    if vendor_new and upstream is None:
        raise SystemExit('vendor_new needs --upstream (the verified upstream source tree)')
    problems = {'vendor': vendor_drift(runtime, json.loads(parent_raw))}
    vendor_files = {}
    if vendor_new:
        jakh_new = {PurePosixPath(name).parts[1] for name in expected_delta['new']
                    if len(PurePosixPath(name).parts) == 3 and PurePosixPath(name).name == '__manifest__.py'}
        present = addon_dirs(runtime / VENDOR_ADDONS) | addon_dirs(runtime / 'addons')
        vendor_files, problems['vendor_new'] = vendor_review(upstream, expected_delta, present, jakh_new)
    if any(found for kind in problems.values() for found in kind.values()):
        print(json.dumps({'ok': False, 'reason': 'upstream addons or vendor files differ from the reviewed plan',
                          'report': problems}, indent=1))
        return 1
    changed, new, payload = [], [], {}
    seen = set()
    for name, path in source_files(repo, names):
        seen.add(name)
        raw = path.read_bytes()
        content = fork.transform_python(raw, name, roots)[0] if path.suffix == '.py' else raw
        live = runtime / name
        if not live.is_file():
            new.append(name)
        elif live.read_bytes() not in (content, raw):
            # Later releases (17-19 Oct) copied some files without the jakh_erp
            # import rename; both spellings resolve to the same objects through
            # the compatibility alias, so either exact form counts as unchanged.
            changed.append(name)
        else:
            continue
        payload[name] = content
    removed = sorted(name for name in runtime_files(runtime, names) if name not in seen)
    actual = {'changed': sorted(changed), 'new': sorted(new), 'removed': removed}
    if actual != {key: sorted(expected_delta[key]) for key in ('changed', 'new', 'removed')}:
        report = {key: {'unexpected': sorted(set(actual[key]) - set(expected_delta[key])),
                        'missing': sorted(set(expected_delta[key]) - set(actual[key]))} for key in actual}
        print(json.dumps({'ok': False, 'reason': 'delta differs from the reviewed expected list', 'report': report}, indent=1))
        return 1
    if output.exists():
        raise SystemExit('Output directory must be new')
    # Upstream addons get the rewrite the framework fork gave every vendor addon.
    for addon, files in sorted(vendor_files.items()):
        for relative, raw in files.items():
            name = '%s/%s/%s' % (VENDOR_ADDONS, addon, relative)
            payload[name] = fork.transform_python(raw, name, roots)[0] if PurePosixPath(relative).suffix == '.py' else raw
    for name, content in payload.items():
        target = output / 'overlay' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    manifest = {'release': release, 'parent_image_id': parent_image,
                'parent_runtime_manifest_sha256': sha(parent_raw),
                'source_commit': expected_delta['source_commit'],
                'files': {name: sha(content) for name, content in sorted(payload.items())}}
    if vendor_new:
        lock = json.loads((repo / 'vendor.lock.json').read_text())['odoo']
        manifest['vendor_new'] = {addon: expected_delta['vendor_tree'][addon] for addon in sorted(vendor_new)}
        manifest['upstream'] = {key: lock[key] for key in ('version', 'url', 'sha256', 'bytes')}
    manifest_raw = (json.dumps(manifest, indent=1, sort_keys=True) + '\n').encode()
    (output / 'source-review-manifest.json').write_bytes(manifest_raw)
    (output / 'parent-runtime-manifest.json').write_bytes(parent_raw)
    # Same integrity document the lean/fork builders maintain: every payload
    # file's bytes and hash, plus the chain of reviewed source overlays.
    document = json.loads(parent_raw)
    entries = {entry['path']: entry for entry in document['files']}
    for name, content in payload.items():
        entries[name] = {'path': name, 'bytes': len(content), 'sha256': sha(content)}
    document['files'] = [entries[name] for name in sorted(entries)]
    document['sourceOverlays'] = list(document.get('sourceOverlays', [])) + [{
        'release': release, 'manifest_sha256': sha(manifest_raw), 'parent_image_id': parent_image,
        'parent_runtime_manifest_sha256': sha(parent_raw), 'files': manifest['files']}]
    runtime_raw = (json.dumps(document, indent=2) + '\n').encode()
    (output / 'overlay' / 'runtime-manifest.json').write_bytes(runtime_raw)
    print(json.dumps({'ok': True, 'changed': len(changed), 'new': len(new), 'removed': 0,
                      'vendor_new': len(vendor_files), 'vendor_files': sum(map(len, vendor_files.values())),
                      'manifest_sha256': sha(manifest_raw), 'runtime_manifest_sha256': sha(runtime_raw)}))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--runtime', type=Path, default=Path('/opt/jakh-runtime'))
    parser.add_argument('--expected', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--release', required=True)
    parser.add_argument('--parent-image', required=True)
    parser.add_argument('--upstream', type=Path, help='Verified upstream source root (for vendor_new)')
    args = parser.parse_args()
    sys.exit(build(args.repo, args.runtime, args.expected, args.output, args.release, args.parent_image, args.upstream))


if __name__ == '__main__':
    main()
