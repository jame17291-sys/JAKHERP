"""Fresh website identity, artifact binding and inherited cutover guards."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_r13_test', ROOT / 'deploy/release/website_release_r13.py')
R13 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R13)


class WebsiteR13(unittest.TestCase):
    def test_new_identity_does_not_reuse_r12_receipts(self):
        engine = R13.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261104-r13')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r13.json')
        self.assertEqual(engine.SOURCE, engine.RELEASE_ROOT / 'source')
        self.assertIn('website-20261104-r13', str(engine.RELEASE_ROOT))
        self.assertIn('facts', engine.VM_STAGES)
        self.assertIn('build', engine.VM_STAGES)
        self.assertIn('cutover', engine.VM_STAGES)
        self.assertIn('rollback', engine.VM_STAGES)

    def test_no_cutover_without_observed_server_and_image_receipts(self):
        engine = R13.configure()
        with tempfile.TemporaryDirectory() as folder:
            engine.RELEASE_ROOT = Path(folder)
            with patch.object(engine, 'inspect') as inspect:
                with self.assertRaises(engine.Stop):
                    engine.stage_cutover(None)
                inspect.assert_not_called()

    def test_manifest_binds_exact_current_pages_and_price(self):
        engine = R13.configure()
        routes = ROOT / 'website/dist/client/site-routes.json'
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        if len(json.loads(routes.read_text())['pages']) != 58:
            self.skipTest('The current build is a later website release (R14 has 68 pages)')
        manifest = engine.make_manifest(ROOT)
        self.assertEqual(len(manifest['pages']), 58)
        self.assertIn('10', manifest['expect_text']['/en/pricing/'])
        self.assertIn('en/index.html', manifest['files'])
        self.assertIn('id="enquiry-form"', manifest['expect_text']['/en/demo/'])
        engine.verify_build(ROOT, manifest)
