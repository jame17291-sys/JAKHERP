from lxml import etree

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools.safe_eval import safe_eval

from .test_subcontract_workflow import TestSubcontractWorkflow
from ..models.subcontract_cash_workflow import AccountMoveLine as GuardedControlLine


@tagged('post_install', '-at_install', 'jakh')
class TestSubcontractCashWorkflow(TransactionCase):
    _order = TestSubcontractWorkflow._order
    _ses = TestSubcontractWorkflow._ses
    _bill = TestSubcontractWorkflow._bill

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(cls.env, login='subcontract.cash.manager', groups='jakh_core.group_manager')
        cls.company = cls.env.company
        def account(code, name, account_type, reconcile=False):
            return cls.env['account.account'].create({'code': code, 'name': name, 'account_type': account_type,
                'reconcile': reconcile, 'company_ids': [Command.set(cls.company.ids)]})
        cls.payable = account('JSA9001', 'Subcontract cash payable', 'liability_payable', True)
        cls.expense = account('JSA9002', 'Subcontract cash job cost', 'expense')
        cls.retention = account('JSA9003', 'Subcontract retention held', 'liability_current')
        cls.advance = account('JSA9004', 'Subcontract prepaid advance', 'asset_prepayments')
        cls.bank = account('JSA9005', 'Subcontract bank cash', 'asset_cash', True)
        cls.journal = cls.env['account.journal'].create({'name': 'Subcontract cash AP', 'code': 'JSA', 'type': 'purchase',
            'company_id': cls.company.id, 'default_account_id': cls.expense.id})
        cls.bank_journal = cls.env['account.journal'].create({'name': 'Subcontract cash bank', 'code': 'JSB', 'type': 'bank',
            'company_id': cls.company.id, 'default_account_id': cls.bank.id})
        (cls.bank_journal.outbound_payment_method_line_ids | cls.bank_journal.inbound_payment_method_line_ids).write({'payment_account_id': cls.bank.id})
        cls.vendor = cls.env['res.partner'].create({'name': 'Subcontract cash vendor', 'property_account_payable_id': cls.payable.id})
        cls.service = cls.env['product.product'].create({'name': 'Subcontract cash work', 'type': 'service',
            'purchase_ok': True, 'purchase_method': 'receive', 'property_account_expense_id': cls.expense.id})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({'name': 'Subcontract cash project',
            'company_id': cls.company.id, 'user_id': cls.manager.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'Subcontract cash WBS',
            'code': 'SC-CASH-01', 'project_id': cls.project.id, 'budget_amount': 300})
        cls.wbs.action_release()

    def _agreement(self, order):
        agreement = self.env['jakh.subcontract.finance.agreement'].with_user(self.manager).create({
            'name': 'Approved subcontract cash terms', 'purchase_order_id': order.id, 'journal_id': self.journal.id,
            'retention_percent': 10, 'retention_cap': 20, 'advance_percent': 20, 'advance_cap': 40,
            'recovery_percent': 20, 'retention_account_id': self.retention.id, 'advance_account_id': self.advance.id,
        })
        agreement.action_activate()
        return agreement

    def _cash_document(self, agreement, kind, amount):
        document = self.env['jakh.subcontract.cash.document'].with_user(self.manager).create({
            'name': 'Approved subcontract cash payment', 'agreement_id': agreement.id,
            'document_type': kind, 'amount': amount, 'reason': 'Approved finance evidence and contractual terms.',
        })
        document.action_submit()
        return document

    def _pay(self, invoice):
        method = (self.bank_journal.inbound_payment_method_line_ids if invoice.move_type == 'in_refund'
                  else self.bank_journal.outbound_payment_method_line_ids)[:1]
        register = self.env['account.payment.register'].with_user(self.manager).with_context(
            active_model='account.move', active_ids=invoice.ids).create({
                'journal_id': self.bank_journal.id, 'payment_method_line_id': method.id,
                'payment_date': fields.Date.today(), 'amount': abs(invoice.amount_residual),
            })
        payments = register._create_payments()
        self.assertTrue(invoice.currency_id.is_zero(invoice.amount_residual))
        self.assertTrue(payments)
        return payments

    def _certificate(self, agreement, line, quantity=10):
        ses = self._ses(line, quantity); ses.action_approve()
        action = ses.action_create_bill()
        self.assertEqual(action['res_model'], 'jakh.subcontract.payment.certificate')
        certificate = self.env['jakh.subcontract.payment.certificate'].with_user(self.manager).browse(action['res_id'])
        self.assertEqual(certificate.agreement_id, agreement)
        certificate.action_submit(); certificate.action_approve()
        return certificate

    def test_subcontract_manager_records_work_and_only_reads_the_rest(self):
        order = self._order(); agreement = self._agreement(order)
        advance = self._cash_document(agreement, 'advance', 40)
        certificate = self._certificate(agreement, order.order_line)
        ses = certificate.service_entry_id
        administrator = new_test_user(self.env, login='subcontract.cash.administrator', groups='base.group_system',
                                      company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        setup = self.env['jakh.access.setup'].with_user(administrator).create({
            'preset_id': self.env.ref('jakh_core.access_preset_subcontractor_manager').id,
            'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id,
            'project_scope': 'assigned', 'project_ids': [Command.set(self.project.ids)],
            'name': 'Subcontract reviewer', 'login': 'subcontract.cash.reviewer', 'lang': 'en_US'})
        setup.action_preview(); setup.action_apply()
        reviewer = setup.target_user_id
        for record in (agreement, advance, certificate, ses):
            with self.subTest(model=record._name):
                values = record.with_user(reviewer).read()[0]
                self.assertEqual(values['id'], record.id)
        for record in (agreement, advance, certificate, order, order.order_line):
            with self.subTest(model=record._name), self.assertRaises(AccessError):
                record.with_user(reviewer).check_access('write')
        # Since 1 January 2027 they record measured work (owner decision); accepting it stays with a director or Finance.
        with self.assertRaises(UserError):
            ses.with_user(reviewer).write({'quantity': 1})
        entry = self.env['jakh.subcontract.service.entry'].with_user(reviewer).create({
            'name': 'Measured in the second period', 'purchase_line_id': order.order_line.id, 'quantity': 1, 'notes': 'Axis D.'})
        entry.action_submit()
        self.assertEqual(entry.state, 'submitted')
        for decide in (entry.action_approve, entry.action_reject):
            with self.assertRaises(AccessError):
                decide()
        self.assertEqual(agreement.with_user(reviewer).certificate_ids, certificate)
        for model in ('jakh.subcontract.amendment', 'jakh.subcontract.service.reversal', 'jakh.project.final.account'):
            with self.subTest(model=model):
                self.assertTrue(self.env[model].with_user(reviewer).has_access('read'))
                self.assertFalse(self.env[model].with_user(reviewer).has_access('create'))
        # Approval, billing and payment stay with finance.
        with self.assertRaises(AccessError):
            advance.with_user(reviewer).action_approve()

    def _register(self, invoice, **values):
        return self.env['account.payment.register'].with_user(self.manager).with_context(
            active_model='account.move', active_ids=invoice.ids).create({
                'journal_id': self.bank_journal.id, 'payment_date': fields.Date.today(),
                'payment_method_line_id': self.bank_journal.outbound_payment_method_line_ids[:1].id, **values})

    def _plain_bill(self, amount=840):
        bill = self.env['account.move'].with_user(self.manager).create({
            'move_type': 'in_invoice', 'partner_id': self.vendor.id, 'journal_id': self.journal.id, 'invoice_date': fields.Date.today(),
            'invoice_line_ids': [Command.create({'name': 'Site fuel', 'quantity': 1, 'price_unit': amount,
                                                 'account_id': self.expense.id, 'tax_ids': [Command.clear()]})]})
        bill.action_post()
        return bill

    def test_a_bill_is_not_paid_twice_from_two_open_windows(self):
        """Full test, no. 123: 840 left the bank twice, from two windows or from one Pay sent again."""
        bill = self._plain_bill()
        first, second = self._register(bill), self._register(bill)
        self.env.flush_all()
        first.action_create_payments()
        for window in (second, first):
            with self.assertRaises(UserError), self.env.cr.savepoint():
                window.action_create_payments()
        payments = self.env['account.payment'].search([('partner_id', '=', self.vendor.id)])
        self.assertEqual((len(payments), sum(payments.mapped('amount'))), (1, 840))
        # Part payments go on: each from a window opened after the one before.
        bill = self._plain_bill(1000)
        early, late = self._register(bill, amount=400), self._register(bill)
        early.action_create_payments()
        with self.assertRaises(UserError), self.env.cr.savepoint():
            late.action_create_payments()
        self._register(bill).action_create_payments()
        self.assertTrue(bill.currency_id.is_zero(bill.amount_residual))

    def test_two_windows_of_the_browser_pay_a_bill_once(self):
        """The browser makes the record only when Pay is pressed, so the window itself carries what was open when it was opened."""
        bill = self._plain_bill()
        window = self.env['account.payment.register'].with_user(self.manager).with_context(
            active_model='account.move', active_ids=bill.ids, default_journal_id=self.bank_journal.id)
        first, second = Form(window), Form(window)
        first.save().action_create_payments()
        with self.assertRaisesRegex(UserError, 'Already paid|nothing left to pay'), self.env.cr.savepoint():
            second.save().action_create_payments()
        self.assertEqual(self.env['account.payment'].search_count([('partner_id', '=', self.vendor.id)]), 1)
        # After part of it is paid, the other window would still pay the whole.
        bill = self._plain_bill()
        window = window.with_context(active_ids=bill.ids)
        first, second = Form(window), Form(window)
        first.amount = 100
        first.save().action_create_payments()
        with self.assertRaisesRegex(UserError, 'after this window was opened'), self.env.cr.savepoint():
            second.save().action_create_payments()
        self.assertEqual(self.env['account.payment'].search_count([('partner_id', '=', self.vendor.id)]), 2)

    def test_a_paid_bill_can_show_that_the_bank_has_not_confirmed_it(self):
        bill = self._plain_bill()
        self._register(bill).action_create_payments()
        payment = bill.matched_payment_ids
        self.assertEqual((bill.payment_state, bill.status_in_payment, bill.jakh_waits_for_bank), ('paid', 'paid', False))
        self.company.jakh_bill_waits_for_bank = True
        self.assertEqual(bill.jakh_waits_for_bank, bool(payment.outstanding_account_id) and not payment.is_matched)
        entries = bill.line_ids.mapped('balance')
        self.assertEqual(bill.status_in_payment, 'in_payment' if bill.jakh_waits_for_bank else 'paid')
        self.assertEqual((bill.payment_state, bill.line_ids.mapped('balance')), ('paid', entries), 'only for show')

    def test_one_window_pays_several_bills_once(self):
        bills = self._plain_bill(100) | self._plain_bill(250)
        together, alone = self._register(bills, group_payment=True), self._register(bills[1])
        together.action_create_payments()
        self.assertEqual(bills.mapped('amount_residual'), [0, 0])
        with self.assertRaises(UserError), self.env.cr.savepoint():
            alone.action_create_payments()

    def _routed_certificate(self):
        """A certificate whose first step names the project's own manager, as the demo's rule up to AED 50,000 does."""
        planner = new_test_user(self.env, login='subcontract.cash.planner', groups='jakh_core.group_project_manager',
                                company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        finance = new_test_user(self.env, login='subcontract.cash.finance', groups='jakh_core.group_finance',
                                company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        agreement = self._agreement(self._order())
        self.project.user_id = planner
        self.env['jakh.approval.rule'].create({
            'name': 'Supplier certificates', 'document_model': 'jakh.subcontract.payment.certificate', 'step_ids': [
                Command.create({'name': 'Project manager approval', 'sequence': 1, 'approver_kind': 'project_manager'}),
                Command.create({'name': 'Finance sign-off', 'sequence': 2, 'approver_kind': 'group',
                                'group_id': self.env.ref('jakh_core.group_finance').id})]})
        ses = self._ses(agreement.purchase_order_id.order_line, 10)
        ses.action_approve()
        certificate = self.env['jakh.subcontract.payment.certificate'].with_user(self.manager).browse(ses.action_create_bill()['res_id'])
        return planner, finance, certificate

    def test_the_approver_a_rule_names_can_read_and_approve_the_certificate(self):
        """Full test, no. 138: the project manager saw nothing and was refused, so the certificate was stuck."""
        planner, finance, certificate = self._routed_certificate()
        own = certificate.with_user(planner)
        self.assertFalse(own.has_access('read'), 'a draft is nothing of theirs')
        certificate.action_submit()
        self.env.invalidate_all()
        listed = self.env['jakh.approval.inbox'].with_user(planner).get_inbox()['waiting']
        self.assertIn(certificate.id, [row['id'] for row in listed if row['model'] == certificate._name])
        form = self.env[certificate._name].with_user(planner).get_view(view_type='form')
        names = {node.get('name') for node in etree.fromstring(form['arch']).xpath("//field[not(ancestor::field)]")}
        self.assertEqual(own.read(sorted(names))[0]['net_before_tax'], certificate.net_before_tax)
        shown = own.web_read({name: {'fields': {'display_name': {}}} if own._fields[name].type == 'many2one' else {} for name in names})
        self.assertEqual(shown[0]['agreement_id']['display_name'], certificate.agreement_id.display_name)
        for refused in (lambda: own.write({'name': 'Changed'}), lambda: own.unlink(),
                        lambda: own.env['jakh.subcontract.finance.agreement'].search([])):
            with self.assertRaises(AccessError), self.env.cr.savepoint():
                refused()
        own.action_approve()
        self.assertEqual(certificate.state, 'submitted')
        self.env.invalidate_all()
        self.assertTrue(own.has_access('read'), 'what they decided stays readable')
        certificate.with_user(finance).action_approve()
        self.assertEqual(certificate.state, 'approved')

    def test_only_the_named_approver_reads_the_certificate(self):
        planner, _finance, certificate = self._routed_certificate()
        certificate.action_submit()
        other = new_test_user(self.env, login='subcontract.cash.other', groups='jakh_core.group_project_manager',
                              company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        self.env.invalidate_all()
        Certificate = self.env['jakh.subcontract.payment.certificate']
        self.assertEqual(Certificate.with_user(planner).search([]), certificate)
        for user in (other, new_test_user(self.env, login='subcontract.cash.site', groups='base.group_user')):
            self.assertFalse(Certificate.with_user(user).search([]))
            # Posting a journal entry looks for agreements as the person who posts, so those who may not see them must still be stopped.
            self.assertFalse(self.env['jakh.subcontract.finance.agreement'].with_user(user).has_access('read'))

    def test_an_order_without_a_wbs_line_names_what_to_charge(self):
        """Full test, no. 139: the message ended with ": ." when the line repeats the product's name."""
        self.company.jakh_require_wbs_on_purchases = True
        order = self.env['purchase.order'].with_user(self.manager).create({
            'partner_id': self.vendor.id, 'order_line': [Command.create({'product_id': self.service.id, 'product_qty': 1, 'price_unit': 5})]})
        order.order_line.name = False
        with self.assertRaisesRegex(UserError, self.service.name):
            order.button_confirm()

    def test_measured_work_offers_only_confirmed_subcontract_lines(self):
        view = self.env['jakh.subcontract.service.entry'].get_view(view_type='form')
        field = etree.fromstring(view['arch']).xpath("//field[@name='purchase_line_id']")[0]
        domain = safe_eval(field.get('domain')) + [('order_id.company_id', '=', self.company.id)]
        offered = self.env['purchase.order.line'].search(domain)
        order = self._order()
        self.assertEqual(self.env['purchase.order.line'].search(domain) - offered, order.order_line)
        request_line = order.order_line.jakh_request_line_id
        request_line.flush_recordset()
        self.env.cr.execute("UPDATE jakh_purchase_request_line SET jakh_acquisition = 'hire' WHERE id = %s", [request_line.id])
        request_line.invalidate_recordset()
        self.assertNotIn(order.order_line, self.env['purchase.order.line'].search(domain))
        goods = self.env['product.product'].create({'name': 'Subcontract test blocks', 'type': 'consu'})
        self.env.cr.execute("UPDATE jakh_purchase_request_line SET jakh_acquisition = 'purchase' WHERE id = %s", [request_line.id])
        self.env.cr.execute('UPDATE purchase_order_line SET product_id = %s WHERE id = %s', [goods.id, order.order_line.id])
        self.env.invalidate_all()
        self.assertNotIn(order.order_line, self.env['purchase.order.line'].search(domain))

    def test_paid_advance_ses_certificate_retention_release_reconciles_native_ap(self):
        order = self._order(); agreement = self._agreement(order)
        advance = self._cash_document(agreement, 'advance', 40)
        advance.action_approve(); advance.action_create_bill(); advance.invoice_id.action_post()
        self.assertEqual(agreement._available_paid_advance(), 0, 'A posted unpaid bill is not cash advanced.')
        self.assertTrue(advance.jakh_payment_due)
        self._pay(advance.invoice_id)
        self.assertFalse(advance.jakh_payment_due)
        self.assertEqual(agreement._available_paid_advance(), 40)
        certificate = self._certificate(agreement, order.order_line)
        self.assertEqual(certificate.gross_amount, 200)
        self.assertEqual(certificate.retention_amount, 20)
        self.assertEqual(certificate.recovery_amount, 40)
        self.assertEqual(certificate.net_before_tax, 140)
        certificate.action_create_bill(); first_bill = certificate.invoice_id
        certificate.action_create_bill(); self.assertEqual(certificate.invoice_id, first_bill)
        self.assertEqual(certificate.service_entry_id.invoice_id, first_bill)
        self.assertFalse(certificate.jakh_payment_due)
        first_bill.action_post()
        self.assertTrue(certificate.jakh_payment_due)
        self._pay(first_bill)
        self.assertFalse(certificate.jakh_payment_due)
        self.assertEqual(agreement._account_balances(), (20, 0))
        release = self._cash_document(agreement, 'release', 20)
        release.action_approve(); release.action_create_bill(); release.invoice_id.action_post()
        self._pay(release.invoice_id)
        self.assertEqual(agreement._account_balances(), (0, 0))
        expense_lines = (advance.invoice_id | first_bill | release.invoice_id).line_ids.filtered(lambda line: line.account_id == self.expense)
        self.assertEqual(sum(expense_lines.mapped('balance')), 200)
        self.assertEqual(self.env['jakh.project.control.entry']._sum(self.wbs, ['actual_cost']), 200)
        self.assertFalse(agreement._closing_obstacles())
        agreement.action_close(); self.assertEqual(agreement.state, 'closed')

    def test_caps_and_unpaid_advance_do_not_forge_recovery_or_release(self):
        order = self._order(); agreement = self._agreement(order)
        excess = self._cash_document(agreement, 'advance', 41)
        with self.assertRaises(UserError):
            excess.action_approve()
        premature = self._cash_document(agreement, 'release', 1)
        with self.assertRaises(UserError):
            premature.action_approve()
        advance = self._cash_document(agreement, 'advance', 40)
        advance.action_approve(); advance.action_create_bill(); advance.invoice_id.action_post()
        certificate = self._certificate(agreement, order.order_line)
        self.assertEqual(certificate.recovery_amount, 0)
        with self.assertRaises(AccessError):
            certificate.write({'recovery_amount': 40})
        with self.assertRaises(UserError):
            agreement.action_close()
        additional = self._cash_document(agreement, 'advance', 1)
        with self.assertRaises(UserError):
            additional.action_approve()

    def test_agreement_blocks_manual_po_bill_and_tampered_control_lines(self):
        order = self._order(); agreement = self._agreement(order)
        certificate = self._certificate(agreement, order.order_line)
        manual = self._bill(order.order_line, 10)
        with self.assertRaises(UserError):
            manual.action_post()
        certificate.action_create_bill()
        retention = certificate.invoice_id.invoice_line_ids.filtered(lambda line: line.jakh_subcontract_control == 'retention')
        retention.write({'price_unit': -19})
        with self.assertRaises(UserError):
            certificate.invoice_id.action_post()
        retention.write({'price_unit': -20})
        gross = certificate.invoice_id.invoice_line_ids.filtered(lambda line: line.jakh_subcontract_control == 'gross')
        gross.write({'account_id': self.advance.id})
        with self.assertRaises(UserError):
            certificate.invoice_id.action_post()
        gross.write({'account_id': self.expense.id})
        certificate.invoice_id.action_post()
        with self.assertRaises(AccessError):
            self.env['account.move'].with_user(self.manager).create({'move_type': 'in_invoice',
                'partner_id': self.vendor.id, 'jakh_subcontract_certificate_id': certificate.id})

    def test_native_certificate_credit_restores_controls_and_preserves_history(self):
        order = self._order(); agreement = self._agreement(order)
        advance = self._cash_document(agreement, 'advance', 40)
        advance.action_approve(); advance.action_create_bill(); advance.invoice_id.action_post(); self._pay(advance.invoice_id)
        certificate = self._certificate(agreement, order.order_line)
        certificate.action_create_bill(); bill = certificate.invoice_id; bill.action_post()
        credit = bill._reverse_moves(default_values_list=[{'date': fields.Date.today(), 'invoice_date': fields.Date.today()}])
        credit.action_post()
        self.assertEqual(agreement._account_balances(), (0, 40))
        self.assertEqual(self.env['jakh.project.control.entry']._sum(self.wbs, ['actual_cost']), 0)
        payables = (bill | credit).line_ids.filtered(lambda line: line.account_id.account_type == 'liability_payable' and not line.reconciled)
        if payables:
            payables.reconcile()
        certificate.action_cancel()
        self.assertEqual(certificate.state, 'cancelled')
        self.assertEqual(bill.state, 'posted')
        self.assertEqual(credit.state, 'posted')
        self.assertTrue(agreement._closing_obstacles(), 'Outstanding cash advanced still blocks final closure.')

    def test_general_journal_cannot_manufacture_retention_liability(self):
        agreement = self._agreement(self._order())
        journal = self.env['account.journal'].create({'name': 'Subcontract abuse proof', 'code': 'JSX',
            'type': 'general', 'company_id': self.company.id})
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.env['account.move'].with_user(self.manager).create({'move_type': 'entry', 'journal_id': journal.id,
                'line_ids': [Command.create({'name': 'Forged retained liability', 'account_id': self.retention.id,
                    'credit': 1000, 'jakh_subcontract_agreement_id': agreement.id, 'jakh_subcontract_control': 'retention'}),
                    Command.create({'name': 'Forged counterpart', 'account_id': self.expense.id, 'debit': 1000})]})
        # Simulate an unposted legacy row already carrying the old markers;
        # posting validation must reject it even though it is a general entry.
        legacy = self.env['account.move'].with_user(self.manager).create({'move_type': 'entry', 'journal_id': journal.id,
            'line_ids': [Command.create({'name': 'Legacy marker', 'account_id': self.retention.id, 'credit': 1000}),
                Command.create({'name': 'Legacy counterpart', 'account_id': self.expense.id, 'debit': 1000})]})
        marker = legacy.line_ids.filtered(lambda line: line.account_id == self.retention)
        super(GuardedControlLine, marker).write({'jakh_subcontract_agreement_id': agreement.id, 'jakh_subcontract_control': 'retention'})
        with self.assertRaises(UserError):
            legacy.action_post()
        self.assertEqual(agreement._account_balances(), (0, 0))
        release = self._cash_document(agreement, 'release', 1000)
        with self.assertRaises(UserError):
            release.action_approve()

    def test_posted_finance_and_credit_lines_are_sealed_but_native_payment_still_reconciles(self):
        order = self._order(); agreement = self._agreement(order)
        certificate = self._certificate(agreement, order.order_line)
        certificate.action_create_bill(); bill = certificate.invoice_id; bill.action_post()
        line = bill.invoice_line_ids.filtered(lambda item: item.jakh_subcontract_control == 'gross')
        for values in ({'price_unit': 21}, {'account_id': self.advance.id}, {'debit': 201}, {'amount_residual': 0}):
            with self.assertRaises(AccessError):
                line.write(values)
        with self.assertRaises(AccessError):
            bill.write({'date': fields.Date.today(), 'journal_id': self.journal.id})
        with self.assertRaises(AccessError):
            bill.write({'state': 'draft'})
        with self.assertRaises(AccessError):
            line.unlink()
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.env['account.move.line'].with_user(self.manager).create([
                {'move_id': bill.id, 'name': 'Balanced append debit', 'account_id': self.expense.id, 'debit': 1},
                {'move_id': bill.id, 'name': 'Balanced append credit', 'account_id': self.payable.id, 'credit': 1},
            ])
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.env['account.move.line'].with_user(self.manager).with_context(default_move_id=bill.id).create([
                {'name': 'Default-parent debit', 'account_id': self.expense.id, 'debit': 1},
                {'name': 'Default-parent credit', 'account_id': self.payable.id, 'credit': 1},
            ])
        self._pay(bill)
        self.assertTrue(bill.currency_id.is_zero(bill.amount_residual))
        credit = bill._reverse_moves(default_values_list=[{'date': fields.Date.today(), 'invoice_date': fields.Date.today()}])
        credit.action_post()
        with self.assertRaises(AccessError):
            credit.invoice_line_ids[:1].write({'price_unit': 999})
