"""Standard forms count linked documents: the orders of a lot, the invoices of an order, the parcels of a transfer.

Counting them as a reader without rights to those documents refused the whole form. Here a counter holds only what the
reader may open, which can be nothing, and the form opens.
"""
from odoo import fields, models


def readable_count(rows, name, count):
    """Count the linked documents the reader may open. The link itself stays complete: cancelling an order must meet a
    draft invoice the reader may not touch, and be refused, instead of leaving it behind."""
    allowed = rows[name]._filtered_access('read')
    for row in rows:
        row[count] = len(row[name] & allowed)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _get_invoiced(self):
        super(SaleOrder, self.sudo())._get_invoiced()
        if not self.env.su:
            readable_count(self, 'invoice_ids', 'invoice_count')

    def _compute_project_ids(self):
        super(SaleOrder, self.sudo())._compute_project_ids()
        if not self.env.su:
            allowed = self.project_ids._filtered_access('read')
            for order in self.sudo():
                order.project_ids &= allowed
                order.project_count = len(order.project_ids.filtered('active'))


class StockLot(models.Model):
    _inherit = 'stock.lot'

    def _compute_delivery_ids(self):
        super(StockLot, self.sudo())._compute_delivery_ids()
        if not self.env.su:
            readable_count(self, 'delivery_ids', 'delivery_count')

    def _compute_purchase_order_ids(self):
        super(StockLot, self.sudo())._compute_purchase_order_ids()
        if not self.env.su:
            readable_count(self, 'purchase_order_ids', 'purchase_order_count')

    def _compute_sale_order_ids(self):
        super(StockLot, self.sudo())._compute_sale_order_ids()
        if not self.env.su:
            readable_count(self, 'sale_order_ids', 'sale_order_count')


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _compute_packages_count(self):
        if self.env['stock.package.history'].has_access('read'):
            return super()._compute_packages_count()
        self.packages_count = 0


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    # Whether the form shows a bank account follows the payment method, and expenses look at the journal entry for it,
    # which a payables or receivables clerk may not open.
    show_partner_bank_account = fields.Boolean(compute_sudo=True)
    require_partner_bank_account = fields.Boolean(compute_sudo=True)


class PrintLayout(models.Model):
    _inherit = 'ir.actions.report'

    def _compute_linked_view_ids(self):
        # A contact links to its invoice layout; the views behind the layout are for the administrator.
        if self.env['ir.ui.view'].has_access('read'):
            return super()._compute_linked_view_ids()
        for layout in self.sudo():
            layout.linked_view_ids, layout.linked_view_count = False, 0
