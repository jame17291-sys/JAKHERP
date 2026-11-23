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
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == '_lt' and node.args
                    and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                terms.add(node.args[0].value)
        self.assertIn('Pending agent selection', terms)
        self.assertGreaterEqual(len(terms), 20)
        source = (ROOT/'addons/jakh_resources/models/payroll.py').read_text()
        self.assertIn("_lt = LazyTranslate('jakh_resources')", source)
        self.assertNotRegex(source, r"self\.env\._\(['\"]")
        for message in terms:
            with self.subTest(message=message):
                self.translated(message)
                self.assertIn('odoo-python', self.catalog.find(message).comment.splitlines())

    def test_payroll_buttons_and_payslip_headings_are_translated(self):
        tree = ElementTree.parse(ROOT/'addons/jakh_resources/views/payroll_views.xml')
        terms = {element.get('string') for element in tree.iter() if element.get('string')}
        report_tree = ElementTree.parse(ROOT/'addons/jakh_resources/report/payslip.xml')
        for template in report_tree.iter('template'):
            terms.update(element.text.strip() for element in template.iter()
                         if element.text and element.text.strip())
        for template in report_tree.iter('template'):
            for element in template.iter():
                if element.text and element.text.strip():
                    self.assertIn(('model_terms:ir.ui.view,arch_db:jakh_resources.payslip_document', ''),
                                  self.catalog.find(element.text.strip()).occurrences)
        for message in terms | {'Payroll', 'My payslips', 'WPS status'}:
            with self.subTest(message=message):
                self.translated(message)

    def test_company_wps_validation_and_controls_are_translated(self):
        source = ROOT/'addons/jakh_resources/models/payroll_wps.py'
        for node in ast.walk(ast.parse(source.read_text())):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == '_lt' and node.args):
                self.translated(node.args[0].value)
        tree = ElementTree.parse(ROOT/'addons/jakh_resources/views/payroll_wps_views.xml')
        for element in tree.iter():
            for attribute in ('string', 'confirm'):
                if element.get(attribute): self.translated(element.get(attribute))
            if element.tag in ('div', 'span') and element.text and element.text.strip():
                self.translated(element.text.strip())


if __name__ == '__main__':
    unittest.main()
