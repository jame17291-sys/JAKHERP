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
assert receipt['release']=='jakh-demo-20261125-localized-menus'
assert receipt['source_commit']=='d3088e28b0ea8c97b7e354ad4d9fff4e6befa65145827dfeef90139eb1a58756'
assert receipt['runtime_manifest_sha256']==sha(manifest_path.read_bytes())
name='addons/jakh_branding/static/src/language_switch.js'
path=root/name
original=path.read_bytes()
entry=next(item for item in manifest['files'] if item['path']==name)
assert sha(original)==entry['sha256']=='8ec007e5a21e244bde29e90ae771c84590de95369e005bc32d90f967228260eb'
key='/** A personal preference, using native permissions and the native form guard. */'
insert='''function showLanguageSwitchProgress() {
    const destination = new URL(browser.location.href);
    const lang = destination.searchParams.get("jakh_lang");
    if (!session.jakh_language_codes?.includes(lang) || !browser.document) return;

    const doc = browser.document;
    const start = () => {
        const isReady = () => Boolean(doc.querySelector(".o_main_navbar"));
        if (isReady()) return;
        const status = doc.createElement("div");
        status.className = "position-fixed top-50 start-50 translate-middle text-center";
        status.setAttribute("role", "status");
        status.textContent = lang.startsWith("ar") ? "جارٍ تبديل اللغة…" : "Switching language…";
        const finish = () => {
            browser.clearTimeout(retry);
            observer.disconnect();
            status.remove();
        };
        const observer = new browser.MutationObserver(() => {
            if (isReady()) finish();
        });
        const retry = browser.setTimeout(() => {
            if (isReady()) return finish();
            // The preference is already saved. Retry the same page once without
            // the marker so a failed startup cannot leave a blank screen or loop.
            destination.searchParams.delete("jakh_lang");
            browser.location.replace(destination.href);
        }, 6000);
        doc.body.append(status);
        observer.observe(doc.body, { childList: true, subtree: true });
    };
    if (doc.readyState === "loading") {
        doc.addEventListener("DOMContentLoaded", start, { once: true });
    } else {
        start();
    }
}

'''
assert original.count(key.encode())==1
updated=original.replace(key.encode(),(insert+key).encode())+b'\nshowLanguageSwitchProgress();\n'
digest=sha(updated)
assert digest=='b5cc3521010344285187b9bca8d9be82e28227fa96b6d04477901d629165a1ba'
path.write_bytes(updated)
entry.update(sha256=digest,bytes=len(updated))
manifest['runtimePayloadBytes']=sum(item['bytes'] for item in manifest['files'])
manifest['savedBytes']=manifest['sourceBytes']-manifest['runtimePayloadBytes']
manifest_path.write_text(json.dumps(manifest,indent=2)+'\n')
verify_runtime(root)
receipt.update(release='jakh-demo-20261125-language-recovery',source_commit=digest,
               parent_image_id='sha256:df38e0dce26e1336e03bff3be8f86132cb9e643bf1411f69c44859ef4a4f10b9',
               runtime_manifest_sha256=sha(manifest_path.read_bytes()))
receipt_path.write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
