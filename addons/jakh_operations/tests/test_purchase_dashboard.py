"""Days to Order (R45, 19 November 2026, walkthrough 15): never negative, "Not enough data" when nothing can be measured.

The demo showed -155.66: its orders were created when it was seeded and approved on earlier, back-dated days, as an
imported history would be. Orders approved before they were created are left out of the average.
"""
from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'jakh')
class TestPurchaseDashboardDays(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Keep company-wide totals and routing independent of pre-existing demo records.
        company = cls.env['res.company'].create({'name': 'QA ' + cls.__name__, 'currency_id': cls.env.company.currency_id.id})
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=company.ids))
        cls.vendor = cls.env['res.partner'].create({'name': 'QA fictional block supplier'})
        cls.product = cls.env['product.product'].create({'name': 'QA hollow block 200 mm', 'type': 'consu'})

    def order(self, created_days_ago, approved_days_ago):
        order = self.env['purchase.order'].create({'partner_id': self.vendor.id, 'order_line': [
            (0, 0, {'product_id': self.product.id, 'product_qty': 10, 'price_unit': 4.5})]})
        order.button_confirm()
        now = fields.Datetime.now()
        self.env.cr.execute('UPDATE purchase_order SET create_date = %s, date_approve = %s WHERE id = %s',
                            (now - timedelta(days=created_days_ago), now - timedelta(days=approved_days_ago), order.id))
        order.invalidate_recordset(['create_date', 'date_approve'])
        return order

    def days(self):
        # A new synthetic database (--without-demo) has no other confirmed orders.
        return self.env['purchase.order'].retrieve_dashboard()['global']['days_to_order']

    def test_imported_history_is_left_out(self):
        self.order(created_days_ago=1, approved_days_ago=150)   # approved long before it was created (imported)
        self.assertIs(self.days(), False, 'Not enough data, never a negative figure')
        self.order(created_days_ago=5, approved_days_ago=3)     # created, then approved two days later
        self.assertEqual(self.days(), '2.00')

    def test_engine_counters_are_unchanged(self):
        self.order(created_days_ago=5, approved_days_ago=3)
        data = self.env['purchase.order'].retrieve_dashboard()
        for key in ('draft', 'sent', 'late', 'not_acknowledged', 'late_receipt'):
            self.assertIn(key, data['global'])
        self.assertIn('days_to_purchase', data)
