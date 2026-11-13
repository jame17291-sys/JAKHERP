"""Exact additive release contract; unknown action changes must still stop rollout."""
import hashlib
from historical_transport import source_bytes
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'deploy/release'))
import update_public_material_lifecycle as release
import update_public_form_navigation as base


class MaterialLifecycleRelease(unittest.TestCase):
    def test_exact_combined_parent_overlay_and_acceptance(self):
        program = """
import sys
sys.path.insert(0,'deploy/release')
import update_public_material_lifecycle as r
r.configure()
m=r.T.I.M;u=m.U
assert m.PARENT_APP=='jakh-demo-r25-live'
assert m.PARENT_SOURCE=='907265e1b1f37f6ab0d7122ccca6fd403b498ffb'
assert m.PARENT_IMAGE=='sha256:8378898b332644e81665981cfc16156c08516dd0610697f2847a62fe2fb5d408'
assert m.PARENT_DIRECTORY=='public-r25-live-fa9dde4515a2'
assert m.PARENT_VERSIONS['jakh_operations']=='20.0.6.23.0'
assert m.PARENT_VERSIONS['jakh_branding']=='20.0.1.16.0'
assert m.VERSIONS['jakh_operations']=='20.0.6.24.0'
assert m.VERSIONS['jakh_branding']=='20.0.1.17.0'
assert len(u.FILES)==9 and set(u.FILES)==set(r.C.FILES)|{'addons/jakh_branding/__manifest__.py','addons/jakh_branding/static/src/interior.scss'}
assert set(u.ADDED_FILES)==set(r.NEW_FILES) and len(u.ADDED_FILES)==3
assert u.APP=='jakh-demo-r27-live' and u.RELEASE=='jakh-demo-20261112-r27'
assert u.ROLLBACK_PARENTS==('jakh-demo-r25-live',)
assert u.ENRICH_DEMO is False
assert 'visible_window_actions_compiled_bilingually' in u.AFTER_UPGRADE_CHECK
assert 'material_result' in u.AFTER_UPGRADE_CHECK
assert 'New material records must remain empty' in u.AFTER_UPGRADE_CHECK
assert 'env.cr.rollback()' in u.AFTER_UPGRADE_CHECK
compile(u.AFTER_UPGRADE_CHECK,'<r27>','exec')
"""
        done = subprocess.run([sys.executable,'-B','-c',program],cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(done.returncode,0,done.stderr)

    def _compare(self, old, new, **probe):
        return release.compare_material_menu_scopes(base.compare_menu_scopes,old,old,new,
            {'policy_unchanged':True,'rollback_verified':True,'invalid_paths_before':0,**probe})

    def test_only_two_exact_additions_preserve_every_existing_user_and_shortcut(self):
        old={'7':[['existing.menu','ir.actions.act_window','existing.action']],'8':[]}
        for addition in release.C.NEW_MENU_ACTIONS:
            new={**old,'7':old['7']+[list(addition)]}
            self.assertEqual(self._compare(old,new),0)
        new={**old,'7':old['7']+[list(row) for row in release.C.NEW_MENU_ACTIONS]}
        self.assertEqual(self._compare(old,new),0)
        bads=[{'7':new['7']}, {**new,'9':[]}, {**new,'7':new['7'][1:]},
              {**old,'7':old['7']+[['jakh_operations.menu_material_plans','ir.actions.server','dangerous.action']]},
              {**old,'7':old['7']+[['jakh_operations.another_menu','ir.actions.act_window','another.action']]},
              {**old,'7':old['7']+old['7']}]
        for candidate in bads:
            with self.subTest(candidate=candidate),self.assertRaises(RuntimeError):
                self._compare(old,candidate)
        with self.assertRaises(RuntimeError):self._compare(old,new,rollback_verified=False)
        with self.assertRaises(RuntimeError):self._compare(old,new,policy_unchanged=False)

    def test_stale_baseline_repair_cannot_hide_removed_old_shortcuts(self):
        old={'7':[['old','ir.actions.client','old.action']]}
        canonical={'7':old['7']+[['recovered','ir.actions.client','recovered.action']]}
        candidate={'7':canonical['7']+[list(release.C.NEW_MENU_ACTIONS[0])]}
        self.assertEqual(release.compare_material_menu_scopes(base.compare_menu_scopes,old,canonical,candidate,
            {'policy_unchanged':True,'rollback_verified':True,'invalid_paths_before':1}),1)
        with self.assertRaises(RuntimeError):
            release.compare_material_menu_scopes(base.compare_menu_scopes,old,{'7':[]},{'7':[]},
                {'policy_unchanged':True,'rollback_verified':True,'invalid_paths_before':1})

    def test_transport_hashes_cover_exact_archive_and_execute_new_controller(self):
        script=(ROOT/'deploy/release/run_public_material_lifecycle.sh').read_text()
        archive=re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',script,re.M)
        pairs=re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"',script)
        self.assertEqual(set(archive),{p for _,p in pairs})
        self.assertEqual(len(pairs),len(set(archive)))
        for sha,path in pairs:self.assertEqual(hashlib.sha256(source_bytes(path)).hexdigest(),sha,path)
        self.assertIn('$JAKH_FORM_TOOLS/deploy/release/update_public_material_lifecycle.py"',script)
        self.assertIn('jakh-material-lifecycle-',script)
        self.assertIn('StandardOutput=journal',script)
        self.assertEqual(subprocess.run(['bash','-n'],input=script,text=True).returncode,0)
