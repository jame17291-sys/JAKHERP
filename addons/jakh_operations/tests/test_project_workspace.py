from datetime import timedelta
from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import tagged, TransactionCase, new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestProjectWorkspace(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        values = {'company_id': company.id, 'company_ids': [Command.set(company.ids)],
                  'context': {'no_reset_password': True, 'tracking_disable': True}}
        cls.manager = new_test_user(cls.env, login='workspace.manager', groups='jakh_core.group_manager', **values)
        cls.technical = new_test_user(cls.env, login='workspace.technical', groups='jakh_core.group_technical', **values)
        cls.project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Workspace evidence project', 'company_id': company.id, 'privacy_visibility': 'employees'})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({
            'project_id': cls.project.id, 'name': 'Foundation', 'code': 'WORK-01', 'budget_amount': 1000})
        cls.wbs.action_release()

    def test_budget_fallback_is_explicit_and_no_wip_is_not_zero(self):
        brief = self.project.with_user(self.manager).get_jakh_project_workspace()
        self.assertEqual(brief['fallback_count'], 1)
        self.assertIsNone(brief['forecasts'][0]['date'])
        self.assertFalse(brief['wip']['available'])
        self.assertIsNone(brief['wip']['earned'])
        self.assertEqual(brief['cards'][1]['value'], 1000)
        self.assertTrue(all(item['action']['domain'][0] == ('company_id', '=', self.env.company.id)
                            for item in brief['sources']))

    def test_empty_project_does_not_look_like_zero_cost_or_margin(self):
        empty = self.env['project.project'].with_user(self.manager).create({
            'name': 'No budget yet', 'company_id': self.env.company.id})
        brief = empty.get_jakh_project_workspace()
        self.assertFalse(brief['has_basis'])
        self.assertTrue(all(card['value'] is None for card in brief['cards']))

    def test_approved_forecast_basis_and_staleness_use_the_same_control_facts(self):
        day = fields.Date.context_today(self.project) - timedelta(days=45)
        self.env['jakh.project.control.entry'].with_user(self.manager)._record(
            name='Approved forecast source', company=self.env.company, project=self.project, wbs=self.wbs,
            entry_type='forecast_final_cost', amount=1250, source_model=self.wbs._name,
            source_id=self.wbs.id, source_key='workspace-forecast', entry_date=day)
        brief = self.project.with_user(self.manager).get_jakh_project_workspace()
        self.assertEqual(brief['fallback_count'], 0)
        self.assertEqual(brief['stale_count'], 1)
        self.assertIsNone(brief['margin_movement'])  # No approved contract revenue basis in this fixture.
        self.assertFalse(brief['has_contract_basis'])
        self.assertEqual(brief['cards'][1]['value'], 1250)

    def test_technical_user_cannot_read_financial_workspace(self):
        with self.assertRaises(AccessError):
            self.project.with_user(self.technical).get_jakh_project_workspace()

    def test_cross_company_selection_refused(self):
        other = self.env['res.company'].create({'name': 'Workspace other company'})
        project = self.env['project.project'].create({'name': 'Other company work', 'company_id': other.id})
        with self.assertRaises(AccessError):
            project.with_user(self.manager).get_jakh_project_workspace()
