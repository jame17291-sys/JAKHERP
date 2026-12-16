"""Apply the reviewed inspection filename overlay to the verified MAR release."""
from hashlib import sha256
import ast
import json
from pathlib import Path

from build_framework_fork import root_module_names, transform_python, verify_runtime

runtime = Path('/opt/jakh-runtime')
source = Path('/opt/jakh-r47-release/runtime-source-receipt.json')
overlay = Path('/tmp/jakh-forms-overlay.json')
release = 'jakh-demo-20261125-inspection-filenames'
metadata = json.loads(overlay.read_bytes())
manifest_path = runtime / 'runtime-manifest.json'
manifest = json.loads(manifest_path.read_bytes())
receipt = json.loads(source.read_bytes())
assert receipt['release'] == 'jakh-demo-20261125-mar-filename'
assert receipt['source_commit'] == '45b303c868323db88c14e5ee83dafd20487f5d63bd6c48c6986fe5c5ed2c07b3'
assert receipt['runtime_manifest_sha256'] == sha256(manifest_path.read_bytes()).hexdigest()
files = {item['path']: item for item in manifest['files']}
roots = root_module_names(runtime / 'vendor/jakh_erp')
for name, expected in metadata['files'].items():
    target = runtime / name
    data = target.read_bytes()
    assert sha256(data).hexdigest() == expected, name
    if target.suffix == '.py':
        data, _ = transform_python(data, name, roots)
        target.write_bytes(data)
    files[name] = {'path': name, 'sha256': sha256(data).hexdigest(), 'bytes': len(data)}

manifest['files'] = [files[name] for name in sorted(files)]
manifest['runtimePayloadBytes'] = sum(item['bytes'] for item in files.values())
manifest['savedBytes'] = manifest['sourceBytes'] - manifest['runtimePayloadBytes']
manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
verify_runtime(runtime)
versions = receipt['module_versions']
for module in metadata['modules']:
    versions[module] = ast.literal_eval((runtime / 'addons' / module / '__manifest__.py').read_text())['version']
receipt.update(release=release, source_commit=metadata['overlay_sha256'],
               parent_image_id=metadata['parent'], runtime_manifest_sha256=sha256(manifest_path.read_bytes()).hexdigest())
source.write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
overlay.unlink()
