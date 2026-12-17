"""Website R31: JAKH Enterprises, customer hosting and search titles on the live R30 source; guarded R30 parent."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
SPEC = importlib.util.spec_from_file_location('website_r31_test', ROOT / 'deploy/release/website_release_r31.py')
R31 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R31)
DIST = ROOT / 'website/dist/client'
R30_IMAGE = 'sha256:8ba4bbd84d70df1100ddb7e4b02dbf42f35d66293ddf433929adade1101c4492'
R30_MAIN = ('assets/index-BzAgzLGQ.js', 'assets/index-gFo9swU6.css', 'assets/vendor-C35vrKDC.js')
PARTNER_PAGES = {'/en/partners/', '/ar/partners/', '/en/partners/agreement/', '/ar/partners/agreement/'}


class WebsiteR31(unittest.TestCase):
    def test_new_identity(self):
        engine = R31.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261215-r31')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r31.json')
        self.assertTrue(str(engine.RELEASE_ROOT).endswith('website-20261215-r31'))
        self.assertTrue(str(engine.SOURCE).endswith('website-20261215-r31/source'))
        self.assertEqual(engine.REHEARSAL, 'jakh-website-20261215-r31-rehearsal')

    def test_only_the_live_r30_image_passes_the_parent_gate(self):
        self.assertEqual(R31.PARENT_IMAGE, R30_IMAGE)
        engine = R31.configure()
        for image in ('sha256:unknown', 'sha256:c67dc887614d2f26f077494147de3025fa50f8017fd7e79f06a26c26e13f7697'):  # R22 too
            with patch.object(engine, 'inspect', return_value={'Image': image}), patch.object(engine, 'receipt') as receipt:
                with self.assertRaisesRegex(engine.Stop, 'R31 requires the accepted R30 website image'):
                    engine.VM_STAGES['facts'](None)
                receipt.assert_not_called()

    def test_reviewed_manifest_keeps_every_r30_page_and_file(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r31.json').read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r30.json').read_text())
        self.assertEqual(manifest['release'], 'jakh-website-20261215-r31')
        self.assertEqual((len(manifest['pages']), manifest['redirects']), (76, 160))
        self.assertEqual(set(manifest['pages']), set(parent['pages']))
        self.assertTrue(PARTNER_PAGES <= set(manifest['pages']))
        self.assertEqual(set(parent['files']) - set(manifest['files']), set(), 'every R30 file is still served')
        for name in R30_MAIN:
            self.assertEqual(manifest['files'][name], parent['files'][name], name)
        self.assertEqual(manifest['runtime_files'], parent['runtime_files'])
        self.assertEqual(set(manifest['server_files']), {'index.mjs', 'enquiries.mjs', 'chat.mjs'})
        for path, text in {**R31.EXPECT_TEXT}.items():
            self.assertEqual(manifest['expect_text'][path], text)
        for path, text in R31.EXPECT_ABSENT.items():
            self.assertEqual(manifest['expect_absent'][path], text)
        self.assertIn('/en/partners/?r23=commission', manifest['expect_text'], 'the partner checks still run')

    def test_retained_r30_assets_are_the_live_bytes(self):
        parent = json.loads((ROOT / 'deploy/release/website-r30.json').read_text())
        retained = {item['path']: item['sha256'] for item in json.loads((ROOT / 'website/deploy/retained-assets.json').read_text())['files']}
        for name in R30_MAIN[:2]:
            data = (ROOT / 'website/public' / name).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), parent['files'][name], name)
            self.assertEqual(retained[name], parent['files'][name], name)

    def test_the_current_built_site_passes_every_r31_release_gate(self):
        routes = DIST / 'site-routes.json'
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        if (ROOT / 'deploy/release/website-r32.json').exists():
            self.skipTest('The current build is R32; tests/test_website_r32.py checks it')
        engine = R31.configure()
        reviewed = json.loads((ROOT / engine.MANIFEST).read_text())
        manifest = engine.make_manifest(ROOT)
        self.assertEqual(manifest, reviewed)
        engine.verify_build(ROOT, manifest)
        registry = json.loads(routes.read_text())
        pages = {page['path']: page['file'] for page in registry['pages']}
        redirects = {item['from'] for item in registry['redirects']}
        not_found = (DIST / '404.html').read_text()

        def get(path):   # as website/server/index.mjs answers
            path = path.split('?')[0]
            if path == '/api/chat':
                return 200, '{"available":false}'
            if path in redirects:
                return 308, ''
            if path in pages:
                return 200, (DIST / pages[path]).read_text()
            public = path in ('/robots.txt', '/sitemap.xml', '/favicon.ico') or path.startswith(('/assets/', '/licenses/'))
            file = DIST / path.lstrip('/')
            return (200, file.read_bytes().decode(errors='replace')) if public and file.is_file() else (404, not_found)
        result = engine.site_checks(get, manifest, ['/' + name for name in R30_MAIN])
        self.assertEqual(result['failures'], [])
        self.assertEqual(result['pages_ok'], 76)

    def test_the_old_hosting_and_demo_wording_fails_the_checks(self):
        engine = R31.configure()
        manifest = {'pages': [], 'expect_text': {}, 'expect_absent': dict(R31.EXPECT_ABSENT)}
        result = engine.site_checks(lambda path: (200, 'hosting is paid directly to Google; a 30-minute call; Google hosting costs; © 2026 JAKH. All'), manifest, [])
        self.assertGreaterEqual(len([f for f in result['failures'] if '?r31=' in f]), 4)


if __name__ == '__main__':
    unittest.main()
