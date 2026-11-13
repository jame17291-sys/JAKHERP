"""R25 transport integrity and exact-parent/rollback gates are part of the feature."""
import ast
import hashlib
from historical_transport import source_bytes
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class InteriorUpdate(unittest.TestCase):
    def test_child_configuration_retains_exact_r24_and_existing_release_gates(self):
        program = """
import sys,json
sys.path.insert(0,'deploy/release')
import update_public_interior as c
c.configure()
assert c.M.PARENT_APP=='jakh-demo-r24-live'
assert c.M.PARENT_DIRECTORY=='public-r24-live-a14dde2933bd'
assert c.M.U.APP=='jakh-demo-r25-live'
assert c.M.U.ENRICH_DEMO is False
assert c.M.U.ROLLBACK_PARENTS==('jakh-demo-r24-live',)
assert c.M.U.ADDED_FILES==c.NEW_FILES
assert set(c.NEW_FILES).issubset(c.M.U.FILES)
assert 'project.action_jakh_journey' in c.M.U.AFTER_UPGRADE_CHECK
assert 'visible_window_actions_compiled_bilingually' in c.M.U.AFTER_UPGRADE_CHECK
assert 'env.cr.rollback()' in c.M.U.AFTER_UPGRADE_CHECK
compile(c.M.U.AFTER_UPGRADE_CHECK,'<acceptance>','exec')
print(json.dumps(c.M.VERSION_CHANGES if hasattr(c.M,'VERSION_CHANGES') else c.VERSION_CHANGES))
"""
        p = subprocess.run([sys.executable, '-B', '-c', program], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_transport_archives_each_dependency_once_and_checks_current_bytes(self):
        script = (ROOT/'deploy/release/run_public_interior.sh').read_text()
        archive = re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script, re.M)
        pairs = re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', script)
        self.assertEqual(len(pairs), len({path for _, path in pairs}))
        self.assertEqual(set(archive), {path for _, path in pairs})
        for sha, path in pairs:
            self.assertEqual(hashlib.sha256(source_bytes(path)).hexdigest(), sha, path)
        self.assertIn('/usr/bin/python3 -B "$JAKH_FORM_TOOLS/deploy/release/update_public_interior.py"', script)
        self.assertIn('StandardOutput=journal', script)
        self.assertEqual(subprocess.run(['bash', '-n'], input=script, text=True).returncode, 0)

    def test_additive_overlay_requires_exact_new_paths_and_covers_their_content(self):
        source = (ROOT/'deploy/release/update_public_form_navigation.py').read_text()
        tree = ast.parse(source)
        func = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'build_overlay')
        program = next(n.value for n in ast.walk(func) if isinstance(n, ast.Constant)
                       and isinstance(n.value, str) and 'added=NEW_ADDON_FILES' in n.value)
        # Execute the generated overlay against files in a temporary runtime.
        import tempfile, json, types
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory)
            name = 'addons/jakh_operations/views/new.xml'
            (runtime/Path(name).parent).mkdir(parents=True)
            (runtime/name).write_text('<odoo/>')
            manifest = runtime/'runtime-manifest.json'
            manifest.write_text(json.dumps({'files': []}))
            native_path = Path
            def paths(value): return runtime if value == '/opt/jakh-runtime' else native_path(value)
            verifier = types.ModuleType('build_framework_fork')
            verifier.verify_runtime = lambda root: None
            verifier.root_module_names = lambda root: []
            verifier.transform_python = lambda data, *args: (data, {})
            for allowed in ((), (name,)):
                body = program.replace('PATCH_FILES', repr((name,))).replace('NEW_ADDON_FILES', repr(allowed))
                for key, value in [('RELEASE_NAME', 'r25'), ('SOURCE_REF', 'a'*40), ('BASE_IMAGE', 'sha256:'+'a'*64)]:
                    body = body.replace(key, repr(value))
                with patch.dict(sys.modules, {'build_framework_fork': verifier}), patch('pathlib.Path', paths), patch.object(sys, 'argv', ['overlay.py','apply']):
                    if not allowed:
                        with self.assertRaisesRegex(RuntimeError, 'unreviewed'): exec(body, {})
                    else: exec(body, {})
            row = json.loads(manifest.read_text())['files'][0]
            self.assertEqual(row['sha256'], hashlib.sha256((runtime/name).read_bytes()).hexdigest())
            self.assertEqual(row['bytes'], 7)
