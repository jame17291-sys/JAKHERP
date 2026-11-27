"""Website R18: pricing back on the website, R17's pages kept, R17's assets retained."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_r18_test', ROOT / 'deploy/release/website_release_r18.py')
R18 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R18)
DIST = ROOT / 'website/dist/client'


class WebsiteR18(unittest.TestCase):
    def test_new_identity_and_only_the_live_r17_parent(self):
        engine = R18.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261127-r18')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r18.json')
        self.assertIn('website-20261127-r18', str(engine.RELEASE_ROOT))
        with patch.object(engine, 'inspect', return_value={'Image': 'sha256:unknown'}), patch.object(engine, 'receipt') as receipt:
            with self.assertRaisesRegex(engine.Stop, 'accepted R17'):
                engine.VM_STAGES['facts'](None)
            receipt.assert_not_called()

    def test_reviewed_manifest_restores_pricing_keeps_r17_pages_and_assets(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r18.json').read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r17.json').read_text())
        self.assertEqual((len(manifest['pages']), manifest['redirects']), (74, 150))
        self.assertEqual(set(manifest['pages']) - set(parent['pages']), {'/en/pricing/', '/ar/pricing/'})
        self.assertEqual(set(parent['pages']) - set(manifest['pages']), set())
        for path in list(manifest['expect_text']) + list(manifest['expect_absent']):
            self.assertIn(path.split('?')[0], manifest['pages'])
        for name, digest in parent['files'].items():
            if name.startswith('assets/'):
                self.assertEqual(manifest['files'].get(name), digest, name)

    def test_a_missing_pricing_page_or_menu_fails_the_gate(self):
        engine = R18.configure()
        nav = ''.join(R18.NAV_HTML % key for key in R18.NAV_GROUPS)
        manifest = {'pages': ['/en/'], 'expect_text': {}, 'expect_absent': {}}
        failures = engine.site_checks(lambda path: (308, '') if not path.endswith('/') else (200, '<p>no menu</p>'), manifest, [])['failures']
        self.assertTrue(any('missing collapsed platform' in item for item in failures))
        self.assertIn('/en/pricing/: the pricing page must be a page again', failures)
        manifest['pages'] += list(R18.PRICING_PAGES)
        clean = engine.site_checks(lambda path: (308, '') if not path.endswith('/') else (200, nav), manifest, [])
        self.assertEqual(clean['failures'], [])

    def test_the_built_site_passes_every_r18_gate(self):
        routes = DIST / 'site-routes.json'
        if (ROOT / 'deploy/release/website-r19.json').exists():
            self.skipTest('The current build is website R19; R18 is a historical record')
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        engine = R18.configure()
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
        self.assertEqual(result['pages_ok'], 74)


if __name__ == '__main__':
    unittest.main()
