"""Role centre picker for administrators, side menu in the saved order, larger touch grips: the image overlay of jakh-demo-20261209-dashboard-followups.

Runs inside the image build (Dockerfile beside this file). Writes exactly the runtime files listed in
payload.json from the reviewed copies under payload/ (named by SHA-256); each file it replaces must
still be byte for byte its reviewed parent and each added file must not exist yet. It refuses unless the
runtime is jakh-demo-20261209-dashboard-order (its receipt names that release's payload digest) and the modules are
at their live versions. Made by scripts/make_release_package.py.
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
CURRENT = 'jakh-demo-20261209-dashboard-order'
RELEASE = 'jakh-demo-20261209-dashboard-followups'
# The dashboard-order overlay set its receipt's source to the SHA-256 of its payload.json
# (handover/dashboard-box-order-2026-12-09/release-controls/payload.json).
CURRENT_SOURCE = '3b462f304338cfad6bc76d58c73b8264c3244864e6cbcfc526d0e48702cb0c20'
ADDED = set()

receipt = json.loads(RECEIPT.read_bytes())
manifest = json.loads(MANIFEST.read_bytes())
parent = json.loads((SOURCE / 'parent.json').read_bytes())
raw_payload = (SOURCE / 'payload.json').read_bytes()
payload = json.loads(raw_payload)
assert payload['parent_release'] == CURRENT and payload['release'] == RELEASE
assert receipt['release'] == CURRENT and receipt['source_commit'] == parent['source'] == CURRENT_SOURCE, 'not the dashboard-order runtime'
assert receipt['runtime_manifest_sha256'] == sha256(MANIFEST.read_bytes()).hexdigest()
entries = {item['path']: item for item in manifest['files']}


def digest(data):
    return sha256(data).hexdigest()


assert len(payload['files']) == 10 and set(payload['module_versions']) == {'jakh_branding', 'jakh_core'}
assert {path for path, item in payload['files'].items() if item['parent_sha256'] is None} == ADDED, 'this release adds no file'
assert all(path.startswith(('addons/jakh_branding/', 'addons/jakh_core/')) for path in payload['files'])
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
print('JAKH_DASHBOARD_FOLLOWUPS_OVERLAY ' + json.dumps({'release': RELEASE, 'files': len(payload['files']),
                                                       'module_versions': payload['module_versions']}))
