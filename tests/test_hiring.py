"""HR-23: Odoo's recruitment app joins the reviewed runtime, and the shipped onboarding checklist (static, no ORM)."""
import ast
import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
RECRUITMENT = {'hr_recruitment', 'attachment_indexation', 'hr_recruitment_skills', 'hr_recruitment_sms'}


class Recruitment(unittest.TestCase):
    def test_the_recruitment_app_and_its_automatic_bridges_are_in_the_reviewed_inventory(self):
        profile = json.loads((ROOT / 'deploy/runtime-modules.json').read_text())
        installed = set(profile['installedModules'])
        self.assertLessEqual(RECRUITMENT, installed)
        self.assertNotIn('hr_recruitment', profile['excludedOptionalModules'])
        # Public online recruitment stays out.
        self.assertIn('website_hr_recruitment', profile['excludedOptionalModules'])
        self.assertFalse(installed & set(profile['excludedOptionalModules']))
        manifest = ast.literal_eval((ROOT / 'addons/jakh_resources/__manifest__.py').read_text())
        self.assertIn('hr_recruitment', manifest['depends'])
        for path in ('data/onboarding_plan_data.xml', 'views/hiring_views.xml'):
            self.assertIn(path, manifest['data'])

    def test_the_shipped_checklist_is_written_once_and_counts_from_the_hiring_day(self):
        root = ET.parse(ROOT / 'addons/jakh_resources/data/onboarding_plan_data.xml').getroot()
        data = root.find('data')
        self.assertEqual(data.get('noupdate'), '1', 'Later updates keep the steps HR changed')
        plan = data.find("record[@model='mail.activity.plan']")
        self.assertEqual(plan.find("field[@name='res_model']").text, 'hr.employee')
        steps = data.findall("record[@model='mail.activity.plan.template']")
        self.assertEqual(len(steps), 11)
        for step in steps:
            with self.subTest(step=step.get('id')):
                self.assertEqual(step.find("field[@name='delay_from']").text, 'after_plan_date')
                self.assertIn(step.find("field[@name='responsible_type']").text, ('on_demand', 'manager'))


if __name__ == '__main__':
    unittest.main()
