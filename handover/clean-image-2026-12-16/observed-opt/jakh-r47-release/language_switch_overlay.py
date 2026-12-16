import ast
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
assert receipt['release'] == 'jakh-demo-20261125-designer-renderer'
assert receipt['source_commit'] == 'd58b3d4f0cb7369927f8502962bc83304de37a7b225deead50f5d02e5f2bffad'
assert receipt['runtime_manifest_sha256'] == sha(manifest_path.read_bytes())
files = {item['path']: item for item in manifest['files']}

def edit(path, old_sha, apply):
    target = root / path
    src = target.read_bytes()
    assert old_sha == sha(src) == files[path]['sha256'], path
    data = apply(src.decode()).encode()
    target.write_bytes(data)
    files[path] = {'path': path, 'sha256': sha(data), 'bytes': len(data)}
    return files[path]['sha256']

def branding(source):
    line = "        result['product_version'] = '2.0'\n"
    assert source.count(line) == 1
    change = "        result['jakh_language_codes'] = [code for code, _name in self.env['res.lang'].get_installed()]\n"
    source = source.replace(line, line + change)
    ast.parse(source)
    return source

def language(source):
    source = source.replace('Component, onWillStart, proxy', 'Component, proxy')
    source = source.replace('import { loadLanguages } from "@web/core/l10n/translation";\n', '')
    key = 'import { clearUncommittedChanges } from "@web/webclient/actions/action_plugin";\n'
    source = source.replace(key, key + 'import { session } from "@web/session";\n')
    start = source.index('        this.state = proxy(')
    end = source.index('\n    }', start)
    change = '''        const codes = session.jakh_language_codes || [];
        this.isArabic = user.context.lang?.startsWith("ar");
        const targetCode = this.isArabic
            ? (codes.includes("en_US") ? "en_US" : null)
            : (codes.includes("ar_001") ? "ar_001" : codes.find((code) => code.startsWith("ar_")) || null);
        this.state = proxy({ busy: false, targetCode });'''
    result = source[:start] + change + source[end:]
    assert sha(result.encode()) == '9f5f4a68d9a07b5e74fa9bb51de4c3cf1a657d4da1cda95dba7dcf9d05640b58'
    return result

py = edit('addons/jakh_branding/models/branding.py', '02a5aac62afb84c63cf279a25ec82910c1af49ee22477411e59c74a70c6c4fbe', branding)
js = edit('addons/jakh_branding/static/src/language_switch.js', '0a81a0e7beac6ea9c9ab53aff3d04b0202c7efe285a18d5bf4b0cfc5391ddc3e', language)
manifest['files'] = [files[name] for name in sorted(files)]
manifest['runtimePayloadBytes'] = sum(item['bytes'] for item in files.values())
manifest['savedBytes'] = manifest['sourceBytes'] - manifest['runtimePayloadBytes']
manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
verify_runtime(root)
receipt.update(release='jakh-demo-20261125-language-switch', source_commit=sha((py + js).encode()),
               parent_image_id='sha256:9012039d12c82300218fe1fbc5a4e5fce2fb64f5921b1cbfbf714fef97a8810e',
               runtime_manifest_sha256=sha(manifest_path.read_bytes()))
receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
