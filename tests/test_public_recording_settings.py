"""Owner release changes recording presentation only and preserves exact-parent rehearsal gates."""
import ast,hashlib,json,re,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
UPDATER='deploy/release/update_public_recording_settings.py'
R34_EVIDENCE=ROOT/'handover/app-icons-r34-2026-11-15/live-result-summary.json'
# Once committed, R35 is checked against its own release commit (the last one to change
# its controller), so later releases built in the same tree never alter its evidence.
R35_SOURCE=subprocess.check_output(['git','log','-1','--format=%H','--',UPDATER],cwd=ROOT,text=True).strip()
if R35_SOURCE and subprocess.run(['git','diff','--quiet',R35_SOURCE,'--',UPDATER],cwd=ROOT).returncode:
    R35_SOURCE=''  # The controller is being edited: check the working tree until it is committed.


def r35_bytes(path):
    if R35_SOURCE:
        return subprocess.check_output(['git','show',R35_SOURCE+':'+path],cwd=ROOT)
    return (ROOT/path).read_bytes()


def configured():
    code="""
import sys,json
sys.path.insert(0,'deploy/release')
import update_public_recording_settings as r
r.configure();m=r.R34.T.S.C.D.B.I.M;u=m.U
print(json.dumps({'parent':m.PARENT_APP,'image':m.PARENT_IMAGE,'source':m.PARENT_SOURCE,'directory':m.PARENT_DIRECTORY,'release':m.PARENT_RELEASE,
'rollback':u.ROLLBACK_PARENTS,'files':u.FILES,'added':u.ADDED_FILES,'versions':u.VERSIONS,'parent_versions':m.PARENT_VERSIONS,'app':u.APP,
'enrich':u.ENRICHMENT_HOOK.__module__,'check':u.AFTER_UPGRADE_CHECK,'select':u.select_parent.__module__,
'compact':getattr(u.build_overlay,'compact_overlay',False)}))
"""
    return json.loads(subprocess.check_output([sys.executable,'-B','-c',code],cwd=ROOT,text=True))


class RecordingSettingsRelease(unittest.TestCase):
    def test_configuration_preserves_r34_gates_and_only_changes_meeting(self):
        data=configured()
        evidence=json.loads(R34_EVIDENCE.read_text())['receipt']
        self.assertIs(evidence['passed'],True)
        self.assertEqual((data['image'],data['source'],data['release']),(evidence['image'],evidence['source'],evidence['release']))
        self.assertEqual((data['parent'],data['directory'],data['rollback']),('jakh-demo-r34-live','public-r34-live-b2878fd6fc45',['jakh-demo-r34-live']))
        self.assertEqual(data['app'],'jakh-demo-r35-live')
        self.assertTrue(all(p.startswith('addons/jakh_meeting/') for p in data['files']))
        self.assertEqual(data['added'],['addons/jakh_meeting/static/src/settings.scss'])
        self.assertEqual({k:v for k,v in data['versions'].items() if data['parent_versions'][k]!=v},{'jakh_meeting':'20.0.1.0.2'})
        self.assertEqual(data['parent_versions']['jakh_branding'],'20.0.1.19.0')
        self.assertEqual(data['enrich'],'update_public_demo_coverage')
        for term in ('Module list icons were not refreshed','Activity menu shows vendor artwork','R34_ACCEPTANCE_JSON:',
                     'Public demo must still refuse live recording'):
            self.assertIn(term,data['check'])
        self.assertEqual(data['check'].count("print('ERP_REVIEW_JSON:'"),1)
        self.assertEqual(data['select'],'update_public_erp_review','Inherited exact image/state/receipt check')
        self.assertIs(data['compact'],True,'R34 has 453 image layers: R35 must build in two layers')
        # The runtime delta from live R34 is exactly the overlaid files.
        if R35_SOURCE:
            paths=subprocess.check_output(['git','diff','--name-only',data['source'],R35_SOURCE,'--','addons'],cwd=ROOT,text=True).splitlines()
        else:
            paths=subprocess.check_output(['git','diff','--name-only',data['source'],'--','addons'],cwd=ROOT,text=True).splitlines()
            paths+=subprocess.check_output(['git','ls-files','--others','--exclude-standard','--','addons'],cwd=ROOT,text=True).splitlines()
        self.assertEqual({p for p in paths if '/tests/' not in p},set(data['files']))
    def test_runner_bundle_checksum_inventory(self):
        script=r35_bytes('deploy/release/run_public_recording_settings.sh').decode()
        paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',script,re.M))
        hashes=dict((path,sha) for sha,path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"',script))
        self.assertEqual(paths,set(hashes))
        r34_paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',(ROOT/'deploy/release/run_public_app_icons.sh').read_text(),re.M))
        self.assertTrue(r34_paths<=paths,'Nothing the deployed R34 shipped is dropped')
        for path,sha in hashes.items():
            self.assertEqual(hashlib.sha256(r35_bytes(path)).hexdigest(),sha,path)
        subprocess.run(['bash','-n','deploy/release/run_public_recording_settings.sh'],cwd=ROOT,check=True)
        self.assertIn('jakh-recording-settings-',script);self.assertIn('systemd-run --wait --collect',script)
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)
            for name in paths:
                p=target/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(r35_bytes(name))
            r=subprocess.run([sys.executable,'-B',str(target/UPDATER),'--help'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr);self.assertIn('R35',r.stdout)
    def test_no_runtime_readiness_or_capture_files_in_patch(self):
        tree=ast.parse((ROOT/UPDATER).read_text())
        files=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='FILES' for t in n.targets))
        self.assertNotIn('addons/jakh_meeting/models/policy.py',files)
        self.assertFalse(any('/controllers/' in p or p.endswith('recording_service.js') for p in files))

if __name__=='__main__':unittest.main()
