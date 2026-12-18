"""Sentence case for the engine's menu and page names (owner, 18 December 2026). Loads the pure module by path."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'addons/jakh_core/text_case.py'
spec = importlib.util.spec_from_file_location('jakh_text_case', SOURCE)
text_case = importlib.util.module_from_spec(spec)
spec.loader.exec_module(text_case)


class SentenceCase(unittest.TestCase):
    def test_engine_names(self):
        for source, expected in [
            ('Requests for Quotation', 'Requests for quotation'), ('Purchase Orders', 'Purchase orders'),
            ('VAT Report', 'VAT report'), ('RFQs to Approve', 'RFQs to approve'), ('UoM Categories', 'UoM categories'),
            ('Lots/Serial Numbers', 'Lots/serial numbers'), ('Bank Statements (Import)', 'Bank statements (import)'),
            ('Google Calendar', 'Google calendar'), ('Time Off by Monday', 'Time off by Monday'),
            ('Arabic Templates', 'Arabic templates'), ('Earned Value and S-curve', 'Earned value and S-curve'), ('Configuration', 'Configuration'), ('', ''), ('123', '123'),
        ]:
            with self.subTest(source=source):
                self.assertEqual(text_case.sentence_case(source), expected)

    def test_idempotent_and_framework_free(self):
        self.assertEqual(text_case.sentence_case(text_case.sentence_case('Chart of Accounts')), 'Chart of accounts')
        source = SOURCE.read_text()
        self.assertNotIn('import odoo', source)
        self.assertNotIn('from odoo', source)

    def test_menu_set_up_applies_it(self):
        foundation = (ROOT / 'addons/jakh_core/models/foundation.py').read_text()
        self.assertIn('from ..text_case import sentence_case', foundation)
        self.assertIn('self._jakh_sentence_case_native_menus()', foundation)


if __name__ == '__main__':
    unittest.main()
