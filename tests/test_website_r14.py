"""Website R14: fresh identity, bound artifacts, the new pages and the removed claims."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_r14_test', ROOT / 'deploy/release/website_release_r14.py')
R14 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R14)
NEW_PAGES = ('portals', 'data-migration', 'plant-equipment', 'quality-documents', 'whats-new')


class WebsiteR14(unittest.TestCase):
    def test_new_identity_does_not_reuse_earlier_receipts(self):
        engine = R14.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261115-r14')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r14.json')
        self.assertIn('website-20261115-r14', str(engine.RELEASE_ROOT))
        self.assertEqual(engine.SOURCE, engine.RELEASE_ROOT / 'source')
        for stage in ('facts', 'build', 'cutover', 'rollback'):
            self.assertIn(stage, engine.VM_STAGES)

    def test_no_cutover_without_observed_server_and_image_receipts(self):
        engine = R14.configure()
        with tempfile.TemporaryDirectory() as folder:
            engine.RELEASE_ROOT = Path(folder)
            with patch.object(engine, 'inspect') as inspect:
                with self.assertRaises(engine.Stop):
                    engine.stage_cutover(None)
                inspect.assert_not_called()

    def test_reviewed_manifest_binds_new_pages_and_removed_claims(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r14.json').read_text())
        self.assertEqual(manifest['release'], 'jakh-website-20261115-r14')
        self.assertEqual(len(manifest['pages']), 68)
        self.assertEqual(manifest['redirects'], 138)
        for key in NEW_PAGES:
            self.assertIn('/en/%s/' % key, manifest['pages'])
            self.assertIn('/ar/%s/' % key, manifest['pages'])
        self.assertEqual(manifest['expect_absent']['/en/roles/?r14=payroll'], 'Payroll Officer')
        self.assertEqual(manifest['expect_absent']['/en/platform/'], 'consent-based AI reviews')
        # The base controller's sign-in and badge guards are kept, not overwritten.
        self.assertIn('/en/', manifest['expect_text'])
        self.assertIn('/en/roles/', manifest['expect_absent'])
        for path in manifest['expect_text']:
            self.assertIn(path.split('?')[0], manifest['pages'])
        for path in manifest['expect_absent']:
            self.assertIn(path.split('?')[0], manifest['pages'])

    def test_manifest_matches_the_current_build(self):
        engine = R14.configure()
        routes = ROOT / 'website/dist/client/site-routes.json'
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        if (ROOT / 'deploy/release/website-r15.json').exists():
            self.skipTest('The current build is a later website release (R15); R14 is a historical record')
        manifest = engine.make_manifest(ROOT)
        self.assertEqual(manifest, json.loads((ROOT / engine.MANIFEST).read_text()))
        engine.verify_build(ROOT, manifest)


if __name__ == '__main__':
    unittest.main()
