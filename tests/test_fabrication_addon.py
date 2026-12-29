"""The fabrication workshop as part of the standard product: registers, guide and Arabic text."""
import ast
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FabricationAddonTests(unittest.TestCase):
    def test_part_of_the_product(self):
        profile = json.loads((ROOT / 'deploy/runtime-modules.json').read_text())
        self.assertLessEqual({'mrp', 'project_mrp', 'jakh_manufacturing'}, set(profile['installedModules']))
        self.assertFalse(set(profile['installedModules']) & set(profile['excludedOptionalModules']))
        self.assertFalse((ROOT / 'scripts/pilot_addons').exists())

    def test_every_stored_model_is_registered(self):
        """A new fabrication document cannot be forgotten in history or in the spreadsheet decisions."""
        import ast
        import re
        import runpy

        addon = Path(__file__).resolve().parents[1] / 'addons/jakh_manufacturing'
        stored, tracked = set(), set()
        for path in addon.glob('*.py'):
            for node in ast.parse(path.read_text()).body:
                if not isinstance(node, ast.ClassDef) or 'models.Model' not in {ast.unparse(base) for base in node.bases}:
                    continue
                values = {item.targets[0].id: item.value for item in node.body
                          if isinstance(item, ast.Assign) and isinstance(item.targets[0], ast.Name)}
                name = values.get('_name') and ast.literal_eval(values['_name'])
                parents = ast.literal_eval(values['_inherit']) if '_inherit' in values else []
                if name and name not in parents:
                    stored.add(name)
                    if 'mail.thread' in parents and 'state' in values:
                        tracked.add(name)
        prefix = ('jakh.fabrication.', 'jakh.curing')
        excluded = runpy.run_path(str(ROOT / 'addons/jakh_core/excel_registry.py'))['EXCLUDED']
        self.assertEqual(stored, {name for name in excluded if name.startswith(prefix)})
        history = (ROOT / 'addons/jakh_core/chatter_history.py').read_text()
        self.assertEqual(tracked, set(re.findall(r"'(jakh\.(?:fabrication\.|curing)[a-z._]*)'", history)))

    def test_screens_open_in_the_browser(self):
        """Faults that only a real browser showed: this engine binds an input with t-model.proxy, and it sends the text
        context of a model field to the server as text, which refuses it. A context belongs in the view."""
        for path in (ROOT / 'addons').glob('jakh_*/static/src/**/*.xml'):
            self.assertNotRegex(path.read_text(), r'\bt-model(?:\.(?!proxy)\w+)*=', path)
            # A template sees the component only, never the browser's own functions.
            self.assertNotRegex(path.read_text(), r'\bt-[\w.-]+="[^"]*(?<![\w.])(?:Number|String|Boolean|parseInt|parseFloat|JSON|document|Set|Map)\b[(.]', path)
        for path in (ROOT / 'addons').glob('jakh_*/**/*.py'):
            if 'tests' in path.parts:
                continue
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'Many2one':
                    self.assertFalse([key for key in node.keywords if key.arg == 'context' and isinstance(key.value, ast.Constant)],
                                     '%s:%s' % (path, node.lineno))

    def test_workshop_guide_matches_the_screens(self):
        """Both languages stay paired, and every bold label is the exact label a person sees."""
        import ast
        import re
        import runpy

        root = Path(__file__).resolve().parents[1]
        guide = root / 'handover/manufacturing-pilot'
        text = (guide / 'WORKSHOP.md').read_text(encoding='utf-8')
        sections = list(runpy.run_path(str(guide / 'handbook.py'))['topics'](text))
        self.assertGreater(len(sections), 15)
        labels = {'Print', 'طباعة'}  # Odoo's own print menu
        for path in root.glob('addons/jakh_*/i18n/ar.po'):
            for block in re.findall(r'^msg(?:id|str) ((?:".*"\n?)+)', path.read_text(encoding='utf-8'), re.M):
                labels.add(''.join(ast.literal_eval(line) for line in block.splitlines()))
        used = {part for bold in re.findall(r'\*\*(.+?)\*\*', text) for part in re.split(' [→←] ', bold)}
        self.assertFalse(used - labels)

    def test_arabic_catalog_and_search_terms(self):
        import xml.etree.ElementTree as ET
        import polib

        addon = Path(__file__).resolve().parents[1] / 'addons/jakh_manufacturing'
        catalog = polib.pofile(str(addon / 'i18n/ar.po'), check_for_duplicates=True)
        self.assertEqual(catalog.metadata['Language'], 'ar')
        self.assertFalse(catalog.untranslated_entries())
        self.assertFalse(catalog.fuzzy_entries())
        view = ET.parse(addon / 'release.xml').find(".//record[@id='release_search']")
        labels = {node.attrib['string'] for node in view.findall('.//search//*[@string]')}
        self.assertIn('Consumed lot number', labels)
        for label in labels | {'Finish after required date'}:
            with self.subTest(label=label):
                term = catalog.find(label)
                self.assertIsNotNone(term)
                self.assertRegex(term.msgstr, r'[ء-ي]')
                if label in labels:
                    self.assertTrue(any(ref.endswith(':jakh_manufacturing.release_search')
                                        for ref, _ in term.occurrences))
