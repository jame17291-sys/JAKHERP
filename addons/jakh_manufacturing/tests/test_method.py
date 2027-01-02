"""Make to order, make to stock, and one design for one project."""
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from .test_quality import QualityCase


@tagged('post_install', '-at_install', 'jakh')
class TestMethods(QualityCase):
    def setUp(self):
        super().setUp()
        self.kerb = self.env['product.product'].create({
            'name': 'Kerb', 'type': 'consu', 'is_storable': True, 'categ_id': self.panel.categ_id.id, 'lst_price': 90})
        self.design = self.env['mrp.bom'].create({
            'product_tmpl_id': self.kerb.product_tmpl_id.id, 'product_id': self.kerb.id, 'product_qty': 1, 'code': 'KERB',
            'bom_line_ids': [Command.create({'product_id': self.fitting.id, 'product_qty': 2})]})

    def approve_design(self, method, **values):
        design = self.design.with_user(self.production)
        design.write(dict({'jakh_method': method, 'design_reference': 'DS-7 rev 1'}, **values))
        design.action_submit_design()
        self.design.with_user(self.technical).action_approve_design()
        return self.design

    def orders(self):
        return self.env['mrp.production'].search([('product_id', '=', self.kerb.id)], order='id')

    def finish(self, order):
        order.action_assign()
        order.qty_producing = order.product_qty
        order._set_qty_producing()
        order.with_user(self.approver).button_mark_done()
        self.assertEqual(order.state, 'done')

    def test_a_design_is_approved_by_someone_else_and_then_frozen(self):
        design = self.design.with_user(self.production)
        design.jakh_method = 'order'
        with self.assertRaises(UserError), self.cr.savepoint():
            design.action_submit_design()
        design.design_reference = 'DS-7'
        with self.assertRaises(AccessError), self.cr.savepoint():
            design.design_state = 'approved'
        design.action_submit_design()
        with self.assertRaises(AccessError), self.cr.savepoint():
            design.action_approve_design()
        order = self.env['mrp.production'].create({'product_id': self.kerb.id, 'bom_id': design.id, 'product_qty': 1})
        with self.assertRaises(UserError), self.cr.savepoint():
            order.action_confirm()
        Form(self.design.with_user(self.technical), 'mrp.mrp_bom_form_view')
        self.design.with_user(self.technical).action_approve_design()
        order.action_confirm()
        self.assertEqual((self.design.design_approved_by, order.state), (self.technical, 'confirmed'))
        for change in (lambda: design.write({'code': 'X'}), lambda: design.bom_line_ids.write({'product_qty': 3}), lambda: design.bom_line_ids.unlink()):
            with self.assertRaises(UserError), self.cr.savepoint():
                change()
        design.action_change_design()
        design.bom_line_ids.product_qty = 3
        self.assertEqual((self.design.design_state, self.design.copy().design_state), ('draft', 'draft'))

    def test_a_sale_starts_its_own_order(self):
        self.approve_design('order')
        sale = self.env['sale.order'].create({'partner_id': self.env['res.partner'].create({'name': 'Kerb buyer'}).id, 'order_line': [
            Command.create({'product_id': self.kerb.id, 'product_uom_qty': 4, 'price_unit': 90})]})
        sale.action_confirm()
        order = self.orders()
        self.assertEqual((order.product_qty, order.state, order.jakh_method), (4, 'confirmed', 'order'))
        self.point('finished')
        self.quants._update_available_quantity(self.fitting, self.stock, 8)
        self.finish(order)
        delivery = sale.picking_ids.move_ids
        self.assertEqual(delivery.quantity, 0)
        self.answer(order.quality_check_ids)
        self.assertEqual((delivery.state, delivery.quantity), ('assigned', 4))

    def test_a_sale_waits_while_the_design_is_open(self):
        self.approve_design('order').with_user(self.production).action_change_design()
        self.env['sale.order'].create({'partner_id': self.project.partner_id.id or self.env.user.partner_id.id, 'order_line': [
            Command.create({'product_id': self.kerb.id, 'product_uom_qty': 1, 'price_unit': 90})]}).action_confirm()
        self.assertEqual(self.orders().state, 'draft')

    def test_stock_is_filled_between_its_levels(self):
        with self.assertRaises(UserError), self.cr.savepoint():
            self.approve_design('stock')
        self.approve_design('stock', jakh_minimum=5, jakh_maximum=20)
        rule = self.env['stock.warehouse.orderpoint'].search([('product_id', '=', self.kerb.id)])
        self.assertEqual((len(rule), rule.product_min_qty, rule.product_max_qty, rule.bom_id), (1, 5, 20, self.design))
        rule._procure_orderpoint_confirm(company_id=self.env.company)
        self.assertEqual((len(self.orders()), self.orders().product_qty), (1, 20))
        # Levels follow demand and need no new approval.
        self.design.with_user(self.production).write({'jakh_minimum': 10, 'jakh_maximum': 30})
        self.assertEqual((rule.product_min_qty, rule.product_max_qty, self.design.design_state), (10, 30, 'approved'))

    def site_demand(self, quantity=6):
        demand = self.env_manager['jakh.material.request'].create({
            'name': 'Kerbs', 'project_id': self.project.id, 'wbs_id': self.boq.wbs_id.id, 'contract_line_id': self.boq.id,
            'location_id': self.locations[0].id, 'product_id': self.kerb.id, 'quantity': quantity, 'source_location_id': self.stock.id,
            'consumption_location_id': self.site.id, 'reason': 'Entrance',
            # Not today: an order started in the last hour of a day ends on the next one.
            'required_date': fields.Date.today() + timedelta(days=3)})
        demand.action_submit()
        demand.action_approve()
        return demand

    def test_the_workshop_makes_what_a_site_misses(self):
        demand = self.site_demand()
        self.assertFalse(demand.can_be_made)
        with self.assertRaises(UserError), self.cr.savepoint():
            demand.action_make()
        self.approve_design('order')
        demand.invalidate_recordset()
        self.assertTrue(demand.can_be_made)
        with self.assertRaises(AccessError), self.cr.savepoint():
            demand.with_user(self.store).action_make()
        action = demand.with_user(self.production).action_make()
        order = self.env['mrp.production'].browse(action['res_id'])
        self.assertEqual((order.product_qty, order.jakh_material_request_id, order.state, demand.in_production), (6, demand, 'confirmed', 6))
        for step in (demand.with_user(self.production).action_make, demand.action_prepare_shortage):
            with self.assertRaises(UserError), self.cr.savepoint():
                step()
        with self.assertRaises(AccessError), self.cr.savepoint():
            order.jakh_material_request_id = False
        # The finished goods are this project's.
        self.env.company.jakh_keep_project_stock = True
        self.point('finished')
        self.quants._update_available_quantity(self.fitting, self.stock, 12)
        self.finish(order)
        check = order.quality_check_ids
        self.assertEqual(check.project_id, self.project)
        kept = lambda: sum(self.env['jakh.project.stock'].search([('product_id', '=', self.kerb.id), ('project_id', '=', self.project.id)]).mapped('quantity'))
        self.env.flush_all()
        self.assertEqual(kept(), 6)
        self.answer(check, reject=1)
        self.decided(check.rejection_ids, 'dismantle', self.finance)
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertEqual((kept(), demand.available_quantity, demand.shortage_quantity), (5, 5, 1))

    def test_a_project_design_answers_no_other_demand(self):
        self.design.jakh_method = 'project'
        found = self.env['mrp.bom']._bom_find(self.kerb, company_id=self.env.company.id)[self.kerb]
        self.assertFalse(found)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.design.with_user(self.production).action_submit_design()

    def test_products_without_a_method_work_as_before(self):
        order = self.env['mrp.production'].create({'product_id': self.kerb.id, 'bom_id': self.design.id, 'product_qty': 1})
        order.action_confirm()
        self.assertEqual(order.state, 'confirmed')


@tagged('post_install', '-at_install', 'jakh')
class TestMethodsArabic(TestMethods):
    allow_inherited_tests_method = True
    language = 'ar_001'
