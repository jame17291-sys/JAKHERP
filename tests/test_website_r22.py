"""Website R22: jakh.net answers unknown addresses itself; ERP paths keep their redirect; guarded parent."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_r22_test', ROOT / 'deploy/release/website_release_r22.py')
R22 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R22)
DIST = ROOT / 'website/dist/client'
NEW_FILES = {'404.html', 'assets/not-found.css', 'favicon.ico'}


class WebsiteR22(unittest.TestCase):
    def test_new_identity(self):
        engine = R22.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261203-r22')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r22.json')
        self.assertIn('website-20261203-r22', str(engine.RELEASE_ROOT))

    def test_only_the_r21_image_passes_the_parent_gate(self):
        engine = R22.configure()
        with patch.object(engine, 'inspect', return_value={'Image': 'sha256:unknown'}), \
                patch.object(engine, 'receipt') as receipt:
            with self.assertRaisesRegex(engine.Stop, 'R22 requires the accepted R21 website image'):
                engine.VM_STAGES['facts'](None)
            receipt.assert_not_called()
        self.assertEqual(R22.PARENT_IMAGE, 'sha256:0c8338e834958288ac5e3b1e592e6c7e2725b7b78e27b58d2bd497a87bb19869')

    def test_reviewed_manifest_is_r21_plus_the_404_page_and_icon(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r22.json').read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r21.json').read_text())
        self.assertEqual((len(manifest['pages']), manifest['redirects']), (72, 152))
        self.assertEqual(manifest['pages'], parent['pages'])
        self.assertEqual(set(manifest['files']) - set(parent['files']), NEW_FILES)
        for name, digest in parent['files'].items():
            self.assertEqual(manifest['files'][name], digest, name)
        self.assertNotEqual(manifest['server_index_sha256'], parent['server_index_sha256'])

    def test_rehearsal_reads_the_new_paths(self):
        engine = R22.configure()
        manifest = json.loads((ROOT / engine.MANIFEST).read_text())
        paths = engine.checked_paths(manifest, [])
        for path in ('/favicon.ico', *R22.NOT_FOUND_PATHS):
            self.assertIn(path, paths)

    def test_the_built_site_passes_every_r22_gate(self):
        routes = DIST / 'site-routes.json'
        if (ROOT / 'deploy/release/website-r23.json').exists():
            self.skipTest('The current build is website R23; R22 is a historical record')
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        engine = R22.configure()
        manifest = engine.make_manifest(ROOT)
        self.assertEqual(manifest, json.loads((ROOT / engine.MANIFEST).read_text()))
        engine.verify_build(ROOT, manifest)
        registry = json.loads(routes.read_text())
        pages = {page['path']: page['file'] for page in registry['pages']}
        redirects = {item['from'] for item in registry['redirects']}
        not_found = (DIST / '404.html').read_text()

        def get(path):   # as website/server/index.mjs answers
            path = path.split('?')[0]
            if path in redirects:
                return 308, ''
            if path in pages:
                return 200, (DIST / pages[path]).read_text()
            public = path in ('/robots.txt', '/sitemap.xml', '/favicon.ico') or path.startswith(('/assets/', '/licenses/'))
            file = DIST / path.lstrip('/')
            return (200, file.read_bytes().decode(errors='replace')) if public and file.is_file() else (404, not_found)
        result = engine.site_checks(get, manifest, [])
        self.assertEqual(result['failures'], [])
        self.assertEqual(result['pages_ok'], 72)

    def test_an_unknown_address_that_is_not_the_404_page_fails(self):
        engine = R22.configure()
        manifest = {'pages': [], 'expect_text': {}, 'expect_absent': {}}
        result = engine.site_checks(lambda path: (302, '') if path in R22.NOT_FOUND_PATHS else (200, 'x'), manifest, [])
        for path in R22.NOT_FOUND_PATHS:
            self.assertIn('%s: expected the 404 page, got 302' % path, result['failures'])

    def test_erp_paths_must_still_reach_the_demo(self):
        engine = R22.configure()

        def answers(location_of):
            def http_full(_port, path):
                location = location_of(path)
                return (302, [('location', location)], '') if location else (404, [], '')
            with patch.object(engine, 'http_full', side_effect=http_full), \
                    patch.object(engine, 'erp_sign_in', return_value=(302, engine.DEMO_SIGN_IN)):
                return engine.erp_answers(1)
        self.assertTrue(answers(lambda path: 'https://demo.jakh.net' + path))
        self.assertFalse(answers(lambda path: None if path == '/my/orders' else 'https://demo.jakh.net' + path))
        self.assertFalse(answers(lambda path: 'https://jakh.net' + path))


if __name__ == '__main__':
    unittest.main()
