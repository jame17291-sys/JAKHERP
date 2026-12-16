"""Produce the target once from selected sources. No migration or release controller runs."""
import ast
import hashlib
import json
from pathlib import Path
import sys

from build_clean_runtime import build_clean_runtime
from build_framework_fork import verify_runtime

MANIFEST = '5bd168e42d4b2d3543b4cbffaef2df2ce1a73ac6c460fffa342914f71e08ccf3'
RECEIPT = '9732209397d2bde3ebda7e7427cc912e3b025531867113de5b1d99e2dd801fa5'


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def assemble(archive, records, destination):
    historical = records / 'runtime-manifest.json'
    raw = historical.read_bytes()
    require(digest(raw) == MANIFEST, 'Unrecognized target manifest')
    target = json.loads(raw)
    receipt = (records / 'runtime-source-receipt.json').read_bytes()
    require(digest(receipt) == RECEIPT, 'Unrecognized release receipt')
    receipt = json.loads(receipt)
    require(receipt['runtime_manifest_sha256'] == MANIFEST, 'Receipt mismatch')
    build = destination.with_name('canonical')
    build_clean_runtime(archive, build)
    generated, _ = verify_runtime(build)
    expected = {e['path']: e for e in target['files']}
    actual = {e['path']: e for e in generated['files']}
    require(len(expected) == len(target['files']) == 14455, 'Unexpected target inventory')
    require(set(actual) == set(expected) | {'clean-build-receipt.json'}, 'Source file set differs')
    require(set(generated['includedModules']) == set(target['includedModules'])
            and len(target['includedModules']) == receipt['module_count'] == 166, 'Wrong module closure')
    # The two records describe the original base. Never substitute an application
    # file from an earlier build or silently include a new provenance record.
    originals = {'upstream-runtime-manifest.json', 'framework-fork-receipt.json'}
    destination.mkdir()
    for name, item in expected.items():
        source = (records if name in originals else build) / name
        data = source.read_bytes()
        require(len(data) == item['bytes'] and digest(data) == item['sha256'], 'Byte mismatch ' + name)
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(data)
        path.chmod(0o755 if source.stat().st_mode & 0o111 else 0o644)
    (destination / historical.name).write_bytes(raw)
    report, result = verify_runtime(destination)
    versions = {p.parent.name: ast.literal_eval(p.read_text())['version']
                for p in (destination / 'addons').glob('jakh_*/__manifest__.py')}
    require(versions == receipt['module_versions'] and len(versions) == 13, 'Custom module version mismatch')
    require(result == raw and sum(i['bytes'] for i in report['files']) == target['runtimePayloadBytes'],
            'Bad runtime inventory')
    print('Verified 14,455 payload files, 166 modules, 13 custom versions and manifest', MANIFEST)


if __name__ == '__main__':
    assemble(*(Path(value) for value in sys.argv[1:]))
