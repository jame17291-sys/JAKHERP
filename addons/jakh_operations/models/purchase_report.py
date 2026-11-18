"""Purchase analysis opens again (R44, 18 November 2026; owner: "reports don't open").

The engine's purchase analysis multiplies each total by the company's consolidation rate (a joined currency rate)
without grouping by it, so every read of Procurement > Purchasing > Reporting > Purchase failed in PostgreSQL ("column
... rate must appear in the GROUP BY clause"). The rate is one value per company and line currency, already grouped
by order and company, so grouping by it as well changes no figure and no group; it only makes the query valid.
"""
from odoo import models


class PurchaseReport(models.Model):
    _inherit = 'purchase.report'

    def _groupby_list(self, table):
        return [*super()._groupby_list(table), table.consolidation_rate]
