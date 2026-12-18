"""Regression tests for the demo test of 18 December 2026 (release c7d6f177)."""
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestCertificateTaxInvoice(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(cls.env, login='jakh.finding1.manager', groups='jakh_core.group_manager')
        company = cls.env.company
        Account = cls.env['account.account']

        def account(code, name, kind, reconcile=False):
            return Account.create({'code': code, 'name': name, 'account_type': kind, 'reconcile': reconcile,
                                   'company_ids': [Command.set(company.ids)]})
        cls.receivable = account('JF1001', 'Finding QA Receivables', 'asset_receivable', True)
        cls.income = account('JF1002', 'Finding QA Certified Revenue', 'income')
        cls.retention = account('JF1003', 'Finding QA Retention Control', 'asset_current')
        cls.advance = account('JF1004', 'Finding QA Advance Control', 'liability_current')
        cls.journal = cls.env['account.journal'].create({'name': 'Finding QA Sales', 'code': 'JFQ', 'type': 'sale',
                                                         'company_id': company.id, 'default_account_id': cls.income.id})
        cls.customer = cls.env['res.partner'].create({'name': 'Finding QA Customer', 'is_company': True,
                                                      'property_account_receivable_id': cls.receivable.id})
        cls.project = cls.env['project.project'].create({'name': 'Finding QA Project', 'company_id': company.id,
                                                         'privacy_visibility': 'employees'})
        cls.wbs = cls.env['jakh.wbs'].create({'name': 'Measured work', 'code': 'F1-QA', 'project_id': cls.project.id,
                                              'budget_amount': 1000})
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({
            'name': 'Finding QA Contract', 'project_id': cls.project.id, 'partner_id': cls.customer.id,
            'journal_id': cls.journal.id, 'income_account_id': cls.income.id,
            'retention_percent': 10, 'retention_cap': 100, 'retention_account_id': cls.retention.id,
            'advance_account_id': cls.advance.id,
            'line_ids': [Command.create({'name': 'Concrete work', 'code': 'BOQ-F1', 'wbs_id': cls.wbs.id, 'quantity': 10,
                                         'unit_price': 100, 'uom_id': cls.env.ref('uom.product_uom_unit').id})],
        })
        cls.contract.action_activate()

    def _invoice(self, certificate_date):
        certificate = self.env['jakh.payment.certificate'].with_user(self.manager).create({
            'name': 'Finding QA Certificate', 'contract_id': self.contract.id, 'date': certificate_date,
            'line_ids': [Command.create({'contract_line_id': self.contract.line_ids.id, 'cumulative_quantity': 5})],
        })
        certificate.action_submit()
        certificate.action_approve()
        certificate.action_create_invoice()
        return certificate, certificate.invoice_id

    def test_invoice_from_old_certificate_is_dated_today(self):
        """Finding 10: an invoice raised today for an October certificate is not overdue on day one."""
        today = fields.Date.context_today(self.env['account.move'])
        certificate, invoice = self._invoice(today - timedelta(days=60))
        self.assertEqual(invoice.invoice_date, today)
        invoice.action_post()
        self.assertEqual(invoice.state, 'posted')
        self.assertGreaterEqual(invoice.invoice_date_due, today)

    def test_invoice_cannot_be_backdated_before_its_certificate(self):
        today = fields.Date.context_today(self.env['account.move'])
        certificate, invoice = self._invoice(today)
        invoice.write({'invoice_date': today - timedelta(days=1)})
        with self.assertRaises(UserError):
            invoice.action_post()

    def test_posted_invoice_never_renders_as_proforma(self):
        """Finding 1: the portal preview of a posted invoice is the final document, not a pro forma."""
        today = fields.Date.context_today(self.env['account.move'])
        certificate, invoice = self._invoice(today)
        Report = self.env['ir.actions.report'].with_context(proforma_invoice=True)
        draft_html = str(Report._render_qweb_html('account.account_invoices', invoice.ids)[0])
        self.assertIn('Proforma', draft_html)
        invoice.action_post()
        posted_html = str(Report._render_qweb_html('account.account_invoices', invoice.ids)[0])
        self.assertNotIn('Proforma', posted_html)
        self.assertNotIn('proforma', invoice._get_invoice_proforma_pdf_report_filename())
