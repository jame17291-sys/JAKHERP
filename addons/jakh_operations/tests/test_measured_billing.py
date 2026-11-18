"""Native accounting regressions for construction-versus-standard billing."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from ..models.measured_billing import ContractMeasuredBilling


@tagged('post_install', '-at_install', 'jakh', 'jakh_measured_billing')
class TestMeasuredBilling(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.manager = new_test_user(cls.env, login='jakh.billing.manager', groups='jakh_core.group_manager')
        cls.finance = new_test_user(cls.env, login='jakh.billing.finance', groups='jakh_core.group_finance')
        cls.salesperson = new_test_user(cls.env, login='jakh.billing.sales', groups='sales_team.group_sale_salesman')

        def account(code, name, kind, reconcile=False):
            return cls.env['account.account'].create({'code': code, 'name': name, 'account_type': kind,
                'reconcile': reconcile, 'company_ids': [Command.set(cls.company.ids)]})

        cls.receivable = account('JMB001', 'Billing test receivable', 'asset_receivable', True)
        cls.income = account('JMB002', 'Billing test income', 'income')
        cls.retention = account('JMB003', 'Billing test retention', 'asset_current')
        cls.advance = account('JMB004', 'Billing test advance', 'liability_current')
        cls.journal = cls.env['account.journal'].create({'name': 'Measured billing test', 'code': 'JMB',
            'type': 'sale', 'company_id': cls.company.id, 'default_account_id': cls.income.id})
        cls.customer = cls.env['res.partner'].create({'name': 'Fictional billing-policy customer',
            'property_account_receivable_id': cls.receivable.id})
        cls.product = cls.env['product.product'].create({'name': 'Fictional ordered construction work',
            'type': 'service', 'invoice_policy': 'order', 'property_account_income_id': cls.income.id,
            'taxes_id': [Command.clear()]})
        cls.pricelist = cls.env['product.pricelist'].create({'name': 'Billing test company currency',
            'company_id': cls.company.id, 'currency_id': cls.company.currency_id.id})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Fictional measured billing project', 'company_id': cls.company.id,
            'user_id': cls.manager.id, 'privacy_visibility': 'employees'})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'Measured billing scope',
            'code': 'JMB-01', 'project_id': cls.project.id, 'budget_amount': 800})
        cls.wbs.action_release()

    def _order(self):
        order = self.env['sale.order'].with_user(self.manager).create({'partner_id': self.customer.id,
            'company_id': self.company.id, 'pricelist_id': self.pricelist.id, 'user_id': self.salesperson.id,
            'order_line': [Command.create({'product_id': self.product.id, 'name': self.product.name,
                'product_uom_qty': 10, 'price_unit': 100, 'tax_ids': [Command.clear()]})]})
        order.action_confirm()
        return order

    def _contract(self, order, activate=False, legacy_link=False):
        values = {
            'name': 'Fictional measured billing contract', 'project_id': self.project.id,
            'partner_id': self.customer.id, 'sale_order_id': order.id,
            'journal_id': self.journal.id, 'income_account_id': self.income.id,
            'retention_percent': 10, 'retention_cap': 100, 'retention_account_id': self.retention.id,
            'advance_cap': 100, 'advance_account_id': self.advance.id,
            'line_ids': [Command.create({'name': 'Measured scope', 'code': 'JMB-BOQ',
                'wbs_id': self.wbs.id, 'quantity': 10, 'unit_price': 100, 'uom_id': self.product.uom_id.id})]}
        model = self.env['jakh.project.contract'].with_user(self.manager)
        if legacy_link:
            # Test-only emulation of a contract linked before this new gate was
            # installed. Preserve all former role/company/business validations;
            # there is deliberately no runtime context flag for this exception.
            contract = super(ContractMeasuredBilling, model).create(values)
        else:
            contract = model.create(values)
        if activate:
            contract.action_activate()
        return contract

    def _wizard(self, order, method):
        return self.env['sale.advance.payment.inv'].with_user(self.manager).with_context(
            active_model='sale.order', active_ids=order.ids).create({
                'sale_order_ids': [Command.set(order.ids)], 'advance_payment_method': method,
                **({'amount': 20} if method == 'percentage' else {}),
                **({'fixed_amount': 200} if method == 'fixed' else {}),
            })

    def test_standard_and_all_downpayment_routes_are_blocked(self):
        order = self._order()
        self._contract(order)
        before_moves = self.env['account.move'].search_count([])
        before_lines = order.order_line
        with self.assertRaises(UserError), self.cr.savepoint():
            order._create_invoices()
        for method in ('delivered', 'percentage', 'fixed'):
            with self.subTest(method=method), self.assertRaises(UserError), self.cr.savepoint():
                self._wizard(order, method).create_invoices()
        self.assertEqual(self.env['account.move'].search_count([]), before_moves)
        self.assertEqual(order.order_line, before_lines)

    def test_policy_is_computed_for_existing_links_and_cannot_be_forged(self):
        order = self._order()
        self.assertFalse(order.jakh_measured_billing)
        contract = self._contract(order)
        self.env.flush_all()
        order.invalidate_recordset(['jakh_measured_billing'])
        self.assertTrue(order.jakh_measured_billing)
        self.assertFalse(self.env['jakh.project.contract'].with_user(self.salesperson).has_access('read'))
        self.assertTrue(order.with_user(self.salesperson).jakh_measured_billing)
        with self.assertRaises(UserError), self.cr.savepoint():
            order.with_user(self.salesperson)._create_invoices()
        for field, value in [('jakh_measured_billing', False), ('jakh_measured_contract_ids', [Command.clear()])]:
            with self.subTest(field=field), self.assertRaises(AccessError), self.cr.savepoint():
                order.write({field: value})
            with self.assertRaises(AccessError), self.cr.savepoint():
                self.env['sale.order'].with_user(self.manager).create({'partner_id': self.customer.id, field: value})
            with self.assertRaises(AccessError), self.cr.savepoint():
                self.env['sale.order'].with_user(self.manager).with_context(**{'default_' + field: value}).create({'partner_id': self.customer.id})
        with self.assertRaises(UserError), self.cr.savepoint():
            order.with_context(jakh_measured_billing=False, skip_jakh_measured_billing=True,
                default_jakh_measured_billing=False)._create_invoices()
        # R44: only the ERP administrator deletes a (draft) contract configuration.
        owner = new_test_user(self.env, login='jakh.billing.owner', groups='jakh_core.group_platform_owner')
        contract.with_user(owner).unlink()
        self.assertFalse(order.jakh_measured_billing)

    def test_imported_or_edited_drafts_cannot_post_outside_certificates(self):
        order = self._order()
        self._contract(order)
        imported = self.env['account.move'].with_user(self.manager).create({
            'move_type': 'out_invoice', 'company_id': self.company.id, 'partner_id': self.customer.id,
            'journal_id': self.journal.id, 'invoice_date': fields.Date.today(),
            'invoice_line_ids': [Command.create({'name': 'Imported construction sale line',
                'account_id': self.income.id, 'product_id': self.product.id, 'quantity': 1, 'price_unit': 100,
                'sale_line_ids': [Command.set(order.order_line.ids)], 'tax_ids': [Command.clear()]})]})
        with self.assertRaises(UserError), self.cr.savepoint():
            imported.action_post()
        self.assertEqual(imported.state, 'draft')
        ordinary = self._order()
        other_invoice = ordinary._create_invoices()
        other_invoice.write({'journal_id': self.journal.id, 'invoice_date': fields.Date.today()})
        with self.assertRaises(UserError), self.cr.savepoint():
            (other_invoice | imported).action_post()
        self.assertEqual(other_invoice.state, 'draft')
        other_invoice.invoice_line_ids.filtered(lambda row: row.display_type == 'product').write({
            'sale_line_ids': [Command.set(order.order_line.ids)]})
        with self.assertRaises(UserError), self.cr.savepoint():
            other_invoice.with_context(skip_jakh_measured_billing=True).action_post()
        self.assertEqual(other_invoice.state, 'draft')

    def test_unrelated_sales_and_native_reversals_are_unchanged(self):
        order = self._order()
        invoice = order.with_user(self.salesperson)._create_invoices().with_user(self.manager)
        invoice.write({'journal_id': self.journal.id, 'invoice_date': fields.Date.today()})
        invoice.action_post()
        self.assertEqual(invoice.state, 'posted')
        credit = invoice._reverse_moves([{'date': fields.Date.today()}])
        credit.action_post()
        self.assertEqual(credit.state, 'posted')
        other = self._order()
        downpayment = self._wizard(other, 'percentage')._create_invoices(other)
        self.assertEqual(downpayment.amount_total, 200)
        self.assertTrue(downpayment.invoice_line_ids.sale_line_ids)

    def test_posted_prelink_invoice_keeps_a_complete_native_reversal(self):
        order = self._order()
        invoice = order._create_invoices()
        invoice.write({'journal_id': self.journal.id, 'invoice_date': fields.Date.today()})
        invoice.action_post()
        self._contract(order, legacy_link=True)
        credit = invoice._reverse_moves([{'date': fields.Date.today()}])
        duplicate = invoice._reverse_moves([{'date': fields.Date.today()}])
        with self.assertRaises(UserError), self.cr.savepoint():
            (credit | duplicate).action_post()
        self.assertEqual(credit.state, 'draft')
        self.assertEqual(duplicate.state, 'draft')
        changed = credit.invoice_line_ids.filtered(lambda row: row.display_type == 'product')
        with self.assertRaises(UserError), self.cr.savepoint():
            changed.write({'price_unit': 999})
            credit.action_post()
        credit.action_post()
        self.assertEqual(credit.state, 'posted')
        with self.assertRaises(UserError), self.cr.savepoint():
            duplicate.action_post()
        self.assertEqual(duplicate.state, 'draft')

    def test_new_and_reassigned_contract_links_reject_invoice_exposure(self):
        for posted in (False, True):
            with self.subTest(posted=posted):
                order = self._order()
                invoice = order._create_invoices()
                invoice.write({'journal_id': self.journal.id, 'invoice_date': fields.Date.today()})
                if posted:
                    invoice.action_post()
                with self.assertRaises(UserError), self.cr.savepoint():
                    self._contract(order)
                with self.assertRaises(UserError), self.cr.savepoint():
                    self.env['jakh.project.contract'].with_user(self.manager).with_context(
                        default_sale_order_id=order.id).create({'name': 'Context-linked contract',
                            'project_id': self.project.id, 'partner_id': self.customer.id})
                clean_order = self._order()
                contract = self._contract(clean_order)
                with self.assertRaises(UserError), self.cr.savepoint():
                    contract.write({'sale_order_id': order.id})
                self.assertEqual(contract.sale_order_id, clean_order)
                self.assertTrue(clean_order.jakh_measured_billing)
                self.assertFalse(order.jakh_measured_billing)

    def test_cancelled_or_fully_reversed_reconciled_history_can_link(self):
        order = self._order()
        invoice = order._create_invoices()
        invoice.button_cancel()
        self._contract(order)
        self.assertTrue(order.jakh_measured_billing)
        paid_order = self._order()
        original = paid_order._create_invoices()
        original.write({'journal_id': self.journal.id, 'invoice_date': fields.Date.today()})
        original.action_post()
        credit = original._reverse_moves([{'date': fields.Date.today()}])
        credit.action_post()
        receivables = (original | credit).line_ids.filtered(lambda row: row.account_id == self.receivable)
        # Native reversal posting can reconcile the pair automatically. Exercise
        # the genuinely open state through its native unreconciliation action.
        receivables.remove_move_reconcile()
        self.assertTrue(any(not line.reconciled for line in receivables))
        with self.assertRaises(UserError), self.cr.savepoint():
            self._contract(paid_order)
        receivables.reconcile()
        self._contract(paid_order)
        self.assertTrue(paid_order.jakh_measured_billing)

    def test_measured_certificate_cash_and_their_reversals_remain_native(self):
        order = self._order()
        contract = self._contract(order, activate=True)
        certificate = self.env['jakh.payment.certificate'].with_user(self.manager).create({
            'name': 'Fictional interim certificate', 'contract_id': contract.id,
            'line_ids': [Command.create({'contract_line_id': contract.line_ids.id, 'cumulative_quantity': 5})]})
        certificate.action_submit()
        certificate = certificate.with_user(self.finance)
        certificate.action_approve()
        certificate.action_create_invoice()
        self.assertEqual(certificate.invoice_id.state, 'draft')
        certificate.invoice_id.action_post()
        self.assertFalse(certificate.invoice_id.line_ids.sale_line_ids)
        self.assertEqual(certificate.invoice_id.amount_total, 450)
        credit = certificate.invoice_id._reverse_moves([{'date': fields.Date.today()}])
        credit.action_post()
        self.assertEqual(credit.state, 'posted')
        advance = self.env['jakh.contract.cash.document'].with_user(self.finance).create({
            'name': 'Fictional contract advance', 'contract_id': contract.id, 'kind': 'advance', 'amount': 100,
            'reason': 'Synthetic acceptance of the governed contract advance route.'})
        advance.action_submit(); advance.action_approve(); advance.action_create_invoice()
        advance.invoice_id.action_post()
        self.assertEqual(advance.invoice_id.state, 'posted')
        self.assertFalse(advance.invoice_id.line_ids.sale_line_ids)
