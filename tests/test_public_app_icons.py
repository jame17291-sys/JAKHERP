"""R34 replaces vendor app artwork with JAKH icons on the exact live R33, reusing its recipe."""
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from PIL import Image, ImageChops

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'deploy/release'))
sys.path.insert(0,str(ROOT/'scripts'))
import build_module_icons as icons
import update_public_demo_coverage as r31
import update_public_app_icons as release

R33_EVIDENCE=ROOT/'handover/server-cleanup-2026-11-14/r33-completion-observed.json'
APP_ICONS=icons.APP_ICONS
# Once committed, R34 is checked against its own release commit (the last one to change
# its controller), so later releases built in the same tree never alter its evidence.
R34_SOURCE=subprocess.check_output(['git','log','-1','--format=%H','--','deploy/release/update_public_app_icons.py'],cwd=ROOT,text=True).strip()


def r34_bytes(path):
    if R34_SOURCE:
        return subprocess.check_output(['git','show',R34_SOURCE+':'+path],cwd=ROOT)
    return (ROOT/path).read_bytes()


def r34_delta():
    if R34_SOURCE:
        return subprocess.check_output(['git','diff','--name-only',release.PARENT_SOURCE,R34_SOURCE,'--','addons'],cwd=ROOT,text=True).splitlines()
    paths=subprocess.check_output(['git','diff','--name-only',release.PARENT_SOURCE,'--','addons'],cwd=ROOT,text=True).splitlines()
    return paths+subprocess.check_output(['git','ls-files','--others','--exclude-standard','--','addons'],cwd=ROOT,text=True).splitlines()


def configured():
    code="""import json,update_public_app_icons as r
r.configure();m=r.T.S.C.D.B.I.M;u=m.U
print(json.dumps({'parent':m.PARENT_APP,'image':m.PARENT_IMAGE,'source':m.PARENT_SOURCE,'directory':m.PARENT_DIRECTORY,
'release':m.PARENT_RELEASE,'parent_versions':m.PARENT_VERSIONS,'rollback':u.ROLLBACK_PARENTS,'app':u.APP,'target':u.RELEASE,
'prefix':u.RELEASE_DIR_PREFIX,'files':u.FILES,'added':u.ADDED_FILES,'tools':u.TOOL_FILES,'versions':u.VERSIONS,
'enrich':u.ENRICH_DEMO,'hook':u.ENRICHMENT_HOOK.__module__+'.'+u.ENRICHMENT_HOOK.__name__,
'select':u.select_parent.__module__+'.'+u.select_parent.__name__,'checks':u.AFTER_UPGRADE_CHECK}))"""
    return json.loads(subprocess.check_output([sys.executable,'-B','-c',code],cwd=ROOT/'deploy/release',text=True))


class PublicAppIcons(unittest.TestCase):
    def test_exact_live_r33_parent_and_minimal_delta(self):
        r=configured()
        evidence=json.loads(R33_EVIDENCE.read_text())
        self.assertEqual((evidence['result'],evidence['exit_status']),('success',0))
        self.assertEqual((r['source'],r['directory']),(evidence['source'],evidence['receipt_directory']))
        self.assertIs(evidence['exact_image_not_in_journal_tail'],True)
        self.assertIsNone(r['image'],'The R33 image is adopted on the VM only to compare with state and receipt')
        self.assertEqual((r['parent'],r['rollback'],r['release']),('jakh-demo-r33-live',['jakh-demo-r33-live'],'jakh-demo-20261115-r33'))
        self.assertEqual(r['select'],'update_public_app_icons.select_parent')
        self.assertEqual((r['app'],r['target'],r['prefix']),('jakh-demo-r34-live','jakh-demo-20261115-r34','public-r34-live-'))
        self.assertEqual(r['files'],list(release.FILES))
        self.assertEqual(r['added'],list(release.NEW_FILES))
        self.assertEqual(len(r['versions']),13)
        self.assertEqual({k:v for k,v in r['versions'].items() if r['parent_versions'][k]!=v},{'jakh_branding':'20.0.1.19.0'})
        for name,version in r['versions'].items():
            self.assertEqual(ast.literal_eval(r34_bytes('addons/'+name+'/__manifest__.py').decode())['version'],version)
        self.assertEqual({p for p in r34_delta() if '/tests/' not in p},set(release.FILES))
        for path in release.NEW_FILES:
            self.assertTrue(subprocess.run(['git','cat-file','-e',release.PARENT_SOURCE+':'+path],cwd=ROOT,capture_output=True).returncode,path)

    def test_parent_image_is_adopted_only_to_compare_with_state_and_receipt(self):
        M=release.T.S.C.D.B.I.M
        for image,exists in (('sha256:'+'1'*64,False),('sha256:short',True),('',True)):
            with self.subTest(image=image),mock.patch.object(M,'PARENT_IMAGE',None),\
                    mock.patch.object(M.U.P,'exists',return_value=exists),\
                    mock.patch.object(M.U.R,'inspect',return_value={'Image':image}),\
                    mock.patch.object(M,'select_parent') as inherited:
                with self.assertRaisesRegex(RuntimeError,'Exact accepted R33 parent'):
                    release.select_parent(Path('/nonexistent'))
                inherited.assert_not_called()
        full='sha256:'+'2'*64
        with mock.patch.object(M,'PARENT_IMAGE',None),mock.patch.object(M.U.P,'exists',return_value=True),\
                mock.patch.object(M.U.R,'inspect',return_value={'Image':full}),\
                mock.patch.object(M,'select_parent',side_effect=lambda home:(M.PARENT_IMAGE,home)) as inherited:
            self.assertEqual(release.select_parent(Path('/home')),(full,Path('/home')))
            inherited.assert_called_once()

    def test_deployed_gates_and_vendor_icon_check_are_retained(self):
        r=configured()
        self.assertIs(r['enrich'],True)
        self.assertEqual(r['hook'],'update_public_demo_coverage.enrich_demo')
        self.assertEqual(r['tools'],list(r31.TOOL_FILES))
        checks=r['checks']
        for term in ('timesheet_wbs_sql_read_valid','settings.new','Native RTL','inspect_arch','R31_ACCEPTANCE_JSON:',
                     'R32_ACCEPTANCE_JSON:','R33_ACCEPTANCE_JSON:','withAppIcons','get_module_icon','padding-inline:60px8px'):
            self.assertIn(term,checks)
        self.assertEqual(checks.count("print('ERP_REVIEW_JSON:'"),1)
        added=checks.split('R33_ACCEPTANCE_JSON:',1)[1]
        for term in ('jakh_icon_url','icon_image','_get_activity_groups','jakhModuleIcon','name="icon"','env.cr.rollback()'):
            self.assertIn(term,added)
        self.assertTrue(checks.rstrip().endswith("'vendor_app_icons_replaced':len(listed)},sort_keys=True))"))

    def test_glyph_table_tiles_and_browser_copy_agree(self):
        self.assertEqual(tuple(APP_ICONS.tile_glyphs()),release.TILE_GLYPHS)
        tiles=sorted(p.name for p in (ROOT/'addons'/APP_ICONS.TILE_DIRECTORY).glob('*.png'))
        self.assertEqual(tiles,sorted(name+'.png' for name in release.TILE_GLYPHS),'No stale or missing tiles')
        self.assertEqual(icons.SCRIPT.read_text(),icons.browser_table(),'Regenerate app_icons.js with scripts/build_module_icons.py')
        self.assertEqual(APP_ICONS.icon_url('jakh_core'),'/jakh_core/static/description/icon.png')
        self.assertEqual(APP_ICONS.icon_url('crm'),'/jakh_branding/static/img/app_icons/handshake.png')
        self.assertEqual(APP_ICONS.glyph_for('sale_stock'),'sell')
        self.assertEqual(APP_ICONS.glyph_for('l10n_ae'),'flag')
        self.assertEqual(APP_ICONS.glyph_for('unknown_addon'),APP_ICONS.DEFAULT_ICON)
        for path in release.TILE_FILES:
            with self.subTest(path=path),Image.open(ROOT/path) as image:
                self.assertEqual((image.format,image.mode,image.size),('PNG','RGBA',(icons.SIZE,icons.SIZE)))
                self.assertEqual(image.getpixel((0,0))[3],0,'Rounded transparent corner')
                self.assertEqual(image.getpixel((icons.SIZE//2,12)),icons.TILE,'Home screen tile colour')

    @unittest.skipUnless(os.environ.get('JAKH_NATIVE_SOURCE'),'Requires the pinned native icon font')
    def test_tiles_match_a_fresh_render_from_the_native_font(self):
        from PIL import ImageFont
        source=Path(os.environ['JAKH_NATIVE_SOURCE'])
        points=icons.codepoints(source)
        self.assertFalse(set(release.TILE_GLYPHS)-set(points))
        font=ImageFont.truetype(str(source/icons.FONT),icons.GLYPH)
        for name in release.TILE_GLYPHS:
            with self.subTest(glyph=name),Image.open(ROOT/'addons'/APP_ICONS.TILE_DIRECTORY/f'{name}.png') as stored:
                self.assertIsNone(ImageChops.difference(stored.convert('RGBA'),icons.render(font,points[name])).getbbox())

    def test_transport_is_complete_hashed_and_independent_of_laptop(self):
        script=r34_bytes('deploy/release/run_public_app_icons.sh').decode()
        paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',script,re.M))
        hashes={path:sha for sha,path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"',script)}
        self.assertEqual(paths,set(hashes))
        self.assertTrue(set(release.FILES+r31.TOOL_FILES)<=paths)
        r33_paths=set(re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)',(ROOT/'deploy/release/run_public_module_icons.sh').read_text(),re.M))
        self.assertTrue(r33_paths<=paths,'Nothing the deployed R33 shipped is dropped')
        self.assertEqual(paths-r33_paths,set(release.FILES[1:])|{'deploy/release/update_public_app_icons.py'})
        for path,sha in hashes.items():
            self.assertEqual(hashlib.sha256(r34_bytes(path)).hexdigest(),sha,path)
        self.assertIn('JAKH_FORM_UNIT="jakh-app-icons-',script)
        self.assertIn('--wait --collect',script)
        self.assertIn('deploy/release/update_public_app_icons.py" \\\n      --source',script)
        self.assertNotIn('/Users/',script)
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)
            for name in paths:
                p=target/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(r34_bytes(name))
            r=subprocess.run([sys.executable,'-B',str(target/'deploy/release/update_public_app_icons.py'),'--help'],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertIn('R34',r.stdout)


if __name__=='__main__':
    unittest.main()
