"""Make release-controls/payload.json and payload/ for the dashboard box-order release, straight from Git.

    python -B build-payload.py

The live runtime (report-order release, 9 December 2026) is the build of 83954829 with the six report-order files of
a6520dd6 written over it, so for every JAKH addon file it is what the runtime build makes from a6520dd6: the Git blob,
put through scripts/build_framework_fork.py transform_python when it is Python (odoo becomes jakh_erp). Refuses unless
the only addon changes from a6520dd6 to the release commit are the 14 reviewed files (12 replaced, 2 added) plus the
one test file, which is not shipped, and unless the parents of the four report-order files it replaces are exactly the
files the report-order payload shipped (its payload.json, SHA-256 b008f9d7..., is the live receipt's source).
"""
import ast
from hashlib import sha256
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tokenize

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONTROLS = HERE / 'release-controls'
PARENT = 'a6520dd6499b7a6c60d95b26c0a053f4701272f5'
SOURCE = '009501005707af16d7519a8c1c184d486c7d3a28'
SHIPPED = sorted([
    'addons/jakh_core/__manifest__.py', 'addons/jakh_core/i18n/ar.po', 'addons/jakh_core/models/dashboard.py',
    'addons/jakh_core/static/src/dashboard.js', 'addons/jakh_core/static/src/dashboard.xml',
    'addons/jakh_core/static/src/home.js', 'addons/jakh_core/static/src/home.xml',
    'addons/jakh_core/static/src/reorder.js', 'addons/jakh_core/static/src/reorder.scss',
    'addons/jakh_operations/__manifest__.py', 'addons/jakh_operations/i18n/ar.po',
    'addons/jakh_operations/static/src/project_workspace.js', 'addons/jakh_operations/static/src/project_workspace.scss',
    'addons/jakh_operations/static/src/project_workspace.xml'])
ADDED = ['addons/jakh_core/static/src/reorder.js', 'addons/jakh_core/static/src/reorder.scss']
TESTS = ['addons/jakh_operations/tests/test_role_centre.py']
VERSIONS = {'jakh_core': ['20.0.2.35.2', '20.0.2.36.0'], 'jakh_operations': ['20.0.6.29.4', '20.0.6.29.5']}
LIVE_PAYLOAD = ROOT / 'handover/workspace-report-order-2026-12-08/release-controls/payload.json'
LIVE_PAYLOAD_SHA256 = 'b008f9d7fc11609df5b5153068e9f5f43faa170509f9752674fa7373bbc8e9b0'
sys.path.insert(0, str(ROOT / 'scripts'))
from build_framework_fork import transform_python  # noqa: E402


def git(*args):
    return subprocess.run(['git', '-C', str(ROOT), *args], check=True, capture_output=True).stdout


def runtime(path, data):
    """The runtime bytes of a source file, as the runtime build makes them."""
    if not path.endswith('.py'):
        return data
    # The rewrite's package roots only matter for "odoo." inside strings; these files have none.
    assert not [t for t in tokenize.tokenize(io.BytesIO(data).readline) if t.type == tokenize.STRING and 'odoo' in t.string], path
    return transform_python(data, path, ['api', 'exceptions', 'fields', 'http', 'models', 'tools'])[0]


parent_commit = git('rev-parse', PARENT + '^{commit}').decode().strip()
changed = sorted(git('diff', '--name-only', parent_commit, SOURCE, '--', 'addons').decode().split())
assert changed == sorted(SHIPPED + TESTS), changed
added = sorted(git('diff', '--name-only', '--diff-filter=A', parent_commit, SOURCE, '--', 'addons').decode().split())
assert added == sorted(ADDED), added
assert not git('diff', '--name-only', '--diff-filter=DR', parent_commit, SOURCE, '--', 'addons').strip()

for module, (old, new) in VERSIONS.items():
    path = f'addons/{module}/__manifest__.py'
    assert ast.literal_eval(git('show', f'{parent_commit}:{path}').decode())['version'] == old, module
    assert ast.literal_eval(git('show', f'{SOURCE}:{path}').decode())['version'] == new, module

live = LIVE_PAYLOAD.read_bytes()
assert sha256(live).hexdigest() == LIVE_PAYLOAD_SHA256, 'the report-order payload.json changed'
live_files = json.loads(live)['files']

payload = CONTROLS / 'payload'
if payload.exists():
    shutil.rmtree(payload)
payload.mkdir()
entries = {}
for path in SHIPPED:
    before = None if path in ADDED else runtime(path, git('show', f'{parent_commit}:{path}'))
    after = runtime(path, git('show', f'{SOURCE}:{path}'))
    if path in live_files:
        assert sha256(before).hexdigest() == live_files[path]['sha256'], ('parent is not the live report-order file', path)
    if path.endswith('.py'):
        compile(after, path, 'exec')
    digest = sha256(after).hexdigest()
    (payload / (digest + Path(path).suffix)).write_bytes(after)
    entries[path] = {'parent_sha256': before and sha256(before).hexdigest(), 'sha256': digest, 'bytes': len(after)}
document = {'release': 'jakh-demo-20261209-dashboard-order', 'parent_release': 'jakh-demo-20261208-workspace-order',
            'parent_commit': parent_commit, 'source_commit': SOURCE, 'module_versions': VERSIONS,
            'files': entries, 'test_files_not_shipped': TESTS, 'build_metadata_not_shipped': []}
(CONTROLS / 'payload.json').write_text(json.dumps(document, indent=1, sort_keys=True) + '\n')
print(json.dumps({'shipped': len(entries), 'added': len(ADDED), 'checked_against_live_payload':
                  sorted(path for path in SHIPPED if path in live_files), 'module_versions': VERSIONS}))
