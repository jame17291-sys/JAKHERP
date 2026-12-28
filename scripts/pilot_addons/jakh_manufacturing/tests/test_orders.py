"""An approved order stays what was approved: its quantity, its materials and its operations."""
from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from .test_designations import DesignationCase


@tagged('post_install', '-at_install', 'jakh')
class TestApprovedOrders(DesignationCase):

    def test_sales_designations_cannot_edit_manufacturing(self):
        """Odoo's sales bridge lets every salesperson edit manufacturing orders. The ERP's estimating roles
        carry sales rights, but no workshop duty."""
        self.supply(20, 10)
        self.order.action_assign()
        for code in ('estimator', 'tendering_manager', 'commercial_manager', 'director'):
            order = self.order.with_user(self.staff(code))
            for values in (dict(product_qty=99), dict(date_start='2027-02-01 08:00:00'), dict(user_id=order.env.uid),
                           dict(qty_producing=3)):
                with self.subTest(designation=code, values=values), self.assertRaises(AccessError), self.cr.savepoint():
                    order.write(values)
        self.assertEqual((self.order.product_qty, self.order.qty_producing), (10, 0))
        for code in ('estimator', 'director'):
            self.assertEqual(self.order.with_user(self.env['res.users'].search([('login', '=', 'fab.' + code)])).name, self.order.name)

    def test_removal_restores_the_native_sales_rights(self):
        from odoo.addons.jakh_manufacturing.access import scope_order_permissions
        rows = [self.env.ref('sale_mrp.access_mrp_production_salesman'),
                self.env.ref('sale_mrp.access_mrp_production_workcenter_line_salesman')]
        self.assertEqual([row.operation for row in rows], ['r', 'r'])
        scope_order_permissions(self.env, restore=True)
        self.assertEqual([row.operation for row in rows], ['cru', 'cr'])
        scope_order_permissions(self.env)
        self.assertEqual([row.operation for row in rows], ['r', 'r'])

    def test_planned_quantity_stays_within_the_approval(self):
        production = self.staff('production_manager')
        order = self.order.with_user(production)
        wizard = self.env['change.production.qty'].with_user(production)
        for attempt in (lambda: order.write(dict(product_qty=20)),
                        lambda: wizard.create(dict(mo_id=order.id, product_qty=20)).change_prod_qty()):
            with self.assertRaises(UserError), self.cr.savepoint():
                attempt()
        self.assertEqual((order.product_qty, sum(self.order.move_raw_ids.mapped('product_uom_qty'))), (10, 30))
        # A smaller plan and its correction stay possible.
        wizard.create(dict(mo_id=order.id, product_qty=6)).change_prod_qty()
        wizard.create(dict(mo_id=order.id, product_qty=10)).change_prod_qty()
        self.assertEqual(order.product_qty, 10)

    def test_materials_follow_the_approved_recipe(self):
        """A swapped, added, removed or increased component is an engineering change, not a workshop edit."""
        production = self.staff('production_manager')
        self.supply(40, 20)
        order = self.order.with_user(production)
        other = self.fitting.copy(dict(name='Unapproved anchor'))
        self.quants._update_available_quantity(other, self.stock, 50)
        profiles = order.move_raw_ids.filtered(lambda move: move.product_id == self.profile)
        fittings = order.move_raw_ids - profiles

        def add():
            order.write(dict(move_raw_ids=[Command.create(dict(
                product_id=other.id, product_uom_qty=10, uom_id=other.uom_id.id, location_id=order.location_src_id.id,
                location_dest_id=order.production_location_id.id))]))
        for name, change in dict(
                more=lambda: profiles.write(dict(product_uom_qty=30)), less=lambda: profiles.write(dict(product_uom_qty=10)),
                added=add, removed=lambda: fittings._action_cancel()).items():
            with self.subTest(change=name), self.cr.savepoint() as point:
                change()
                self.order.action_assign()
                self.checker.check_reference = 'IN-01'
                with self.assertRaises(UserError):
                    self.checker.action_check()
                with self.assertRaises(UserError):
                    self.release.with_user(self.approver).action_shortage()
                point.rollback()
        self.order.action_assign()
        self.checker.check_reference = 'IN-01'
        self.checker.action_check()
        self.assertTrue(self.release.checked_by)

    def test_operations_cannot_be_removed(self):
        production = self.staff('production_manager')
        works = self.order.workorder_ids.with_user(production)
        self.assertTrue(works)
        with self.assertRaises(UserError), self.cr.savepoint():
            works.unlink()
        with self.assertRaises(UserError), self.cr.savepoint():
            self.order.with_user(production).write(dict(workorder_ids=[Command.clear()]))
        self.assertTrue(works.exists())

    def test_other_orders_stay_native(self):
        """Orders outside fabrication keep every native edit."""
        production = self.staff('production_manager')
        order = self.env['mrp.production'].with_user(production).create(dict(
            product_id=self.panel.id, bom_id=self.bom.copy(dict(code='LOOSE')).id, product_qty=2))
        order.action_confirm()
        self.env['change.production.qty'].with_user(production).create(dict(mo_id=order.id, product_qty=5)).change_prod_qty()
        order.move_raw_ids[:1].product_uom_qty = 7
        self.assertEqual(order.product_qty, 5)
