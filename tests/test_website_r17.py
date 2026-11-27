"""Website R17: no pricing on any page, old pricing addresses forward, people/payroll/WPS and the Saudi page."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_r17_test', ROOT / 'deploy/release/website_release_r17.py')
R17 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R17)
DIST = ROOT / 'website/dist/client'


class WebsiteR17(unittest.TestCase):
    def test_new_identity_and_only_the_live_r16_parent(self):
        engine = R17.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261122-r17')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r17.json')
        self.assertIn('website-20261122-r17', str(engine.RELEASE_ROOT))
        with patch.object(engine, 'inspect', return_value={'Image': 'sha256:unknown'}), patch.object(engine, 'receipt') as receipt:
            with self.assertRaisesRegex(engine.Stop, 'accepted R16'):
                engine.VM_STAGES['facts'](None)
            receipt.assert_not_called()

    def test_reviewed_manifest_has_no_pricing_page_and_keeps_every_parent_asset(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r17.json').read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r16.json').read_text())
        self.assertEqual((len(manifest['pages']), manifest['redirects']), (72, 152))
        self.assertEqual(sorted(set(parent['pages']) - set(manifest['pages'])), ['/ar/pricing/', '/en/pricing/'])
        self.assertEqual(set(manifest['pages']) - set(parent['pages']), {'/en/saudi-arabia/', '/ar/saudi-arabia/', '/en/people-payroll/', '/ar/people-payroll/', '/en/ai/', '/ar/ai/'})
        self.assertFalse([name for name in manifest['files'] if 'pricing' in name])
        for path in list(manifest['expect_text']) + list(manifest['expect_absent']):
            self.assertIn(path.split('?')[0], manifest['pages'])
        # Cached R16 pages keep loading: every asset R16 served is still shipped, byte for byte.
        for name, digest in parent['files'].items():
            if name.startswith('assets/'):
                self.assertEqual(manifest['files'].get(name), digest, name)
        for kept in ('assets/index-B0GVp4EO.js', 'assets/index-BbpcCcL_.css', 'assets/vendor-CMOCQTWn.js'):
            self.assertIn(kept, manifest['files'])

    def test_a_price_a_missing_menu_or_a_live_pricing_address_fails_the_gate(self):
        engine = R17.configure()
        manifest = {'pages': ['/en/'], 'expect_text': {}, 'expect_absent': {}}
        nav = ''.join(R17.NAV_HTML % key for key in R17.NAV_GROUPS)

        def get(path):
            if path in R17.RETIRED or path in ('/en/roles', '/ar/roles'):
                return (200, '') if path == '/ar/pricing/' else (308, '')
            return 200, nav + '<p>From $12 per user</p>'
        failures = engine.site_checks(get, manifest, [])['failures']
        self.assertIn('/en/: shows pricing ($1)', failures)
        self.assertTrue(any(item.startswith('/ar/pricing/ 200') for item in failures))
        self.assertEqual(len(failures), 2)
        clean = engine.site_checks(lambda path: (308, '') if not path.endswith('/') or 'pricing' in path else (200, nav), manifest, [])
        self.assertEqual(clean['failures'], [])

    def test_the_rehearsal_fetches_every_path_the_gate_reads(self):
        engine = R17.configure()
        manifest = json.loads((ROOT / engine.MANIFEST).read_text())
        assets = ['/assets/index-old.css', '/assets/index-old.js']
        fetched = engine.checked_paths(manifest, assets)
        self.assertEqual(len(fetched), len(set(fetched)))
        read = []

        def get(path):
            read.append(path)
            return 200, ''
        engine.site_checks(get, manifest, assets)
        self.assertEqual(sorted(set(read) - set(fetched)), [], 'read but never fetched')
        for path in R17.RETIRED:
            self.assertIn(path, fetched)

    def test_the_built_site_passes_every_r17_gate(self):
        routes = DIST / 'site-routes.json'
        if (ROOT / 'deploy/release/website-r18.json').exists():
            self.skipTest('The current build is website R18 (pricing back); R17 is a historical record')
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        engine = R17.configure()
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


if __name__ == '__main__':
    unittest.main()
