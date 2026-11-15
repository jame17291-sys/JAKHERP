"""R37 carries the consultant and supplier portal corrections on the exact accepted R36."""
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
sys.path.insert(0,str(ROOT/'deploy/release'))
import update_public_demo_coverage as r31
import update_public_portals_review as release

UPDATER='deploy/release/update_public_portals_review.py'
# Once committed, R37 is checked against its own release commit (the last one to change
# its controller), so later releases built in the same tree never alter its evidence.
R37_SOURCE=subprocess.check_output(['git','log','-1','--format=%H','--',UPDATER],cwd=ROOT,text=True).strip()
if R37_SOURCE and subprocess.run(['git','diff','--quiet',R37_SOURCE,'--',UPDATER],cwd=ROOT).returncode:
    R37_SOURCE=''  # The controller is being edited: check the working tree until it is committed.


def r37_bytes(path):
    if R37_SOURCE:
        return subprocess.check_output(['git','show',R37_SOURCE+':'+path],cwd=ROOT)
    return (ROOT/path).read_bytes()


def configured():
    code="""import json,update_public_portals_review as r
r.configure();m=r.R36.R35.R34.T.S.C.D.B.I.M;u=m.U
print(json.dumps({'parent':m.PARENT_APP,'image':m.PARENT_IMAGE,'source':m.PARENT_SOURCE,'directory':m.PARENT_DIRECTORY,
'release':m.PARENT_RELEASE,'parent_versions':m.PARENT_VERSIONS,'rollback':u.ROLLBACK_PARENTS,'app':u.APP,'target':u.RELEASE,
'prefix':u.RELEASE_DIR_PREFIX,'archive':u.CONTROL_ARCHIVE,'files':u.FILES,'added':u.ADDED_FILES,'tools':u.TOOL_FILES,'versions':u.VERSIONS,
'enrich':u.ENRICH_DEMO,'hook':u.ENRICHMENT_HOOK.__module__+'.'+u.ENRICHMENT_HOOK.__name__,
'select':u.select_parent.__module__+'.'+u.select_parent.__name__,'checks':u.AFTER_UPGRADE_CHECK,
'compact':getattr(u.build_overlay,'compact_overlay',False)}))"""
    return json.loads(subprocess.check_output([sys.executable,'-B','-c',code],cwd=ROOT/'deploy/release',text=True))


BUILD = r'''
import json,shutil,sys
from pathlib import Path
sys.path.insert(0,'deploy/release')
import update_public_portals_review as r
r.configure()
U=r.R36.R35.R34.T.S.C.D.B.I.M.U
work=Path(sys.argv[1])
U.BASE='sha256:'+'b'*64
def run(*args,**kwargs):
    args=tuple(str(a) for a in args)
    if args[:3]==('docker','image','inspect') and '{{len .RootFS.Layers}}' in args:
        return str(457 if args[-1]==U.BASE else 459).encode()
    if args[:3]==('docker','image','inspect'):return ('sha256:'+'a'*64).encode()
    if args[:2]==('docker','build'):shutil.copytree(args[-1],work/'context')
    return b''
U.R.run=run
release=work/'public-r37-live-0123456789ab';release.mkdir()
U.build_overlay(Path('.').resolve(),release,'c'*40)
print(json.dumps({'files':list(U.FILES)}))
'''


class PublicPortalsReview(unittest.TestCase):
    def test_exact_r36_parent_and_minimal_delta(self):
        r=configured()
        r36=subprocess.check_output(['git','log','-1','--format=%H','--','deploy/release/update_public_apps_cleanup.py'],cwd=ROOT,text=True).strip()
        self.assertEqual(r['source'],r36,'R37 must follow the reviewed R36 release commit')
        self.assertEqual((r['parent'],r['rollback'],r['release']),('jakh-demo-r36-live',['jakh-demo-r36-live'],'jakh-demo-20261115-r36'))
        self.assertIsNone(r['image']);self.assertIsNone(r['directory'])
        self.assertEqual(r['select'],'update_public_portals_review.select_parent')
        self.assertEqual((r['app'],r['target'],r['prefix'],r['archive']),
                         ('jakh-demo-r37-live','jakh-demo-20261115-r37','public-r37-live-','r37-control.tar.gz'))
        self.assertEqual(r['files'],list(release.FILES));self.assertEqual(r['added'],[])
        self.assertEqual({k:v for k,v in r['versions'].items() if r['parent_versions'][k]!=v},{'jakh_portal':'20.0.3.0.3'})
        self.assertEqual((r['parent_versions']['jakh_branding'],r['parent_versions']['jakh_meeting']),('20.0.1.20.0','20.0.1.0.2'))
        for name,version in r['versions'].items():
            self.assertEqual(ast.literal_eval(r37_bytes('addons/'+name+'/__manifest__.py').decode())['version'],version)
        if R37_SOURCE:
            paths=subprocess.check_output(['git','diff','--name-only',r['source'],R37_SOURCE,'--','addons'],cwd=ROOT,text=True).splitlines()
        else:
            paths=subprocess.check_output(['git','diff','--name-only',r['source'],'--','addons'],cwd=ROOT,text=True).splitlines()
            paths+=subprocess.check_output(['git','ls-files','--others','--exclude-standard','--','addons'],cwd=ROOT,text=True).splitlines()
        self.assertEqual({p for p in paths if '/tests/' not in p},set(release.FILES))
        for path in release.FILES:
            self.assertFalse('/models/' in path or path.endswith('.csv') or '/migrations/' in path or '/security/' in path,
                             'R37 changes no model, access rule or migration: '+path)

    def test_builds_in_two_layers_like_r35(self):
        # Live R34 has 453 image layers; R37 must inherit R35's compact two-layer build.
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
        M=release.R36.R35.R34.T.S.C.D.B.I.M
        good={'Image':'sha256:'+'4'*64,'Config':{'Labels':{'jakh.public-release':'public-r36-live-0123456789ab'}}}
        bad_label={'Image':good['Image'],'Config':{'Labels':{'jakh.public-release':'public-r35-live-0123456789ab'}}}
        bad_image={'Image':'sha256:short','Config':good['Config']}
        for info,exists in ((good,False),(bad_label,True),(bad_image,True)):
            with self.subTest(info=info,exists=exists),mock.patch.object(M,'PARENT_IMAGE',None),mock.patch.object(M,'PARENT_DIRECTORY',None),\
                    mock.patch.object(M.U.P,'exists',return_value=exists),mock.patch.object(M.U.R,'inspect',return_value=info),\
                    mock.patch.object(M,'select_parent') as inherited:
                with self.assertRaisesRegex(RuntimeError,'Exact accepted R36 parent'):
                    release.select_parent(Path('/nonexistent'))
                inherited.assert_not_called()
        with mock.patch.object(M,'PARENT_IMAGE',None),mock.patch.object(M,'PARENT_DIRECTORY',None),\
                mock.patch.object(M.U.P,'exists',return_value=True),mock.patch.object(M.U.R,'inspect',return_value=good),\
                mock.patch.object(M,'select_parent',side_effect=lambda home:(M.PARENT_IMAGE,M.PARENT_DIRECTORY)) as inherited:
            self.assertEqual(release.select_parent(Path('/home')),(good['Image'],'public-r36-live-0123456789ab'))
            inherited.assert_called_once()

    def test_inherited_gates_and_portal_check(self):
        r=configured()
        self.assertIs(r['enrich'],True);self.assertEqual(r['hook'],'update_public_demo_coverage.enrich_demo')
        self.assertEqual(r['tools'],list(r31.TOOL_FILES))
        checks=r['checks']
        for term in ('R31_ACCEPTANCE_JSON:','R32_ACCEPTANCE_JSON:','R33_ACCEPTANCE_JSON:','R34_ACCEPTANCE_JSON:','R35_ACCEPTANCE_JSON:',
                     'R36_ACCEPTANCE_JSON:','Public demo must still refuse live recording','Paid vendor placeholders are listed'):
            self.assertIn(term,checks)
        self.assertEqual(checks.count("print('ERP_REVIEW_JSON:'"),1)
        added=checks.split('R36_ACCEPTANCE_JSON:',1)[1]
        for term in ('t-if="can_apply"','لم تُقبل الملفات','web.assets_frontend','break-word','rtl=rtl','env.cr.rollback()',
                     "'apps_page':apps_page","'recording_settings':recording_settings"):
            self.assertIn(term,added)
        compile(added.split('\n',1)[1],'r37-check','exec')

    def test_transport_is_complete_hashed_and_independent_of_laptop(self):
        script=r37_bytes('deploy/release/run_public_portals_review.sh').decode()
        paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',script,re.M))
        hashes={path:sha for sha,path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"',script)}
        self.assertEqual(paths,set(hashes))
        r36_paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',(ROOT/'deploy/release/run_public_apps_cleanup.sh').read_text(),re.M))
        self.assertTrue(r36_paths<=paths,'Nothing R36 ships is dropped')
        self.assertEqual(paths-r36_paths,{'addons/jakh_portal/views/portal_templates.xml',UPDATER})
        self.assertTrue(set(release.FILES)<=paths)
        for path,sha in hashes.items():
            self.assertEqual(hashlib.sha256(r37_bytes(path)).hexdigest(),sha,path)
        for term in ('JAKH_FORM_UNIT="jakh-portals-','--wait --collect',UPDATER+'" \\\n      --source','Portals update service:',
                     'Expected the full reviewed R37 portals update commit.'):
            self.assertIn(term,script)
        self.assertNotIn('/Users/',script)
        self.assertEqual(subprocess.run(['bash','-n'],input=script,text=True).returncode,0)
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)
            for name in paths:
                p=target/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(r37_bytes(name))
            r=subprocess.run([sys.executable,'-B',str(target/UPDATER),'--help'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr);self.assertIn('R37',r.stdout)


if __name__=='__main__':
    unittest.main()
