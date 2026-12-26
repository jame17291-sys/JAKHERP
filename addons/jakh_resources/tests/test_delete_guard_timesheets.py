"""R44 delete rule for timesheets: an uncharged line is the person's draft time; once charged it stays.

The labour charge is the posting step for time (jakh_actual_feed_id). Analytic lines that are not timesheets follow
the general rule (only the administrator deletes them). Synthetic records only.
"""
from datetime import date

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

FEATURE = 'R44 delete rule (timesheets)'


@tagged('post_install', '-at_install', 'jakh')
class TestDeleteGuardTimesheets(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True}
        common = dict(context=context, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.manager = new_test_user(cls.env, login='r44.time.manager', groups='jakh_core.group_manager', **common)
        cls.worker = new_test_user(cls.env, login='r44.time.worker', groups='hr_timesheet.group_hr_timesheet_user,project.group_project_manager', **common)
        cls.employee = cls.env['hr.employee'].create({'name': 'R44 Mason', 'company_id': cls.company.id,
                                                      'user_id': cls.worker.id, 'hourly_cost': 40})
        Account = cls.env['account.account']
        cls.cost = Account.create({'name': 'R44 labour cost', 'code': 'R44L901', 'account_type': 'expense_direct_cost',
                                   'company_ids': [Command.set(cls.company.ids)]})
        cls.clearing = Account.create({'name': 'R44 payroll clearing', 'code': 'R44L902', 'account_type': 'liability_current',
                                       'company_ids': [Command.set(cls.company.ids)]})
        cls.journal = cls.env['account.journal'].create({'name': 'R44 labour', 'code': 'R44L', 'type': 'general',
                                                         'company_id': cls.company.id})
        cls.project = cls.env['project.project'].create({'name': 'R44 Labour Tower', 'company_id': cls.company.id,
                                                         'privacy_visibility': 'employees', 'allow_timesheets': True})
        cls.task = cls.env['project.task'].create({'name': 'R44 blockwork', 'project_id': cls.project.id})
        cls.wbs = cls.env['jakh.wbs'].create({'name': 'R44 frame', 'code': 'R44-LAB-1', 'project_id': cls.project.id})
        cls.wbs.with_user(cls.manager).action_release()

    def time(self, hours, wbs=False):
        return self.env['account.analytic.line'].create({
            'name': 'R44 site work', 'project_id': self.project.id, 'task_id': self.task.id,
            'employee_id': self.employee.id, 'unit_amount': hours, 'date': date(2026, 9, 10), 'jakh_wbs_id': wbs and wbs.id})

    def test_uncharged_time_is_removable_and_charged_time_stays(self):
        draft, by_task, charged = self.time(1), self.time(2), self.time(3, self.wbs)
        self.env['jakh.labour.charge'].with_user(self.manager).create({
            'project_ids': [Command.set(self.project.ids)], 'date_to': date(2026, 9, 30), 'journal_id': self.journal.id,
            'expense_account_id': self.cost.id, 'clearing_account_id': self.clearing.id}).action_charge()
        self.assertTrue(charged.sudo().jakh_actual_feed_id, FEATURE)
        lines = (draft | by_task | charged).with_user(self.worker)
        self.assertEqual(lines._jakh_draft_lines(), (draft | by_task).with_user(self.worker), FEATURE)
        draft.with_user(self.worker).unlink()
        self.task.with_user(self.worker).write({'timesheet_ids': [Command.delete(by_task.id)]})
        self.assertFalse((draft | by_task).exists(), FEATURE + ': uncharged time is removed by its author')
        with self.assertRaises(UserError, msg=FEATURE):
            charged.with_user(self.worker).unlink()
        self.assertTrue(charged.exists(), FEATURE)

    def test_records_without_a_cancel_step_send_the_person_to_an_administrator(self):
        for model in ('jakh.plant.fuel.issue', 'jakh.maintenance.part'):
            self.assertEqual(self.env[model]._jakh_delete_advice(), 'administrator', FEATURE + ': ' + model)
        self.assertEqual(self.env['account.move']._jakh_delete_advice(), 'cancel', FEATURE + ': an ordinary entry is cancelled')

    def test_analytic_lines_that_are_not_timesheets_follow_the_general_rule(self):
        plan = self.env['account.analytic.plan'].create({'name': 'R44 plan'})
        analytic = self.env['account.analytic.account'].create({'name': 'R44 account', 'plan_id': plan.id})
        entry = self.env['account.analytic.line'].create({'name': 'R44 entry', 'account_id': analytic.id, 'amount': -10})
        self.assertFalse(entry.with_user(self.manager)._jakh_draft_lines(), FEATURE)
        with self.assertRaises(AccessError, msg=FEATURE) as caught:
            entry.with_user(self.manager).unlink()
        self.assertIn((
            'اطلب من المسؤول إزالته.'
            if self.env.lang == 'ar_001' else
            'Ask an administrator to remove it.'), str(caught.exception), FEATURE)
