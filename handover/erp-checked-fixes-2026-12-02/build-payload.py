"""Make release-controls/payload.json and payload/ from two runtimes built by scripts/build_clean_runtime.py.

    python -B build-payload.py PARENT_RUNTIME NEW_RUNTIME SOURCE_COMMIT

PARENT_RUNTIME: built from cf1ea42e (proved byte-identical to the live native-PDF runtime for all non-test files).
NEW_RUNTIME: built from the release commit (the checked fixes of ec2310e1 plus the H03 Arabic upgrade step). Refuses
unless the two runtimes differ only in JAKH addon files: the 31 changed non-test files and the one added upgrade step.
"""
import ast
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
CONTROLS = HERE / 'release-controls'
MODULES = ('jakh_assurance', 'jakh_core', 'jakh_migration', 'jakh_operations', 'jakh_portal', 'jakh_resources')


def files(runtime):
    manifest = json.loads((runtime / 'runtime-manifest.json').read_text())
    return {item['path']: item for item in manifest['files']}


parent_root, new_root = map(Path, sys.argv[1:3])
parent, new = files(parent_root), files(new_root)
ADDED = ['addons/jakh_assurance/migrations/20.0.2.5.1/post-migrate.py']
assert set(parent) <= set(new) and sorted(set(new) - set(parent)) == ADDED, sorted(set(new) ^ set(parent))
changed = sorted(path for path in parent if parent[path]['sha256'] != new[path]['sha256'])
# Build metadata records source sizes and hashes; the image keeps its own (earlier overlays did not change them).
METADATA = ('clean-build-receipt.json', 'framework-fork-receipt.json', 'upstream-runtime-manifest.json')
metadata = [path for path in changed if path in METADATA]
changed = [path for path in changed if path not in METADATA]
assert all(path.startswith('addons/jakh_') for path in changed), changed
tests = [path for path in changed if '/tests/' in path]
shipped = [path for path in changed if '/tests/' not in path]
assert len(shipped) == 31 and {path.split('/')[1] for path in shipped} == set(MODULES), shipped
shipped = sorted(shipped + ADDED)

versions = {}
for module in MODULES:
    old = ast.literal_eval((parent_root / 'addons' / module / '__manifest__.py').read_text())['version']
    version = ast.literal_eval((new_root / 'addons' / module / '__manifest__.py').read_text())['version']
    assert old != version
    versions[module] = [old, version]

payload = CONTROLS / 'payload'
if payload.exists():
    shutil.rmtree(payload)
entries = {}
for path in shipped:
    data = (new_root / path).read_bytes()
    assert sha256(data).hexdigest() == new[path]['sha256']
    if path in ADDED:
        assert not (parent_root / path).exists()
    else:
        assert sha256((parent_root / path).read_bytes()).hexdigest() == parent[path]['sha256']
    # Stored by content: payload/<sha256><suffix>. Runtime paths stay out of the repository tree (the publish check
    # refuses a data/ folder outside an addon); payload.json maps each runtime path to its file.
    payload.mkdir(exist_ok=True)
    (payload / (new[path]['sha256'] + Path(path).suffix)).write_bytes(data)
    entries[path] = {'parent_sha256': parent[path]['sha256'] if path in parent else None,
                     'sha256': new[path]['sha256'], 'bytes': len(data)}
document = {'release': 'jakh-demo-20261202-checked-fixes', 'parent_release': 'jakh-demo-20261201-native-pdf',
            'parent_commit': 'cf1ea42e91950f63315ccfc6acb3680e61183a8f',
            'source_commit': sys.argv[3],
            'module_versions': versions, 'files': entries, 'test_files_not_shipped': tests,
            'build_metadata_not_shipped': metadata}
(CONTROLS / 'payload.json').write_text(json.dumps(document, indent=1, sort_keys=True) + '\n')
print(json.dumps({'shipped': len(shipped), 'test_files_not_shipped': len(tests), 'module_versions': versions}))
