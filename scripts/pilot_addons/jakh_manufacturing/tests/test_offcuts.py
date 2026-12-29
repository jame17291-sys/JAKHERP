"""Reversing production that also left offcuts: the steel comes back whole and the offcuts disappear."""
from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import tagged
from .test_sharing import SharingCase


@tagged('post_install', '-at_install', 'jakh')
class TestOffcutReversal(SharingCase):

    def make_with_offcuts(self, order, name, millimetres):
        """Finish the whole order and record the remnant it left."""
        order.action_assign()
        self.checker.check_reference = 'IN-' + name
        self.checker.action_check()
        lot, rest = self.new_lot(name), self.env['stock.lot'].create(dict(name='REM-' + name, product_id=self.offcut.id))
        order.write(dict(lot_producing_ids=[Command.set(lot.ids)], qty_producing=2))
        order._set_qty_producing()
        order.move_byproduct_ids.write(dict(quantity=millimetres, picked=True))
        order.move_byproduct_ids.move_line_ids.lot_id = rest
        for work in order.workorder_ids.with_user(self.operator):
            work.duration = 24
            work.button_finish()
        order.button_mark_done()
        self.assertEqual(order.state, 'done')
        self.time_passes()
        return lot, rest

    def test_steel_returns_and_offcuts_go(self):
        length = self.env.ref('uom.product_uom_millimeter')
        self.offcut = self.env['product.product'].create(dict(
            name='Profile remnant', type='consu', is_storable=True, tracking='lot', uom_id=length.id, categ_id=self.profile.categ_id.id))
        bom = self.first.bom_id.sudo().copy(dict(byproduct_ids=[Command.create(dict(product_id=self.offcut.id, product_qty=180, uom_id=length.id))]))
        batch = self.new_batch('Offcut tower', 2, bom_id=bom.id, trade='steel', specification='S355', mass_kg=50)
        self.supply(4, 2)
        self.work_on(batch)
        order = self.start()
        steel, value = self.on_hand(self.heat), self.profile.sudo().total_value
        lot, rest = self.make_with_offcuts(order, 'OC-1', 360)
        self.assertEqual((self.on_hand(self.heat), self.on_hand(lot), self.on_hand(rest)), (steel - 4, 2, 360))
        self.assertEqual(self.offcut.sudo().total_value, 0)

        request = self.reverse(order)
        self.assertEqual((self.on_hand(self.heat), self.on_hand(lot), self.on_hand(rest)), (steel, 0, 0))
        self.assertAlmostEqual(self.profile.sudo().total_value, value, 2)
        taken = request.sudo().unbuild_id.produce_line_ids.filtered(lambda move: move.product_id == self.offcut)
        self.assertEqual((sum(taken.mapped('quantity')), taken.move_line_ids.lot_id), (360, rest))
        self.assertAlmostEqual(self.ledger(self.clearing), 0, 2)
        self.assertEqual(request.sudo().new_order_id.product_qty, 2)

        # A remnant that is no longer whole stops a second reversal, because the bar cannot come back whole.
        self.work_on(batch)
        again = request.sudo().new_order_id.with_user(self.approver)
        lot, rest = self.make_with_offcuts(again, 'OC-2', 360)
        scrap = self.env['jakh.fabrication.scrap'].with_user(self.inspector).create(dict(
            release_id=batch.id, kind='offcut', lot_id=rest.id, quantity=100, cause='cutting', note='Too short'))
        scrap.with_user(self.judge_for_scrap).action_post()
        self.assertEqual(self.on_hand(rest), 260)
        with self.assertRaisesRegex(UserError, 'REM-OC-2'), self.env.cr.savepoint():
            self.ask_reversal(again)
        self.assertEqual((self.on_hand(self.heat), self.on_hand(lot)), (steel - 4, 2))

    def setUp(self):
        super().setUp()
        self.judge_for_scrap = self.staff('quality_hse')
