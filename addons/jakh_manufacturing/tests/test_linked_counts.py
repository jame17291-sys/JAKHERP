"""Production forms open for the roles that may read them, whatever else the form counts."""
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_core.tests.forms import open_form
from .common import BatchCase


@tagged('post_install', '-at_install', 'jakh', 'jakh_fabrication')
class TestLinkedCounts(BatchCase):
    def test_an_order_opens_for_every_role_that_reads_it(self):
        order = self.env['mrp.production'].search([('project_id', '=', self.boq.contract_id.project_id.id)], limit=1)
        self.assertTrue(order)
        for name, group in {'stores': 'stock.group_stock_user', 'quality': 'jakh_core.group_quality', 'pm': 'jakh_core.group_project_manager',
                            'finance': 'jakh_core.group_finance', 'planner': 'jakh_core.group_planner'}.items():
            with self.subTest(role=name):
                user = new_test_user(self.env, login='counts.' + name, groups='base.group_user,' + group)
                self.assertEqual(open_form(order, user)['product_id']['id'], order.product_id.id)
                links = self.env['mrp.production.group'].with_user(user)
                self.assertEqual([links.has_access(right) for right in ('read', 'write', 'create', 'unlink')], [True, False, False, False])

    def test_a_work_centre_opens_without_the_figures_of_the_workshop(self):
        centre = self.env['mrp.workcenter'].create({'name': 'Counts bed'})
        for group in ('jakh_core.group_quality', 'jakh_core.group_technical'):
            user = new_test_user(self.env, login='counts.' + group[-7:], groups=group)
            self.assertNotIn('oee', open_form(centre, user))
        self.assertIn('oee', open_form(centre, self.operator))

    def test_a_new_scrap_or_reversal_opens_empty(self):
        for name in ('jakh.fabrication.scrap', 'jakh.fabrication.reversal'):
            open_form(self.env[name], self.manager)
