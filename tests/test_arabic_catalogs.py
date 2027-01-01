"""Static regression coverage for native Arabic catalogs (run in the Odoo venv)."""
import ast
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

import polib


ADDONS = Path(__file__).resolve().parents[1] / 'addons'
PLACEHOLDER = re.compile(r'%(?:\([^)]+\))?[#0 +\-]*\d*(?:\.\d+)?[a-zA-Z%]')
UNAMBIGUOUS_PLACEHOLDER = re.compile(r'%(?:\([^)]+\))?[#0+\-]*\d*(?:\.\d+)?[a-zA-Z%]')


def formatted_messages(module):
    """Whitespace printf flags apply only to actual formatted Python calls.

    Without arguments, native translation correctly treats '100% after' as
    literal prose, not an ascii conversion named '% a'. Keep full placeholder
    checks for calls that really interpolate positional or named arguments.
    """
    result = set()
    for source in module.rglob('*.py'):
        if 'tests' in source.relative_to(module).parts:
            continue
        for node in ast.walk(ast.parse(source.read_text())):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, 'attr', None)
            if (name in ('_', '_lt') and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str) and (len(node.args) > 1 or node.keywords)):
                result.add(node.args[0].value)
    return result


class TestArabicCatalogs(unittest.TestCase):
    def test_every_custom_module_has_complete_non_fuzzy_arabic_catalog(self):
        modules = sorted(path.parent for path in ADDONS.glob('*/__manifest__.py'))
        self.assertEqual({module.name for module in modules}, {
            'jakh_core', 'jakh_estimate', 'jakh_operations', 'jakh_assurance',
            'jakh_migration', 'jakh_workflow', 'jakh_branding', 'jakh_designer', 'jakh_resources', 'jakh_portal',
            'jakh_mcp', 'jakh_meeting', 'jakh_ai', 'jakh_assistant', 'jakh_health', 'jakh_manufacturing',
            'jakh_einvoice', 'jakh_steel'})
        for module in modules:
            with self.subTest(module=module.name):
                catalog = polib.pofile(str(module / 'i18n/ar.po'))
                self.assertTrue(catalog)
                self.assertEqual(catalog.metadata['Language'], 'ar')
                self.assertFalse(catalog.untranslated_entries())
                self.assertFalse(catalog.fuzzy_entries())
                self.assertEqual(len({entry.msgid for entry in catalog}), len(catalog))
                interpolated = formatted_messages(module)
                for entry in catalog:
                    self.assertRegex(entry.comment, r'^modules?: \w+',
                                     'Native translation import requires the module marker: ' + entry.msgid)
                    for path, line in entry.occurrences:
                        # The native reader parses a code reference's line number; without one the whole
                        # catalog fails to load (31 October 2026).
                        if path.startswith('code:'):
                            self.assertTrue(line.isdigit(), 'A code reference needs its line number: %s (%s)' % (path, entry.msgid))
                    pattern = PLACEHOLDER if entry.msgid in interpolated or 'python-format' in entry.flags else UNAMBIGUOUS_PLACEHOLDER
                    self.assertEqual(sorted(pattern.findall(entry.msgid)),
                                     sorted(pattern.findall(entry.msgstr)), entry.msgid)

    def test_words_added_for_engine_screens_are_complete_and_keep_their_markup(self):
        catalog = polib.pofile(str(ADDONS / 'jakh_manufacturing/i18n_extra/ar.po'))
        self.assertEqual(len({entry.msgid for entry in catalog}), len(catalog))
        tags = re.compile(r'<[^>]*>')
        for entry in catalog:
            with self.subTest(entry=entry.msgid):
                self.assertRegex(entry.msgstr, '[\u0600-\u06ff]|BIC/SWIFT')
                self.assertRegex(entry.comment, r'^modules?: \w+')
                self.assertTrue(entry.occurrences)
                self.assertFalse([path for path, _line in entry.occurrences if ':jakh_' in path])
                bare = [[re.sub(r'(title|aria-label|placeholder)="[^"]*"', r'\1', tag) for tag in tags.findall(text)]
                        for text in (entry.msgid, entry.msgstr)]
                self.assertEqual(*bare)

    def test_python_literal_markers_have_native_catalog_entries(self):
        for module in sorted(path.parent for path in ADDONS.glob('*/__manifest__.py')):
            messages = {entry.msgid: entry for entry in polib.pofile(str(module / 'i18n/ar.po'))}
            for source in module.rglob('*.py'):
                if 'tests' in source.relative_to(module).parts:
                    continue
                tree = ast.parse(source.read_text(), filename=str(source))
                for node in ast.walk(tree):
                    if not isinstance(node, ast.Call) or not node.args:
                        continue
                    name = node.func.id if isinstance(node.func, ast.Name) else (
                        node.func.attr if isinstance(node.func, ast.Attribute) else None)
                    if name not in ('_', '_lt') or not isinstance(node.args[0], ast.Constant):
                        continue
                    message = node.args[0].value
                    if isinstance(message, str):
                        self.assertTrue(message in messages, f'{source}:{node.lineno}: Missing Arabic term: {message}')
                        # The engine loads a Python string's translation only from entries marked
                        # odoo-python; without it Arabic users read English (31 October 2026).
                        self.assertIn('odoo-python', messages[message].comment or '',
                                      f'{source}:{node.lineno}: Arabic term not marked odoo-python: {message}')

    def test_project_overview_includes_multiline_explanations_and_form_shortcut(self):
        module = ADDONS / 'jakh_operations'
        catalog = {entry.msgid: entry for entry in polib.pofile(str(module / 'i18n/ar.po'))}
        source = module / 'static/src/project_workspace.js'
        for literal in re.findall(r'_t\(\s*("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')', source.read_text()):
            message = ast.literal_eval(literal)
            self.assertIn(message, catalog, message)
            self.assertIn('odoo-javascript', catalog[message].comment, message)
        self.assertIn(('model_terms:ir.ui.view,arch_db:jakh_operations.project_process_navigation', ''),
                      catalog['Project overview'].occurrences)

    def test_frontend_messages_use_native_javascript_catalog_markers(self):
        for module in ('jakh_core', 'jakh_branding', 'jakh_meeting', 'jakh_ai'):
            catalog = {entry.msgid: entry for entry in polib.pofile(str(ADDONS / module / 'i18n/ar.po'))}
            for source in (ADDONS / module / 'static/src').glob('*.js'):
                for literal in re.findall(r'_t\(("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')', source.read_text()):
                    message = ast.literal_eval(literal)
                    self.assertIn(message, catalog, source)
                    self.assertIn('odoo-javascript', catalog[message].comment, message)

    def test_native_menu_override_references_are_retained(self):
        catalog = polib.pofile(str(ADDONS / 'jakh_core/i18n/ar.po'))
        references = {reference for entry in catalog for reference, line in entry.occurrences}
        for xmlid in ('crm.crm_menu_root', 'sale.sale_menu_root', 'project.menu_main_pm',
                      'purchase.menu_purchase_root', 'stock.menu_stock_root', 'account.menu_finance',
                      'contacts.menu_contacts', 'mail.menu_root_discuss', 'project_todo.menu_todo_todos',
                      'spreadsheet_dashboard.spreadsheet_dashboard_menu_root',
                      'spreadsheet_dashboard.spreadsheet_dashboard_menu_configuration'):
            self.assertIn('model:ir.ui.menu,name:' + xmlid, references)

    def test_plant_hire_charge_screens_have_arabic_view_terms(self):
        """The engine imports view terms per view: a term needs an entry that names the view it is on, or
        Arabic users read English there, as on Plant hours from site diaries before the plan E3 review."""
        module = ADDONS / 'jakh_resources'
        references = {}
        for entry in polib.pofile(str(module / 'i18n/ar.po')):
            for reference, line in entry.occurrences:
                references.setdefault(reference, set()).add(entry.msgid)
        for record in ET.parse(module / 'views/resource_charge_views.xml').iter('record'):
            if record.get('model') != 'ir.ui.view':
                continue
            terms = set()
            for node in record.find("field[@name='arch']").iter():
                terms.update(node.get(name) for name in ('string', 'help', 'sum', 'confirm', 'placeholder') if node.get(name))
                if node.tag == 'p' and (node.text or '').strip():
                    terms.add(' '.join(node.text.split()))
            with self.subTest(view=record.get('id')):
                self.assertFalse(terms - references.get('model_terms:ir.ui.view,arch_db:jakh_resources.' + record.get('id'), set()))


if __name__ == '__main__':
    unittest.main()
