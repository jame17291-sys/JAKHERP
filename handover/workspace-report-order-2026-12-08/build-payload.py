"""Make release-controls/payload.json and payload/ for the report-order release, straight from Git.

    python -B build-payload.py

The live runtime is the build of 83954829 for every non-test file (checked-fixes release, 2 December 2026). The
runtime build copies JAKH addon files unchanged except Python, which scripts/build_framework_fork.py rewrites
(transform_python: the odoo namespace becomes jakh_erp). So each runtime file is the Git blob at that path, put
through that same function when it is Python. Refuses unless the only JAKH addon changes from 83954829 to the
release commit are the six reviewed files of jakh_operations (plus its test file, which is not shipped), and unless
the rewritten parent of project_workspace.py is the file read from the live image on 9 December (b8b3e17a...).
"""
import ast
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tokenize
import io

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONTROLS = HERE / 'release-controls'
PARENT = '83954829'
SOURCE = 'a6520dd6499b7a6c60d95b26c0a053f4701272f5'
SHIPPED = sorted(['addons/jakh_operations/__manifest__.py', 'addons/jakh_operations/i18n/ar.po',
                  'addons/jakh_operations/models/project_workspace.py',
                  'addons/jakh_operations/static/src/project_workspace.js',
                  'addons/jakh_operations/static/src/project_workspace.scss',
                  'addons/jakh_operations/static/src/project_workspace.xml'])
TESTS = ['addons/jakh_operations/tests/test_project_workspace.py']
# Read from the live checked-fixes image on 9 December 2026 (owner run in Cloud Shell).
LIVE = {'addons/jakh_operations/models/project_workspace.py':
        'b8b3e17a8678503c7c9124987156b60e92137d9598baeb0ee6645b557360a0e1'}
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
assert not git('diff', '--name-only', '--diff-filter=AD', parent_commit, SOURCE, '--', 'addons').strip()

versions = {}
old = ast.literal_eval(git('show', f'{parent_commit}:addons/jakh_operations/__manifest__.py').decode())['version']
new = ast.literal_eval(git('show', f'{SOURCE}:addons/jakh_operations/__manifest__.py').decode())['version']
assert (old, new) == ('20.0.6.29.3', '20.0.6.29.4'), (old, new)
versions['jakh_operations'] = [old, new]

payload = CONTROLS / 'payload'
if payload.exists():
    shutil.rmtree(payload)
payload.mkdir()
entries = {}
for path in SHIPPED:
    before = runtime(path, git('show', f'{parent_commit}:{path}'))
    after = runtime(path, git('show', f'{SOURCE}:{path}'))
    if path in LIVE:
        assert sha256(before).hexdigest() == LIVE[path], ('parent is not the live file', path)
    if path.endswith('.py'):
        compile(after, path, 'exec')
    digest = sha256(after).hexdigest()
    (payload / (digest + Path(path).suffix)).write_bytes(after)
    entries[path] = {'parent_sha256': sha256(before).hexdigest(), 'sha256': digest, 'bytes': len(after)}
document = {'release': 'jakh-demo-20261208-workspace-order', 'parent_release': 'jakh-demo-20261202-checked-fixes',
            'parent_commit': parent_commit, 'source_commit': SOURCE, 'module_versions': versions,
            'files': entries, 'test_files_not_shipped': TESTS, 'build_metadata_not_shipped': []}
(CONTROLS / 'payload.json').write_text(json.dumps(document, indent=1, sort_keys=True) + '\n')
print(json.dumps({'shipped': len(entries), 'module_versions': versions}))
