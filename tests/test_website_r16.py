"""R16 must not adopt an unknown live website or accept missing navigation."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('website_r16_test', ROOT / 'deploy/release/website_release_r16.py')
R16 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R16)


class WebsiteR16(unittest.TestCase):
    def test_unknown_parent_refused_before_facts_are_recorded(self):
        engine = R16.configure()
        with patch.object(engine, 'inspect', return_value={'Image': 'sha256:unknown'}), patch.object(engine, 'receipt') as receipt:
            with self.assertRaisesRegex(engine.Stop, 'accepted R15'):
                engine.VM_STAGES['facts'](None)
            receipt.assert_not_called()

    def test_missing_navigation_fails_every_page_gate(self):
        engine = R16.configure()
        manifest = {'pages': ['/en/', '/ar/'], 'expect_text': {}, 'expect_absent': {}}
        result = engine.site_checks(lambda path: (200, '<h1>Page</h1>'), manifest, [])
        self.assertEqual(len([item for item in result['failures'] if 'missing collapsed' in item]), 8)
        self.assertTrue(any('/ar/: missing collapsed resources' in item for item in result['failures']))

    def test_reviewed_build_keeps_every_parent_asset(self):
        import json
        engine = R16.configure()
        manifest = json.loads((ROOT / engine.MANIFEST).read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r15.json').read_text())
        if not (ROOT / 'deploy/release/website-r17.json').exists():   # the current build is R17's
            engine.verify_build(ROOT, manifest)
        for name, digest in parent['files'].items():
            if name.startswith('assets/'):
                self.assertEqual(manifest['files'].get(name), digest, name)


if __name__ == '__main__':
    unittest.main()
