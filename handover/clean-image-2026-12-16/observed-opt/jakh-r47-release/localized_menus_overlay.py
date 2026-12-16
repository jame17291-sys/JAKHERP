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
assert receipt['release']=='jakh-demo-20261125-language-navigation'
assert receipt['source_commit']=='212f0832765f75f33d062e8bedd6229368c735cf034dd227ef33e3a1836d4c8b'
assert receipt['runtime_manifest_sha256']==sha(manifest_path.read_bytes())

def edit(name,expected,old,new):
    path=root/name
    original=path.read_bytes()
    entry=next(item for item in manifest['files'] if item['path']==name)
    assert expected==sha(original)==entry['sha256'] and original.count(old)==1
    updated=original.replace(old,new)
    digest=sha(updated)
    path.write_bytes(updated)
    entry.update(sha256=digest,bytes=len(updated))
    return digest

old=b'''            if (destination.searchParams.get("lang") === lang) {
                destination.searchParams.delete("lang");
            } else {
                destination.searchParams.set("lang", lang);
            }'''
new=b'''            // The native lang query overrides the signed-in browser context.
            // Load the saved preference and use a separate navigation marker.
            destination.searchParams.delete("lang");
            if (destination.searchParams.get("jakh_lang") === lang) {
                destination.searchParams.delete("jakh_lang");
            } else {
                destination.searchParams.set("jakh_lang", lang);
            }'''
a=edit('addons/jakh_branding/static/src/language_switch.js',receipt['source_commit'],old,new)
assert a=='8ec007e5a21e244bde29e90ae771c84590de95369e005bc32d90f967228260eb'
b=edit('vendor/jakh_erp/addons/web/static/src/webclient/menus/menu_service.js',
       '8fd2858c9153742ad6b229f6b7c5e0641e21eeb3597621eada712884898bf7a8',
       b'const key = JSON.stringify({ debug: debugMode.isActive() });',
       b'const key = JSON.stringify({ debug: debugMode.isActive(), lang: session.user_context?.lang });')
manifest['runtimePayloadBytes']=sum(item['bytes'] for item in manifest['files'])
manifest['savedBytes']=manifest['sourceBytes']-manifest['runtimePayloadBytes']
manifest_path.write_text(json.dumps(manifest,indent=2)+'\n')
verify_runtime(root)
receipt.update(release='jakh-demo-20261125-localized-menus',source_commit=sha((a+b).encode()),
               parent_image_id='sha256:0092adbdb42f8192523881607ddc3169356d42399e0d02a7084f3c3e448e82f8',
               runtime_manifest_sha256=sha(manifest_path.read_bytes()))
receipt_path.write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
