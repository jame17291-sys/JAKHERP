"""Project journey bar (30 October 2026)."""
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestProjectJourney(TransactionCase):
    def test_a_direct_award_project_shows_where_it_stands(self):
        manager = new_test_user(self.env, login='jakh.journey.manager', groups='jakh_core.group_manager', context={'no_reset_password': True})
        project = self.env['project.project'].with_user(manager).create({'name': 'Journey project', 'company_id': self.env.company.id})
        wbs = self.env['jakh.wbs'].with_user(manager).create({'name': 'Works', 'code': 'JRN-01', 'project_id': project.id, 'budget_amount': 100})
        steps = {step['key']: step for step in project.jakh_journey}
        self.assertEqual(list(steps), ['tender', 'estimate', 'contract', 'mobilisation', 'budget', 'procurement', 'progress', 'cost'])
        self.assertEqual(steps['tender']['state'], 'done', 'A project without an estimate is a direct award')
        self.assertEqual(steps['estimate']['state'], 'current')
        wbs.action_release()
        project.invalidate_recordset(['jakh_journey'])
        self.assertEqual({step['key']: step for step in project.jakh_journey}['budget']['state'], 'done', 'Every WBS line is released')
        self.assertEqual(project.with_user(manager).action_jakh_journey('budget')['res_model'], 'jakh.wbs')
