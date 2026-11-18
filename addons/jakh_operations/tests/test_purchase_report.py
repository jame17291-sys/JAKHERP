"""Procurement > Purchasing > Reporting > Purchase opens and adds up (R44, 18 November 2026)."""
from odoo import Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'jakh')
class TestPurchaseReport(TransactionCase):
    def test_the_purchase_analysis_reads_and_totals_stay_the_order_totals(self):
        vendor = self.env['res.partner'].create({'name': 'QA fictional cladding supplier'})
        product = self.env['product.product'].create({'name': 'QA aluminium panel', 'type': 'consu', 'standard_price': 40.0})
        order = self.env['purchase.order'].create({'partner_id': vendor.id, 'order_line': [
            Command.create({'product_id': product.id, 'product_qty': 10.0, 'price_unit': 50.0}),
            Command.create({'product_id': product.id, 'product_qty': 4.0, 'price_unit': 25.0})]})
        order.button_confirm()
        Report = self.env['purchase.report']
        self.assertGreaterEqual(Report.search_count([]), 1, 'The analysis lists rows instead of failing')
        groups = Report.formatted_read_group([('order_id', '=', order.id)], ['order_id'], ['__count', 'untaxed_total:sum', 'qty_ordered:sum'])
        self.assertEqual(len(groups), 1)
        self.assertAlmostEqual(groups[0]['untaxed_total:sum'], order.amount_untaxed, places=2)
        self.assertAlmostEqual(groups[0]['qty_ordered:sum'], 14.0, places=2)
        # The pivot's own grouping by month and vendor reads too.
        self.assertTrue(Report.formatted_read_group([], ['date_order:month', 'partner_id'], ['__count', 'price_total:sum']))
