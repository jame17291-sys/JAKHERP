"""The warning before VAT on retention held for a year can fall due."""
from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import Form, TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import format_date


@tagged('post_install', '-at_install', 'jakh')
class TestRetentionVat(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.today = fields.Date.today()
        cls.manager = new_test_user(cls.env, login='jakh.retention.vat', groups='jakh_core.group_manager')

        def account(code, name, kind):
            return cls.env['account.account'].create({'code': code, 'name': name, 'account_type': kind,
                                                      'reconcile': kind == 'asset_receivable',
                                                      'company_ids': [Command.set(cls.env.company.ids)]})

        receivable = account('JRV9001', 'Retention VAT receivables', 'asset_receivable')
        cls.income = account('JRV9002', 'Retention VAT revenue', 'income')
        cls.retention = account('JRV9003', 'Retention VAT control', 'asset_current')
        cls.sales_journal = cls.env['account.journal'].create({
            'name': 'Retention VAT sales', 'code': 'JRVS', 'type': 'sale', 'company_id': cls.env.company.id,
            'default_account_id': cls.income.id})
        cls.customer = cls.env['res.partner'].create({'name': 'Retention VAT customer', 'property_account_receivable_id': receivable.id})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Retention VAT project', 'company_id': cls.env.company.id, 'user_id': cls.manager.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({
            'name': 'Retention VAT work', 'code': 'RV-01', 'project_id': cls.project.id, 'budget_amount': 1000})
        cls.wbs.action_release()
        cls.tax = cls.env['account.tax'].create({'name': 'Retention VAT 5%', 'amount': 5, 'type_tax_use': 'sale'})
        cls.taxed = cls._contract('Taxed retention contract', cls.tax)

    @classmethod
    def _contract(cls, name, retention_tax):
        contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({
            'name': name, 'project_id': cls.project.id, 'partner_id': cls.customer.id,
            'journal_id': cls.sales_journal.id, 'income_account_id': cls.income.id, 'tax_ids': [Command.set(cls.tax.ids)],
            'retention_percent': 10, 'retention_cap': 1000, 'retention_account_id': cls.retention.id,
            'retention_tax_ids': [Command.set(retention_tax.ids)],
            'line_ids': [Command.create({'name': 'Scope', 'code': 'RV-1', 'wbs_id': cls.wbs.id, 'quantity': 10, 'unit_price': 100,
                                         'uom_id': cls.env.ref('uom.product_uom_unit').id})]})
        contract.action_activate()
        return contract

    def _certify(self, contract, quantity, date, name):
        certificate = self.env['jakh.payment.certificate'].with_user(self.manager).create({
            'name': name, 'contract_id': contract.id, 'date': date})
        certificate.action_prepare_lines()
        certificate.line_ids.write({'cumulative_quantity': quantity})
        certificate.action_submit()
        certificate.action_approve()
        certificate.action_create_invoice()
        certificate.invoice_id.action_post()
        return certificate

    def _release(self, contract, amount):
        document = self.env['jakh.contract.cash.document'].with_user(self.manager).create({
            'name': 'Release', 'contract_id': contract.id, 'kind': 'retention', 'amount': amount, 'reason': 'Agreed release.'})
        document.action_submit()
        document.action_approve()
        document.action_create_invoice()
        document.invoice_id.action_post()

    def _remind(self):
        self.env['jakh.payment.certificate']._cron_retention_vat()
        self.env.invalidate_all()

    def test_finance_is_reminded_once_30_days_before_the_year(self):
        old = self._certify(self.taxed, 4, self.today - relativedelta(years=1) + relativedelta(days=31), 'RV certificate 1')
        self.assertEqual(self.taxed.retention_vat_date, old.date + relativedelta(years=1))
        self.assertFalse(self.taxed.retention_vat_warning, '31 days before is too early')
        self._remind()
        self.assertFalse(self.taxed.activity_ids)
        due = self._certify(self._contract('Due contract', self.tax), 4, self.today - relativedelta(years=1) + relativedelta(days=30), 'RV due')
        self.assertTrue(due.contract_id.retention_vat_warning)
        self._remind()
        activity = due.contract_id.activity_ids
        self.assertEqual((len(activity), activity.user_id, activity.date_deadline), (1, self.manager, self.today))
        self.assertIn('RV due', activity.note)
        self.assertIn(format_date(self.env, due.date + relativedelta(years=1), date_format='d MMMM yyyy'), activity.note)
        self.assertNotIn('40.00', activity.note, 'No amount in the to-do')
        groups = self.env['res.users'].with_user(self.manager)._get_activity_groups()
        mine = [group for group in groups if group['model'] == 'jakh.project.contract']
        self.assertEqual([group['total_count'] for group in mine], [1], 'The activity menu counts it from the first day')
        self._remind()
        self.assertEqual(len(due.contract_id.activity_ids), 1, 'One reminder per certificate')

    def test_a_release_covers_the_oldest_retention_first(self):
        first = self._certify(self.taxed, 4, self.today - relativedelta(months=14), 'RV certificate 1')
        second = self._certify(self.taxed, 10, self.today - relativedelta(months=6), 'RV certificate 2')
        self.assertEqual(self.taxed.retention_vat_date, first.date + relativedelta(years=1))
        self._release(self.taxed, 30)
        self.assertEqual(self.taxed.retention_vat_date, first.date + relativedelta(years=1), 'Part of the first is still held')
        self._release(self.taxed, 10)
        self.taxed.invalidate_recordset()
        self.assertEqual(self.taxed.retention_vat_date, second.date + relativedelta(years=1))
        self.assertFalse(self.taxed.retention_vat_warning)
        self._remind()
        self.assertFalse(self.taxed.activity_ids, 'The old retention was released in time')
        self._release(self.taxed, 60)
        self.taxed.invalidate_recordset()
        self.assertFalse(self.taxed.retention_vat_date)

    def test_a_draft_contract_opens_without_a_date_or_notice(self):
        contract = self.env['jakh.project.contract'].with_user(self.manager).create({
            'name': 'Draft', 'project_id': self.project.id, 'partner_id': self.customer.id, 'retention_percent': 10,
            'retention_tax_ids': [Command.set(self.tax.ids)]})
        for form in (Form(contract), Form(self.env['jakh.project.contract'].with_user(self.manager))):
            form.retention_percent = 5
            form.tax_ids.add(self.tax)
            self.assertFalse(form.retention_vat_date or form.retention_vat_warning)

    def test_no_warning_when_the_vat_was_charged_with_the_work(self):
        charged = self._contract('VAT charged with the work', self.env['account.tax'])
        self._certify(charged, 4, self.today - relativedelta(months=14), 'RV certificate 1')
        self._remind()
        self.assertFalse(charged.retention_vat_date or charged.retention_vat_warning or charged.activity_ids)

    def test_the_reminder_moves_no_money_and_the_flag_is_the_servers(self):
        certificate = self._certify(self.taxed, 4, self.today - relativedelta(months=14), 'RV certificate 1')
        before = self.env['account.move'].search_count([])
        self._remind()
        self.assertTrue(certificate.retention_vat_reminded)
        self.assertEqual(self.env['account.move'].search_count([]), before)
        with self.assertRaises(AccessError):
            certificate.write({'retention_vat_reminded': False})
