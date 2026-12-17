"""Days to Order on Procurement > Requests for Quotation (R45, 19 November 2026, walkthrough 15).

The engine's figure is the average time from creating a purchase order to its approval, over the orders created in the
last three months. On the demo it read -155.66: the orders were created when the demonstration was seeded but carry
earlier, back-dated approvals. A customer's imported history does the same (created on import day, approved long
before). An order approved before it was created says nothing about how long ordering takes, so it is left out of the
average; with no order left the figure is "Not enough data" (shown muted on the screen), never a negative number.
The demo's own orders get creation dates before their approval through R45's demo phase (scripts/demo_r45_walkthrough.py).
"""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.tools import float_repr


def days_to_order(orders):
    """Average days from creation to approval over the orders approved after they were created; False without any."""
    seconds = [(order.date_approve - order.create_date).total_seconds() for order in orders
               if order.date_approve and order.create_date and order.date_approve >= order.create_date]
    if not seconds:
        return False
    return float_repr(sum(seconds) / len(seconds) / 86400, precision_digits=2)


class PurchaseOrderDashboard(models.Model):
    _inherit = 'purchase.order'

    @api.model
    def retrieve_dashboard(self):
        result = super().retrieve_dashboard()
        since = fields.Datetime.now() - relativedelta(months=3)
        orders = self.search_fetch([('company_id', '=', self.env.company.id), ('state', '=', 'purchase'), ('create_date', '>=', since), ('date_approve', '!=', False)],
                                   ['create_date', 'date_approve', 'user_id'])
        result['global']['days_to_order'] = days_to_order(orders)
        result['my']['days_to_order'] = days_to_order(orders.filtered(lambda order: order.user_id == self.env.user))
        return result
