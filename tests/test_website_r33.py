"""Verify the R33 workflow pages, retained assets and guarded R32 parent."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
SPEC = importlib.util.spec_from_file_location('website_r33_test', ROOT / 'deploy/release/website_release_r33.py')
R33 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R33)
DIST = ROOT / 'website/dist/client'
R32_IMAGE = 'sha256:9a1131e084dc027df3bb569f7fec0f181d9a49d062e2b81203f3488937f35e3c'
R30_IMAGE = 'sha256:8ba4bbd84d70df1100ddb7e4b02dbf42f35d66293ddf433929adade1101c4492'
R32_MAIN = ('assets/index-5Yr-7MJm.js', 'assets/index-BhbUAH1O.css', 'assets/vendor-C35vrKDC.js')
PARTNER_PAGES = {'/en/partners/', '/ar/partners/', '/en/partners/agreement/', '/ar/partners/agreement/'}


class WebsiteR33(unittest.TestCase):
    def test_new_identity(self):
        engine = R33.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261226-r33')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r33.json')
        self.assertTrue(str(engine.RELEASE_ROOT).endswith('website-20261226-r33'))
        self.assertTrue(str(engine.SOURCE).endswith('website-20261226-r33/source'))
        self.assertEqual(engine.REHEARSAL, 'jakh-website-20261226-r33-rehearsal')

    def test_only_the_live_r32_image_passes_the_parent_gate(self):
        self.assertEqual(R33.PARENT_IMAGE, R32_IMAGE)
        engine = R33.configure()
        for image in ('sha256:unknown', R30_IMAGE):
            with patch.object(engine, 'inspect', return_value={'Image': image}), patch.object(engine, 'receipt') as receipt:
                with self.assertRaisesRegex(engine.Stop, 'R33 requires the accepted R32 website image'):
                    engine.VM_STAGES['facts'](None)
                receipt.assert_not_called()

    def test_reviewed_manifest_keeps_every_r32_page_and_file(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r33.json').read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r32.json').read_text())
        self.assertEqual(manifest['release'], 'jakh-website-20261226-r33')
        self.assertEqual((len(manifest['pages']), manifest['redirects']), (76, 160))
        self.assertEqual(set(manifest['pages']), set(parent['pages']))
        self.assertTrue(PARTNER_PAGES <= set(manifest['pages']))
        self.assertEqual(set(parent['files']) - set(manifest['files']), set(), 'every R32 file is still served')
        for name in R32_MAIN:
            self.assertEqual(manifest['files'][name], parent['files'][name], name)
        self.assertEqual(manifest['runtime_lock_sha256'], 'badcb529da6fbd6818116c2860f737bba0ff91df6c762e2d80b2b8f00092171b')
        self.assertEqual(manifest['runtime_files'], {
            'count': 161,
            'sha256': '49c3c08d7ef45718e369a308ad91a4d82bd443106402b2c1f145ad6bd86072dd',
            'mail': True,
        })
        self.assertEqual(manifest['server_files'], parent['server_files'], 'the server code is unchanged')
        for path, text in R33.EXPECT_TEXT.items():
            self.assertEqual(manifest['expect_text'][path], text)
        for path, text in R33.EXPECT_ABSENT.items():
            self.assertEqual(manifest['expect_absent'][path], text)
        self.assertIn('/en/partners/?r23=commission', manifest['expect_text'], 'the partner checks still run')

    def test_retained_r32_main_js_is_the_live_bytes(self):
        parent = json.loads((ROOT / 'deploy/release/website-r32.json').read_text())
        retained = {item['path']: item['sha256'] for item in json.loads((ROOT / 'website/deploy/retained-assets.json').read_text())['files']}
        name = R32_MAIN[0]
        data = (ROOT / 'website/public' / name).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), parent['files'][name], name)
        self.assertEqual(retained[name], parent['files'][name], name)

    def test_current_build_matches_the_reviewed_manifest(self):
        routes = DIST / 'site-routes.json'
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        engine = R33.configure()
        manifest = json.loads((ROOT / engine.MANIFEST).read_text())
        self.assertEqual(engine.make_manifest(ROOT), manifest)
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
        result = engine.site_checks(get, manifest, ['/' + name for name in R32_MAIN])
        self.assertEqual(result['failures'], [])
        self.assertEqual(result['pages_ok'], 76)
