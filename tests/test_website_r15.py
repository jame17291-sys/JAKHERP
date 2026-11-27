"""Website R15: fresh identity, bound artifacts, the short homepage, AI review status and sharp screenshots."""
import importlib.util
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_r15_test', ROOT / 'deploy/release/website_release_r15.py')
R15 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R15)


class WebsiteR15(unittest.TestCase):
    def test_new_identity_does_not_reuse_earlier_receipts(self):
        engine = R15.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261115-r15')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r15.json')
        self.assertIn('website-20261115-r15', str(engine.RELEASE_ROOT))
        self.assertEqual(engine.SOURCE, engine.RELEASE_ROOT / 'source')
        for stage in ('facts', 'build', 'cutover', 'rollback'):
            self.assertIn(stage, engine.VM_STAGES)

    def test_no_cutover_without_observed_server_and_image_receipts(self):
        engine = R15.configure()
        with tempfile.TemporaryDirectory() as folder:
            engine.RELEASE_ROOT = Path(folder)
            with patch.object(engine, 'inspect') as inspect:
                with self.assertRaises(engine.Stop):
                    engine.stage_cutover(None)
                inspect.assert_not_called()

    def test_reviewed_manifest_binds_the_r15_changes(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r15.json').read_text())
        self.assertEqual(manifest['release'], 'jakh-website-20261115-r15')
        self.assertEqual(len(manifest['pages']), 68)
        self.assertEqual(manifest['redirects'], 138)
        self.assertEqual(manifest['expect_text']['/en/platform/?r15=ai'], 'Released · checks only')
        self.assertEqual(manifest['expect_absent']['/en/platform/?r15=old-ai'], 'not yet released')
        self.assertEqual(manifest['expect_absent']['/en/?r15=form'], 'id="enquiry-form"')
        # The base controller's sign-in and badge guards are kept, not overwritten.
        self.assertIn('/en/', manifest['expect_text'])
        self.assertIn('/en/roles/', manifest['expect_absent'])
        for path in list(manifest['expect_text']) + list(manifest['expect_absent']):
            self.assertIn(path.split('?')[0], manifest['pages'])
        # Every screenshot in both languages ships at 1x and 2x; the retained R14 files stay too.
        screens = re.findall(r"'([a-z-]+)'", re.search(r'SCREEN_NAMES = Object\.freeze\(\[(.*?)\]\)',
                                                       (ROOT / 'website/src/screens.js').read_text(), re.S).group(1))
        self.assertEqual(len(screens), 13)
        for name in screens:
            for suffix in ('', '-ar'):
                for width in (1280, 2560):
                    self.assertIn('assets/product-%s%s-20261115-%d.webp' % (name, suffix, width), manifest['files'])
        for kept in ('assets/index-Xl8FRfep.js', 'assets/index-DHP8PjBN.css', 'assets/product-estimate-20261115.webp'):
            self.assertIn(kept, manifest['files'])

    def test_manifest_matches_the_current_build(self):
        engine = R15.configure()
        routes = ROOT / 'website/dist/client/site-routes.json'
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        if (ROOT / 'deploy/release/website-r17.json').exists():
            self.skipTest('The current build is a later website release (R17); R15 is a historical record')
        manifest = engine.make_manifest(ROOT)
        self.assertEqual(manifest, json.loads((ROOT / engine.MANIFEST).read_text()))
        engine.verify_build(ROOT, manifest)


if __name__ == '__main__':
    unittest.main()
