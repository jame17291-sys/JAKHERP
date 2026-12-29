import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from manufacturing_pilot import BRIDGES, pilot_profile


class ManufacturingProfileTests(unittest.TestCase):
    def setUp(self):
        self.profile = dict(installedModules=['base', 'web'], excludedOptionalModules={
            'mrp': 'manual', 'project_mrp': 'manual', 'other': 'unrelated'})
        self.modules = {name: {'manifest': {}} for name in ('base', 'web', 'mrp')}
        for name in BRIDGES:
            self.modules[name] = {'manifest': dict(auto_install=True, depends=['mrp'])}
        self.modules['project_mrp_account']['manifest']['depends'] = ['project_mrp']

    def test_explicit_and_isolated(self):
        before = copy.deepcopy(self.profile)
        result = pilot_profile(self.profile, self.modules)
        self.assertEqual(self.profile, before)
        self.assertEqual(result['excludedOptionalModules'], {'other': 'unrelated'})
        self.assertEqual(set(result['installedModules']), BRIDGES | {'mrp', 'base', 'web'})

    def test_unreviewed_bridge(self):
        self.modules['surprise'] = {'manifest': dict(auto_install=['sale_mrp'], depends=['sale_mrp', 'web'])}
        with self.assertRaisesRegex(ValueError, 'changed'):
            pilot_profile(self.profile, self.modules)

    def test_missing_bridge(self):
        self.modules['mrp_account']['manifest']['auto_install'] = False
        with self.assertRaisesRegex(ValueError, 'changed'):
            pilot_profile(self.profile, self.modules)

    def test_conflicting_policy(self):
        self.profile['excludedOptionalModules']['sale_mrp'] = 'blocked'
        with self.assertRaisesRegex(ValueError, 'sale_mrp'):
            pilot_profile(self.profile, self.modules)

    def test_private_registries(self):
        import tempfile
        from stage_fabrication import HISTORY, REASONS, ROOT, stage
        with self.assertRaises(ValueError):
            stage(ROOT / 'addons')
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory).resolve()
            names = ['jakh_core/chatter_history.py', 'jakh_branding/app_icons.py', 'jakh_core/excel_registry.py', 'jakh_core/models/dashboard.py']
            for name in names:
                (dest / name).parent.mkdir(exist_ok=True, parents=True)
                (dest / name).write_bytes((ROOT / 'addons' / name).read_bytes())
            stage(dest)
            first = [(dest / n).read_text() for n in names]
            stage(dest)
            self.assertEqual(first, [(dest / n).read_text() for n in names])
            for key in HISTORY:
                self.assertEqual(first[0].count(f"'jakh.fabrication.{key}',"), 1)
            self.assertIn('jakh_manufacturing', first[1])
            self.assertEqual(first[2].count('jakh.fabrication.'), len(REASONS))
            self.assertEqual(first[3].count("'production'"), 3)
            (dest / names[2]).write_text('unexpected')
            with self.assertRaises(ValueError):
                stage(dest)

    def test_every_stored_model_is_registered(self):
        """A new fabrication document cannot be forgotten in history or in the spreadsheet decisions."""
        import ast
        from stage_fabrication import HISTORY, REASONS

        addon = Path(__file__).resolve().parents[1] / 'scripts/pilot_addons/jakh_manufacturing'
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
        prefix = 'jakh.fabrication.'
        self.assertEqual(stored, {prefix + key for key in REASONS})
        self.assertEqual(tracked, {prefix + key for key in HISTORY})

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
        for path in (*root.glob('addons/jakh_*/i18n/ar.po'), root / 'scripts/pilot_addons/jakh_manufacturing/i18n/ar.po'):
            for block in re.findall(r'^msg(?:id|str) ((?:".*"\n?)+)', path.read_text(encoding='utf-8'), re.M):
                labels.add(''.join(ast.literal_eval(line) for line in block.splitlines()))
        used = {part for bold in re.findall(r'\*\*(.+?)\*\*', text) for part in re.split(' [→←] ', bold)}
        self.assertFalse(used - labels)

    def test_arabic_catalog_and_search_terms(self):
        import xml.etree.ElementTree as ET
        import polib

        addon = Path(__file__).resolve().parents[1] / 'scripts/pilot_addons/jakh_manufacturing'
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
