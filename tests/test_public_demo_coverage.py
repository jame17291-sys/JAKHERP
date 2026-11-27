"""R31 must retain R30 safety gates and account for every transported input."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
R31_SOURCE='e3c4cbba0c82590fe5ca55d1d5be676aa75cc938'
sys.path.insert(0,str(ROOT/'deploy/release'))
import update_public_demo_coverage as release


def r31_bytes(path):
    # R31 is live; its recipe is checked against its reviewed commit, not later source.
    return subprocess.check_output(['git','show',R31_SOURCE+':'+path],cwd=ROOT)


class PublicDemoCoverage(unittest.TestCase):
    def test_exact_parent_shared_delta_and_preserved_gates(self):
        code="""import json,update_public_demo_coverage as r
r.configure();m=r.D.B.I.M;u=m.U
print(json.dumps({'parent':m.PARENT_APP,'image':m.PARENT_IMAGE,'source':m.PARENT_SOURCE,'rollback':u.ROLLBACK_PARENTS,
'app':u.APP,'files':u.FILES,'tools':u.TOOL_FILES,'versions':u.VERSIONS,'hook':u.ENRICHMENT_HOOK.__name__,'checks':u.AFTER_UPGRADE_CHECK}))"""
        r=json.loads(subprocess.check_output([sys.executable,'-B','-c',code],cwd=ROOT/'deploy/release',text=True))
        self.assertEqual(r['parent'],'jakh-demo-r30-live')
        self.assertEqual(r['source'],release.PARENT_SOURCE)
        self.assertEqual(r['image'],release.PARENT_IMAGE)
        self.assertEqual(r['rollback'],['jakh-demo-r30-live'])
        self.assertEqual(r['app'],'jakh-demo-r31-live')
        self.assertEqual(r['hook'],'enrich_demo')
        self.assertEqual(set(r['files']),set(release.FILES))
        self.assertEqual(set(r['tools']),set(release.TOOL_FILES))
        self.assertEqual(len(r['versions']),13)
        # R31 is live from its reviewed commit; later source changes are not part of its delta.
        paths=subprocess.check_output(['git','diff','--name-only',release.PARENT_SOURCE,R31_SOURCE,'--','addons'],cwd=ROOT,text=True).splitlines()
        self.assertEqual({p for p in paths if '/tests/' not in p},set(release.FILES))
        for name,version in r['versions'].items():
            self.assertEqual(ast.literal_eval(r31_bytes('addons/'+name+'/__manifest__.py').decode())['version'],version)
        for term in ('timesheet_wbs_sql_read_valid','settings.new','Native RTL','inspect_arch'):
            self.assertIn(term,r['checks'])

    def test_transport_is_complete_hashed_and_independent_of_laptop(self):
        script=(ROOT/'deploy/release/run_public_demo_coverage.sh').read_text()
        paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',script,re.M))
        hashes={path:sha for sha,path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"',script)}
        self.assertEqual(paths,set(hashes))
        self.assertTrue(set(release.FILES+release.TOOL_FILES)<=paths)
        for path,sha in hashes.items():
            self.assertEqual(hashlib.sha256(r31_bytes(path)).hexdigest(),sha,path)
        self.assertIn('jakh-demo-coverage-',script)
        self.assertIn('--wait --collect',script)
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)
            for name in paths:
                p=target/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(r31_bytes(name))
            r=subprocess.run([sys.executable,'-B',str(target/'deploy/release/update_public_demo_coverage.py'),'--help'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertIn('R31',r.stdout)


if __name__=='__main__':
    unittest.main()
