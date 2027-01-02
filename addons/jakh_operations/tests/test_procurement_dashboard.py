"""The Procurement dashboard (D7, R45): financial roles only, live late deliveries, drill-down to the records."""
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools.misc import format_amount


@tagged('post_install', '-at_install', 'jakh')
class TestProcurementDashboard(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Keep company-wide totals and routing independent of pre-existing demo records.
        company = cls.env['res.company'].create({'name': 'QA ' + cls.__name__, 'currency_id': cls.env.company.currency_id.id})
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=company.ids))
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.buyer = new_test_user(cls.env, login='qa.d7.buyer', groups='jakh_core.group_procurement', context=context)
        cls.storekeeper = new_test_user(cls.env, login='qa.d7.storekeeper', groups='jakh_core.group_storekeeper', context=context)
        cls.vendor = cls.env['res.partner'].create({'name': 'QA D7 supplier', 'company_id': cls.company.id, 'supplier_rank': 1})
        cls.product = cls.env['product.product'].create({'name': 'QA D7 cement bag', 'type': 'consu', 'is_storable': True,
                                                         'purchase_method': 'receive', 'company_id': cls.company.id})
        Order = cls.env['purchase.order'].with_user(cls.buyer)
        line = {'product_id': cls.product.id, 'product_qty': 10, 'price_unit': 25}
        cls.rfq = Order.create({'partner_id': cls.vendor.id, 'order_line': [Command.create(dict(line))]})
        cls.late = Order.create({'partner_id': cls.vendor.id, 'order_line': [Command.create(dict(line))]})
        cls.late.button_confirm()
        cls.late.order_line.date_planned = fields.Datetime.now() - timedelta(days=3)
        cls.dashboard = cls.env.ref('jakh_operations.dashboard_d7')

    def overview(self, user):
        return self.env['spreadsheet.dashboard'].with_user(user).with_context(
            allowed_company_ids=self.company.ids).get_jakh_construction_overview(self.dashboard.id)

    def test_more_than_ordered_is_not_more_than_on_time(self):
        order = self.env['purchase.order'].create({'partner_id': self.vendor.id, 'order_line': [
            Command.create({'product_id': self.product.id, 'product_qty': 10, 'price_unit': 25})]})
        order.button_confirm()
        order.order_line.date_planned = fields.Datetime.now() + timedelta(days=3)
        move = order.picking_ids.move_ids
        move.write({'quantity': 11, 'picked': True})
        order.picking_ids.button_validate()
        self.late.button_cancel()
        self.vendor.invalidate_recordset(['on_time_rate'])
        self.assertEqual(self.vendor.on_time_rate, 100)

    def test_records_menu_and_hub_entry(self):
        groups = {self.env.ref('jakh_core.group_manager'), self.env.ref('jakh_core.group_procurement')}
        menu = self.env.ref('jakh_operations.menu_procurement_dashboard')
        self.assertEqual(set(self.dashboard.group_ids), groups)
        self.assertEqual(set(menu.group_ids), groups)
        self.assertEqual(menu.parent_id, self.env.ref('jakh_core.menu_area_procurement'))
        self.assertEqual(menu.action, self.env.ref('jakh_operations.action_dashboard_d7'))
        entry = self.env['jakh.report.catalogue'].search([('code', '=', 'D7')])
        self.assertEqual((entry.home_menu_id, entry.section, set(entry.group_ids)), (menu, 'procurement', groups))

    def test_buyer_sees_live_figures_with_drilldown(self):
        data = self.overview(self.buyer)
        kpis = {kpi['key']: kpi for kpi in data['kpis']}
        self.assertEqual(data['code'], 'D7')
        self.assertEqual(set(kpis), {'ordered', 'rfqs', 'open', 'late', 'waiting', 'cycle', 'on_time', 'over_budget'})
        self.assertGreaterEqual(kpis['rfqs']['value'], 1)
        self.assertGreaterEqual(kpis['late']['value'], 1)
        self.assertTrue(kpis['late']['danger'], 'late deliveries are a problem figure, shown in red')
        late = self.env['purchase.order'].with_user(self.buyer).search(kpis['late']['domain'])
        self.assertIn(self.late, late, 'the card opens exactly the late orders')
        self.assertNotIn(self.rfq, late)
        self.assertIn(self.rfq, self.env['purchase.order'].with_user(self.buyer).search(kpis['rfqs']['domain']))
        supplier = next(row for row in data['rows'] if row['key'] == str(self.vendor.id))
        self.assertEqual(supplier['values']['ordered'], 250.0)
        self.assertEqual(supplier['values']['orders'], 1)
        self.assertEqual(len(data['sections'][0]['rows']), 12, 'spend by month covers the last 12 months')
        self.assertIn(format_amount(self.env, 250.0, self.company.currency_id), data['headline'])
        # Received in full: no longer late, and no longer open.
        self.late.order_line.qty_received = 10
        self.late.invalidate_recordset()
        kpis = {kpi['key']: kpi for kpi in self.overview(self.buyer)['kpis']}
        self.assertNotIn(self.late, self.env['purchase.order'].search(kpis['late']['domain']))

    def test_storekeeper_has_no_money_dashboard(self):
        with self.assertRaises(AccessError):
            self.overview(self.storekeeper)
        menu = self.env.ref('jakh_operations.menu_procurement_dashboard')
        self.assertFalse(menu.with_user(self.storekeeper)._filter_visible_menus())

    def test_project_filter_refuses_foreign_projects(self):
        with self.assertRaises(AccessError):
            self.env['spreadsheet.dashboard'].with_user(self.buyer).get_jakh_construction_overview(self.dashboard.id, 999999)

    def test_current_company_without_orders_shows_the_active_one_with_orders(self):
        """An administrator works with every company active; the current one may have no purchases (the demo's)."""
        other = self.env['res.company'].create({'name': 'QA D7 empty company', 'currency_id': self.company.currency_id.id})
        self.buyer.write({'company_ids': [Command.link(other.id)]})
        data = self.env['spreadsheet.dashboard'].with_user(self.buyer).with_context(
            allowed_company_ids=[other.id, self.company.id]).get_jakh_construction_overview(self.dashboard.id)
        self.assertEqual(data['company'], self.company.display_name)
        self.assertGreaterEqual({kpi['key']: kpi for kpi in data['kpis']}['ordered']['value'], 250.0)
