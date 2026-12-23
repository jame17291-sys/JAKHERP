"""Systemic-review release keeps the existing recovery and identity boundaries."""
from pinned_server import checked_hostname
import ast
import importlib.util
import hashlib
from historical_transport import source_bytes
import json
import os
from pathlib import Path
import sys
import re
import subprocess
import tempfile
import unittest
import builtins
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
spec = importlib.util.spec_from_file_location('erp_review_candidate', ROOT / 'deploy/release/update_public_erp_review.py')
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class PublicErpReview(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('JAKH_NATIVE_SOURCE'), 'Requires pinned native source for translation regression')
    def test_acceptance_translation_uses_addon_catalogue_with_native_framework(self):
        program = r'''
import ast, types
from pathlib import Path
import odoo
from odoo.orm.environments import Environment
from odoo.tools.translate import get_translation
from odoo.modules.module import initialize_sys_path
from markupsafe import Markup, escape
root=Path.cwd()
odoo.tools.config['addons_path']=str(root/'addons')
initialize_sys_path()
assert Environment._(types.SimpleNamespace(lang='ar_001'),'Over budget')=='Over budget'
expected=get_translation('jakh_operations','ar_001','Over budget',())
assert expected!='Over budget'
helper=next(n for n in ast.parse((root/'addons/jakh_operations/models/cost_control.py').read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='_cost_breakdown_row')
scope={'__name__':'odoo.addons.jakh_operations.models.cost_control','Markup':Markup,'escape':escape}
exec(compile(ast.Module(body=[helper],type_ignores=[]),'<renderer>','exec'),scope)
class Currency:
    def __init__(self,lang):
        self.env=types.SimpleNamespace(lang=lang)
        self.env._=types.MethodType(Environment._,self.env)
    def compare_amounts(self,a,b):return (a>b)-(a<b)
    def format(self,value):return str(value)
class User:
    context={}
    def __call__(self,context):
        return types.SimpleNamespace(company=types.SimpleNamespace(currency_id=Currency(context['lang'])))
tree=ast.parse((root/'deploy/release/update_public_erp_review.py').read_text())
code=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='ACCEPTANCE' for t in n.targets))
loop=next(n for n in ast.parse(code).body if isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id=='lang')
scope.update(user=User(),get_translation=get_translation)
exec(compile(ast.Module(body=[loop],type_ignores=[]),'<actual-acceptance-loop>','exec'),scope)
print('Native addon translation and actual bilingual acceptance loop passed')
'''
        result = subprocess.run([sys.executable, '-c', program], cwd=ROOT,
                                env={**os.environ, 'PYTHONPATH': os.environ['JAKH_NATIVE_SOURCE']},
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('actual bilingual acceptance loop passed', result.stdout)

    def test_first_parent_inspection_has_a_private_operation_journal(self):
        # Exercise the real command runner from main's startup, without Docker.
        class StopAfterInspection(Exception):
            pass
        real_open = builtins.open
        real_popen = subprocess.Popen
        lock_handles = []
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            (home / '.jakh-releases').mkdir()
            def local_open(path, *args, **kwargs):
                if str(path) == '/var/lib/jakh-demo-reset/reset.lock':
                    path = home / 'reset.lock'
                    handle = real_open(path, *args, **kwargs)
                    lock_handles.append(handle)
                    return handle
                return real_open(path, *args, **kwargs)
            def inspect_parent(root):
                self.assertTrue(M.U.R.WORK.is_dir())
                self.assertEqual(M.U.R.WORK.stat().st_mode & 0o777, 0o700)
                self.assertEqual(M.U.R.inspect(M.PARENT_APP), {'State': {'Running': True}})
                logs = list(M.U.R.WORK.glob('operation-*.private.log'))
                self.assertEqual(len(logs), 1)
                self.assertEqual(logs[0].stat().st_mode & 0o777, 0o600)
                raise StopAfterInspection
            def local_process(arguments, **kwargs):
                self.assertEqual(arguments, ['docker', 'inspect', M.PARENT_APP])
                return real_popen([sys.executable, '-c', 'print(\'[ {"State":{"Running":true}} ]\')'], **kwargs)
            with patch.object(M.U.os, 'getuid', return_value=0), \
                 patch.object(M.U.socket, 'gethostname', return_value=checked_hostname(M.U)), \
                 patch.object(M.U.pwd, 'getpwnam', return_value=SimpleNamespace(pw_dir=str(home))), \
                 patch.object(M.U.fcntl, 'flock'), patch('builtins.open', side_effect=local_open), \
                 patch.object(M.U.P, 'exists', return_value=False), \
                 patch.object(M.U, 'select_parent', side_effect=inspect_parent), \
                 patch.object(M.U.R, 'WORK', None), \
                 patch.object(M.U.R.subprocess, 'Popen', side_effect=local_process), \
                 patch.object(sys, 'argv', ['update', '--source', 'b' * 40]):
                with self.assertRaises(StopAfterInspection):
                    M.U.main()
            for handle in lock_handles:
                handle.close()

    def test_only_the_verified_completed_r23_parent_is_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            folder = home / M.PARENT_DIRECTORY
            folder.mkdir(mode=0o700)
            state = {'committed': True, 'source': M.PARENT_SOURCE, 'image': M.PARENT_IMAGE}
            receipt = {'passed': True, 'source': M.PARENT_SOURCE, 'image': M.PARENT_IMAGE, 'release': M.PARENT_RELEASE}
            (folder / 'state.private.json').write_text(json.dumps(state))
            (folder / 'public-result.private.json').write_text(json.dumps(receipt))
            info = {'Image': M.PARENT_IMAGE, 'State': {'Running': True},
                    'Config': {'Labels': {'jakh.public-release': M.PARENT_DIRECTORY}}}
            with patch.object(M.U.P, 'exists', return_value=True), patch.object(M.U.R, 'inspect', return_value=info):
                self.assertEqual(M.select_parent(home)[:3], (M.PARENT_APP, M.PARENT_IMAGE, M.PARENT_RELEASE))
                for key, value in [('passed', False), ('source', 'a' * 40), ('image', 'sha256:' + 'a' * 64)]:
                    (folder / 'public-result.private.json').write_text(json.dumps({**receipt, key: value}))
                    with self.subTest(key=key), self.assertRaises(RuntimeError):
                        M.select_parent(home)
                (folder / 'public-result.private.json').write_text(json.dumps(receipt))
                (folder / 'state.private.json').write_text(json.dumps({**state, 'committed': False}))
                with self.assertRaises(RuntimeError):
                    M.select_parent(home)
            with patch.object(M.U.P, 'exists', return_value=False), self.assertRaises(RuntimeError):
                M.select_parent(home)

    def test_scoped_guard_matches_parent_recipe_and_preserves_security_pins(self):
        original = (ROOT / 'deploy/release/public_r19_launcher.py').read_text()
        self.assertEqual(M.derive_guard(original, M.PARENT_IMAGE, M.PARENT_RELEASE, M.PARENT_VERSIONS),
                         M.U.derive_guard(original, M.PARENT_IMAGE, M.PARENT_RELEASE, M.PARENT_VERSIONS))
        derived = M.derive_guard(original, 'sha256:' + 'a' * 64, 'jakh-demo-20261111-r24', M.VERSIONS)
        scope = {}
        exec(compile(derived, '<derived>', 'exec'), scope)
        self.assertEqual(scope['VERSIONS'], {**M.U.P.guard.VERSIONS, **M.VERSIONS})
        self.assertEqual(scope['ENTRY_SHA256'], M.U.P.guard.ENTRY_SHA256)
        self.assertIn('Private preview/probe accounts cannot be promoted', derived)

    def test_overlay_includes_cross_module_action_sources_and_both_pending_fixes(self):
        required = {'addons/jakh_core/static/src/journey.js', 'addons/jakh_operations/models/cost_control.py',
                    'addons/jakh_operations/models/process_navigation.py', 'addons/jakh_branding/static/src/readability.scss',
                    'addons/jakh_operations/static/src/project_workspace.scss', 'addons/jakh_operations/views/cost_snapshot_views.xml'}
        self.assertTrue(required.issubset(M.FILES))
        self.assertEqual(len(M.FILES), len(set(M.FILES)))
        self.assertEqual({Path(path).parts[1] for path in M.FILES}, set(M.VERSIONS))
        for name in M.FILES:
            self.assertTrue((ROOT / name).is_file(), name)
            self.assertNotIn('/security/', name)
            self.assertNotIn('/migrations/', name)

    def test_acceptance_checks_real_owner_forms_actions_alerts_and_rolls_back(self):
        ast.parse(M.ACCEPTANCE)
        self.assertIn("('en_US','ar_001')", M.ACCEPTANCE)
        self.assertIn("project.action_jakh_journey(step['key'])", M.ACCEPTANCE)
        self.assertIn('target.browse(action[\'res_id\']).check_access(\'read\')', M.ACCEPTANCE)
        self.assertIn('env.cr.rollback()', M.ACCEPTANCE)
        self.assertNotIn('.commit(', M.ACCEPTANCE)
        self.assertNotIn('.sudo(', M.ACCEPTANCE)

    def test_shared_controller_defaults_preserve_historical_r23_and_new_identity_hooks(self):
        self.assertTrue(M.U.ENRICH_DEMO)
        self.assertEqual(M.U.RELEASE_DIR_PREFIX, 'public-r23-live-')
        source = (ROOT / 'deploy/release/update_public_form_navigation.py').read_text()
        self.assertIn("home/(RELEASE_DIR_PREFIX+uuid.uuid4().hex[:12])", source)
        self.assertIn('if not ENRICH_DEMO:', source)
        self.assertIn('studio_and_original_financial_facts_preserved=True', source)

    def test_transport_checks_every_archived_dependency_once_and_launches_new_controller(self):
        script = (ROOT / 'deploy/release/run_public_erp_review.sh').read_text()
        archived = re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script, re.M)
        pins = re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', script)
        self.assertEqual(len(pins), len(set(path for _, path in pins)))
        self.assertEqual(set(archived), {path for _, path in pins})
        self.assertTrue(set(M.FILES).issubset(archived))
        for digest, name in pins:
            self.assertEqual(digest, hashlib.sha256(source_bytes(name)).hexdigest(), name)
        start = script.index('    printf "%s  %s\\n"')
        end = script.index('| sha256sum --check -', start) + len('| sha256sum --check -')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for _, name in pins:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source_bytes(name))
            result = subprocess.run(['bash', '-euo', 'pipefail', '-c', script[start:end]],
                                    env={**os.environ, 'JAKH_FORM_TOOLS': str(root)}, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), len(pins))
        self.assertIn('/usr/bin/python3 -B "$JAKH_FORM_TOOLS/deploy/release/update_public_erp_review.py"', script)
        self.assertIn('StandardOutput=journal', script)
        self.assertIn('--after-cursor', script)

    def test_transport_preserves_ref_and_remote_shell_syntax(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            capture = root / 'arguments.json'
            (root / 'git').write_text('#!/bin/sh\nexit 0\n')
            (root / 'git').chmod(0o755)
            (root / 'gcloud').write_text('#!' + sys.executable + '\nimport json,sys,os\nopen(os.environ["JAKH_CAPTURE"],"w").write(json.dumps(sys.argv[1:]))\n')
            (root / 'gcloud').chmod(0o755)
            ref = 'b' * 40
            environment = {**os.environ, 'PATH': str(root) + os.pathsep + os.environ['PATH'],
                           'JAKH_CAPTURE': str(capture)}
            subprocess.run(['bash', str(ROOT / 'deploy/release/run_public_erp_review.sh'), ref],
                           env=environment, check=True)
            arguments = json.loads(capture.read_text())
            remote = arguments[arguments.index('--command') + 1]
            self.assertIn('--source "' + ref + '"', remote)
            subprocess.run(['bash', '-n'], input=remote, text=True, check=True)
