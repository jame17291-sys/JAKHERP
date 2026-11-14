"""R32 is live from its reviewed commit: its recipe reused R31's gates on the exact R31.

The recipe is checked against that commit's bytes, never later source (R33 and on).
"""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT=Path(__file__).resolve().parents[1]
R32_SOURCE='e3eb49c41696c723445b196ea2a4fc66345f1498'
sys.path.insert(0,str(ROOT/'deploy/release'))
sys.path.insert(0,str(ROOT/'deploy/cleanup'))
import retire_r31_rehearsals as cleanup
import update_public_demo_coverage as r31
import update_public_search_icons as release


def r32_bytes(path):
    return subprocess.check_output(['git','show',R32_SOURCE+':'+path],cwd=ROOT)


def configured():
    code="""import json,update_public_search_icons as r
r.configure();m=r.C.D.B.I.M;u=m.U
print(json.dumps({'parent':m.PARENT_APP,'image':m.PARENT_IMAGE,'source':m.PARENT_SOURCE,'directory':m.PARENT_DIRECTORY,
'release':m.PARENT_RELEASE,'parent_versions':m.PARENT_VERSIONS,'rollback':u.ROLLBACK_PARENTS,'app':u.APP,'target':u.RELEASE,
'prefix':u.RELEASE_DIR_PREFIX,'files':u.FILES,'added':u.ADDED_FILES,'tools':u.TOOL_FILES,'versions':u.VERSIONS,
'enrich':u.ENRICH_DEMO,'hook':u.ENRICHMENT_HOOK.__module__+'.'+u.ENRICHMENT_HOOK.__name__,
'select':u.select_parent.__module__,'checks':u.AFTER_UPGRADE_CHECK}))"""
    return json.loads(subprocess.check_output([sys.executable,'-B','-c',code],cwd=ROOT/'deploy/release',text=True))


class PublicSearchIcons(unittest.TestCase):
    def test_exact_live_r31_parent_and_minimal_delta(self):
        r=configured()
        # The same live identity the owner-run R31 cleanup verified on the VM.
        self.assertEqual(r['parent'],cleanup.LIVE)
        self.assertEqual(r['directory'],cleanup.LIVE_DIRECTORY)
        self.assertEqual(r['source'],cleanup.LIVE_SOURCE)
        self.assertEqual(release.PARENT_IMAGE_PREFIX,cleanup.LIVE_IMAGE_PREFIX)
        self.assertIsNone(r['image'],'The full R31 image is adopted only on the VM')
        self.assertEqual(r['release'],'jakh-demo-20261114-r31')
        self.assertEqual(r['rollback'],['jakh-demo-r31-live'])
        self.assertEqual((r['app'],r['target'],r['prefix']),('jakh-demo-r32-live','jakh-demo-20261114-r32','public-r32-live-'))
        self.assertEqual(r['files'],list(release.FILES))
        self.assertEqual(r['added'],[])
        self.assertEqual(r['select'],'update_public_search_icons')
        # Only jakh_core changes version; every other R31 version is retained.
        self.assertEqual(len(r['versions']),13)
        self.assertEqual({k:v for k,v in r['versions'].items() if r['parent_versions'][k]!=v},{'jakh_core':'20.0.2.30.1'})
        for name,version in r['versions'].items():
            self.assertEqual(ast.literal_eval(r32_bytes('addons/'+name+'/__manifest__.py').decode())['version'],version)
        # The deployed runtime delta from R31 was exactly the overlaid files.
        paths=subprocess.check_output(['git','diff','--name-only',release.PARENT_SOURCE,R32_SOURCE,'--','addons'],cwd=ROOT,text=True).splitlines()
        self.assertEqual({p for p in paths if '/tests/' not in p},set(release.FILES))

    def test_tree_recipe_is_the_deployed_r32_recipe(self):
        for path in ('deploy/release/update_public_search_icons.py','deploy/release/run_public_search_icons.sh'):
            self.assertEqual((ROOT/path).read_bytes(),r32_bytes(path),path)

    def test_r31_gates_and_bundle_check_are_retained(self):
        r=configured()
        self.assertIs(r['enrich'],True)
        self.assertEqual(r['hook'],'update_public_demo_coverage.enrich_demo')
        self.assertEqual(r['tools'],list(r31.TOOL_FILES))
        checks=r['checks']
        for term in ('timesheet_wbs_sql_read_valid','settings.new','Native RTL','inspect_arch','R31_ACCEPTANCE_JSON:'):
            self.assertIn(term,checks)
        self.assertEqual(checks.count("print('ERP_REVIEW_JSON:'"),1)
        for term in ("'web.assets_web'",'rtl=rtl','withAppIcons','.jakh-command-app','env.cr.rollback()'):
            self.assertIn(term,checks.split('R31_ACCEPTANCE_JSON:',1)[1])
        self.assertTrue(checks.rstrip().endswith("'search_icons':search_icons},sort_keys=True))"))

    def test_parent_image_is_adopted_only_from_exact_r31_prefix(self):
        M=release.C.D.B.I.M
        full=release.PARENT_IMAGE_PREFIX+'0'*(71-len(release.PARENT_IMAGE_PREFIX))
        for image,exists in ((full,False),('sha256:'+'1'*64,True),(release.PARENT_IMAGE_PREFIX,True)):
            with self.subTest(image=image),mock.patch.object(M,'PARENT_IMAGE',None),\
                    mock.patch.object(M.U.P,'exists',return_value=exists),\
                    mock.patch.object(M.U.R,'inspect',return_value={'Image':image}),\
                    mock.patch.object(M,'select_parent') as inherited:
                with self.assertRaisesRegex(RuntimeError,'Exact accepted R31 parent'):
                    release.select_parent(Path('/nonexistent'))
                inherited.assert_not_called()
                self.assertIsNone(M.PARENT_IMAGE)
        with mock.patch.object(M,'PARENT_IMAGE',None),mock.patch.object(M.U.P,'exists',return_value=True),\
                mock.patch.object(M.U.R,'inspect',return_value={'Image':full}),\
                mock.patch.object(M,'select_parent',side_effect=lambda home:(M.PARENT_IMAGE,home)) as inherited:
            # The inherited exact check then compares container, state and receipt to this ID.
            self.assertEqual(release.select_parent(Path('/home')),(full,Path('/home')))
            inherited.assert_called_once()

    def test_transport_is_complete_hashed_and_independent_of_laptop(self):
        script=(ROOT/'deploy/release/run_public_search_icons.sh').read_text()
        paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',script,re.M))
        hashes={path:sha for sha,path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"',script)}
        self.assertEqual(paths,set(hashes))
        self.assertTrue(set(release.FILES+r31.TOOL_FILES)<=paths)
        r31_paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',(ROOT/'deploy/release/run_public_demo_coverage.sh').read_text(),re.M))
        self.assertEqual(paths-r31_paths,{*release.FILES[1:],'deploy/release/update_public_search_icons.py'})
        self.assertTrue(r31_paths<=paths,'Nothing R31 shipped is dropped')
        for path,sha in hashes.items():
            self.assertEqual(hashlib.sha256(r32_bytes(path)).hexdigest(),sha,path)
        self.assertIn('JAKH_FORM_UNIT="jakh-search-icons-',script)
        self.assertIn('--wait --collect',script)
        self.assertIn('deploy/release/update_public_search_icons.py" \\\n      --source',script)
        self.assertNotIn('/Users/',script)
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)
            for name in paths:
                p=target/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(r32_bytes(name))
            r=subprocess.run([sys.executable,'-B',str(target/'deploy/release/update_public_search_icons.py'),'--help'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertIn('R32',r.stdout)


if __name__=='__main__':
    unittest.main()
