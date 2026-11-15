"""R36 makes the Apps page read-only and vendor-free on the exact accepted R35."""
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

from lxml import etree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'deploy/release'))
import update_public_demo_coverage as r31
import update_public_apps_cleanup as release

UPDATER='deploy/release/update_public_apps_cleanup.py'
# Once committed, R36 is checked against its own release commit (the last one to change
# its controller), so later releases built in the same tree never alter its evidence.
R36_SOURCE=subprocess.check_output(['git','log','-1','--format=%H','--',UPDATER],cwd=ROOT,text=True).strip()
if R36_SOURCE and subprocess.run(['git','diff','--quiet',R36_SOURCE,'--',UPDATER],cwd=ROOT).returncode:
    R36_SOURCE=''  # The controller is being edited: check the working tree until it is committed.


def r36_bytes(path):
    if R36_SOURCE:
        return subprocess.check_output(['git','show',R36_SOURCE+':'+path],cwd=ROOT)
    return (ROOT/path).read_bytes()


def configured():
    code="""import json,update_public_apps_cleanup as r
r.configure();m=r.R35.R34.T.S.C.D.B.I.M;u=m.U
print(json.dumps({'parent':m.PARENT_APP,'image':m.PARENT_IMAGE,'source':m.PARENT_SOURCE,'directory':m.PARENT_DIRECTORY,
'release':m.PARENT_RELEASE,'parent_versions':m.PARENT_VERSIONS,'rollback':u.ROLLBACK_PARENTS,'app':u.APP,'target':u.RELEASE,
'prefix':u.RELEASE_DIR_PREFIX,'files':u.FILES,'added':u.ADDED_FILES,'tools':u.TOOL_FILES,'versions':u.VERSIONS,
'enrich':u.ENRICH_DEMO,'hook':u.ENRICHMENT_HOOK.__module__+'.'+u.ENRICHMENT_HOOK.__name__,
'select':u.select_parent.__module__+'.'+u.select_parent.__name__,'checks':u.AFTER_UPGRADE_CHECK,
'compact':getattr(u.build_overlay,'compact_overlay',False)}))"""
    return json.loads(subprocess.check_output([sys.executable,'-B','-c',code],cwd=ROOT/'deploy/release',text=True))


BUILD = r'''
import json,shutil,sys
from pathlib import Path
sys.path.insert(0,'deploy/release')
import update_public_apps_cleanup as r
r.configure()
U=r.R35.R34.T.S.C.D.B.I.M.U
work=Path(sys.argv[1])
U.BASE='sha256:'+'b'*64
def run(*args,**kwargs):
    args=tuple(str(a) for a in args)
    if args[:3]==('docker','image','inspect') and '{{len .RootFS.Layers}}' in args:
        return str(455 if args[-1]==U.BASE else 457).encode()
    if args[:3]==('docker','image','inspect'):return ('sha256:'+'a'*64).encode()
    if args[:2]==('docker','build'):shutil.copytree(args[-1],work/'context')
    return b''
U.R.run=run
release=work/'public-r36-live-0123456789ab';release.mkdir()
U.build_overlay(Path('.').resolve(),release,'c'*40)
print(json.dumps({'files':list(U.FILES)}))
'''


class PublicAppsCleanup(unittest.TestCase):
    def test_exact_r35_parent_and_minimal_delta(self):
        r=configured()
        r35=subprocess.check_output(['git','log','-1','--format=%H','--','deploy/release/update_public_recording_settings.py'],cwd=ROOT,text=True).strip()
        self.assertEqual(r['source'],r35,'R36 must follow the reviewed R35 release commit')
        self.assertEqual((r['parent'],r['rollback'],r['release']),('jakh-demo-r35-live',['jakh-demo-r35-live'],'jakh-demo-20261115-r35'))
        self.assertIsNone(r['image']);self.assertIsNone(r['directory'])
        self.assertEqual(r['select'],'update_public_apps_cleanup.select_parent')
        self.assertEqual((r['app'],r['target'],r['prefix']),('jakh-demo-r36-live','jakh-demo-20261115-r36','public-r36-live-'))
        self.assertEqual(r['files'],list(release.FILES));self.assertEqual(r['added'],list(release.NEW_FILES))
        self.assertEqual({k:v for k,v in r['versions'].items() if r['parent_versions'][k]!=v},{'jakh_branding':'20.0.1.20.0'})
        self.assertEqual(r['parent_versions']['jakh_meeting'],'20.0.1.0.2')
        for name,version in r['versions'].items():
            self.assertEqual(ast.literal_eval(r36_bytes('addons/'+name+'/__manifest__.py').decode())['version'],version)
        if R36_SOURCE:
            paths=subprocess.check_output(['git','diff','--name-only',r['source'],R36_SOURCE,'--','addons'],cwd=ROOT,text=True).splitlines()
        else:
            paths=subprocess.check_output(['git','diff','--name-only',r['source'],'--','addons'],cwd=ROOT,text=True).splitlines()
            paths+=subprocess.check_output(['git','ls-files','--others','--exclude-standard','--','addons'],cwd=ROOT,text=True).splitlines()
        self.assertEqual({p for p in paths if '/tests/' not in p},set(release.FILES))

    def test_builds_in_two_layers_like_r35(self):
        # Live R34 has 453 image layers; a per-file R36 build on R35 (455) would pass the
        # overlayfs mount limit, so R36 must inherit R35's compact two-layer build.
        import compact_overlay
        self.assertIs(configured()['compact'],True)
        with tempfile.TemporaryDirectory() as directory:
            work=Path(directory)
            out=subprocess.check_output([sys.executable,'-B','-c',BUILD,str(work)],cwd=ROOT,text=True)
            files=json.loads(out.strip().splitlines()[-1])['files']
            dockerfile=(work/'context/Dockerfile').read_text().splitlines()
            self.assertEqual(dockerfile[1:],['USER root','COPY . /opt/jakh-overlay-stage/',
                                             'RUN python -B /opt/jakh-overlay-stage/compact_overlay_steps.py','USER 101:101'])
            _,steps=compact_overlay.parse((work/'context/Dockerfile.per-file').read_text())
            self.assertEqual([s for s in steps if s[0]=='copy' and s[2].startswith('/opt/jakh-runtime/')],
                             [['copy',n,'/opt/jakh-runtime/'+n,101] for n in files])
            self.assertEqual(files,list(release.FILES))

    def test_parent_identity_is_adopted_only_to_compare(self):
        M=release.R35.R34.T.S.C.D.B.I.M
        good={'Image':'sha256:'+'3'*64,'Config':{'Labels':{'jakh.public-release':'public-r35-live-0123456789ab'}}}
        bad_label={'Image':good['Image'],'Config':{'Labels':{'jakh.public-release':'public-r34-live-b2878fd6fc45'}}}
        bad_image={'Image':'sha256:short','Config':good['Config']}
        for info,exists in ((good,False),(bad_label,True),(bad_image,True)):
            with self.subTest(info=info,exists=exists),mock.patch.object(M,'PARENT_IMAGE',None),mock.patch.object(M,'PARENT_DIRECTORY',None),\
                    mock.patch.object(M.U.P,'exists',return_value=exists),mock.patch.object(M.U.R,'inspect',return_value=info),\
                    mock.patch.object(M,'select_parent') as inherited:
                with self.assertRaisesRegex(RuntimeError,'Exact accepted R35 parent'):
                    release.select_parent(Path('/nonexistent'))
                inherited.assert_not_called()
        with mock.patch.object(M,'PARENT_IMAGE',None),mock.patch.object(M,'PARENT_DIRECTORY',None),\
                mock.patch.object(M.U.P,'exists',return_value=True),mock.patch.object(M.U.R,'inspect',return_value=good),\
                mock.patch.object(M,'select_parent',side_effect=lambda home:(M.PARENT_IMAGE,M.PARENT_DIRECTORY)) as inherited:
            self.assertEqual(release.select_parent(Path('/home')),(good['Image'],'public-r35-live-0123456789ab'))
            inherited.assert_called_once()

    def test_inherited_gates_and_apps_page_check(self):
        r=configured()
        self.assertIs(r['enrich'],True);self.assertEqual(r['hook'],'update_public_demo_coverage.enrich_demo')
        self.assertEqual(r['tools'],list(r31.TOOL_FILES))
        checks=r['checks']
        for term in ('R31_ACCEPTANCE_JSON:','R32_ACCEPTANCE_JSON:','R33_ACCEPTANCE_JSON:','R34_ACCEPTANCE_JSON:','R35_ACCEPTANCE_JSON:',
                     'Activity menu shows vendor artwork','Public demo must still refuse live recording'):
            self.assertIn(term,checks)
        self.assertEqual(checks.count("print('ERP_REVIEW_JSON:'"),1)
        added=checks.split('R35_ACCEPTANCE_JSON:',1)[1]
        for term in ("[('to_buy', '=', False)]",'button_immediate_install','odoo.com','description_html','name="author"','env.cr.rollback()'):
            self.assertIn(term,added)

    def test_view_file_removes_vendor_promotion_and_module_buttons(self):
        tree=etree.parse(str(ROOT/'addons/jakh_branding/views/apps_cleanup_views.xml'))
        exprs={x.get('expr') for x in tree.iter('xpath')}
        for expr in ("//footer/button[@name='button_immediate_install']","//footer/a[contains(@href, 'odoo.com')]",
                     "//button[@name='button_immediate_upgrade']","//button[@name='button_uninstall_wizard']",
                     "//field[@name='description_html']","//header"):
            self.assertIn(expr,exprs)
        domain=tree.xpath("//record[@id='base.open_module_tree']/field[@name='domain']")[0].text
        self.assertEqual(domain,"[('to_buy', '=', False)]")

    def test_transport_is_complete_hashed_and_independent_of_laptop(self):
        script=r36_bytes('deploy/release/run_public_apps_cleanup.sh').decode()
        paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',script,re.M))
        hashes={path:sha for sha,path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"',script)}
        self.assertEqual(paths,set(hashes))
        r35_paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',(ROOT/'deploy/release/run_public_recording_settings.sh').read_text(),re.M))
        self.assertTrue(r35_paths<=paths,'Nothing R35 ships is dropped')
        self.assertEqual(paths-r35_paths,set(release.NEW_FILES)|{UPDATER})
        for path,sha in hashes.items():
            self.assertEqual(hashlib.sha256(r36_bytes(path)).hexdigest(),sha,path)
        for term in ('JAKH_FORM_UNIT="jakh-apps-page-','--wait --collect',UPDATER+'" \\\n      --source','Apps page update service:'):
            self.assertIn(term,script)
        self.assertNotIn('/Users/',script)
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)
            for name in paths:
                p=target/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(r36_bytes(name))
            r=subprocess.run([sys.executable,'-B',str(target/UPDATER),'--help'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr);self.assertIn('R36',r.stdout)


if __name__=='__main__':
    unittest.main()
