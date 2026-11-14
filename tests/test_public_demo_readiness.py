import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'deploy/release'))
import update_public_demo_readiness as release
import update_public_form_navigation as base


class PublicDemoReadiness(unittest.TestCase):
    def test_exact_parent_complete_product_and_separate_demo_hook(self):
        code = '''import json,update_public_demo_readiness as r
r.configure()
u=r.B.I.M.U
print(json.dumps({'parent':r.B.I.M.PARENT_APP,'image':r.B.I.M.PARENT_IMAGE,'source':r.B.I.M.PARENT_SOURCE,
'files':u.FILES,'tools':u.TOOL_FILES,'versions':u.VERSIONS,'app':u.APP,'enrich':u.ENRICH_DEMO,
'hook':u.ENRICHMENT_HOOK.__name__,'rollback':u.ROLLBACK_PARENTS,'checks':u.AFTER_UPGRADE_CHECK}))'''
        r=json.loads(subprocess.check_output([sys.executable,'-B','-c',code],cwd=ROOT/'deploy/release',text=True))
        self.assertEqual(r['parent'],'jakh-demo-r29-live')
        self.assertEqual(r['image'],release.PARENT_IMAGE)
        self.assertEqual(r['source'],'9f571e7ec0cbecdcdff913309d14bc224881892e')
        self.assertEqual(r['app'],'jakh-demo-r30-live')
        self.assertEqual(r['rollback'],['jakh-demo-r29-live'])
        self.assertEqual(len(r['versions']),13)
        self.assertEqual(set(r['files']),set(release.candidate.FILES))
        self.assertEqual(set(r['tools']),set(release.TOOL_FILES))
        self.assertTrue(r['enrich'])
        self.assertEqual(r['hook'],'enrich_demo')
        for term in ('timesheet_wbs_sql_read_valid','settings.new','Native RTL','inspect_arch'):
            self.assertIn(term,r['checks'])

    def test_transport_checks_every_current_input_and_preserves_support_imports(self):
        script=(ROOT/'deploy/release/run_public_demo_readiness.sh').read_text()
        paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',script,re.M))
        hashes=dict((path,sha) for sha,path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"',script))
        self.assertEqual(paths,set(hashes))
        self.assertTrue(set(release.TOOL_FILES+release.candidate.FILES)<=paths)
        for path,sha in hashes.items():
            self.assertEqual(hashlib.sha256((ROOT/path).read_bytes()).hexdigest(),sha,path)
        self.assertIn('jakh-demo-readiness-',script)
        self.assertIn('--wait --collect',script)
        self.assertIn('--after-cursor',script)
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)
            for name in paths:
                p=target/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/name).read_bytes())
            result=subprocess.run([sys.executable,'-B',str(target/'deploy/release/update_public_demo_readiness.py'),'--help'],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('R30',result.stdout)

    def test_initializer_cannot_target_live_network_or_database(self):
        with patch.object(base.R,'run') as run:
            for kwargs in ({'database':'jakh_probe_customer'},
                           {'database':'jakh_prod','socket_dir':'/isolated'},
                           {'database':'jakh_probe_customer','socket_dir':'/isolated','code':'pass'}):
                with self.assertRaises(RuntimeError):
                    base.cli('image','config','data',initialize=('base',),**kwargs)
            run.assert_not_called()

    def test_probe_compiles_and_checks_visual_placeholders_and_all_demo_phases(self):
        for enroll in (True,False):
            code=release.probe_code(enroll=enroll)
            compile(code,'<fresh customer acceptance>','exec')
            self.assertIn('generated_placeholder_records_disabled=True',code)
            self.assertIn("get_view(view_type=kind)",code)
        self.assertEqual(len(release.PHASES),6)
        self.assertIn('run_operations',release.PHASES)

    def test_customer_probe_refuses_nonisolated_or_wrong_attempt(self):
        with tempfile.TemporaryDirectory() as folder:
            info={'Config':{'Labels':{'jakh.form-navigation':'other'}},'HostConfig':{'NetworkMode':'bridge'}}
            with patch.object(base.R,'WORK',Path(folder)),patch.object(base.R,'inspect',return_value=info),patch.object(base.R,'run') as run:
                with self.assertRaises(RuntimeError):
                    release.fresh_customer_probe('live','user','config',Path(folder)/'data',Path(folder)/'socket')
                run.assert_not_called()

    def test_tool_overlay_is_recorded_and_manifest_can_be_read_back(self):
        names=('addons/jakh_branding/__manifest__.py',)
        tools=('scripts/customer_product.py',)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);runtime=root/'runtime';runtime.mkdir()
            target=root/'image';(target/'scripts').mkdir(parents=True)
            parent=runtime/names[0];parent.parent.mkdir(parents=True);parent.write_text('parent')
            (runtime/'runtime-manifest.json').write_text(json.dumps({'files':[{'path':names[0],'bytes':6,'sha256':hashlib.sha256(b'parent').hexdigest()}]}))
            fake=types.SimpleNamespace(verify_runtime=lambda p:None,root_module_names=lambda p:set(),transform_python=lambda raw,*a:(raw,False))
            def run(*args,**kwargs):
                if args[:2]==('docker','build'):
                    context=Path(args[-1]);dockerfile=(context/'Dockerfile').read_text()
                    self.assertIn('COPY --chown=101:101 scripts/customer_product.py /opt/jakh/scripts/customer_product.py',dockerfile)
                    (runtime/names[0]).write_bytes((context/names[0]).read_bytes())
                    (target/tools[0]).write_bytes((context/tools[0]).read_bytes())
                    overlay=(context/'overlay.py').read_text().replace("Path('/opt/jakh-runtime')",'Path('+repr(str(runtime))+')')
                    program=(context/'tools_overlay.py').read_text().replace("Path('/opt/jakh')",'Path('+repr(str(target))+')').replace("Path('/opt/jakh/scripts/tool-overlay-manifest.json')",'Path('+repr(str(target/'scripts/tool-overlay-manifest.json'))+')')
                    with patch.dict(sys.modules,{'build_framework_fork':fake}),patch.object(sys,'argv',['overlay.py','apply']):
                        exec(compile(overlay,'<runtime overlay>','exec'),{})
                        exec(compile(program,'<tools overlay>','exec'),{})
                if args[:3]==('docker','image','inspect'):return ('sha256:'+'b'*64+'\n').encode()
                return b''
            with patch.object(base,'FILES',names),patch.object(base,'TOOL_FILES',tools),patch.object(base,'ADDED_FILES',()),patch.object(base.R,'run',side_effect=run):
                _,hashes=base.build_overlay(ROOT,root,'a'*40)
            self.assertEqual(set(hashes),set(names+tools))
            manifest=json.loads((target/'scripts/tool-overlay-manifest.json').read_text())
            self.assertEqual(manifest['source_commit'],'a'*40)
            self.assertEqual(set(manifest['files']),set(tools))
            self.assertEqual(manifest['files'][tools[0]]['sha256'],hashlib.sha256((target/tools[0]).read_bytes()).hexdigest())


if __name__=='__main__':
    unittest.main()
