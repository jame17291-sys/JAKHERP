"""Prevent payroll screens and validation paths from losing Arabic coverage."""
import ast
from pathlib import Path
import unittest
from xml.etree import ElementTree

import polib

ROOT = Path(__file__).resolve().parents[1]


class PayrollTranslations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = polib.pofile(ROOT/'addons/jakh_resources/i18n/ar.po')

    def translated(self, message):
        entry = self.catalog.find(message)
        self.assertIsNotNone(entry, message)
        self.assertRegex(entry.msgstr, r'[\u0600-\u06ff]', message)
        self.assertTrue(entry.occurrences, message)
        self.assertRegex(entry.comment, r'^modules?: jakh_resources(?:$|\n)', message)

    def test_payroll_validation_and_pending_status_are_translated(self):
        terms = set()
        for node in ast.walk(ast.parse((ROOT/'addons/jakh_resources/models/payroll.py').read_text())):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == '_' and node.args
                    and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                terms.add(node.args[0].value)
        self.assertIn('Pending agent selection', terms)
        for message in terms:
            with self.subTest(message=message):
                self.translated(message)

    def test_payroll_buttons_and_payslip_headings_are_translated(self):
        tree = ElementTree.parse(ROOT/'addons/jakh_resources/views/payroll_views.xml')
        terms = {element.get('string') for element in tree.iter() if element.get('string')}
        for template in tree.iter('template'):
            terms.update(element.text.strip() for element in template.iter()
                         if element.text and element.text.strip())
        for message in terms | {'Payroll', 'My payslips', 'WPS status'}:
            with self.subTest(message=message):
                self.translated(message)


if __name__ == '__main__':
    unittest.main()
