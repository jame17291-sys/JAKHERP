"""Website R19: grouped menu, plain headings, Why JAKH; R18 pages, pricing and assets kept."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_r19_test', ROOT / 'deploy/release/website_release_r19.py')
R19 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R19)
DIST = ROOT / 'website/dist/client'


class WebsiteR19(unittest.TestCase):
    def test_new_identity_and_only_the_live_r18_parent(self):
        engine = R19.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261127-r19')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r19.json')
        with patch.object(engine, 'inspect', return_value={'Image': 'sha256:unknown'}), patch.object(engine, 'receipt') as receipt:
            with self.assertRaisesRegex(engine.Stop, 'accepted R18'):
                engine.VM_STAGES['facts'](None)
            receipt.assert_not_called()

    def test_reviewed_manifest_keeps_every_r18_page_and_asset(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r19.json').read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r18.json').read_text())
        self.assertEqual((len(manifest['pages']), manifest['redirects']), (74, 150))
        self.assertEqual(set(manifest['pages']), set(parent['pages']))
        for path in list(manifest['expect_text']) + list(manifest['expect_absent']):
            self.assertIn(path.split('?')[0], manifest['pages'])
        for name, digest in parent['files'].items():
            if name.startswith('assets/'):
                self.assertEqual(manifest['files'].get(name), digest, name)
        for kept in ('assets/index-kcTEqmeS.js', 'assets/index-CF7UjLxU.css'):
            self.assertIn(kept, manifest['files'])

    def test_the_built_site_passes_every_r19_gate(self):
        routes = DIST / 'site-routes.json'
        if (ROOT / 'deploy/release/website-r20.json').exists():
            self.skipTest('The current build is website R20; R19 is a historical record')
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        engine = R19.configure()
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
