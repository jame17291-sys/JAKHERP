"""Findings 2, 3, 4 and 5 of the demo walkthrough of 17 November 2026 (release R43).

2 a payment certificate's status follows its invoice (posted, partly paid, paid) instead of staying
"Draft invoice created"; 3 the CVR opens on a project with figures and says "Not enough data" instead of
"Undefined"; 4 a purchase order's expected arrival is 08:00 where the person works, not midnight UTC
("4:00 AM"); 5 six-decimal quantities and rates show at least two decimals and no trailing zeros.
"""
import datetime

from odoo import Command, fields
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_operations.models.commercial import invoice_status
from odoo.addons.jakh_operations.models.procurement import planned_arrival


@tagged('post_install', '-at_install', 'jakh')
class TestDemoWalkthroughR43(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Keep company-wide totals and routing independent of pre-existing demo records.
        company = cls.env['res.company'].create({'name': 'QA ' + cls.__name__, 'currency_id': cls.env.company.currency_id.id})
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=company.ids))
        cls.manager = new_test_user(cls.env, login='jakh.r43.manager', groups='jakh_core.group_manager', tz='Asia/Dubai')
        company = cls.env.company

        def account(code, name, kind, reconcile=False):
            return cls.env['account.account'].create({'code': code, 'name': name, 'account_type': kind,
                                                      'reconcile': reconcile, 'company_ids': [Command.set(company.ids)]})

        cls.receivable = account('JR439001', 'R43 receivables', 'asset_receivable', True)
        cls.income = account('JR439002', 'R43 revenue', 'income')
        cls.liquidity = account('JR439003', 'R43 bank', 'asset_cash')
        cls.sales_journal = cls.env['account.journal'].create({'name': 'R43 sales', 'code': 'JR43S', 'type': 'sale',
                                                              'company_id': company.id, 'default_account_id': cls.income.id})
        cls.bank_journal = cls.env['account.journal'].create({'name': 'R43 bank', 'code': 'JR43B', 'type': 'bank',
                                                             'company_id': company.id, 'default_account_id': cls.liquidity.id})
        cls.method = cls.bank_journal.inbound_payment_method_line_ids.filtered(lambda row: row.code == 'manual')[:1]
        cls.method.payment_account_id = cls.liquidity
        cls.customer = cls.env['res.partner'].create({'name': 'R43 customer', 'property_account_receivable_id': cls.receivable.id})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({'name': 'R43 certificate project', 'company_id': company.id,
                                                                               'user_id': cls.manager.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'R43 work', 'code': 'R43-01',
                                                                   'project_id': cls.project.id, 'budget_amount': 1000})
        cls.wbs.action_release()
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({
            'name': 'R43 contract', 'project_id': cls.project.id, 'partner_id': cls.customer.id,
            'journal_id': cls.sales_journal.id, 'income_account_id': cls.income.id,
            'line_ids': [Command.create({'name': 'R43 scope', 'code': 'R43-BOQ', 'wbs_id': cls.wbs.id, 'quantity': 10,
                                        'unit_price': 100, 'uom_id': cls.env.ref('uom.product_uom_unit').id})]})
        cls.contract.action_activate()

    def _pay(self, invoice, amount):
        wizard = self.env['account.payment.register'].with_user(self.manager).with_context(
            active_model='account.move', active_ids=invoice.ids).create({
                'journal_id': self.bank_journal.id, 'payment_method_line_id': self.method.id,
                'payment_date': fields.Date.today(), 'amount': amount})
        wizard._create_payments()

    def test_certificate_status_follows_its_invoice(self):
        certificate = self.env['jakh.payment.certificate'].with_user(self.manager).create({'name': 'R43 certificate', 'contract_id': self.contract.id})
        self.assertEqual((certificate.progress, certificate.invoice_status), ('draft', False))
        certificate.action_prepare_lines()
        certificate.line_ids.write({'cumulative_quantity': 4})
        certificate.action_submit()
        certificate.action_approve()
        self.assertEqual(certificate.progress, 'approved')
        certificate.action_create_invoice()
        invoice = certificate.invoice_id
        self.assertEqual(certificate.state, 'invoiced')
        self.assertEqual(dict(certificate._fields['state'].selection)['invoiced'], 'Invoiced', 'no "Draft invoice created" label')
        self.assertEqual((certificate.progress, certificate.invoice_status), ('invoice_draft', 'invoice_draft'))
        invoice.action_post()
        self.assertEqual(certificate.progress, 'invoice_posted')
        self._pay(invoice, 100)
        self.assertEqual(certificate.progress, 'partly_paid')
        self._pay(invoice, invoice.amount_residual)
        self.assertIn(invoice.payment_state, ('paid', 'in_payment'))
        self.assertEqual(certificate.progress, 'paid')
        self.assertEqual(certificate.state, 'invoiced', 'the stored certificate state and its controls are unchanged')
        # A person without finance rights sees the same status words (the invoice itself stays hidden from them).
        viewer = new_test_user(self.env, login='jakh.r43.viewer', groups='jakh_core.group_project_manager')
        self.assertEqual(certificate.with_user(viewer).progress, 'paid')

    def test_invoice_status_mapping(self):
        self.assertEqual(invoice_status('draft', 'not_paid'), 'invoice_draft')
        self.assertEqual(invoice_status('cancel', 'not_paid'), 'invoice_cancelled')
        self.assertEqual(invoice_status('posted', 'not_paid'), 'invoice_posted')
        self.assertEqual(invoice_status('posted', 'partial'), 'partly_paid')
        self.assertEqual(invoice_status('posted', 'in_payment'), 'paid')
        self.assertEqual(invoice_status('posted', 'paid'), 'paid')
        self.assertEqual(invoice_status('posted', 'reversed'), 'credited')
        progress = dict(self.env['jakh.payment.certificate']._fields['progress'].selection)
        self.assertEqual(progress['paid'], 'Paid')
        self.assertNotIn('Draft invoice created', progress.values())

    def test_cvr_opens_on_a_project_with_figures(self):
        Report = self.env['jakh.project.control.report'].with_user(self.manager)
        empty = self.env['project.project'].with_user(self.manager).create({'name': 'R43 empty project', 'company_id': self.env.company.id})
        self.env['jakh.project.control.entry']._record(
            name='R43 actual', company=self.env.company, project=self.project, wbs=self.wbs, entry_type='actual_cost',
            amount=250, source_model='jakh.wbs', source_id=self.wbs.id, source_key='r43:actual:%s' % self.wbs.id,
            entry_date=fields.Date.today())
        defaults = Report.default_get(['project_id', 'as_of_date'])
        self.assertEqual(defaults['project_id'], self.project.id, 'the project with the latest cost facts, not an empty one')
        self.assertNotEqual(defaults['project_id'], empty.id)
        # Opened from a project: that project.
        self.assertEqual(Report.with_context(active_model='project.project', active_id=empty.id).default_get(['project_id'])['project_id'], empty.id)
        # The new report previews its lines before Generate CVR.
        report = Report.new({'project_id': self.project.id, 'as_of_date': fields.Date.today()})
        report._onchange_jakh_preview()
        line = report.line_ids.filtered(lambda row: row.wbs_id == self.wbs)
        self.assertEqual(line.actual_cost, 250)
        self.assertEqual(report.name, (
            'تكلفة المشروع وتوقعاته · R43 certificate project'
            if self.env.lang == 'ar_001' else
            'Project cost & forecast · R43 certificate project'))
        # Cost but no earned value: CPI 0. No planned value yet: "Not enough data", never "Undefined".
        self.assertEqual((report.total_cpi_display, report.total_spi_display), ('0.0000', ('البيانات غير كافية' if self.env.lang == 'ar_001' else 'Not enough data')))
        self.assertEqual(line.schedule_performance_display, ('البيانات غير كافية' if self.env.lang == 'ar_001' else 'Not enough data'))
        empty_report = Report.new({'project_id': empty.id, 'as_of_date': fields.Date.today()})
        empty_report._onchange_jakh_preview()
        self.assertEqual(empty_report.total_cpi_display, ('البيانات غير كافية' if self.env.lang == 'ar_001' else 'Not enough data'))
        self.assertEqual(Report.new({'project_id': False}).name, ('تكلفة المشروع وتوقعاته' if self.env.lang == 'ar_001' else 'Project cost & forecast'), 'no trailing "·" without a project')
        # Saving and generating works as before.
        saved = Report.create({'project_id': self.project.id})
        saved.action_generate()
        self.assertTrue(saved.line_ids)
        self.assertNotIn('undefined', saved.scope_note.lower().replace('"not enough data"', ''))

    def test_cvr_preview_without_report_rights(self):
        reader = new_test_user(self.env, login='jakh.r43.reader', groups='base.group_user')
        self.assertFalse(self.env['jakh.project.control.report'].with_user(reader)._jakh_default_project())

    def test_expected_arrival_is_the_start_of_the_working_day(self):
        env = self.env(user=self.manager)
        arrival = planned_arrival(env, datetime.date(2026, 11, 14))
        self.assertEqual(arrival, datetime.datetime(2026, 11, 14, 4, 0), '08:00 in Dubai is 04:00 UTC')
        self.assertEqual(fields.Datetime.context_timestamp(env.user, arrival).strftime('%H:%M'), '08:00')
        self.assertFalse(planned_arrival(env, False))

    def test_six_decimal_fields_show_sensible_precision(self):
        fields_seen = 0
        for model in ('jakh.payment.certificate.line', 'jakh.project.contract.line', 'jakh.purchase.request.line'):
            for field in self.env[model]._fields.values():
                if field.type == 'float' and field.get_digits(self.env) == (16, 6):
                    self.assertEqual(field.get_min_display_digits(self.env), 2, '%s.%s' % (model, field.name))
                    fields_seen += 1
        self.assertTrue(fields_seen)
        description = self.env['jakh.payment.certificate.line'].fields_get(['cumulative_quantity'])['cumulative_quantity']
        self.assertEqual(description.get('min_display_digits'), 2)
