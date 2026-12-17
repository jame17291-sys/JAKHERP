"""Website R23: the referral partner programme pages and forms; guarded R22 parent; R22 assets retained."""
import hashlib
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
NEW_PAGES = {'/en/partners/', '/ar/partners/', '/en/partners/agreement/', '/ar/partners/agreement/'}
R22_MAIN = ('assets/index-D_ucrk4_.js', 'assets/index-D-gwW7X9.css', 'assets/vendor-vf9zdaai.js')


class WebsiteR23(unittest.TestCase):
    def test_new_identity(self):
        engine = R23.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261203-r23')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r23.json')
        self.assertIn('website-20261203-r23', str(engine.RELEASE_ROOT))

    def test_only_the_r22_image_passes_the_parent_gate(self):
        engine = R23.configure()
        for image in ('sha256:unknown', 'sha256:0c8338e834958288ac5e3b1e592e6c7e2725b7b78e27b58d2bd497a87bb19869'):  # R21 too
            with patch.object(engine, 'inspect', return_value={'Image': image}), patch.object(engine, 'receipt') as receipt:
                with self.assertRaisesRegex(engine.Stop, 'R23 requires the accepted R22 website image'):
                    engine.VM_STAGES['facts'](None)
                receipt.assert_not_called()
        self.assertEqual(R23.PARENT_IMAGE, 'sha256:c67dc887614d2f26f077494147de3025fa50f8017fd7e79f06a26c26e13f7697')

    def test_reviewed_manifest_is_r22_plus_the_partner_pages(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r23.json').read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r22.json').read_text())
        self.assertEqual((len(manifest['pages']), manifest['redirects']), (76, 160))
        self.assertEqual(set(manifest['pages']) - set(parent['pages']), NEW_PAGES)
        self.assertEqual(set(parent['pages']) - set(manifest['pages']), set())
        self.assertEqual(set(parent['files']) - set(manifest['files']), set(), 'every R22 file is still served')
        for name in R22_MAIN:
            self.assertEqual(manifest['files'][name], parent['files'][name], name)

    def test_retained_r22_assets_are_the_live_bytes(self):
        parent = json.loads((ROOT / 'deploy/release/website-r22.json').read_text())
        retained = {item['path']: item['sha256'] for item in json.loads((ROOT / 'website/deploy/retained-assets.json').read_text())['files']}
        for name in R22_MAIN:
            data = (ROOT / 'website/public' / name).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), parent['files'][name], name)
            self.assertEqual(retained[name], parent['files'][name], name)
            self.assertIn(name + '.gz', retained)

    def test_the_current_built_site_passes_every_partner_release_gate(self):
        routes = DIST / 'site-routes.json'
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        if (ROOT / 'deploy/release/website-r31.json').exists():
            self.skipTest('The current build is R31; tests/test_website_r31.py checks it')
        engine = R23.configure(30)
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
            if path == '/api/chat':   # no key in a rehearsal or before website_chat.py set
                return 200, '{"available":false}'
            if path in redirects:
                return 308, ''
            if path in pages:
                return 200, (DIST / pages[path]).read_text()
            public = path in ('/robots.txt', '/sitemap.xml', '/favicon.ico') or path.startswith(('/assets/', '/licenses/'))
            file = DIST / path.lstrip('/')
            return (200, file.read_bytes().decode(errors='replace')) if public and file.is_file() else (404, not_found)
        result = engine.site_checks(get, manifest, [])
        self.assertEqual(result['failures'], [])
        self.assertEqual(result['pages_ok'], 76)

    def test_the_image_gets_every_server_file_the_knowledge_and_the_mail_runtime(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r23.json').read_text())
        # Before R23 only server/index.mjs was copied: the partner form types in enquiries.mjs would never go live.
        self.assertEqual(set(manifest['server_files']), {'index.mjs', 'enquiries.mjs', 'chat.mjs'})
        self.assertTrue(manifest['runtime_files']['mail'])
        self.assertGreater(manifest['runtime_files']['count'], 10)
        lock = json.loads((ROOT / 'website/deploy/runtime/package-lock.json').read_text())
        self.assertEqual(lock['packages']['']['dependencies'], {'nodemailer': '10.1.4'})
        self.assertTrue(all(item.get('integrity', '').startswith('sha512-') for name, item in lock['packages'].items() if name))
        self.assertEqual(manifest['expect_text']['/api/chat?r23=status'], '{"available":')

    def test_a_changed_server_file_or_package_stops_the_release(self):
        engine = R23.configure()
        if not (DIST / 'site-routes.json').exists():
            self.skipTest('Build the reviewed website first')
        manifest = engine.make_manifest(ROOT)
        for key, change in (('server_files', {'chat.mjs': '0' * 64}), ('runtime_files', {'sha256': '0' * 64})):
            altered = json.loads(json.dumps(manifest))
            altered[key].update(change)
            with self.assertRaises(engine.Stop):
                engine.verify_build(ROOT, altered)

    def test_the_knowledge_and_packages_are_never_public_files(self):
        engine = R23.configure()
        manifest = {'pages': [], 'expect_text': {}, 'expect_absent': {}}
        self.assertTrue(set(R23.PRIVATE_PATHS) <= set(engine.checked_paths(manifest, [])), 'the rehearsal fetches them')
        result = engine.site_checks(lambda path: (200, 'x'), manifest, [])
        for path in R23.PRIVATE_PATHS:
            self.assertIn('%s answered 200 instead of 404' % path, result['failures'])

    def test_a_release_without_the_partner_pages_fails(self):
        engine = R23.configure()
        result = engine.site_checks(lambda path: (200, 'x'), {'pages': [], 'expect_text': {}, 'expect_absent': {}}, [])
        for path in NEW_PAGES:
            self.assertIn('%s: the partner page is missing from the release' % path, result['failures'])


if __name__ == '__main__':
    unittest.main()
