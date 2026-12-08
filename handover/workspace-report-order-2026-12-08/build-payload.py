"""Make release-controls/payload.json and payload/ for the report-order release, straight from Git.

    python -B build-payload.py

The live runtime is the build of 83954829 for every non-test file (checked-fixes release, 2 December 2026), and
scripts/build_lean_runtime.py copies JAKH addon files byte for byte, so each runtime file is the Git blob at that
path. Refuses unless the only JAKH addon changes from 83954829 to the release commit are the six reviewed files of
jakh_operations (plus its test file, which is not shipped).
"""
import ast
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess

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


def git(*args):
    return subprocess.run(['git', '-C', str(ROOT), *args], check=True, capture_output=True).stdout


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
    before, after = git('show', f'{parent_commit}:{path}'), git('show', f'{SOURCE}:{path}')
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
