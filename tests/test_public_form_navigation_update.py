"""Publication invariants for the small form/navigation overlay."""
import hashlib
from historical_transport import source_bytes
import ast
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'deploy/release'))
SPEC=importlib.util.spec_from_file_location('public_form_update',ROOT/'deploy/release/update_public_form_navigation.py')
M=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(M)

class PublicFormUpdate(unittest.TestCase):
    def test_current_composite_versions_match_source_manifests(self):
        # Combine current source candidates for the source/version check; each transport retains its own exact parent.
        tree = ast.parse((ROOT/'deploy/release/update_public_erp_review.py').read_text())
        current = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                       and any(isinstance(target, ast.Name) and target.id == 'VERSIONS' for target in node.targets))
        for child_name in ('update_public_interior.py', 'update_public_table_visibility.py', 'material_lifecycle_candidate.py', 'portal_workflow_candidate.py', 'data_centre_candidate.py', 'update_public_browser_review.py', 'demo_readiness_candidate.py', 'update_public_demo_coverage.py', 'update_public_search_icons.py', 'update_public_module_icons.py', 'update_public_app_icons.py', 'update_public_recording_settings.py', 'update_public_apps_cleanup.py', 'update_public_portals_review.py', 'update_public_ai_checks.py', 'update_public_speed_names.py', 'update_public_brand_grants.py', 'update_public_ui_fixes.py', 'update_public_walkthrough_fixes.py', 'update_public_view_as_dashboards.py', 'demo_data_r45_candidate.py', 'r45_employee_candidate.py', 'r45_pictures_candidate.py'):
            child = ast.parse((ROOT/'deploy/release'/child_name).read_text())
            current.update(next(ast.literal_eval(node.value) for node in child.body if isinstance(node, ast.Assign)
                                and any(isinstance(target, ast.Name) and target.id == 'VERSION_CHANGES' for target in node.targets)))
        for module, version in {**M.P.guard.VERSIONS, **current}.items():
            manifest_path = f'addons/{module}/__manifest__.py'
            # The historical composite has its own exact Resources and MCP versions.
            # R46/R47 shipped as image overlays without a release controller here, so modules they moved on
            # keep the exact manifest of the last recorded composite (R45 era) for this historical check.
            # Later packaged releases freeze theirs too (jakh_ai: the 15 December 2026 administrators release).
            frozen = ROOT / 'tests/fixtures/r45' / f"{module.removeprefix('jakh_')}-manifest.py"
            if frozen.is_file():
                contents = frozen.read_text()
            elif module == 'jakh_mcp':
                contents = source_bytes(manifest_path).decode()
            else:
                contents = (ROOT / manifest_path).read_text()
            manifest = ast.literal_eval(contents)
            self.assertEqual(manifest['version'], version, module)

    def test_child_guard_preserves_engine_and_security_and_changes_only_release_identity(self):
        before=(ROOT/'deploy/release/public_r19_launcher.py').read_text()
        after=M.updated_guard(before,'sha256:'+'a'*64)
        scope={};exec(compile(after,'<guard>','exec'),scope)
        self.assertEqual(scope['IMAGE'],'sha256:'+'a'*64)
        self.assertEqual(scope['RELEASE'],M.RELEASE)
        self.assertEqual(scope['ENTRY_SHA256'],M.P.guard.ENTRY_SHA256)
        self.assertEqual(scope['VERSIONS'],{**M.P.guard.VERSIONS,**M.VERSIONS})
        self.assertIn('Private preview/probe accounts cannot be promoted',after)
        with self.assertRaises(RuntimeError):M.updated_guard(before.replace(M.BASE,'other'),'sha256:'+'a'*64)

    def test_overlay_json_is_valid_and_inventory_hashes_cover_every_replaced_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);runtime=root/'runtime';runtime.mkdir()
            files=[]
            for name in M.FILES:
                p=runtime/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('parent')
                files.append({'path':name,'bytes':6,'sha256':hashlib.sha256(b'parent').hexdigest()})
            manifest=runtime/'runtime-manifest.json';manifest.write_text(json.dumps({'files':files}))
            def verify(path):
                doc=json.loads((path/'runtime-manifest.json').read_text())
                for row in doc['files']:
                    data=(path/row['path']).read_bytes()
                    self.assertEqual(row['sha256'],hashlib.sha256(data).hexdigest())
                return doc,[]
            fake=types.SimpleNamespace(verify_runtime=verify,root_module_names=lambda p:set(),transform_python=lambda data,*a:(data,False))
            def run(*args,**kwargs):
                if args[:2]==('docker','build'):
                    context=args[-1]
                    for name in M.FILES:(runtime/name).write_bytes((context/name).read_bytes())
                    program=(context/'overlay.py').read_text().replace("Path('/opt/jakh-runtime')",'Path('+repr(str(runtime))+')')
                    with patch.dict(sys.modules,{'build_framework_fork':fake}),patch.object(sys,'argv',['overlay.py','apply']):
                        exec(compile(program,'<overlay>','exec'),{})
                if args[:3]==('docker','image','inspect'):return ('sha256:'+'a'*64+'\n').encode()
                return b''
            with patch.object(M.R,'run',side_effect=run):
                image,hashes=M.build_overlay(ROOT,root,'b'*40)
            self.assertEqual(image,'sha256:'+'a'*64)
            self.assertEqual(set(hashes),set(M.FILES))
            self.assertEqual(len(json.loads(manifest.read_text())['sourceOverlays']),1)

    def test_parent_selection_accepts_only_original_or_exact_completed_form_update(self):
        with tempfile.TemporaryDirectory() as directory:
            home=Path(directory).resolve()
            with patch.object(M.P,'exists',return_value=False):
                self.assertEqual(M.select_parent(home)[:2],('jakh-demo-r19-live',M.BASE_R19))
            label='public-r20-live-'+'a'*12
            folder=home/label;folder.mkdir(mode=0o700)
            state={'committed':True,'source':M.FORM_SOURCE,'image':'sha256:'+'b'*64}
            (folder/'state.private.json').write_text(json.dumps(state))
            info={'Config':{'Labels':{'jakh.public-release':label}},'State':{'Running':True},'Image':state['image']}
            with patch.object(M.P,'exists',side_effect=lambda name:name=='jakh-demo-r20-live'),patch.object(M.R,'inspect',return_value=info):
                chosen=M.select_parent(home)
                self.assertEqual(chosen[:3],('jakh-demo-r20-live',state['image'],'jakh-demo-20261110-r20'))
                self.assertEqual(chosen[3],{**M.P.guard.VERSIONS,**M.FORM_VERSIONS})
                for field,value in (('committed',False),('source','c'*40),('image','sha256:'+'d'*64)):
                    (folder/'state.private.json').write_text(json.dumps({**state,field:value}))
                    with self.subTest(field=field),self.assertRaises(RuntimeError):M.select_parent(home)
                (folder/'state.private.json').write_text(json.dumps(state))
                info['State']['Running']=False
                with self.assertRaises(RuntimeError):M.select_parent(home)
                info['State']['Running']=True;folder.chmod(0o755)
                with self.assertRaises(RuntimeError):M.select_parent(home)

    def test_exact_completed_r21_parent_is_accepted_before_historical_r20(self):
        with tempfile.TemporaryDirectory() as directory:
            home=Path(directory).resolve();label='public-r21-live-'+'e'*12
            parent=home/label;parent.mkdir(mode=0o700)
            state={'committed':True,'source':M.NAV_SOURCE,'image':'sha256:'+'f'*64}
            (parent/'state.private.json').write_text(json.dumps(state))
            info={'Config':{'Labels':{'jakh.public-release':label}},'State':{'Running':True},'Image':state['image']}
            with patch.object(M.P,'exists',side_effect=lambda name:name=='jakh-demo-r21-live'),patch.object(M.R,'inspect',return_value=info):
                chosen=M.select_parent(home)
                self.assertEqual(chosen[0],'jakh-demo-r21-live')
                self.assertEqual(chosen[3]['jakh_core'],'20.0.2.26.0')
                self.assertEqual(chosen[3]['jakh_estimate'],'20.0.2.7.0')
                self.assertEqual(chosen[3]['jakh_operations'],'20.0.6.21.0')
                state['committed']=False;(parent/'state.private.json').write_text(json.dumps(state))
                with self.assertRaises(RuntimeError):M.select_parent(home)

    def test_overlay_inputs_are_only_the_five_reviewed_addons(self):
        self.assertEqual(len(M.FILES),34)
        self.assertEqual({Path(name).parts[1] for name in M.FILES},set(M.VERSIONS))
        self.assertFalse(any('/security/' in n or '/migrations/' in n for n in M.FILES))

    def test_compile_check_exercises_both_languages_without_business_writes(self):
        self.assertIn("('en_US','ar_001')",M.FORM_CHECK)
        self.assertIn('SET TRANSACTION READ ONLY',M.FORM_CHECK)
        self.assertNotIn('.sudo(',M.FORM_CHECK)
        self.assertNotIn('.write(',M.FORM_CHECK)

    def test_transport_pins_every_source_and_control_file(self):
        import re
        script=(ROOT/'deploy/release/run_public_form_navigation.sh').read_text()
        pins=re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^"]+)"',script)
        self.assertEqual(len(pins),47)
        for sha,path in pins:
            with self.subTest(path=path):self.assertEqual(hashlib.sha256(source_bytes(path)).hexdigest(),sha)
        self.assertIn('StandardOutput=journal',script)
        self.assertIn('--after-cursor',script)
        self.assertIn('if wait "$JAKH_FORM_WAIT_PID"; then',script)
        self.assertNotIn('--pipe',script)

    def test_transport_passes_the_validated_ref_to_a_syntactically_valid_remote_shell(self):
        import os,subprocess
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);capture=root/'capture.json'
            (root/'git').write_text('#!/bin/sh\nexit 0\n');(root/'git').chmod(0o755)
            (root/'gcloud').write_text('#!'+sys.executable+'\nimport json,sys,os\nopen(os.environ["JAKH_CAPTURE"],"w").write(json.dumps(sys.argv[1:]))\n');(root/'gcloud').chmod(0o755)
            ref='b'*40
            env={**os.environ,'PATH':str(root)+os.pathsep+os.environ['PATH'],'JAKH_CAPTURE':str(capture)}
            subprocess.run(['bash',str(ROOT/'deploy/release/run_public_form_navigation.sh'),ref],env=env,check=True)
            arguments=json.loads(capture.read_text());remote=arguments[arguments.index('--command')+1]
            self.assertIn('--source "'+ref+'"',remote)
            subprocess.run(['bash','-n'],input=remote,text=True,check=True)

    def test_remote_checksum_pipeline_actually_verifies_every_file(self):
        import os, re, subprocess
        script=(ROOT/'deploy/release/run_public_form_navigation.sh').read_text()
        begin=script.index('    printf "%s  %s\\n"')
        end=script.index('| sha256sum --check -',begin)+len('| sha256sum --check -')
        block=script[begin:end]
        expected=re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"',block)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for _, name in expected:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source_bytes(name))
            result=subprocess.run(['bash','-euo','pipefail','-c',block],
                                  env={**os.environ,'JAKH_FORM_TOOLS':str(root)},
                                  text=True,capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(len(result.stdout.splitlines()),len(expected))
        self.assertTrue(all(line.endswith(': OK') for line in result.stdout.splitlines()),result.stdout)

    def test_stale_index_recovery_requires_exact_canonical_action_scope(self):
        old={'2':[[10,'ir.actions.client',20]]}
        canonical={'2':[[10,'ir.actions.client',20],[11,'ir.actions.act_window',21]]}
        probe={'invalid_paths_before':3,'policy_unchanged':True,'rollback_verified':True}
        self.assertEqual(M.compare_menu_scopes(old,canonical,canonical,probe),1)
        for candidate in (old,{'2':canonical['2']+[[12,'ir.actions.client',22]]}):
            with self.assertRaises(RuntimeError):M.compare_menu_scopes(old,canonical,candidate,probe)

    def test_index_probe_does_not_allow_a_policy_change_or_missing_rollback(self):
        old={'2':[[10,'ir.actions.client',20]]}
        expanded={'2':old['2']+[[11,'ir.actions.act_window',21]]}
        for probe in ({'invalid_paths_before':0,'policy_unchanged':True,'rollback_verified':True},
                      {'invalid_paths_before':2,'policy_unchanged':False,'rollback_verified':True},
                      {'invalid_paths_before':2,'policy_unchanged':True,'rollback_verified':False}):
            with self.assertRaises(RuntimeError):M.compare_menu_scopes(old,expanded,expanded,probe)
        with self.assertRaises(RuntimeError):
            M.compare_menu_scopes(expanded,old,old,{'invalid_paths_before':2,'policy_unchanged':True,'rollback_verified':True})

    def test_canonical_probe_always_rolls_back_and_keeps_regular_snapshot_read_only(self):
        import ast
        code=M.canonical_menu_snapshot_code();tree=ast.parse(code)
        self.assertIn('SET TRANSACTION READ ONLY',M.MENU_SNAPSHOT)
        blocks=[n for n in ast.walk(tree) if isinstance(n,ast.Try)]
        self.assertTrue(blocks)
        self.assertIn('ROLLBACK TO SAVEPOINT jakh_menu_index_probe',ast.unparse(ast.Module(body=blocks[0].finalbody,type_ignores=[])))
        self.assertNotIn('.commit(',code)
        self.assertNotIn('.write(',code)

    def test_unverified_r22_is_refused_without_inspecting_or_adopting_it(self):
        with patch.object(M.P,'exists',side_effect=lambda name:name=='jakh-demo-r22-live'),patch.object(M.R,'inspect') as inspect:
            with self.assertRaisesRegex(RuntimeError,'R22 has no verified acceptance receipt'):
                M.select_parent(Path('/unneeded'))
            inspect.assert_not_called()
