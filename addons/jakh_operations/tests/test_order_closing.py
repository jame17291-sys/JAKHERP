"""Purchasing closes what a supplier will not deliver: the budget is free again, and what was ordered stays on record."""
import importlib.util

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.modules.module import get_module_path
from odoo.tests import Form, tagged

from odoo.addons.jakh_core.models.access_setup import _APPLY_TOKEN
from .test_receiving_quality import QualityCase


@tagged('post_install', '-at_install', 'jakh')
class TestOrderClosing(QualityCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.point.active = False
        cls.line = cls.env['jakh.wbs'].with_user(cls.manager).create({
            'name': 'Roof', 'code': 'LTP-03', 'project_id': cls.project.id, 'budget_amount': 1000})
        cls.line.action_release()

    def requisition(self, quantity, price=100):
        """Priced and submitted by purchasing."""
        request = self.env['jakh.purchase.request'].with_user(self.buyer).create({
            'name': 'Roof steel', 'project_id': self.project.id, 'wbs_id': self.line.id, 'material_plan_reference': 'Roof plan',
            'supplier_id': self.vendor.id, 'line_ids': [Command.create({
                'name': self.steel.name, 'product_id': self.steel.id, 'uom_id': self.steel.uom_id.id, 'quantity': quantity})]})
        self.env['jakh.purchase.request.cost'].with_user(self.buyer).create({'line_id': request.line_ids.id, 'unit_price': price})
        request.action_submit()
        return request

    def order(self, request):
        request.with_user(self.manager).action_approve()
        request.with_user(self.buyer).action_release()
        order = request.purchase_order_id
        order.button_confirm()
        return order

    def direct(self, quantity, price=100, **values):
        order = self.env['purchase.order'].with_user(self.buyer).create({
            'partner_id': self.vendor.id, 'order_line': [Command.create({
                'product_id': self.steel.id, 'product_qty': quantity, 'price_unit': price, 'tax_ids': [Command.clear()], **values})]})
        order.button_confirm()
        return order

    def deliver(self, order, quantity, backorder=False):
        """The stores receive ``quantity`` and answer the question about a backorder."""
        picking = order.sudo().picking_ids.filtered(lambda row: row.state not in ('done', 'cancel')).with_user(self.keeper)
        picking.move_ids.write({'quantity': quantity, 'picked': True})
        asked = picking.button_validate()
        if isinstance(asked, dict):
            wizard = Form(self.env[asked['res_model']].with_user(self.keeper).with_context(asked['context'])).save()
            wizard.process() if backorder else wizard.process_cancel_backorder()
        self.env.flush_all()
        self.time_passes()

    def close(self, order, user=None, reason='The supplier has no more stock'):
        action = order.with_user(user or self.buyer).action_jakh_close_rest()
        wizard = self.env['jakh.order.closing'].with_user(user or self.buyer).browse(action['res_id'])
        wizard.reason = reason
        wizard.action_close()
        self.env.invalidate_all()
        return wizard

    def reminders(self, order):
        return order.sudo().activity_ids.filtered(lambda row: row.activity_type_id == self.env.ref('jakh_operations.activity_order_rest'))

    def committed(self):
        self.env.flush_all()
        self.env.invalidate_all()
        return self.line.control_committed

    def test_the_budget_is_free_again(self):
        """Ten approved, six delivered, no backorder. The other four can be bought elsewhere within the same budget."""
        request = self.requisition(10)
        order = self.order(request)
        self.assertFalse(order.jakh_rest_waiting)
        self.deliver(order, 6)
        line = order.order_line
        self.assertEqual((order.receipt_status, line.jakh_rest_quantity, self.committed(), request.reserved_amount), ('partial', 4, 1000, 1000))
        self.assertEqual(self.reminders(order).user_id, order.user_id)
        self.assertIn(order, self.env['purchase.order'].with_user(self.buyer).search([('jakh_rest_waiting', '=', True)]))
        again = self.requisition(4)
        with self.assertRaises(UserError), self.cr.savepoint():
            again.with_user(self.manager).action_approve()
        wizard = self.env['jakh.order.closing'].with_user(self.buyer).browse(order.action_jakh_close_rest()['res_id'])
        self.assertEqual((wizard.line_ids, wizard.amount, wizard.delivery_open), (line, 400, False))
        self.close(order)
        self.assertEqual((order.receipt_status, self.committed(), request.reserved_amount), ('full', 600, 600))
        self.assertEqual((line.product_qty, line.jakh_closed_quantity, line.jakh_rest_quantity, line.price_subtotal), (10, 4, 0, 1000))
        self.assertEqual((request.line_ids.quantity, request.state), (10, 'released'))
        self.assertFalse(self.reminders(order))
        self.assertNotIn(order, self.env['purchase.order'].search([('jakh_rest_waiting', '=', True)]))
        # The approved fact stays. The closing is a fact of its own, with the same kind of cost.
        facts = self.env['jakh.project.control.entry'].search([('wbs_id', '=', self.line.id), ('entry_type', '=', 'commitment')], order='id')
        self.assertEqual((facts.mapped('amount'), facts.mapped('quantity')), ([1000, -400], [10, -4]))
        self.assertEqual([facts[0].cost_type, facts[0].cost_source], [facts[1].cost_type, facts[1].cost_source])
        self.assertEqual(self.env['jakh.audit.event'].search([('operation', '=', 'purchase.rest_closed')]).mapped('resource_id'), order.ids)
        again.with_user(self.manager).action_approve()
        self.assertEqual(self.committed(), 1000)
        bill = self.bill(order)
        self.assertEqual((bill.amount_untaxed, order.invoice_status), (600, 'invoiced'))

    def test_an_order_charged_to_a_wbs_line(self):
        order = self.direct(10, jakh_wbs_id=self.line.id)
        self.deliver(order, 6, backorder=True)
        backorder = order.picking_ids.filtered(lambda row: row.state != 'done')
        self.assertFalse(order.jakh_rest_waiting or self.reminders(order))
        wizard = self.close(order)
        self.assertEqual((backorder.state, self.committed()), ('cancel', 600))
        facts = self.env['jakh.project.control.entry'].search([('source_model', '=', 'purchase.order.line'), ('source_id', '=', order.order_line.id)])
        self.assertEqual((sum(facts.mapped('amount')), sum(facts.mapped('quantity'))), (600, 6))
        # A price agreed later applies to what is still ordered.
        order.order_line.price_unit = 110
        self.assertEqual(self.committed(), 660)
        for values in ({'product_qty': 12}, {'product_qty': 6}):
            with self.assertRaisesRegex(UserError, self.words('Part of this line is closed')), self.cr.savepoint():
                order.order_line.write(values)
        with self.assertRaisesRegex(UserError, self.words('Nothing is left to close')):
            wizard.action_close()

    def test_nothing_more_is_received(self):
        order = self.order(self.requisition(10))
        self.deliver(order, 6)
        self.close(order)
        move = self.env['stock.move'].create(dict(order.order_line.sudo()._prepare_stock_move_vals(self.env['stock.picking'], 100, 1, self.steel.uom_id)))
        move._action_confirm(merge=False)
        move.write({'quantity': 1, 'picked': True})
        with self.assertRaisesRegex(UserError, self.words('cannot exceed the approved PO quantity')), self.cr.savepoint():
            move._action_done()

    def test_a_purchase_for_no_project(self):
        order = self.direct(10)
        self.deliver(order, 6)
        self.assertTrue(self.reminders(order))
        self.assertEqual(self.close(order).amount, 0)
        self.assertEqual((order.order_line.jakh_closed_quantity, self.committed()), (4, 0))

    def test_only_goods_that_arrived_in_part(self):
        order = self.direct(10)
        self.assertFalse(order.jakh_can_close_rest)
        with self.assertRaisesRegex(UserError, self.words('Nothing is left to close')):
            order.action_jakh_close_rest()
        self.deliver(order, 10)
        self.assertFalse(order.jakh_can_close_rest or order.jakh_rest_waiting or self.reminders(order))

    def test_one_line_stays_open(self):
        order = self.env['purchase.order'].with_user(self.buyer).create({'partner_id': self.vendor.id, 'order_line': [
            Command.create({'product_id': self.steel.id, 'name': name, 'product_qty': 10, 'price_unit': 100, 'tax_ids': [Command.clear()]})
            for name in ('Short', 'Long')]})
        order.button_confirm()
        picking = order.sudo().picking_ids
        picking.move_ids.write({'quantity': 6, 'picked': True})
        picking.move_ids._action_done()
        wizard = self.env['jakh.order.closing'].with_user(self.buyer).browse(order.action_jakh_close_rest()['res_id'])
        self.assertEqual(wizard.line_ids, order.order_line)
        wizard.write({'reason': 'Not needed', 'line_ids': [Command.unlink(order.order_line[1].id)]})
        wizard.action_close()
        self.assertEqual(order.order_line.mapped('jakh_closed_quantity'), [4, 0])
        self.assertTrue(order.jakh_can_close_rest)

    def test_billed_for_more_than_arrived(self):
        order = self.direct(10)
        self.deliver(order, 6)
        bill = self.bill(order, quantity=10, post=False)
        with self.assertRaisesRegex(UserError, self.words('billed for more than arrived')), self.cr.savepoint():
            self.close(order)
        bill.sudo().button_cancel()
        self.close(order)
        self.assertEqual(order.order_line.jakh_closed_quantity, 4)

    def test_rejected_goods(self):
        """A replacement still comes. What is credited instead is closed like anything else that did not arrive."""
        self.point.active = True
        order = self.direct(10, jakh_wbs_id=self.line.id)
        self.deliver(order, 10)
        row = self.send_back(self.decide(self.reject(order, 4), 'replace', self.buyer))
        self.assertEqual((order.order_line.qty_received, order.order_line.jakh_rest_quantity), (6, 0))
        self.assertFalse(order.jakh_can_close_rest or self.reminders(order))
        row.with_user(self.buyer).action_change_to_credit()
        self.env.invalidate_all()
        self.assertEqual((row.state, order.order_line.jakh_rest_quantity), ('done', 4))
        self.assertTrue(self.reminders(order))
        self.close(order)
        self.assertEqual(self.committed(), 600)

    def test_who_closes(self):
        order = self.direct(10)
        self.deliver(order, 6)
        for user in (self.keeper, self.giver, self.finance, self.engineer):
            with self.assertRaises(AccessError), self.cr.savepoint():
                self.close(order, user=user)
        with self.assertRaisesRegex(UserError, self.words('Give the reason')), self.cr.savepoint():
            self.close(order, reason=' ')
        for forged in (lambda: order.order_line.write({'jakh_closed_quantity': 4}),
                       lambda: self.direct(1, jakh_closed_quantity=1),
                       lambda: self.env['purchase.order.line'].with_context(default_jakh_closed_quantity=1).create({
                           'order_id': order.id, 'product_id': self.steel.id})):
            with self.assertRaises(AccessError), self.cr.savepoint():
                forged()
        self.buyer.sudo().with_context(_jakh_access_apply=_APPLY_TOKEN).write({'jakh_access_managed': True, 'jakh_access_readonly': True})
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.close(order)
        self.close(order, user=self.director)
        self.assertEqual(order.order_line.jakh_closed_quantity, 4)

    def test_a_site_demand_is_bought_again(self):
        demand = self.demand(10)
        bought = self.env['jakh.purchase.request'].with_user(self.manager).browse(demand.action_prepare_shortage()['res_id'])
        bought.supplier_id = self.vendor
        self.env['jakh.purchase.request.cost'].with_user(self.manager).create({'line_id': bought.line_ids.id, 'unit_price': 10})
        bought.action_submit()
        order = self.order(bought)
        self.deliver(order, 6)
        self.assertEqual(demand.action_prepare_shortage()['res_id'], bought.id)
        self.close(order)
        again = self.env['jakh.purchase.request'].browse(demand.action_prepare_shortage()['res_id'])
        self.assertNotEqual(again, bought)
        self.assertEqual(again.line_ids.quantity, 4)

    def test_the_screens(self):
        order = self.direct(10)
        self.deliver(order, 6)
        for user in (self.buyer, self.director):
            with Form(self.env['purchase.order'].with_user(user).browse(order.id)) as form:
                self.assertTrue(form.jakh_rest_waiting and form.jakh_can_close_rest)
        action = order.action_jakh_close_rest()
        form = Form(self.env[action['res_model']].with_user(self.buyer).browse(action['res_id']))
        form.reason = 'Not needed'
        form.save().action_close()
        note = order.sudo().message_ids.sorted('id')[-1:].body
        self.assertIn('Not needed', note)
        self.assertEqual(order.order_line.jakh_closed_quantity, 4)

    def test_the_upgrade_corrects_the_status_of_short_orders(self):
        short, whole = self.direct(10), self.direct(10)
        self.deliver(short, 6)
        self.deliver(whole, 10)
        self.env.cr.execute("UPDATE purchase_order SET receipt_status = 'full' WHERE id = %s", [short.id])
        self.env.invalidate_all()
        spec = importlib.util.spec_from_file_location(
            'receipt_status', get_module_path('jakh_operations') + '/migrations/20.0.6.35.0/end-migrate.py')
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        script.migrate(self.env.cr, '20.0.6.34.0')
        self.assertEqual((short.receipt_status, whole.receipt_status), ('partial', 'full'))
