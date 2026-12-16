import ast
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import polib

sys.path.insert(0, '/opt/jakh-r47-release')
from build_framework_fork import verify_runtime

root = Path('/opt/jakh-runtime')
receipt_path = Path('/opt/jakh-r47-release/runtime-source-receipt.json')
manifest_path = root / 'runtime-manifest.json'
root_prefix = 'addons/jakh_portal/'
receipt = json.loads(receipt_path.read_bytes())
manifest = json.loads(manifest_path.read_bytes())
assert receipt['release'] == 'jakh-demo-20261127-onboarding'
assert receipt['runtime_manifest_sha256'] == sha256(manifest_path.read_bytes()).hexdigest()
entries = {item['path']: item for item in manifest['files']}
plan_path = Path(__file__).with_name('payload.json')
plan = json.loads(plan_path.read_bytes())
parent = Path(__file__).with_name('parent.json')
parent = json.loads(parent.read_bytes())
assert parent['source'] == receipt['source_commit']

def get(name):
    full = root_prefix + name
    data = (root/full).read_bytes()
    assert entries[full]['sha256'] == sha256(data).hexdigest(), name
    return data.decode()

def put(name, content, new=False):
    full = root_prefix + name
    path = root / full
    if new:
        assert full not in entries and not path.exists(), name
    data = content.encode()
    if name.endswith('.py'):
        compile(data, name, 'exec')
    path.write_bytes(data)
    entries[full] = {'path':full,'sha256':sha256(data).hexdigest(),'bytes':len(data)}

for name, content in plan['files'].items():
    put(name, content, new=True)
for folder in ('models', 'controllers'):
    name = folder + '/__init__.py'
    old = get(name)
    imports = ['from . import ' + item for item in plan['policy'][folder]]
    assert not any(item in old.splitlines() for item in imports)
    put(name, old.rstrip() + '\n' + '\n'.join(imports) + '\n')
name = 'security/ir.access.csv'
old = get(name)
assert not any(row.startswith('correspondence_') for row in old.splitlines())
put(name, old.rstrip()+'\n'+plan['acl'])
name = '__manifest__.py'
old = get(name)
values = ast.literal_eval(old)
version = values['version']
assert version == receipt['module_versions']['jakh_portal']
prefix, patch = version.rsplit('.', 1)
new_version = prefix + '.' + str(int(patch)+1)
old, count = re.subn(r"(['\"]version['\"]:\s*['\"])"+re.escape(version)+r"(['\"])",
                     lambda match:match[1]+new_version+match[2],old)
assert count == 1
anchor = repr(values['data'][-1]) + ']'
assert old.count(anchor) == 1
old = old.replace(anchor, repr(values['data'][-1])+',\n             '+', '.join(map(repr, plan['policy']['data']))+']')
assert all(item in ast.literal_eval(old)['data'] for item in plan['policy']['data'])
put(name,old)
receipt['module_versions']['jakh_portal'] = new_version

name = 'i18n/ar.po'
text = get(name)
catalogue = polib.pofile(text,check_for_duplicates=True)
for msgid,msgstr,refs in plan['translations']:
    existing = catalogue.find(msgid)
    if not existing:
        existing = polib.POEntry(msgid=msgid,msgstr=msgstr,comment='module: jakh_portal')
        catalogue.append(existing)
    existing.occurrences = sorted(set(existing.occurrences) | {(ref,'') for ref in refs})
put(name,str(catalogue))

manifest['files'] = [entries[name] for name in sorted(entries)]
manifest['runtimePayloadBytes'] = sum(item['bytes'] for item in manifest['files'])
manifest['savedBytes'] = manifest['sourceBytes'] - manifest['runtimePayloadBytes']
manifest_path.write_text(json.dumps(manifest,indent=2)+'\n')
verify_runtime(root)
receipt.update(release='jakh-demo-20261127-document-control',
               source_commit=sha256(plan_path.read_bytes()).hexdigest(),
               parent_image_id=parent['image'], runtime_manifest_sha256=sha256(manifest_path.read_bytes()).hexdigest())
receipt_path.write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
