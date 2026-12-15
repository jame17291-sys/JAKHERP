"""Website R23: JAKH Enterprises, customer hosting requirements, search titles; R22 404 and ERP paths kept; guarded parent."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_r23_test', ROOT / 'deploy/release/website_release_r23.py')
R23 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R23)
DIST = ROOT / 'website/dist/client'
RETAINED_R21 = {'assets/index-D_ucrk4_.js', 'assets/index-D-gwW7X9.css'}


class WebsiteR23(unittest.TestCase):
    def test_new_identity(self):
        engine = R23.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261215-r23')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r23.json')
        self.assertIn('website-20261215-r23', str(engine.RELEASE_ROOT))

    def test_only_the_r22_image_passes_the_parent_gate(self):
        engine = R23.configure()
        with patch.object(engine, 'inspect', return_value={'Image': 'sha256:unknown'}), \
                patch.object(engine, 'receipt') as receipt:
            with self.assertRaisesRegex(engine.Stop, 'R23 requires the accepted R22 website image'):
                engine.VM_STAGES['facts'](None)
            receipt.assert_not_called()
        self.assertEqual(R23.PARENT_IMAGE, 'sha256:c67dc887614d2f26f077494147de3025fa50f8017fd7e79f06a26c26e13f7697')

    def test_reviewed_manifest_keeps_r22_pages_and_the_r21_client(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r23.json').read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r22.json').read_text())
        self.assertEqual((len(manifest['pages']), manifest['redirects']), (72, 152))
        self.assertEqual(manifest['pages'], parent['pages'])
        for name in ('404.html', 'favicon.ico', 'assets/not-found.css', 'assets/vendor-vf9zdaai.js', *RETAINED_R21):
            self.assertEqual(manifest['files'][name], parent['files'][name], name)
        self.assertNotEqual(manifest['files']['en/pricing/index.html'], parent['files']['en/pricing/index.html'])
        for path, text in R23.EXPECT_ABSENT.items():
            self.assertIn(path, manifest['expect_absent'])

    def test_rehearsal_reads_the_new_paths(self):
        engine = R23.configure()
        manifest = json.loads((ROOT / engine.MANIFEST).read_text())
        paths = engine.checked_paths(manifest, [])
        for path in ('/favicon.ico', *R23.NOT_FOUND_PATHS):
            self.assertIn(path, paths)

    def test_the_built_site_passes_every_r22_gate(self):
        routes = DIST / 'site-routes.json'
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        engine = R23.configure()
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
        for path, text in R23.EXPECT_TEXT.items():
            self.assertIn(text, get(path)[1], path)
        for path, text in R23.EXPECT_ABSENT.items():
            self.assertNotIn(text, get(path)[1], path)
        self.assertEqual(result['pages_ok'], 72)

    def test_an_unknown_address_that_is_not_the_404_page_fails(self):
        engine = R23.configure()
        manifest = {'pages': [], 'expect_text': {}, 'expect_absent': {}}
        result = engine.site_checks(lambda path: (302, '') if path in R23.NOT_FOUND_PATHS else (200, 'x'), manifest, [])
        for path in R23.NOT_FOUND_PATHS:
            self.assertIn('%s: expected the 404 page, got 302' % path, result['failures'])

    def test_erp_paths_must_still_reach_the_demo(self):
        engine = R23.configure()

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
