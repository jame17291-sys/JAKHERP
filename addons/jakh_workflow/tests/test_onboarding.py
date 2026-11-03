"""Project set-up checklist: statuses from real records, roles act with their own rights."""
from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestProjectOnboarding(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.manager = new_test_user(cls.env, login='setup.director', groups='jakh_core.group_manager', context=context)
        cls.engineer = new_test_user(cls.env, login='setup.engineer', groups='jakh_core.group_technical', context=context)
        cls.income = cls.env['account.account'].create({'name': 'Synthetic set-up income', 'code': 'SETUP903',
            'account_type': 'income', 'company_ids': [Command.set(cls.company.ids)]})
        cls.sales = cls.env['account.journal'].create({'name': 'Set-up sales', 'code': 'SUS', 'type': 'sale',
            'company_id': cls.company.id, 'default_account_id': cls.income.id})
        cls.client = cls.env['res.partner'].create({'name': 'Synthetic set-up client'})
        cls.unit = cls.env.ref('uom.product_uom_unit')

    def test_direct_project_goes_through_the_steps(self):
        setup = self.env['jakh.project.onboarding'].with_user(self.manager).create({
            'path': 'direct', 'new_project_name': 'Synthetic onboarding tower', 'client_id': self.client.id})
        self.assertEqual((setup.step_project, setup.progress), ('todo', 0))
        setup.action_step_project()
        project = setup.project_id
        self.assertEqual((project.name, setup.step_project, setup.progress), ('Synthetic onboarding tower', 'done', 17))
        wbs = self.env['jakh.wbs'].with_user(self.manager).create({'name': 'Superstructure', 'code': 'SET-01',
            'project_id': project.id, 'budget_amount': 5000})
        self.assertEqual((setup.step_boq, setup.step_budget), ('todo', 'todo'))
        contract = self.env['jakh.project.contract'].with_user(self.manager).create({
            'name': 'Synthetic set-up contract', 'project_id': project.id, 'partner_id': self.client.id,
            'journal_id': self.sales.id, 'income_account_id': self.income.id,
            'line_ids': [Command.create({'name': 'Concrete frame', 'code': 'SET-BOQ', 'wbs_id': wbs.id,
                                         'uom_id': self.unit.id, 'quantity': 10, 'unit_price': 600})]})
        setup.invalidate_recordset()
        self.assertEqual(setup.step_boq, 'done')
        self.assertEqual(setup.action_step_budget()['domain'], [('project_id', '=', project.id)])
        wbs.action_release()
        setup.invalidate_recordset()
        self.assertEqual(setup.step_budget, 'done')
        setup.write({'team_line_ids': [Command.create({'role': 'project_manager', 'user_id': self.manager.id}),
                                       Command.create({'role': 'site_engineer', 'user_id': self.engineer.id})]})
        with self.assertRaises(AccessError):
            setup.with_user(self.engineer).action_apply_team()
        setup.action_apply_team()
        self.assertEqual((setup.step_team, project.user_id), ('done', self.manager))
        self.assertIn(self.engineer.partner_id, project.message_partner_ids)
        setup.write({'team_line_ids': [Command.create({'role': 'storekeeper', 'user_id': self.engineer.id})]})
        self.assertEqual(setup.step_team, 'todo', 'a changed team is applied again')
        setup.action_apply_team()
        self.assertEqual(setup.step_activate, 'todo')
        self.assertEqual(setup.action_step_activate()['res_id'], contract.id)
        contract.action_activate()
        setup.invalidate_recordset()
        # Mobilisation follows activation (plan M3, critique 53): a new project still has its plan to prepare.
        self.assertEqual((setup.step_activate, setup.step_mobilise, setup.progress), ('done', 'todo', 83))
        self.assertEqual(project.action_jakh_onboarding()['res_id'], setup.id)

    def test_team_needs_one_project_manager_and_tender_needs_an_estimate(self):
        setup = self.env['jakh.project.onboarding'].with_user(self.manager).create({'path': 'tender'})
        with self.assertRaises(ValidationError):
            setup.action_step_project()
        direct = self.env['jakh.project.onboarding'].with_user(self.manager).create({
            'path': 'direct', 'new_project_name': 'Synthetic team check'})
        pm = new_test_user(self.env, login='setup.pm', groups='jakh_core.group_project_manager',
                           context={'no_reset_password': True})
        with self.assertRaises(AccessError):
            direct.with_user(pm).action_step_project()  # a director creates the project and its cost centre
        self.assertFalse(direct.project_id)
        direct.action_step_project()
        direct.write({'team_line_ids': [Command.create({'role': 'site_engineer', 'user_id': self.engineer.id})]})
        with self.assertRaises(ValidationError):
            direct.action_apply_team()
