"""Exact-parent and transport checks for the small R26 presentation correction."""
import hashlib
from historical_transport import source_bytes
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TableVisibilityRelease(unittest.TestCase):
    def test_only_two_presentation_files_change_and_all_release_gates_remain(self):
        program = """
import sys
sys.path.insert(0,'deploy/release')
import update_public_table_visibility as c
c.configure()
m=c.I.M; u=m.U
assert m.PARENT_APP=='jakh-demo-r25-live'
assert m.PARENT_IMAGE=='sha256:8378898b332644e81665981cfc16156c08516dd0610697f2847a62fe2fb5d408'
assert m.PARENT_SOURCE=='907265e1b1f37f6ab0d7122ccca6fd403b498ffb'
assert m.PARENT_DIRECTORY=='public-r25-live-fa9dde4515a2'
assert m.PARENT_VERSIONS['jakh_branding']=='20.0.1.16.0'
assert m.VERSIONS['jakh_branding']=='20.0.1.17.0'
assert {k:v for k,v in m.VERSIONS.items() if v!=m.PARENT_VERSIONS[k]}=={'jakh_branding':'20.0.1.17.0'}
assert set(u.FILES)=={'addons/jakh_branding/__manifest__.py','addons/jakh_branding/static/src/interior.scss'}
assert u.ADDED_FILES==()
assert u.ENRICH_DEMO is False
assert u.APP=='jakh-demo-r26-live'
assert u.ROLLBACK_PARENTS==('jakh-demo-r25-live',)
assert 'visible_window_actions_compiled_bilingually' in u.AFTER_UPGRADE_CHECK
assert 'env.cr.rollback()' in u.AFTER_UPGRADE_CHECK
compile(u.AFTER_UPGRADE_CHECK,'<r26-acceptance>','exec')
"""
        result = subprocess.run([sys.executable, '-B', '-c', program], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_transport_checksums_and_background_journal_are_complete(self):
        script = (ROOT/'deploy/release/run_public_table_visibility.sh').read_text()
        archive = re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script, re.M)
        pairs = re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', script)
        self.assertEqual(len(pairs), len({p for _, p in pairs}))
        self.assertEqual(set(archive), {p for _, p in pairs})
        for sha, path in pairs:
            self.assertEqual(hashlib.sha256(source_bytes(path)).hexdigest(), sha, path)
        self.assertIn('update_public_table_visibility.py', script)
        self.assertIn('StandardOutput=journal', script)
        self.assertEqual(subprocess.run(['bash', '-n'], input=script, text=True).returncode, 0)
