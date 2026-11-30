"""Add Training Library to the exact reviewed R47 runtime."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree

sys.path.insert(0, '/opt/jakh-r47-release')
from build_framework_fork import verify_runtime

ROOT = Path('/opt/jakh-runtime')
SOURCE = Path(__file__).resolve().parent
RECEIPT = Path('/opt/jakh-r47-release/runtime-source-receipt.json')
MANIFEST = ROOT / 'runtime-manifest.json'
ADDON = 'addons/jakh_branding/'
CURRENT = 'jakh-demo-20261127-document-control'
RELEASE = 'jakh-demo-20261130-arabic-training'
receipt = json.loads(RECEIPT.read_bytes())
manifest = json.loads(MANIFEST.read_bytes())
parent = json.loads((SOURCE / 'parent.json').read_bytes())
assert receipt['release'] == CURRENT and receipt['source_commit'] == parent['source']
assert receipt['runtime_manifest_sha256'] == sha256(MANIFEST.read_bytes()).hexdigest()
entries = {item['path']: item for item in manifest['files']}


def read(path):
    data = (ROOT / path).read_bytes()
    assert entries[path]['sha256'] == sha256(data).hexdigest(), path
    return data.decode()


def write(path, text):
    if path.endswith('.py'):
        compile(text, path, 'exec')
    elif path.endswith('.xml'):
        ElementTree.fromstring(text)
    data = text.encode()
    (ROOT / path).write_bytes(data)
    entries[path] = {'path': path, 'bytes': len(data), 'sha256': sha256(data).hexdigest()}


def engine_imports(text):
    return re.sub(r'^from odoo(?=[ .])', 'from jakh_erp', text, flags=re.M)


def apply_patch(path, lines):
    text = read(path)
    old, new = [], []
    def apply_hunk(content):
        before, after = ''.join(old), ''.join(new)
        if path.endswith('.py'):
            before, after = engine_imports(before), engine_imports(after)
        assert before and content.count(before) == 1, ('runtime patch context', path)
        return content.replace(before, after, 1)

    for line in lines:
        if line.startswith('@@'):
            if old:
                text = apply_hunk(text)
            old, new = [], []
        elif line.startswith(' '):
            old.append(line[1:])
            new.append(line[1:])
        elif line.startswith('-') and not line.startswith('--- '):
            old.append(line[1:])
        elif line.startswith('+') and not line.startswith('+++ '):
            new.append(line[1:])
    if old:
        text = apply_hunk(text)
    write(path, text)


patch = (SOURCE / 'erp-training.patch').read_text()
for file_patch in re.split(r'(?=^diff --git )', patch, flags=re.M):
    if not file_patch:
        continue
    lines = file_patch.splitlines(keepends=True)
    path = lines[0].strip().split(' b/', 1)[1]
    assert path in {ADDON + f for f in ('controllers/branding.py',
                  'views/branding_templates.xml', 'static/src/branding.scss')}, path
    apply_patch(path, lines[1:])

training = ADDON + 'controllers/training.py'
assert training not in entries and not (ROOT / training).exists()
source = engine_imports((SOURCE / 'training.py').read_text())
original = "    base = Path(config['data_dir']).resolve()"
hosted = "    base = Path('/opt/jakh-training-media').resolve()"
assert source.count(original) == 1
write(training, source.replace(original, hosted))
module_file = ADDON + '__manifest__.py'
module = read(module_file)
old = ast.literal_eval(module)['version']
assert old == receipt['module_versions']['jakh_branding']
prefix, patch = old.rsplit('.', 1)
version = f'{prefix}.{int(patch) + 1}'
module, replaced = re.subn(r"(['\"]version['\"]\s*:\s*['\"])"+re.escape(old)+r"(['\"])",
                          lambda m: m[1]+version+m[2], module)
assert replaced == 1
write(module_file, module)
receipt['module_versions']['jakh_branding'] = version

manifest['files'] = [entries[name] for name in sorted(entries)]
manifest['runtimePayloadBytes'] = sum(item['bytes'] for item in manifest['files'])
manifest['savedBytes'] = manifest['sourceBytes'] - manifest['runtimePayloadBytes']
MANIFEST.write_text(json.dumps(manifest, indent=2)+'\n')
verify_runtime(ROOT)
revision = sha256()
for name in ('erp-training.patch','training.py','media-manifest.json'):
    revision.update(sha256((SOURCE / name).read_bytes()).digest())
receipt.update(release=RELEASE, source_commit=revision.hexdigest(), parent_image_id=parent['image'],
               runtime_manifest_sha256=sha256(MANIFEST.read_bytes()).hexdigest())
RECEIPT.write_text(json.dumps(receipt, indent=2, sort_keys=True)+'\n')
