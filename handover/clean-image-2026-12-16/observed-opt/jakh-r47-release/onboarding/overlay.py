"""Apply only exact matching edits and update the protected runtime receipt."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, '/opt/jakh-r47-release')
from build_framework_fork import verify_runtime

root = Path('/opt/jakh-runtime')
receipt_path = Path('/opt/jakh-r47-release/runtime-source-receipt.json')
manifest_path = root / 'runtime-manifest.json'
receipt = json.loads(receipt_path.read_bytes())
manifest = json.loads(manifest_path.read_bytes())
assert receipt['release'] == 'jakh-demo-20261126-project-company', receipt['release']
assert receipt['source_commit'] == '5d5ef54bf15cbad9e4049b0e02f55099a3d2701097d8e10f94a7887af74c4093', 'Wrong source receipt'
assert receipt['runtime_manifest_sha256'] == sha256(manifest_path.read_bytes()).hexdigest()
entries = {item['path']:item for item in manifest['files']}
edit_path = Path(__file__).with_name('edits.json')
payload = json.loads(edit_path.read_bytes())

def put(name, content):
    data = content.encode()
    if name.endswith('.py'):
        compile(data, name, 'exec')
    (root / name).write_bytes(data)
    entries[name] = {'path':name, 'sha256':sha256(data).hexdigest(), 'bytes':len(data)}

for name, changes in payload['edits'].items():
    data = (root / name).read_bytes()
    assert entries[name]['sha256'] == sha256(data).hexdigest(), name
    text = data.decode()
    if name == 'addons/jakh_portal/i18n/ar.po':
        before, after = changes[0]
        assert len(changes) == 1 and after.startswith(before)
        patch = after[len(before):]
        assert all(line not in text.splitlines() for line in patch.splitlines() if line.startswith('msgid '))
        put(name, text.rstrip() + chr(10) + patch)
        continue
    for before, after in changes:
        assert before and text.count(before) == 1, (name, before.splitlines()[:2], text.count(before))
        text = text.replace(before, after, 1)
    put(name, text)

for name, text in payload['new'].items():
    assert name not in entries and not (root / name).exists(), name
    put(name, text)

for module in ('jakh_core','jakh_migration','jakh_portal','jakh_resources'):
    name = f'addons/{module}/__manifest__.py'
    old = (root / name).read_text()
    version = ast.literal_eval(old)['version']
    assert receipt['module_versions'][module] == version, (module,version)
    prefix, patch = version.rsplit('.',1)
    replacement = '%s.%d' % (prefix, int(patch)+1)
    updated, count = re.subn(r"(['\"]version['\"]\s*:\s*['\"])" + re.escape(version) + r"(['\"])",
                             lambda match:match[1]+replacement+match[2], old)
    assert count == 1
    put(name, updated)
    receipt['module_versions'][module] = replacement

manifest['files'] = [entries[name] for name in sorted(entries)]
manifest['runtimePayloadBytes'] = sum(item['bytes'] for item in manifest['files'])
manifest['savedBytes'] = manifest['sourceBytes'] - manifest['runtimePayloadBytes']
manifest_path.write_text(json.dumps(manifest, indent=2)+'\n')
verify_runtime(root)
receipt.update(release='jakh-demo-20261127-onboarding',
               source_commit=sha256(edit_path.read_bytes()).hexdigest(),
               parent_image_id='sha256:7082bb4d5702883795db19fbac00306938b53488a819037ec621c8d7fb416adf',
               runtime_manifest_sha256=sha256(manifest_path.read_bytes()).hexdigest())
receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True)+'\n')
