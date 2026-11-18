"""The Delegations screen explains itself in English and Arabic (R44, 18 November 2026).

The owner asked whether delegation really works and whether people understand it. Static checks: every term
of the explanation, the delegation views and the scheduled job has Arabic that names where it is used; the
date columns read "From" and "To"; the documents covered are not hard-coded on the screen; the Documentation
article says what a delegation covers and what it does not, in both languages.
"""
import ast
import json
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

import polib

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / 'addons/jakh_core'


def catalog():
    references = {}
    entries = {}
    for entry in polib.pofile(str(CORE / 'i18n/ar.po')):
        entries[entry.msgid] = entry
        for reference, _line in entry.occurrences:
            references.setdefault(reference, set()).add(entry.msgid)
    return entries, references


class TestDelegationScreen(unittest.TestCase):
    def test_every_explanation_term_has_arabic(self):
        entries, references = catalog()
        terms = set()
        for template in ET.parse(CORE / 'static/src/delegations.xml').getroot():
            for node in template.iter():
                for text in (node.text, node.tail):
                    text = ' '.join((text or '').split())
                    if text and re.search('[A-Za-z]', text):
                        terms.add(text)
        self.assertIn('How delegation works', terms)
        self.assertFalse(terms - references.get('code:addons/jakh_core/static/src/delegations.xml', set()))
        for term in terms:
            self.assertTrue(entries[term].msgstr, term)
            self.assertIn('odoo-javascript', entries[term].comment, term)

    def test_delegation_views_and_job_have_arabic(self):
        entries, references = catalog()
        root = ET.parse(CORE / 'views/approval_views.xml').getroot()
        for record in root.iter('record'):
            if record.get('model') != 'ir.ui.view' or 'delegation' not in record.get('id'):
                continue
            terms = set()
            for node in record.find("field[@name='arch']").iter():
                if node.tag == 'widget' and node.get('name') == 'web_ribbon':
                    terms.add(node.get('title'))
                terms.update(node.get(name) for name in ('string', 'placeholder') if node.get(name))
            with self.subTest(view=record.get('id')):
                self.assertFalse(terms - references.get('model_terms:ir.ui.view,arch_db:jakh_core.' + record.get('id'), set()))
        self.assertIn('JAKH: approval delegation to-dos',
                      references['model:ir.actions.server,name:jakh_core.cron_approval_delegation_todos_ir_actions_server'])
        prefix = 'model:ir.model.fields,field_description:jakh_core.field_jakh_approval_delegation__'
        self.assertEqual(references[prefix + 'date_from'], {'From'})
        self.assertEqual(references[prefix + 'date_to'], {'To'})
        self.assertNotIn('Date From', entries)
        for value in ('active', 'upcoming', 'ended'):
            self.assertTrue(references['model:ir.model.fields.selection,name:jakh_core.selection__jakh_approval_delegation__status__' + value])

    def test_the_screen_lists_kinds_from_the_engine_only(self):
        source = (CORE / 'static/src/delegations.js').read_text()
        labels = re.findall(r"'jakh\.[a-z.]+': _\('([^']+)'\)", (CORE / 'models/approvals.py').read_text())
        self.assertGreater(len(labels), 10)
        for label in labels:
            self.assertNotIn('"%s"' % label, source)
        self.assertIn('get_guide', source)
        model = ast.parse((CORE / 'models/approvals.py').read_text())
        names = {node.name for node in ast.walk(model) if isinstance(node, ast.FunctionDef)}
        self.assertLessEqual({'delegation_kinds', 'get_guide', '_jakh_sync_todos', '_cron_keep_todos', '_jakh_rights_warning'}, names)
        views = (CORE / 'views/approval_views.xml').read_text()
        self.assertIn('js_class="jakh_delegation_list"', views)
        self.assertIn("{'search_default_current': 1}", views)
        self.assertNotIn('<menuitem', views, 'No new menu: the existing Delegations menu and action stay')

    def test_the_article_says_what_a_delegation_covers(self):
        data = json.loads((CORE / 'data/documentation/handbook.json').read_text())
        article = next(row for row in data['articles'] if row['key'] == 'approvals')
        self.assertEqual(article['title']['en'], 'Approvals, delegation and locked records')
        english = ' '.join([article['purpose']['en']] + article['steps']['en'] + article['checks']['en'] + article['terms']['en'])
        for words in ('My Work → Delegations', 'time off, expenses, purchase order confirmation, posting', 'one hop',
                      'final approval', 'Active now, Upcoming and Ended', 'no other permission'):
            self.assertIn(words, english)
        arabic = ' '.join([article['purpose']['ar']] + article['steps']['ar'] + article['checks']['ar'] + article['terms']['ar'])
        for words in ('التفويضات', 'الإجازات والمصروفات', 'خطوة واحدة', 'الاعتماد النهائي', 'سارٍ الآن', 'لا يمنح أي صلاحية أخرى'):
            self.assertIn(words, arabic)
        # The delegation lines (7 steps, 5 checks, 5 terms) plus what other R44 features add (the admin-only delete rule
        # adds one of each); English and Arabic stay line for line.
        for part, least in (('steps', 7), ('checks', 5), ('terms', 5)):
            self.assertGreaterEqual(len(article[part]['en']), least, part)
            self.assertEqual(len(article[part]['en']), len(article[part]['ar']), part)


if __name__ == '__main__':
    unittest.main()
