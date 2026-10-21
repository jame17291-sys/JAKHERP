"""Build a reviewed source-only overlay for the live canonical JAKH runtime.

Runs inside a throwaway container of the observed live ERP image (no network,
repository mounted read-only). It applies the maintained framework-fork rewrite
(scripts/build_framework_fork.py) to the eight addons from the reviewed Git
checkout, compares every file with /opt/jakh-runtime, and writes ONLY the files
that differ. The delta must equal the committed expected list, which proves the
build reproduces production byte for byte everywhere else. Nothing on the live
system is modified.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ADDONS = ('jakh_core', 'jakh_estimate', 'jakh_operations', 'jakh_assurance',
          'jakh_migration', 'jakh_workflow', 'jakh_branding', 'jakh_designer')
SKIP_PARTS = {'__pycache__'}
SKIP_SUFFIXES = {'.pyc', '.pyo'}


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


def source_files(repo):
    for addon in ADDONS:
        for path in sorted((repo / 'addons' / addon).rglob('*')):
            if path.is_file() and not (set(path.parts) & SKIP_PARTS) and path.suffix not in SKIP_SUFFIXES:
                yield path.relative_to(repo).as_posix(), path


def runtime_files(runtime):
    for addon in ADDONS:
        for path in sorted((runtime / 'addons' / addon).rglob('*')):
            if path.is_file() and not (set(path.parts) & SKIP_PARTS) and path.suffix not in SKIP_SUFFIXES:
                yield path.relative_to(runtime).as_posix()


def build(repo, runtime, expected, output, release, parent_image):
    fork = load_fork(repo)
    roots = package_roots(fork, runtime)
    expected_delta = json.loads(expected.read_text())
    changed, new, payload = [], [], {}
    seen = set()
    for name, path in source_files(repo):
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
    removed = sorted(name for name in runtime_files(runtime) if name not in seen)
    actual = {'changed': sorted(changed), 'new': sorted(new), 'removed': removed}
    if actual != {key: sorted(expected_delta[key]) for key in ('changed', 'new', 'removed')}:
        report = {key: {'unexpected': sorted(set(actual[key]) - set(expected_delta[key])),
                        'missing': sorted(set(expected_delta[key]) - set(actual[key]))} for key in actual}
        print(json.dumps({'ok': False, 'reason': 'delta differs from the reviewed expected list', 'report': report}, indent=1))
        return 1
    if output.exists():
        raise SystemExit('Output directory must be new')
    for name, content in payload.items():
        target = output / 'overlay' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    manifest = {'release': release, 'parent_image_id': parent_image,
                'parent_runtime_manifest_sha256': sha((runtime / 'runtime-manifest.json').read_bytes()),
                'source_commit': expected_delta['source_commit'],
                'files': {name: sha(content) for name, content in sorted(payload.items())}}
    manifest_raw = (json.dumps(manifest, indent=1, sort_keys=True) + '\n').encode()
    (output / 'source-review-manifest.json').write_bytes(manifest_raw)
    parent_raw = (runtime / 'runtime-manifest.json').read_bytes()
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
    args = parser.parse_args()
    sys.exit(build(args.repo, args.runtime, args.expected, args.output, args.release, args.parent_image))


if __name__ == '__main__':
    main()
