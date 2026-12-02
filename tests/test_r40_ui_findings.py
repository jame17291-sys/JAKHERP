"""Source checks for the six findings of the R40 browser check (16 November 2026).

1 portal counts use singular, dual and plural forms; 2-3 the task label and default task stages have
Arabic wording; 4 project names keep their own direction on cards; 5 English dates read day/month/year
(owner decision, 17 November 2026); 6 every page names its language. Native behaviour is covered by
jakh_core test_project_language, jakh_branding test_page_language and jakh_portal test_count_phrases.
"""
import ast
import importlib.util
import os
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ADDONS = ROOT / 'addons'
ARABIC = re.compile('[؀-ۿ]')
NATIVE_SOURCE = Path(os.environ['JAKH_NATIVE_SOURCE']) if os.environ.get('JAKH_NATIVE_SOURCE') else None


def version_key(version):
    return tuple(int(part) for part in version.split('.'))


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def literal(path, name):
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Assign) and any(getattr(target, 'id', None) == name for target in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError('%s not found in %s' % (name, path))


def manifest(module):
    return ast.literal_eval((ADDONS / module / '__manifest__.py').read_text())


class TestPluralRules(unittest.TestCase):
    plural = load(ADDONS / 'jakh_core/plural.py', 'jakh_plural_under_test')

    def test_cldr_categories(self):
        category = self.plural.plural_category
        self.assertEqual([category('en_US', n) for n in (0, 1, 2, 5)], ['other', 'one', 'other', 'other'])
        arabic = {0: 'zero', 1: 'one', 2: 'two', 3: 'few', 10: 'few', 11: 'many', 99: 'many', 100: 'other',
                  101: 'other', 102: 'other', 103: 'few', 110: 'few', 111: 'many', 199: 'many', 200: 'other', 1011: 'many'}
        for count, expected in arabic.items():
            with self.subTest(count=count):
                self.assertEqual(category('ar_001', count), expected)
        self.assertEqual(category('ar', 2), 'two')
        self.assertEqual(category(None, 1), 'one')

    def test_missing_category_uses_other(self):
        forms = {'en': {'other': '{count} overdue'}, 'ar': {'one': 'بند واحد متأخر', 'other': '{count} بند متأخر'}}
        self.assertEqual(self.plural.count_phrase('en_US', 1, forms), '1 overdue')
        self.assertEqual(self.plural.count_phrase('ar_001', 0, forms), '0 بند متأخر')
        self.assertEqual(self.plural.count_phrase('ar_001', 1, forms), 'بند واحد متأخر')

    def test_no_framework_import(self):
        source = (ADDONS / 'jakh_core/plural.py').read_text()
        self.assertNotIn('import odoo', source)
        self.assertNotIn('from odoo', source)


class TestPortalCounts(unittest.TestCase):
    forms = literal(ADDONS / 'jakh_portal/controllers/views.py', 'COUNT_FORMS')
    plural = TestPluralRules.plural

    def test_every_phrase_has_both_languages_and_arabic_number_forms(self):
        self.assertEqual(set(self.forms), {'rfi', 'submittal', 'ncr', 'inspection', 'overdue', 'days_late'})
        for kind, forms in self.forms.items():
            with self.subTest(kind=kind):
                self.assertEqual(set(forms), {'en', 'ar'})
                self.assertLessEqual(set(forms['en']), {'one', 'other'})
                self.assertLessEqual({'one', 'two', 'few', 'other'}, set(forms['ar']))
                self.assertLessEqual(set(forms['ar']), set(self.plural.ARABIC_CATEGORIES))
                for category, text in forms['en'].items():
                    self.assertIn('{count}', text)
                    self.assertIsNone(ARABIC.search(text))
                for category, text in forms['ar'].items():
                    self.assertRegex(text, ARABIC)
                    # One and two are said in words (dual); every other form shows the number.
                    self.assertEqual('{count}' in text, category not in ('one', 'two'), (kind, category))
                if 'other' in forms['en'] and 'one' in forms['en']:
                    self.assertNotEqual(forms['en']['one'], forms['en']['other'])

    def test_the_reported_phrases_now_read_correctly(self):
        phrase = self.plural.count_phrase
        self.assertEqual(phrase('en_US', 1, self.forms['submittal']), '1 submittal')
        self.assertEqual(phrase('en_US', 1, self.forms['ncr']), '1 NCR to verify')
        self.assertEqual(phrase('en_US', 2, self.forms['rfi']), '2 RFIs')
        self.assertEqual(phrase('ar_001', 1, self.forms['submittal']), 'طلب اعتماد واحد')
        self.assertEqual(phrase('ar_001', 2, self.forms['rfi']), 'طلبا استيضاح')
        self.assertEqual(phrase('ar_001', 5, self.forms['submittal']), '5 طلبات اعتماد')
        self.assertEqual(phrase('ar_001', 15, self.forms['inspection']), '15 فحصًا')
        self.assertEqual(phrase('ar_001', 100, self.forms['inspection']), '100 فحص')

    def test_templates_no_longer_glue_a_number_to_a_fixed_plural(self):
        fixed = re.compile(r'<t t-out="[^"]+"/> ?(RFIs|submittals|NCRs|inspections|days late|overdue)')
        for name in ('portal_consultant_templates.xml', 'portal_templates.xml'):
            source = (ADDONS / 'jakh_portal/views' / name).read_text()
            with self.subTest(template=name):
                self.assertIsNone(fixed.search(source))
        consultant = (ADDONS / 'jakh_portal/views/portal_consultant_templates.xml').read_text()
        self.assertIn('t-foreach="summary" t-as="part"', consultant)
        self.assertIn("t-out=\"view['days_late_text']\"", consultant)
        project = (ADDONS / 'jakh_portal/views/portal_templates.xml').read_text()
        self.assertIn("t-foreach=\"view['summary']\" t-as=\"part\"", project)
        self.assertIn("t-out=\"view['late_text']\"", project)
        self.assertIn("t-out=\"row['late_text']\"", project)

    def test_retired_catalogue_entries_are_gone(self):
        catalogue = (ADDONS / 'jakh_portal/i18n/ar.po').read_text()
        for msgid in ('RFIs ·', 'submittals ·', 'NCRs to verify ·', 'NCRs to verify', 'inspections', 'overdue', 'days late'):
            self.assertNotIn('\nmsgid "%s"\n' % msgid, catalogue)


class TestTaskWording(unittest.TestCase):
    def test_arabic_catalogue_has_the_label_and_stage_wording(self):
        import polib
        catalogue = {entry.msgid: entry for entry in polib.pofile(str(ADDONS / 'jakh_core/i18n/ar.po'))}
        expected = {'Tasks': 'مهام', 'New': 'جديد', 'In Progress': 'قيد التنفيذ', 'Done': 'منجز', 'Cancelled': 'تم الإلغاء',
                    'To plan': 'بانتظار التخطيط', 'In progress': 'قيد التنفيذ'}
        for msgid, msgstr in expected.items():
            with self.subTest(msgid=msgid):
                entry = catalogue[msgid]
                self.assertEqual(entry.msgstr, msgstr)
                # The native reader serves a message to Python code only with this flag and a code reference.
                self.assertIn('odoo-python', entry.comment)
                self.assertIn(('code:addons/jakh_core/models/project_language.py', '0'), entry.occurrences)

    def test_upgrade_step_and_versions(self):
        # R42 installed these versions; later releases (R43) may only move them forward.
        for module, version in (('jakh_core', '20.0.2.31.0'), ('jakh_branding', '20.0.1.20.2'), ('jakh_portal', '20.0.3.0.5')):
            self.assertGreaterEqual(version_key(manifest(module)['version']), version_key(version), module)
        script = (ADDONS / 'jakh_core/migrations/20.0.2.31.0/post-migrate.py').read_text()
        self.assertIn('fill_all(', script)
        self.assertIn('views/project_language_views.xml', manifest('jakh_core')['data'])
        source = (ADDONS / 'jakh_core/models/project_language.py').read_text()
        self.assertIn('def create(self, vals_list)', source)
        self.assertIn("_lt('Tasks')", source)


class TestEnglishDates(unittest.TestCase):
    def test_english_reads_day_month_year_on_install_and_every_update(self):
        source = (ADDONS / 'jakh_core/models/language.py').read_text()
        self.assertEqual(literal(ADDONS / 'jakh_core/models/language.py', 'DAY_MONTH_YEAR'), '%d/%m/%Y')
        self.assertEqual(literal(ADDONS / 'jakh_core/models/language.py', 'ENGINE_US_ORDER'), '%m/%d/%Y')
        self.assertIn('if english.date_format == ENGINE_US_ORDER:', source, 'a format an administrator chose stays')
        self.assertIn('data/date_format.xml', manifest('jakh_core')['data'])
        data = ET.parse(ADDONS / 'jakh_core/data/date_format.xml').getroot()
        self.assertNotEqual(data.get('noupdate'), '1', 'runs on every update: base data reload puts the US order back')
        self.assertEqual([(f.get('model'), f.get('name')) for f in data.iter('function')],
                         [('res.lang', '_jakh_use_day_month_year')])

    def test_readable_english_dates_use_uae_english_in_every_bundle(self):
        for bundle in ('web._assets_core', 'web.assets_frontend'):  # the portal bundle lists core files itself
            self.assertIn('jakh_branding/static/src/date_locale.js', manifest('jakh_branding')['assets'][bundle], bundle)
        source = (ADDONS / 'jakh_branding/static/src/date_locale.js').read_text()
        self.assertIn('export const UAE_ENGLISH = "en-AE";', source)
        self.assertIn('/^en(-US)?$/i', source, 'only English (US) is mapped; Arabic and others pass through')
        workflow = (ROOT / '.github/workflows/quality.yml').read_text()
        self.assertIn('node tests/test_date_locale_frontend.mjs', workflow)

    @unittest.skipUnless(NATIVE_SOURCE, 'Set JAKH_NATIVE_SOURCE to check the engine default')
    def test_engine_default_is_the_us_order_this_replaces(self):
        import csv
        with open(NATIVE_SOURCE / 'odoo/addons/base/data/res.lang.csv', newline='') as stream:
            rows = {row['code']: row for row in csv.DictReader(stream)}
        self.assertEqual(rows['en_US']['date_format'], '%m/%d/%Y')
        self.assertEqual(rows['ar_001']['date_format'], '%d/%m/%Y')


class TestSourceCandidate(unittest.TestCase):
    """deploy/release/r40_ui_findings_candidate.py tells the next release what to carry."""
    candidate = load(ROOT / 'deploy/release/r40_ui_findings_candidate.py', 'r40_ui_findings_candidate_under_test')

    def git(self, *args):
        import subprocess
        return subprocess.run(['git', *args], cwd=ROOT, capture_output=True)

    def test_versions_files_and_new_files(self):
        for module, version in self.candidate.VERSION_CHANGES.items():
            self.assertGreaterEqual(version_key(manifest(module)['version']), version_key(version), module)
        self.assertEqual(len(self.candidate.FILES), len(set(self.candidate.FILES)))
        self.assertLessEqual(set(self.candidate.NEW_FILES), set(self.candidate.FILES))
        if self.git('cat-file', '-e', self.candidate.PARENT_SOURCE + '^{commit}').returncode:
            self.skipTest('parent commit not in this clone')
        for path in self.candidate.FILES:
            with self.subTest(path=path):
                self.assertNotIn('/tests/', path)
                parent = self.git('show', self.candidate.PARENT_SOURCE + ':' + path)
                if path in self.candidate.NEW_FILES:
                    self.assertNotEqual(parent.returncode, 0, 'new runtime files must be absent from the parent')
                else:
                    self.assertNotEqual(parent.stdout, (ROOT / path).read_bytes(), 'listed files changed from the parent')


class TestPageMarkup(unittest.TestCase):
    def test_project_card_name_takes_its_own_direction(self):
        tree = ET.parse(ADDONS / 'jakh_core/views/project_language_views.xml')
        record = tree.find(".//record[@id='project_card_name_direction']")
        self.assertEqual(record.find("field[@name='inherit_id']").get('ref'), 'project.view_project_card')
        xpath = record.find(".//xpath")
        self.assertEqual(xpath.get('expr'), "//span[field[@name='display_name']]")
        self.assertEqual(xpath.find("attribute[@name='dir']").text, 'auto')

    @unittest.skipUnless(NATIVE_SOURCE, 'Set JAKH_NATIVE_SOURCE to check the native card')
    def test_the_native_card_has_exactly_one_truncated_name(self):
        from lxml import etree
        views = etree.parse(str(NATIVE_SOURCE / 'odoo/addons/project/views/project_project_views.xml'))
        card = views.xpath("//record[@id='view_project_card']/field[@name='arch']")[0]
        spans = card.xpath(".//span[field[@name='display_name']]")
        self.assertEqual(len(spans), 1)
        self.assertIn('text-truncate', spans[0].get('class'))

    def test_every_page_names_its_language(self):
        tree = ET.parse(ADDONS / 'jakh_branding/views/branding_templates.xml')
        layout = tree.find(".//template[@id='layout_brand']")
        self.assertEqual(layout.get('inherit_id'), 'web.layout')
        html = [x for x in layout.findall('xpath') if x.get('expr') == '//html']
        self.assertEqual(len(html), 1)
        self.assertEqual(html[0].find("attribute[@name='t-att-lang']").text, "lang and lang.replace('_', '-')")


if __name__ == '__main__':
    unittest.main()
