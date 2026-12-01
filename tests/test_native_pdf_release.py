"""The 1 December 2026 native-document PDF release ships exactly the reviewed renderer file."""
import ast
import hashlib
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
CONTROLS = ROOT / 'handover/native-pdf-2026-12-01/release-controls'
ADDON_FILE = ROOT / 'addons/jakh_operations/models/pdf_renderer.py'


class NativePdfRelease(unittest.TestCase):
    def test_the_release_carries_the_reviewed_renderer(self):
        self.assertEqual((CONTROLS / 'pdf_renderer.py').read_bytes(), ADDON_FILE.read_bytes())
        readme = (ROOT / 'handover/native-pdf-2026-12-01/README.md').read_text()
        for name in ('.dockerignore', 'Dockerfile', 'erp-overlay.py', 'erp-rollout.py', 'pdf_renderer.py',
                     'media-manifest.json'):
            digest = hashlib.sha256((CONTROLS / name).read_bytes()).hexdigest()
            self.assertIn(digest, readme, 'README hash for %s' % name)

    def test_the_image_build_copies_only_the_overlay_inputs(self):
        dockerfile = (CONTROLS / 'Dockerfile').read_text()
        copied = re.search(r'^COPY (.+) /opt/jakh-r47-release/native-pdf/$', dockerfile, re.M).group(1).split()
        allowed = [line[1:] for line in (CONTROLS / '.dockerignore').read_text().split() if line.startswith('!')]
        self.assertEqual(sorted(copied), sorted(set(allowed) - {'Dockerfile'}))
        self.assertTrue(dockerfile.startswith('FROM jakh-demo:native-pdf-parent-20261201\n'))

    def test_the_overlay_changes_one_file_and_guards_its_parent(self):
        source = (CONTROLS / 'erp-overlay.py').read_text()
        tree = ast.parse(source)
        constants = {node.targets[0].id: node.value for node in tree.body
                     if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
        self.assertEqual(ast.literal_eval(constants['TARGET']), 'addons/jakh_operations/models/pdf_renderer.py')
        self.assertEqual(ast.literal_eval(constants['CURRENT']), 'jakh-demo-20261130-learning-library')
        self.assertEqual(len(ast.literal_eval(constants['PARENT_SHA256'])), 2)
        self.assertEqual(source.count('.write_bytes('), 1, 'exactly one runtime file is written')
        self.assertNotIn('module_versions', source, 'no module version changes')

    def test_the_rollout_upgrades_nothing_and_keeps_the_media_mount(self):
        source = (CONTROLS / 'erp-rollout.py').read_text()
        ast.parse(source)
        self.assertNotIn("'-u'", source)
        self.assertIn("parent_app = 'jakh-demo-r47-learning-library-live'", source)
        self.assertIn('dst=/opt/jakh-training-media,readonly', source)
        self.assertIn('pdf_wiring(parent_app)', source)
        self.assertIn('5*1024**3', source)


if __name__ == '__main__':
    unittest.main()
