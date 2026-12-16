import hashlib
import json
from pathlib import Path
from build_framework_fork import verify_runtime

root = Path('/opt/jakh-runtime')
receipt_path = Path('/opt/jakh-r47-release/runtime-source-receipt.json')
manifest_path = root / 'runtime-manifest.json'
receipt = json.loads(receipt_path.read_bytes())
manifest = json.loads(manifest_path.read_bytes())
sha = lambda data: hashlib.sha256(data).hexdigest()
assert receipt['release'] == 'jakh-demo-20261125-language-recovery'
assert receipt['source_commit'] == 'b5cc3521010344285187b9bca8d9be82e28227fa96b6d04477901d629165a1ba'
assert receipt['runtime_manifest_sha256'] == sha(manifest_path.read_bytes())


def edit(name, old, new, transform):
    path = root / name
    previous = path.read_bytes()
    entry = next(item for item in manifest['files'] if item['path'] == name)
    assert sha(previous) == entry['sha256'] == old, name
    updated = transform(previous.decode()).encode()
    assert sha(updated) == new, name
    path.write_bytes(updated)
    entry.update(sha256=new, bytes=len(updated))


def ai(source):
    source = source.replace('Component, onWillStart, proxy', 'Component, onMounted, proxy')
    source = source.replace('this.orm = useService("orm");', 'this.orm = useService("orm").silent;')
    return source.replace('        onWillStart(async () => {', '        // An optional toolbar request must not delay mounting the web client.\n        onMounted(async () => {')


def language(source):
    start = source.index('function showLanguageSwitchProgress() {')
    end = source.index('/** A personal preference', start)
    source = source[:start] + source[end:]
    source = source.removesuffix('\nshowLanguageSwitchProgress();\n')
    start = source.index('            // Save/discard/validation')
    end = source.index('\n        } finally', start)
    replacement = '''            // Save/discard/validation follow the same path as native navigation.
            if (!(await clearUncommittedChanges(this.env.bus))) return;
            await this.orm.write("res.users", [user.userId], { lang: this.state.targetCode });
            // Honor the saved preference by clearing legacy URL locale overrides.
            // Leave the current action, record, company and other parameters intact.
            const destination = new URL(browser.location.href);
            if (destination.searchParams.has("lang") || destination.searchParams.has("jakh_lang")) {
                destination.searchParams.delete("lang");
                destination.searchParams.delete("jakh_lang");
                browser.history.replaceState(browser.history.state, "", destination.href);
            }
            browser.location.reload();'''
    return source[:start] + replacement + source[end:]


ai_hash = '020506f3579dc6f65eb761dd5e9769bae75e02b92d8de3ca8b1ca740b6f1a547'
lang_hash = '2484cbfa0e52834e3aee56cf92746659f82af77e83ac04a49c36a75805a988e1'
edit('addons/jakh_ai/static/src/ai_button.js', '8e2e2a8b5a92c39f42de059880bce17a802adeba1cd41d9df031d39c7a8d8944', ai_hash, ai)
edit('addons/jakh_branding/static/src/language_switch.js', receipt['source_commit'], lang_hash, language)
manifest['runtimePayloadBytes'] = sum(item['bytes'] for item in manifest['files'])
manifest['savedBytes'] = manifest['sourceBytes'] - manifest['runtimePayloadBytes']
manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
verify_runtime(root)
receipt.update(release='jakh-demo-20261125-language-fast', source_commit=sha((ai_hash+lang_hash).encode()),
               parent_image_id='sha256:1a597308e10e9e69d9e98b70c8c6893502647a3d819eca431267114cea153445',
               runtime_manifest_sha256=sha(manifest_path.read_bytes()))
receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
