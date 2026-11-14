"""Owner release changes recording presentation only and preserves exact-parent rehearsal gates."""
import ast,hashlib,json,re,subprocess,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class RecordingSettingsRelease(unittest.TestCase):
    def test_configuration_preserves_r33_gates_and_only_changes_meeting(self):
        code="""
import sys,json
sys.path.insert(0,'deploy/release')
import update_public_recording_settings as r
r.configure();m=r.R33.S.C.D.B.I.M;u=m.U
print(json.dumps({'parent':m.PARENT_APP,'source':m.PARENT_SOURCE,'files':u.FILES,'added':u.ADDED_FILES,'version':u.VERSIONS['jakh_meeting'],'app':u.APP,'enrich':u.ENRICHMENT_HOOK.__module__,'check':u.AFTER_UPGRADE_CHECK,'select':u.select_parent.__module__}))
"""
        data=json.loads(subprocess.check_output([sys.executable,'-B','-c',code],cwd=ROOT,text=True))
        self.assertEqual(data['parent'],'jakh-demo-r33-live');self.assertEqual(data['app'],'jakh-demo-r35-live')
        self.assertEqual(data['source'],'efc050280f445bc0a6cac204b7aba50c58413d7f')
        self.assertTrue(all(p.startswith('addons/jakh_meeting/') for p in data['files']))
        self.assertEqual(data['added'],['addons/jakh_meeting/static/src/settings.scss'])
        self.assertEqual(data['version'],'20.0.1.0.2');self.assertEqual(data['enrich'],'update_public_demo_coverage')
        self.assertIn('Module list icons were not refreshed',data['check']);self.assertIn('Public demo must still refuse live recording',data['check'])
        self.assertEqual(data['select'],'update_public_recording_settings')
    def test_runner_bundle_checksum_inventory(self):
        script=(ROOT/'deploy/release/run_public_recording_settings.sh').read_text()
        paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',script,re.M))
        hashes=dict((path,sha) for sha,path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"',script))
        self.assertEqual(paths,set(hashes))
        for path,sha in hashes.items():
            # Inherited transport files are taken from committed source, not
            # unrelated work currently being edited in this shared checkout.
            content=(ROOT/path).read_bytes() if path.startswith('addons/jakh_meeting/') and not path.endswith('icon.png') or path=='deploy/release/update_public_recording_settings.py' else subprocess.check_output(['git','show','HEAD:'+path],cwd=ROOT)
            self.assertEqual(hashlib.sha256(content).hexdigest(),sha,path)
        subprocess.run(['bash','-n','deploy/release/run_public_recording_settings.sh'],cwd=ROOT,check=True)
        self.assertIn('jakh-recording-settings-',script);self.assertIn('systemd-run --wait --collect',script)
    def test_no_runtime_readiness_or_capture_files_in_patch(self):
        tree=ast.parse((ROOT/'deploy/release/update_public_recording_settings.py').read_text())
        files=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='FILES' for t in n.targets))
        self.assertNotIn('addons/jakh_meeting/models/policy.py',files)
        self.assertFalse(any('/controllers/' in p or p.endswith('recording_service.js') for p in files))

if __name__=='__main__':unittest.main()
