import hashlib
import json
from pathlib import Path
from build_framework_fork import verify_runtime

root = Path('/opt/jakh-runtime')
control = Path('/opt/jakh-r47-release')
receipt_path = control / 'runtime-source-receipt.json'
manifest_path = root / 'runtime-manifest.json'
receipt = json.loads(receipt_path.read_bytes())
manifest = json.loads(manifest_path.read_bytes())
def sha(data):
    return hashlib.sha256(data).hexdigest()

assert receipt['release'] == 'jakh-demo-20261125-language-fast'
assert receipt['source_commit'] == '6323584b4410ab05eb03370adf992d3e6853693a13ad084da66d343a71597872'
assert receipt['runtime_manifest_sha256'] == sha(manifest_path.read_bytes())
name = 'addons/jakh_core/models/construction_setup.py'
path = root / name
entry = next(item for item in manifest['files'] if item['path'] == name)
source = path.read_bytes()
assert sha(source) == entry['sha256'] == '6d923de8224d90c94b5e58f38968ddfa6fe57bf1559ff2804f253b97462d8589'
anchor = b'    def _jakh_prepare_cost_centre(self):'
assert source.count(anchor) == 1
updated = source.replace(anchor, (control / 'company_defaults.txt').read_bytes() + anchor)
new_sha = sha(updated)
assert new_sha == '5d5ef54bf15cbad9e4049b0e02f55099a3d2701097d8e10f94a7887af74c4093', new_sha
compile(updated, str(path), 'exec')
path.write_bytes(updated)
entry.update(sha256=new_sha, bytes=len(updated))
manifest['runtimePayloadBytes'] = sum(item['bytes'] for item in manifest['files'])
manifest['savedBytes'] = manifest['sourceBytes'] - manifest['runtimePayloadBytes']
manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
verify_runtime(root)
receipt.update(release='jakh-demo-20261126-project-company', source_commit=new_sha,
    parent_image_id='sha256:44e4da682af402f1c318bb3466e138fafb5e8c3cf5e17990b377fce0179c175a',
    runtime_manifest_sha256=sha(manifest_path.read_bytes()))
receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
