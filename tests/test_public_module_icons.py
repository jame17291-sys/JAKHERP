"""R33 is live from its reviewed commit: it reused the deployed R32 recipe on the exact R32.

The recipe is checked against that commit's bytes, never later source (R34 and on).
"""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageChops

ROOT=Path(__file__).resolve().parents[1]
R33_SOURCE='efc050280f445bc0a6cac204b7aba50c58413d7f'
sys.path.insert(0,str(ROOT/'deploy/release'))
sys.path.insert(0,str(ROOT/'scripts'))
import build_module_icons as icons
import update_public_demo_coverage as r31
import update_public_module_icons as release


# Addons added after the R33 icon release (18 December 2026: the JAKH Assistant; 22 December 2026: Health Check;
# 29 December 2026: the fabrication workshop).
ADDED_AFTER_R33=('jakh_assistant','jakh_health','jakh_manufacturing')


def r33_bytes(path):
    return subprocess.check_output(['git','show',R33_SOURCE+':'+path],cwd=ROOT)

# Owner-confirmed R32 host evidence recorded with the cleanup handover.
R32_EVIDENCE=ROOT/'handover/server-cleanup-2026-11-14/r32-protected-recovery-observed.json'


def configured():
    code="""import json,update_public_module_icons as r
r.configure();m=r.S.C.D.B.I.M;u=m.U
print(json.dumps({'parent':m.PARENT_APP,'image':m.PARENT_IMAGE,'source':m.PARENT_SOURCE,'directory':m.PARENT_DIRECTORY,
'release':m.PARENT_RELEASE,'parent_versions':m.PARENT_VERSIONS,'rollback':u.ROLLBACK_PARENTS,'app':u.APP,'target':u.RELEASE,
'prefix':u.RELEASE_DIR_PREFIX,'files':u.FILES,'added':u.ADDED_FILES,'tools':u.TOOL_FILES,'versions':u.VERSIONS,
'enrich':u.ENRICH_DEMO,'hook':u.ENRICHMENT_HOOK.__module__+'.'+u.ENRICHMENT_HOOK.__name__,
'select':u.select_parent.__module__+'.'+u.select_parent.__name__,'checks':u.AFTER_UPGRADE_CHECK}))"""
    return json.loads(subprocess.check_output([sys.executable,'-B','-c',code],cwd=ROOT/'deploy/release',text=True))


class PublicModuleIcons(unittest.TestCase):
    def test_exact_live_r32_parent_and_minimal_delta(self):
        r=configured()
        evidence=json.loads(R32_EVIDENCE.read_text())
        self.assertIs(evidence['passed'],True)
        self.assertEqual((r['image'],r['source'],r['release']),(evidence['image'],evidence['source'],evidence['release']))
        self.assertEqual(r['directory'],Path(evidence['receipt_directory']).name)
        self.assertEqual((r['parent'],r['rollback']),('jakh-demo-r32-live',['jakh-demo-r32-live']))
        self.assertEqual(r['select'],'update_public_erp_review.select_parent','Inherited exact image/state/receipt check')
        self.assertEqual((r['app'],r['target'],r['prefix']),('jakh-demo-r33-live','jakh-demo-20261115-r33','public-r33-live-'))
        self.assertEqual(r['files'],list(release.FILES))
        self.assertEqual(r['added'],list(release.MODULE_ICON_FILES))
        self.assertEqual(len(r['versions']),13)
        self.assertEqual({k:v for k,v in r['versions'].items() if r['parent_versions'][k]!=v},{'jakh_core':'20.0.2.30.2'})
        self.assertEqual(r['parent_versions']['jakh_core'],'20.0.2.30.1')
        for name,version in r['versions'].items():
            self.assertEqual(ast.literal_eval(r33_bytes('addons/'+name+'/__manifest__.py').decode())['version'],version)
        # The deployed runtime delta from R32 was exactly the overlaid files.
        paths=subprocess.check_output(['git','diff','--name-only',release.PARENT_SOURCE,R33_SOURCE,'--','addons'],cwd=ROOT,text=True).splitlines()
        self.assertEqual({p for p in paths if '/tests/' not in p},set(release.FILES))

    def test_tree_recipe_is_the_deployed_r33_recipe(self):
        for path in ('deploy/release/update_public_module_icons.py','deploy/release/run_public_module_icons.sh'):
            self.assertEqual((ROOT/path).read_bytes(),r33_bytes(path),path)

    def test_deployed_gates_and_new_checks_are_retained(self):
        r=configured()
        self.assertIs(r['enrich'],True)
        self.assertEqual(r['hook'],'update_public_demo_coverage.enrich_demo')
        self.assertEqual(r['tools'],list(r31.TOOL_FILES))
        checks=r['checks']
        for term in ('timesheet_wbs_sql_read_valid','settings.new','Native RTL','inspect_arch',
                     'R31_ACCEPTANCE_JSON:','R32_ACCEPTANCE_JSON:','withAppIcons','rtl=rtl'):
            self.assertIn(term,checks)
        self.assertEqual(checks.count("print('ERP_REVIEW_JSON:'"),1)
        added=checks.split('R32_ACCEPTANCE_JSON:',1)[1]
        for term in ('get_module_icon','m.icon==','overflow-x:clip','padding-inline:60px8px','env.cr.rollback()'):
            self.assertIn(term,added)
        self.assertTrue(checks.rstrip().endswith("'top_bar_fit':True},sort_keys=True))"))

    def test_every_jakh_addon_has_its_fresh_module_icon(self):
        addons=sorted(p.name for p in (ROOT/'addons').iterdir() if (p/'__manifest__.py').is_file())
        self.assertEqual(sorted(icons.MODULE_ICONS),addons)
        # The R33 icon release covers the addons that existed then; later addons ship their icon in their own release.
        r33_addons=[name for name in addons if name not in ADDED_AFTER_R33]
        self.assertEqual(release.MODULE_ICON_FILES,tuple('addons/%s/static/description/icon.png' % name for name in r33_addons))
        for name in ADDED_AFTER_R33:
            with Image.open(ROOT/'addons'/name/'static/description/icon.png') as image:
                self.assertEqual((image.format,image.mode,image.size),('PNG','RGBA',(icons.SIZE,icons.SIZE)))
        for path in release.MODULE_ICON_FILES:
            with self.subTest(path=path),Image.open(io.BytesIO(r33_bytes(path))) as image:
                self.assertEqual((image.format,image.mode,image.size),('PNG','RGBA',(icons.SIZE,icons.SIZE)))
                self.assertEqual(image.getpixel((0,0))[3],0,'Rounded transparent corner')
                self.assertEqual(image.getpixel((icons.SIZE//2,12)),icons.TILE,'Home screen tile colour')
                self.assertIn(icons.INK,{color for _count,color in image.getcolors(icons.SIZE*icons.SIZE)})

    @unittest.skipUnless(os.environ.get('JAKH_NATIVE_SOURCE'),'Requires the pinned native icon font')
    def test_module_icons_match_a_fresh_render_from_the_native_font(self):
        from PIL import ImageFont
        source=Path(os.environ['JAKH_NATIVE_SOURCE'])
        points=icons.codepoints(source)
        font=ImageFont.truetype(str(source/icons.FONT),icons.GLYPH)
        for module,name in icons.MODULE_ICONS.items():
            with self.subTest(module=module),Image.open(ROOT/'addons'/module/'static/description/icon.png') as stored:
                self.assertIsNone(ImageChops.difference(stored.convert('RGBA'),icons.render(font,points[name])).getbbox())

    def test_transport_is_complete_hashed_and_independent_of_laptop(self):
        script=(ROOT/'deploy/release/run_public_module_icons.sh').read_text()
        paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',script,re.M))
        hashes={path:sha for sha,path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"',script)}
        self.assertEqual(paths,set(hashes))
        self.assertTrue(set(release.FILES+r31.TOOL_FILES)<=paths)
        r32_paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',(ROOT/'deploy/release/run_public_search_icons.sh').read_text(),re.M))
        self.assertTrue(r32_paths<=paths,'Nothing the deployed R32 shipped is dropped')
        self.assertEqual(paths-r32_paths,set(release.FILES[2:])|{'deploy/release/update_public_module_icons.py'})
        for path,sha in hashes.items():
            self.assertEqual(hashlib.sha256(r33_bytes(path)).hexdigest(),sha,path)
        self.assertIn('JAKH_FORM_UNIT="jakh-module-icons-',script)
        self.assertIn('--wait --collect',script)
        self.assertIn('deploy/release/update_public_module_icons.py" \\\n      --source',script)
        self.assertNotIn('/Users/',script)
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)
            for name in paths:
                p=target/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(r33_bytes(name))
            r=subprocess.run([sys.executable,'-B',str(target/'deploy/release/update_public_module_icons.py'),'--help'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertIn('R33',r.stdout)


if __name__=='__main__':
    unittest.main()
