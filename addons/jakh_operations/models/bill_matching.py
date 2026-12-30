"""Supplier bills from their orders for the people who enter them.

Accountants may read and bill purchase orders, but the screens offered the order only to buyers. A bill typed without
its order is not compared with what was ordered and received.
"""
from odoo import api, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    @api.depends_context('uid')
    def _compute_show_invoice_vendor_bill(self):
        """One place to start a bill from: the field that lists orders and earlier bills replaces the one with bills only."""
        super()._compute_show_invoice_vendor_bill()
        if self.env.user.has_group('account.group_account_invoice'):
            self.show_invoice_vendor_bill = False
