"""Regression tests for the demo test of 18 December 2026 (release c7d6f177)."""
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_operations.models import project_health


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

    def test_failed_reload_retains_draft(self):
        move = self.env['account.move'].create({
            'move_type': 'out_invoice', 'journal_id': self.journal.id, 'partner_id': self.customer.id,
            'invoice_date': fields.Date.today(),
            'invoice_line_ids': [Command.create({'name': 'Original', 'price_unit': 10, 'account_id': self.income.id})],
        })
        move.import_source_attachment_id = self.env['ir.attachment'].create({
            'name': 'test.xml', 'raw': b'<test/>', 'res_id': move.id, 'res_model': move._name,
        })
        lines = move.invoice_line_ids
        attempted = []

        def reject(record, data, new):
            attempted.append(not record.invoice_line_ids)
            return 'Rejected test file'

        with patch.object(type(move), '_get_edi_decoder', return_value={'decoder': reject, 'priority': 100}):
            with self.assertRaises(UserError):
                move.action_reload_imported_data()
        self.assertEqual(attempted, [True])
        self.assertEqual(move.partner_id, self.customer)
        self.assertEqual(move.invoice_date, fields.Date.today())
        self.assertEqual(move.invoice_line_ids, lines)
        self.assertEqual(lines.price_unit, 10)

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

    def test_submitted_certificate_shows_the_amount_being_approved(self):
        """Finding 5: approvers see the period amount from submission, not AED 0.00 until finance approves."""
        certificate = self.env['jakh.payment.certificate'].with_user(self.manager).create({
            'name': 'Finding QA submitted certificate', 'contract_id': self.contract.id,
            'date': fields.Date.context_today(self.env['account.move']),
            'line_ids': [Command.create({'contract_line_id': self.contract.line_ids.id, 'cumulative_quantity': 5})],
        })
        certificate.action_submit()
        self.assertEqual(certificate.state, 'submitted')
        self.assertEqual((certificate.period_gross, certificate.retention_amount, certificate.net_before_tax), (500, 50, 450))
        certificate.action_approve()
        self.assertEqual(certificate.net_before_tax, 450)

    def test_independent_review_follows_the_company_default(self):
        """Finding 6: a company can require a different person for each certificate stage on new contracts."""
        Contract = self.env['jakh.project.contract'].with_user(self.manager)
        self.env.company.jakh_certificate_independent_default = True
        self.assertTrue(Contract.default_get(['certificate_independent_review'])['certificate_independent_review'])
        self.env.company.jakh_certificate_independent_default = False
        self.assertFalse(Contract.default_get(['certificate_independent_review'])['certificate_independent_review'])

    def test_forecast_final_cost_is_never_below_posted_cost(self):
        """Finding 8: posted cost above the approved forecast raises the forecast final cost and is flagged."""
        Entry = self.env['jakh.project.control.entry']
        today = fields.Date.context_today(Entry)
        for entry_type, amount in (('forecast_final_cost', 800), ('actual_cost', 900)):
            Entry._record(name='Finding 8 ' + entry_type, company=self.env.company, project=self.project, wbs=self.wbs,
                          entry_type=entry_type, amount=amount, source_model='jakh.wbs', source_id=self.wbs.id,
                          source_key='finding8:%s:%s' % (entry_type, self.wbs.id), entry_date=today)
        rows = self.env['jakh.project.control.report'].with_user(self.manager)._calculation_rows(self.project, today)
        row = next(row for row in rows if row['wbs_id'] == self.wbs.id)
        self.assertEqual((row['forecast_final_cost'], row['approved_forecast_cost'], row['forecast_to_complete']), (900, 800, 0))
        self.assertEqual(row['forecast_basis'], 'actual_floor')
        found = project_health.evaluate(project_health.cvr_row_figures(row))
        self.assertEqual(found['forecast_below_actual'], {'amount': 100.0})

    def test_health_rule_without_an_approved_figure_still_compares_the_forecast(self):
        found = project_health.evaluate({'forecast_final_cost': 1000.0, 'actual_cost': 1100.0})
        self.assertEqual(found['forecast_below_actual'], {'amount': 100.0})
        self.assertNotIn('forecast_below_actual', project_health.evaluate(
            {'forecast_final_cost': 1100.0, 'approved_forecast_cost': 1100.0, 'actual_cost': 1100.0}))

    def test_owner_variation_needs_a_cost_estimate_where_the_company_asks(self):
        """Finding 17: an owner variation approved with no cost estimate showed a 100% margin."""
        if self.wbs.state != 'released':
            self.wbs.with_user(self.manager).action_release()
        values = {'name': 'Finding 17 variation', 'variation_type': 'owner', 'project_id': self.project.id, 'wbs_id': self.wbs.id,
                  'contract_id': self.contract.id, 'partner_id': self.customer.id, 'description': 'Client-requested change.',
                  'quantity': 1, 'uom_id': self.env.ref('uom.product_uom_unit').id, 'unit_price': 1000}
        Variation = self.env['jakh.project.variation'].with_user(self.manager)
        self.env.company.jakh_variation_cost_required = True
        unestimated = Variation.create(values)
        with self.assertRaises(UserError):
            unestimated.action_submit()
        variation = Variation.create({**values, 'estimated_cost': 700})
        variation.action_submit(); variation.action_price(); variation.action_approve()
        self.assertEqual((variation.state, variation.margin), ('approved', 300))

    def test_advance_recovery_carries_the_gross_work_vat(self):
        """Finding 11: VAT is charged on the amount after advance recovery, so recovery takes the gross-work VAT."""
        vat = self.env['account.tax'].create({'name': 'Finding 11 VAT 5%', 'amount': 5, 'amount_type': 'percent',
                                              'type_tax_use': 'sale', 'company_id': self.env.company.id})
        contract = self.env['jakh.project.contract'].with_user(self.manager).create({
            'name': 'Finding 11 contract', 'project_id': self.project.id, 'partner_id': self.customer.id,
            'journal_id': self.journal.id, 'income_account_id': self.income.id, 'tax_ids': [Command.set(vat.ids)],
            'recovery_percent': 20, 'advance_cap': 100, 'advance_account_id': self.advance.id,
            'line_ids': [Command.create({'name': 'Joinery', 'code': 'BOQ-F11', 'wbs_id': self.wbs.id, 'quantity': 1,
                                         'unit_price': 100, 'uom_id': self.env.ref('uom.product_uom_unit').id})]})
        with self.assertRaises(UserError):
            contract.action_activate()
        contract._onchange_recovery_taxes()
        self.assertEqual(contract.recovery_tax_ids, vat)
        contract.action_activate()
        self.assertEqual(contract.state, 'active')

    def test_dashboard_projects_leave_out_templates_and_demonstration_projects(self):
        """Finding 19: the My Work project table listed templates, internal and demonstration-only projects."""
        Project = self.env['project.project']
        template = Project.create({'name': 'Finding 19 template', 'company_id': self.env.company.id, 'is_template': True})
        demo = Project.create({'name': 'DEMO ONLY finding 19', 'company_id': self.env.company.id})
        sections = self.env['jakh.construction.control'].with_user(self.manager).get_portfolio(project_limit=50)
        self.assertEqual(sections[0]['company_id'], self.env.company.id)
        shown = {row['id'] for section in sections for row in section['projects']}
        self.assertIn(self.project.id, shown)
        self.assertFalse({template.id, demo.id} & shown)

    def test_business_audit_shows_readable_events(self):
        """Finding 51: the audit list showed raw codes such as "rfi.closed" and "jakh.rfi"."""
        event = self.env['jakh.audit.event']._append(self.env.company, 'rfi.closed', self.project, {})
        self.assertEqual(event.event_label, 'RFI closed')
        self.assertEqual(event.record_type, self.env['ir.model']._get('project.project').name)
        answer = self.env['jakh.audit.event']._append(self.env.company, 'portal.answer', self.project, {})
        self.assertEqual(answer.event_label, 'Portal answer')
