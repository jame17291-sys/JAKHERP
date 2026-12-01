"""Website R20: review fixes on top of the live document-management build; guarded parent."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_r20_test', ROOT / 'deploy/release/website_release_r20.py')
R20 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R20)
DIST = ROOT / 'website/dist/client'


class WebsiteR20(unittest.TestCase):
    def test_new_identity(self):
        engine = R20.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261127-r20')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r20.json')
        self.assertIn('website-20261127-r20', str(engine.RELEASE_ROOT))

    def test_an_unknown_parent_stops_before_any_record(self):
        engine = R20.configure()
        with patch.object(engine, 'inspect', return_value={'Image': 'sha256:unknown'}), \
                patch.object(engine, 'gateway_port', return_value=8810), \
                patch.object(engine, 'live_assets', return_value=['/assets/index-other.js']), \
                patch.object(engine, 'receipt') as receipt:
            with self.assertRaisesRegex(engine.Stop, 'R20 accepts only'):
                engine.VM_STAGES['facts'](None)
            receipt.assert_not_called()

    def test_r19_or_the_live_build_passes_the_parent_gate(self):
        for image, served in ((R20.PARENT_IMAGE, ['/assets/whatever.js']),
                              ('sha256:cloudflare-build', sorted(R20.LIVE_BUILD_ASSETS))):
            engine = R20.configure()
            calls = []
            with patch.object(engine, 'inspect', return_value={'Image': image}), \
                    patch.object(engine, 'gateway_port', return_value=8810), \
                    patch.object(engine, 'live_assets', return_value=served), \
                    patch.object(engine, 'parent_stage_facts', side_effect=calls.append):
                engine.VM_STAGES['facts']('x')
            self.assertEqual(calls, ['x'], image)

    def test_reviewed_manifest_retires_whats_new_and_keeps_every_live_asset(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r20.json').read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r19.json').read_text())
        self.assertEqual((len(manifest['pages']), manifest['redirects']), (72, 152))
        self.assertEqual(set(parent['pages']) - set(manifest['pages']), {'/en/whats-new/', '/ar/whats-new/'})
        self.assertEqual(set(manifest['pages']) - set(parent['pages']), set())
        for path in list(manifest['expect_text']) + list(manifest['expect_absent']):
            self.assertIn(path.split('?')[0], manifest['pages'])
        for name, digest in parent['files'].items():
            if name.startswith('assets/'):
                self.assertEqual(manifest['files'].get(name), digest, name)
        for asset in R20.LIVE_BUILD_ASSETS:
            self.assertIn(asset.lstrip('/'), manifest['files'])

    def test_the_built_site_passes_every_r20_gate(self):
        routes = DIST / 'site-routes.json'
        if (ROOT / 'deploy/release/website-r21.json').exists():
            self.skipTest('The current build is website R21; R20 is a historical record')
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        engine = R20.configure()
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
