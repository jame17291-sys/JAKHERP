"""Website R21: search and sharing fixes on top of live R20; guarded parent."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_r21_test', ROOT / 'deploy/release/website_release_r21.py')
R21 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R21)
DIST = ROOT / 'website/dist/client'
R20_MAIN = ('assets/index-oKxDbi29.js', 'assets/index-DYNbQW_8.css', 'assets/vendor-vf9zdaai.js')


class WebsiteR21(unittest.TestCase):
    def test_new_identity(self):
        engine = R21.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261201-r21')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r21.json')
        self.assertIn('website-20261201-r21', str(engine.RELEASE_ROOT))

    def test_only_the_r20_image_passes_the_parent_gate(self):
        engine = R21.configure()
        with patch.object(engine, 'inspect', return_value={'Image': 'sha256:unknown'}), \
                patch.object(engine, 'receipt') as receipt:
            with self.assertRaisesRegex(engine.Stop, 'R21 requires the accepted R20 website image'):
                engine.VM_STAGES['facts'](None)
            receipt.assert_not_called()
        self.assertEqual(R21.PARENT_IMAGE, 'sha256:c6901667e9a154b50e1dced37a646bbdca24369eb7f5999606a528b64cab5fc6')

    def test_reviewed_manifest_keeps_every_page_and_every_live_asset(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r21.json').read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r20.json').read_text())
        self.assertEqual((len(manifest['pages']), manifest['redirects']), (72, 152))
        self.assertEqual(set(manifest['pages']), set(parent['pages']))
        for path in list(manifest['expect_text']) + list(manifest['expect_absent']):
            self.assertIn(path.split('?')[0], manifest['pages'])
        for name, digest in parent['files'].items():
            if name.startswith('assets/'):
                self.assertEqual(manifest['files'].get(name), digest, name)
        for name in R20_MAIN:   # R20's served main files stay for cached pages
            self.assertEqual(manifest['files'][name], parent['files'][name], name)
        for name in ('assets/jakh-icon.svg', 'assets/jakh-icon-192.png', 'assets/jakh-icon-180.png',
                     'assets/share-retention-release-checklist.png'):
            self.assertIn(name, manifest['files'])

    def test_the_built_site_passes_every_r21_gate(self):
        routes = DIST / 'site-routes.json'
        if (ROOT / 'deploy/release/website-r22.json').exists():
            self.skipTest('The current build is website R22; R21 is a historical record')
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        engine = R21.configure()
        manifest = engine.make_manifest(ROOT)
        self.assertEqual(manifest, json.loads((ROOT / engine.MANIFEST).read_text()))
        engine.verify_build(ROOT, manifest)
        registry = json.loads(routes.read_text())
        pages = {page['path']: page['file'] for page in registry['pages']}
        redirects = {item['from'] for item in registry['redirects']}

        def get(path):
            path = path.split('?')[0]
            if path in redirects:
                return 308, ''
            if path in pages:
                return 200, (DIST / pages[path]).read_text()
            return (200, '') if (DIST / path.lstrip('/')).is_file() else (404, '')
        result = engine.site_checks(get, manifest, [])
        self.assertEqual(result['failures'], [])
        self.assertEqual(result['pages_ok'], 72)

    def test_a_page_without_the_site_icon_fails(self):
        engine = R21.configure()
        manifest = {'pages': ['/en/'], 'expect_text': {}, 'expect_absent': {}}
        body = ''.join(R21.NAV_HTML % key for key in R21.NAV_GROUPS)
        result = engine.site_checks(lambda path: (200 if path == '/en/' else 308, body), manifest, [])
        self.assertIn('/en/: missing the site icon', result['failures'])


if __name__ == '__main__':
    unittest.main()
