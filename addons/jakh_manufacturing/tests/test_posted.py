"""Posted fabrication is evidence. Native shortcuts must not rewrite or erase it."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from .common import BatchCase


@tagged('post_install', '-at_install', 'jakh')
class TestPostedFabrication(BatchCase):

    def setUp(self):
        super().setUp()
        # The strongest native roles, without any JAKH role that would explain a refusal.
        self.power = self.env['res.users'].create(dict(
            name='Native power user', login='fab.power', group_ids=[Command.set([
                self.env.ref(name).id for name in (
                    'mrp.group_mrp_manager', 'stock.group_stock_manager', 'account.group_account_manager',
                    'stock.group_production_lot', 'jakh_core.group_manager')])]))

    def refuse(self, action, *arguments):
        """The attempt fails and leaves stock, journals and the order exactly as they were."""
        before = self.fingerprint()
        with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
            action(*arguments)
            self.env.flush_all()
        self.env.invalidate_all()
        self.assertEqual(before, self.fingerprint())

    def fingerprint(self):
        self.env.flush_all()
        orders = self.order.production_group_id.production_ids
        moves = orders.move_raw_ids | orders.move_finished_ids
        lines = moves.move_line_ids
        entries = self.env['account.move.line'].search([('journal_id', '=', self.journal.id)])
        return dict(
            orders=orders.mapped(lambda row: (row.id, row.state, row.product_qty, row.qty_producing, row.date_finished,
                                              row.lot_producing_ids.ids, row.production_group_id.id)),
            moves=moves.mapped(lambda row: (row.id, row.state, row.quantity, row.date, row.value)),
            lines=lines.mapped(lambda row: (row.id, row.quantity, row.lot_id.id, row.lot_id.name, row.date)),
            hours=orders.workorder_ids.time_ids.mapped(lambda row: (row.id, row.duration)),
            stock=self.quants.search([('product_id', 'in', (self.panel | self.profile | self.fitting).ids)]).mapped(
                lambda row: (row.id, row.quantity)),
            journal=entries.mapped(lambda row: (row.id, row.balance, row.parent_state)))

    def test_completed_order_cannot_be_reset_or_unbuilt(self):
        self.supply(20, 10)
        good, _rest = self.run_batch(8, 2)
        order = self.order.with_user(self.power)
        for released in (False, True):
            if released:
                self.checker.evidence = 'Batch summary'
                self.checker.action_release()
            with self.subTest(released=released):
                self.refuse(order.action_reset_to_progress)
                self.refuse(order.action_reset_to_draft)
                self.refuse(order.action_cancel)
                self.refuse(order.write, dict(state='confirmed'))
                self.refuse(order.write, dict(qty_producing=9))
                self.refuse(order.write, dict(lot_producing_ids=[Command.set(_rest.ids)]))
                self.refuse(order.write, dict(date_finished=fields.Datetime.subtract(fields.Datetime.now(), days=40)))
                self.refuse(lambda: self.env['change.production.qty'].with_user(self.power).create(dict(
                    mo_id=order.id, product_qty=9)).change_prod_qty())
                for values in (dict(mo_id=order.id), dict(product_id=self.panel.id, bom_id=self.bom.id)):
                    self.refuse(lambda extra=values: self.env['mrp.unbuild'].with_user(self.power).create(dict(
                        extra, lot_ids=[Command.set(good.ids)], product_qty=1, location_id=self.stock.id,
                        location_dest_id=self.stock.id)).action_unbuild())

    def test_posted_movements_cannot_be_edited(self):
        self.supply(20, 10)
        good, rest = self.run_batch(8, 2)
        self.checker.evidence = 'Batch summary'
        self.checker.action_release()
        self.order.with_user(self.power).action_toggle_is_locked()
        for move in (self.order.move_raw_ids.filtered(lambda row: row.product_id == self.profile),
                     self.order.move_finished_ids):
            move = move.with_user(self.power)
            for values in (dict(quantity=1), dict(product_uom_qty=1), dict(state='cancel'), dict(production_id=False),
                           dict(raw_material_production_id=False),
                           dict(date=fields.Datetime.subtract(fields.Datetime.now(), days=40))):
                with self.subTest(product=move.product_id.name, values=values):
                    if any(name in ('production_id', 'raw_material_production_id') and not move[name] for name in values):
                        continue
                    self.refuse(move.write, values)
            other = rest if move.product_id == self.panel else self.env['stock.lot'].create(dict(
                name='HEAT-X', product_id=self.profile.id))
            self.refuse(move.move_line_ids.write, dict(quantity=1))
            self.refuse(move.move_line_ids.write, dict(lot_id=other.id))
            self.refuse(lambda row=move: self.env['stock.move.line'].with_user(self.power).create(dict(
                move_id=row.id, product_id=row.product_id.id, uom_id=row.uom_id.id, quantity=1, lot_id=other.id,
                location_id=row.location_id.id, location_dest_id=row.location_dest_id.id)))
        self.refuse(lambda: self.order.with_user(self.power).write(dict(move_raw_ids=[Command.create(dict(
            product_id=self.fitting.id, product_uom_qty=1, quantity=1, uom_id=self.fitting.uom_id.id,
            location_id=self.stock.id, location_dest_id=self.order.production_location_id.id, picked=True))])))
        self.refuse(good.with_user(self.power).write, dict(name='RENAMED'))
        clock = self.order.workorder_ids.time_ids[:1].with_user(self.power)
        self.refuse(clock.write, dict(date_end=fields.Datetime.add(clock.date_end, hours=5)))
        self.refuse(clock.unlink)
        self.refuse(lambda: self.order.workorder_ids[:1].with_user(self.power).write(dict(duration=900)))
        orders = self.order.production_group_id.production_ids
        labour = orders.workorder_ids.time_ids.account_move_line_id.move_id
        stock = (orders.move_raw_ids | orders.move_finished_ids).account_move_id
        self.assertTrue(labour and stock)
        for entry in (labour[:1], stock[:1]):
            entry = entry.with_user(self.power)
            self.refuse(entry.button_draft)
            self.refuse(entry.button_cancel)

    def test_output_posts_only_through_its_order(self):
        self.supply(20, 10)
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        lot = self.new_lot('PC-LOT-1')

        def shortcut():
            move = self.order.move_finished_ids
            move.write(dict(quantity=10, picked=True, lot_ids=[Command.set(lot.ids)]))
            move._action_done()
        self.refuse(shortcut)
        self.refuse(self.order.with_user(self.power).write, dict(state='done'))
        self.refuse(self.order.with_user(self.power).write, dict(state='cancel'))

    def test_other_orders_keep_native_corrections(self):
        self.supply(20, 10)
        order = self.env['mrp.production'].create(dict(product_id=self.panel.id, bom_id=self.bom.id, product_qty=1))
        order.action_confirm()
        lot = self.new_lot('PLAIN-1')
        self.produce(order, lot, 1)
        lot.name = 'PLAIN-2'
        unbuild = self.env['mrp.unbuild'].create(dict(mo_id=order.id, lot_ids=[Command.set(lot.ids)], product_qty=1))
        unbuild.action_unbuild()
        self.assertEqual(unbuild.state, 'done')
        other = order.copy()
        other.action_confirm()
        self.produce(other, self.new_lot('PLAIN-3'), 1)
        other.action_reset_to_progress()
        self.assertNotEqual(other.state, 'done')
        self.assertFalse(other.move_finished_ids.filtered(lambda move: move.state == 'done'))

    def test_counting_cannot_create_cleared_units(self):
        self.supply(20, 10)
        good, _rest = self.run_batch(8, 2)
        self.checker.evidence = 'Batch summary'
        self.checker.action_release()

        def count(quantity):
            quant = self.quants.search([('lot_id', '=', good.id), ('location_id', '=', self.stock.id)])
            quant.with_user(self.power).with_context(inventory_mode=True).inventory_quantity = quantity
            quant.with_user(self.power).action_apply_inventory()
            self.assertEqual(quant.quantity, quantity)
        self.refuse(count, 9)
        # A missing unit is a real event. Finding it again is too, up to what was made.
        count(7)
        count(8)
        self.refuse(count, 9)


@tagged('post_install', '-at_install', 'jakh')
class TestPostedFabricationArabic(TestPostedFabrication):
    language = 'ar_001'
    allow_inherited_tests_method = True
