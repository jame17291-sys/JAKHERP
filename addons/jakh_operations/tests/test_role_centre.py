"""Financial Controller role centre: figures follow posted documents and the user's own access."""
from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestRoleCentre(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        preset = cls.env.ref('jakh_core.access_preset_financial_controller')
        setup = cls.env['jakh.access.setup'].create({
            'name': 'Role Centre Controller', 'login': 'role.centre.controller', 'preset_id': preset.id,
            'project_scope': 'company', 'company_ids': [Command.set(company.ids)], 'company_id': company.id})
        setup.action_preview()
        setup.action_apply()
        cls.controller = setup.target_user_id
        cls.staff = new_test_user(cls.env, login='role.centre.staff', groups='base.group_user')

        def account(code, name, kind, reconcile=False):
            return cls.env['account.account'].create({'code': code, 'name': name, 'account_type': kind,
                                                      'reconcile': reconcile, 'company_ids': [Command.set(company.ids)]})

        cls.receivable = account('JRC9001', 'Role centre receivables', 'asset_receivable', True)
        cls.income = account('JRC9002', 'Role centre revenue', 'income')
        cls.journal = cls.env['account.journal'].create({'name': 'Role centre sales', 'code': 'JRCS', 'type': 'sale',
                                                         'company_id': company.id, 'default_account_id': cls.income.id})
        cls.customer = cls.env['res.partner'].create({'name': 'Role centre customer',
                                                      'property_account_receivable_id': cls.receivable.id})

    def centre(self, user):
        return self.env['jakh.dashboard'].with_user(user).get_data()['role_centre']

    def kpi(self, centre, key):
        return next(item for item in centre['kpis'] if item['key'] == key)

    def invoice(self, date, amount):
        move = self.env['account.move'].create({
            'move_type': 'out_invoice', 'company_id': self.env.company.id, 'journal_id': self.journal.id,
            'partner_id': self.customer.id, 'invoice_date': date, 'date': date, 'invoice_date_due': date,
            'invoice_line_ids': [Command.create({'name': 'Certified work', 'quantity': 1, 'price_unit': amount,
                                                'account_id': self.income.id, 'tax_ids': [Command.clear()]})]})
        move.action_post()
        return move

    def test_controller_sees_month_to_date_comparison_balances_and_reminders(self):
        before = self.centre(self.controller)
        self.assertEqual((before['family'], before['title']), ('finance', 'Financial Controller'))
        self.assertFalse([kpi['key'] for kpi in before['kpis'] if str(kpi['value']) == '-0.0'], 'No negative zero amounts')
        today = fields.Date.context_today(self.env['jakh.dashboard'])
        previous_start = today.replace(day=1) - relativedelta(months=1)
        self.invoice(today, 1000)
        self.invoice(previous_start, 400)
        after = self.centre(self.controller)
        invoiced_before, invoiced = self.kpi(before, 'invoiced'), self.kpi(after, 'invoiced')
        self.assertEqual(invoiced['value'] - invoiced_before['value'], 1000)
        self.assertEqual(invoiced['previous'] - invoiced_before['previous'], 400)
        self.assertEqual(len(invoiced['trend']), 6)
        self.assertEqual(invoiced['trend'][-1]['month'], today.strftime('%Y-%m'))
        receivable_before, receivable = self.kpi(before, 'receivable'), self.kpi(after, 'receivable')
        self.assertEqual(receivable['value'] - receivable_before['value'], 1400)
        self.assertEqual(receivable['overdue'] - receivable_before['overdue'], 400, 'Due today is not overdue')
        overdue = {item['label']: item['count'] for item in after['reminders']}['Overdue customer invoices']
        self.assertEqual(overdue - {item['label']: item['count'] for item in before['reminders']}['Overdue customer invoices'], 1)
        self.assertTrue(after['reports'])
        self.assertEqual(after['currency'], self.env.company.currency_id.name)

    def test_users_without_a_finance_designation_get_the_shared_overview_only(self):
        self.assertFalse(self.centre(self.staff))
        self.assertFalse(self.centre(self.env.ref('base.user_admin')))
