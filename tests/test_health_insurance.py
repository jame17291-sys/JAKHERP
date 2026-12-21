"""HR-21: health insurance per worker is installed, listed in the document history and linked to the visa
checklist (static, no ORM)."""
import ast
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'jakh.health.insurance'


class HealthInsurance(unittest.TestCase):
    def test_the_screens_load_and_only_hr_has_access(self):
        manifest = ast.literal_eval((ROOT / 'addons/jakh_resources/__manifest__.py').read_text())
        self.assertIn('views/health_insurance_views.xml', manifest['data'])
        self.assertGreater(manifest['data'].index('views/health_insurance_views.xml'),
                           manifest['data'].index('views/document_renewal_views.xml'), 'after the renewal form it extends')
        rows = [line.split(',') for line in (ROOT / 'addons/jakh_resources/security/ir.access.csv').read_text().splitlines()
                if ',%s,' % MODEL in line]
        self.assertEqual({row[3] for row in rows}, {'hr.group_hr_user', ''}, 'HR officers, and the company rule')

    def test_it_is_in_the_document_history_and_its_acceptance_list(self):
        for path in ('addons/jakh_core/chatter_history.py', 'deploy/release/r44_checks/history.py'):
            self.assertIn("'%s'" % MODEL, (ROOT / path).read_text(), path)
        self.assertIn("'%s'" % MODEL, (ROOT / 'addons/jakh_core/excel_registry.py').read_text())

    def test_the_visa_checklist_checks_the_insurance(self):
        root = ET.parse(ROOT / 'addons/jakh_resources/data/document_renewal_data.xml').getroot()
        step = root.find(".//record[@id='document_step_visa_insurance']")
        self.assertIsNotNone(step)
        self.assertEqual(step.find("field[@name='document']").text, 'visa')
        self.assertEqual(root.find('data').get('noupdate'), '1', 'HR keeps its own changes to the checklist')

    def test_nothing_contacts_an_insurer_or_broker(self):
        source = (ROOT / 'addons/jakh_resources/models/health_insurance.py').read_text()
        for term in ('requests', 'urllib', 'http', 'smtp', 'send_mail'):
            self.assertNotIn(term, source.lower().replace('http://', ''), term)


if __name__ == '__main__':
    unittest.main()
