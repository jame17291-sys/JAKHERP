"""Print native documents (quotations, orders, invoices) through the sandboxed PDF service.

Runs inside the image build (Dockerfile beside this file). Replaces exactly one file of the
live R47 learning-library runtime, addons/jakh_operations/models/pdf_renderer.py, with the
reviewed copy beside this script. It refuses unless the runtime is the learning-library
release and that file is still the reviewed live parent (jakh_operations 20.0.6.29.2 from
handover/2026-11-26-laptop-continuity f33dae9, either import spelling). The first attempt
(1 December 2026) pinned Git main 62dc109's older file and was refused here, as intended.
No other file, module version, view, translation or database record changes.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, '/opt/jakh-r47-release')
from build_framework_fork import verify_runtime

ROOT = Path('/opt/jakh-runtime')
SOURCE = Path(__file__).resolve().parent
RECEIPT = Path('/opt/jakh-r47-release/runtime-source-receipt.json')
MANIFEST = ROOT / 'runtime-manifest.json'
TARGET = 'addons/jakh_operations/models/pdf_renderer.py'
BROWSER = 'addons/jakh_operations/pdf_browser.py'
CURRENT = 'jakh-demo-20261130-learning-library'
RELEASE = 'jakh-demo-20261201-native-pdf'
# sha256 of the live parent pdf_renderer.py (f33dae9): as in Git, and with the runtime's canonical engine imports.
PARENT_SHA256 = {
    '5d023eb1faf4645c6bfc3b03e372265064fa0e8d71265ecc7f41e9fcf1723f1d',
    '35b49afaff080b4c6c386a3103f1b0219c7d28a494d138357a4d263731086aad',
}

receipt = json.loads(RECEIPT.read_bytes())
manifest = json.loads(MANIFEST.read_bytes())
parent = json.loads((SOURCE / 'parent.json').read_bytes())
assert receipt['release'] == CURRENT and receipt['source_commit'] == parent['source'], 'not the learning-library runtime'
assert receipt['runtime_manifest_sha256'] == sha256(MANIFEST.read_bytes()).hexdigest()
entries = {item['path']: item for item in manifest['files']}


def engine_imports(text):
    return re.sub(r'^from odoo(?=[ .])', 'from jakh_erp', text, flags=re.M)


current = (ROOT / TARGET).read_bytes()
assert entries[TARGET]['sha256'] == sha256(current).hexdigest(), 'runtime file differs from its manifest'
assert sha256(current).hexdigest() in PARENT_SHA256, 'pdf_renderer.py is not the reviewed parent: stop and compare'
browser = (ROOT / BROWSER).read_bytes()
assert entries[BROWSER]['sha256'] == sha256(browser).hexdigest()
assert b'MAX_DOCUMENTS = 20' in browser and b'def render_parts(documents, binary):' in browser, 'unexpected pdf_browser.py'

text = (SOURCE / 'pdf_renderer.py').read_text()
if b'from jakh_erp' in current:
    text = engine_imports(text)
compile(text, TARGET, 'exec')
data = text.encode()
(ROOT / TARGET).write_bytes(data)
entries[TARGET] = dict(entries[TARGET], bytes=len(data), sha256=sha256(data).hexdigest())

manifest['files'] = [entries[name] for name in sorted(entries)]
manifest['runtimePayloadBytes'] = sum(item['bytes'] for item in manifest['files'])
manifest['savedBytes'] = manifest['sourceBytes'] - manifest['runtimePayloadBytes']
MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n')
verify_runtime(ROOT)
receipt.update(release=RELEASE, source_commit=sha256((SOURCE / 'pdf_renderer.py').read_bytes()).hexdigest(),
               parent_image_id=parent['image'], runtime_manifest_sha256=sha256(MANIFEST.read_bytes()).hexdigest())
RECEIPT.write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
print('JAKH_NATIVE_PDF_OVERLAY ' + json.dumps({'release': RELEASE, 'file': TARGET, 'sha256': entries[TARGET]['sha256']}))
