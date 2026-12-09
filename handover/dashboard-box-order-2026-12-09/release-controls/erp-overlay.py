"""Drag the boxes on every dashboard, for the live R47 runtime (9 December 2026).

Runs inside the image build (Dockerfile beside this file). Writes exactly the 14 runtime files of jakh_core and
jakh_operations listed in payload.json from the reviewed copies under payload/ (named by SHA-256): 12 replacements and
2 additions (reorder.js, reorder.scss). Each copy is what the runtime build makes from the release commit named in
payload.json (files unchanged, except Python, rewritten by scripts/build_framework_fork.py transform_python: odoo
becomes jakh_erp); each file it replaces must still be byte for byte its reviewed parent (the live report-order
runtime), and each added file must not exist yet. It refuses unless the runtime is the report-order release (its
receipt names that release's payload digest) and jakh_core and jakh_operations are the live 20.0.2.35.2 and
20.0.6.29.4. No other file changes; the test file is not shipped. The rollout upgrades the database afterwards.
"""
import ast
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import sys

sys.path.insert(0, '/opt/jakh-r47-release')
from build_framework_fork import verify_runtime

ROOT = Path('/opt/jakh-runtime')
SOURCE = Path(__file__).resolve().parent
RECEIPT = Path('/opt/jakh-r47-release/runtime-source-receipt.json')
MANIFEST = ROOT / 'runtime-manifest.json'
CURRENT = 'jakh-demo-20261208-workspace-order'
RELEASE = 'jakh-demo-20261209-dashboard-order'
# The report-order overlay set its receipt's source to the SHA-256 of its payload.json
# (handover/workspace-report-order-2026-12-08/release-controls/payload.json).
CURRENT_SOURCE = 'b008f9d7fc11609df5b5153068e9f5f43faa170509f9752674fa7373bbc8e9b0'
ADDED = {'addons/jakh_core/static/src/reorder.js', 'addons/jakh_core/static/src/reorder.scss'}

receipt = json.loads(RECEIPT.read_bytes())
manifest = json.loads(MANIFEST.read_bytes())
parent = json.loads((SOURCE / 'parent.json').read_bytes())
raw_payload = (SOURCE / 'payload.json').read_bytes()
payload = json.loads(raw_payload)
assert payload['parent_release'] == CURRENT and payload['release'] == RELEASE
assert receipt['release'] == CURRENT and receipt['source_commit'] == parent['source'] == CURRENT_SOURCE, 'not the report-order runtime'
assert receipt['runtime_manifest_sha256'] == sha256(MANIFEST.read_bytes()).hexdigest()
entries = {item['path']: item for item in manifest['files']}


def digest(data):
    return sha256(data).hexdigest()


assert len(payload['files']) == 14 and set(payload['module_versions']) == {'jakh_core', 'jakh_operations'}
assert {path for path, item in payload['files'].items() if item['parent_sha256'] is None} == ADDED, 'exactly the two added files'
assert all(path.startswith(('addons/jakh_core/', 'addons/jakh_operations/')) for path in payload['files'])
for path, item in sorted(payload['files'].items()):
    relative = PurePosixPath(path)
    assert (path.startswith('addons/jakh_') and not relative.is_absolute() and '..' not in relative.parts
            and '/tests/' not in path and relative.as_posix() == path), path
    if item['parent_sha256'] is None:
        assert path not in entries and not (ROOT / path).exists(), ('added file already present', path)
    else:
        current = (ROOT / path).read_bytes()
        assert entries[path]['sha256'] == digest(current), ('runtime file differs from its manifest', path)
        assert digest(current) == item['parent_sha256'], ('not the reviewed live parent: stop and compare', path)
    data = (SOURCE / 'payload' / (item['sha256'] + PurePosixPath(path).suffix)).read_bytes()
    assert digest(data) == item['sha256'] and len(data) == item['bytes'], ('payload file damaged', path)
    if path.endswith('.py'):
        compile(data, path, 'exec')
    (ROOT / path).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / path).write_bytes(data)
    entries[path] = dict(entries.get(path, {'path': path}), bytes=len(data), sha256=digest(data))

for module, (old, new) in sorted(payload['module_versions'].items()):
    assert receipt['module_versions'][module] == old, ('live module version differs', module)
    version = ast.literal_eval((ROOT / 'addons' / module / '__manifest__.py').read_text())['version']
    assert version == new, ('shipped manifest version', module, version)
    receipt['module_versions'][module] = new

manifest['files'] = [entries[name] for name in sorted(entries)]
manifest['runtimePayloadBytes'] = sum(item['bytes'] for item in manifest['files'])
manifest['savedBytes'] = manifest['sourceBytes'] - manifest['runtimePayloadBytes']
MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n')
verify_runtime(ROOT)
receipt.update(release=RELEASE, source_commit=digest(raw_payload), parent_image_id=parent['image'],
               runtime_manifest_sha256=digest(MANIFEST.read_bytes()))
RECEIPT.write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
print('JAKH_DASHBOARD_ORDER_OVERLAY ' + json.dumps({'release': RELEASE, 'files': len(payload['files']),
                                                   'module_versions': payload['module_versions']}))
