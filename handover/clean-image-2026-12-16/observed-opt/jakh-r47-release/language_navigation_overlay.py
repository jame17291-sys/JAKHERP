import hashlib
import json
from pathlib import Path
from build_framework_fork import verify_runtime

root=Path('/opt/jakh-runtime')
receipt_path=Path('/opt/jakh-r47-release/runtime-source-receipt.json')
manifest_path=root/'runtime-manifest.json'
receipt=json.loads(receipt_path.read_bytes())
manifest=json.loads(manifest_path.read_bytes())
sha=lambda data: hashlib.sha256(data).hexdigest()
assert receipt['release']=='jakh-demo-20261125-language-switch'
assert receipt['source_commit']=='68558e09d2cbe80e461a438f8dc312cb1c0bf8dbf1979f31200140bded32198c'
assert receipt['runtime_manifest_sha256']==sha(manifest_path.read_bytes())
name='addons/jakh_branding/static/src/language_switch.js'
path=root/name
original=path.read_text()
assert sha(original.encode())=='9f5f4a68d9a07b5e74fa9bb51de4c3cf1a657d4da1cda95dba7dcf9d05640b58'
start=original.index('            await this.orm.write(')
end=original.index('\n        } finally',start)
change='''            const lang = this.state.targetCode;
            await this.orm.write("res.users", [user.userId], { lang });
            // Load a fresh document for the new locale without adding a history
            // entry or dropping the current action, record, or URL parameters.
            const destination = new URL(browser.location.href);
            if (destination.searchParams.get("lang") === lang) {
                destination.searchParams.delete("lang");
            } else {
                destination.searchParams.set("lang", lang);
            }
            browser.location.replace(destination.href);'''
updated=(original[:start]+change+original[end:]).encode()
digest=sha(updated)
assert digest=='212f0832765f75f33d062e8bedd6229368c735cf034dd227ef33e3a1836d4c8b'
path.write_bytes(updated)
entry=next(item for item in manifest['files'] if item['path']==name)
assert entry['sha256']==sha(original.encode())
entry.update(sha256=digest,bytes=len(updated))
manifest['runtimePayloadBytes']=sum(item['bytes'] for item in manifest['files'])
manifest['savedBytes']=manifest['sourceBytes']-manifest['runtimePayloadBytes']
manifest_path.write_text(json.dumps(manifest,indent=2)+'\n')
verify_runtime(root)
receipt.update(release='jakh-demo-20261125-language-navigation',source_commit=digest,
               parent_image_id='sha256:ca1de474ec07ad240c4c9d1d8554d0b64b603ee1a6c80f31358a6ed35affb948',
               runtime_manifest_sha256=sha(manifest_path.read_bytes()))
receipt_path.write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
