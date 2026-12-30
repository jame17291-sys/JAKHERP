from odoo import Command
from odoo.tests import Form, TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'jakh')
class TestBillMatching(TransactionCase):
    def test_an_accountant_bills_a_received_order(self):
        """The person who enters bills finds the order on the bill, without the rights of a buyer."""
        accountant = new_test_user(self.env, login='bill.matching.accountant', groups='base.group_user,account.group_account_invoice')
        self.assertFalse(accountant.has_group('purchase.group_purchase_user'))
        supplier = self.env['res.partner'].create({'name': 'Synthetic bill supplier'})
        service = self.env['product.product'].create({'name': 'Synthetic survey', 'type': 'service', 'purchase_method': 'purchase'})
        order = self.env['purchase.order'].create({'partner_id': supplier.id, 'order_line': [Command.create(
            {'product_id': service.id, 'product_qty': 3, 'price_unit': 100, 'tax_ids': [Command.clear()]})]})
        order.button_confirm()
        with Form(self.env['account.move'].with_user(accountant).with_context(default_move_type='in_invoice')) as form:
            form.partner_id = supplier
            form.purchase_vendor_bill_id = self.env['purchase.bill.union'].with_user(accountant).search([('purchase_order_id', '=', order.id)])
        bill = form.save()
        self.assertEqual(bill.invoice_line_ids.purchase_line_id, order.order_line)
        self.assertEqual(bill.amount_untaxed, 300)
        self.assertFalse(bill.with_user(accountant).show_invoice_vendor_bill)
        self.assertIn('action_purchase_matching', self.env['account.move'].with_user(accountant).get_view(view_type='form')['arch'])
