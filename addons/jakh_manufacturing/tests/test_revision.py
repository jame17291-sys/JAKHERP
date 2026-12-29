"""A drawing or bill of materials changes after buying or building has started."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from .common import BatchCase


@tagged('post_install', '-at_install', 'jakh')
class TestRevision(BatchCase):

    def refuse(self, call, error=UserError):
        with self.assertRaises(error), self.cr.savepoint():
            call()

    def bought(self, request, product):
        return sum(request.line_ids.filtered(lambda line: line.product_id == product).mapped('quantity'))

    def test_change_after_purchase(self):
        """Material already on order counts towards the new revision. Nothing is ordered twice or cancelled silently."""
        self.supply(16, 10)
        first = self.env['jakh.purchase.request'].browse(self.approved.action_shortage()['res_id'])
        self.assertEqual(self.bought(first, self.profile), 4)
        first.supplier_id = self.env['res.partner'].create(dict(name='Reinforcement supplier'))
        self.env_manager['jakh.purchase.request.cost'].create([dict(line_id=line.id, unit_price=30) for line in first.line_ids])
        first = first.with_user(self.manager)
        first.action_submit()
        first.action_approve()
        first.action_release()
        first.purchase_order_id.button_confirm()
        old, bom = self.order, self.next_bom()
        order = self.change_to(bom_id=bom.id)
        self.assertEqual((old.state, order.bom_id, order.product_qty), ('cancel', bom, 10))
        self.assertFalse(self.release.shortage_id)
        self.assertEqual(self.release.earlier_requests, first.sudo())
        self.assertEqual(first.state, 'released')
        self.assertTrue(self.release.open_earlier)
        # 30 needed, 16 in stock and 4 on their way.
        second = self.env['jakh.purchase.request'].browse(self.approved.action_shortage()['res_id'])
        self.assertEqual(self.bought(second, self.profile), 10)
        self.assertEqual(self.approved.action_shortage()['res_id'], second.id)
        entries = self.release.sudo()._purchase_facts()
        self.assertEqual(sum(entries.mapped('amount')), 120)
        history = self.release.revisions
        self.assertEqual((history.bom_id, history.quantity, history.shortage_id, history.requested_by, history.decided_by),
                         (self.bom, 0, first.sudo(), self.manager, self.approver))
        self.assertEqual(history.order_ids, old)

    def test_cancelled_requisition_can_be_raised_again(self):
        self.supply(16, 10)
        first = self.env['jakh.purchase.request'].browse(self.approved.action_shortage()['res_id'])
        first.with_user(self.manager).action_cancel()
        second = self.env['jakh.purchase.request'].browse(self.approved.action_shortage()['res_id'])
        self.assertNotEqual(first, second)
        self.assertEqual((self.bought(second, self.profile), self.release.earlier_requests), (4, first.sudo()))
        self.receive(second)
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        self.assertTrue(self.release.checked_by)

    def test_component_lots_are_required(self):
        self.supply(20, 10)
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.order.move_raw_ids.move_line_ids.filtered('lot_id').lot_id = False
        self.refuse(self.checker.action_check)
        self.assertFalse(self.release.checked_by)

    def part_built(self):
        """Four panels finished on the first revision. Casting of the next six has started and stopped after 30 minutes."""
        self.supply(20, 10)
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        self.evidence(self.checker)
        self.lot = self.new_lot('PC-LOT-1')
        self.rest = self.produce(self.order, self.lot, 4, keep_open=True)
        self.rest.workorder_ids[0].with_user(self.operator).duration = 30

    def test_change_after_part_of_the_batch_is_built(self):
        """Built units keep their revision. Only the balance is remade, and no recorded hour is lost."""
        self.part_built()
        casting, crane = self.rest.workorder_ids
        crane.with_user(self.operator).button_start()
        self.release.change_reason = 'Drawing revised'
        self.refuse(self.release.action_request_change)  # Someone must say what happens to the four built units.
        self.release.built_action = 'keep'
        self.release.action_request_change()
        self.assertFalse(crane.time_ids.filtered(lambda row: not row.date_end), 'A hold stops the running clock')
        hours = self.rest.workorder_ids.time_ids
        for work in (casting, crane):
            self.refuse(work.with_user(self.operator).button_start)
            self.refuse(lambda work=work: work.with_user(self.operator).write(dict(duration=90)))
        self.refuse(self.release.action_accept_change, AccessError)
        self.approved.action_accept_change()
        self.assertEqual((self.order.state, self.rest.state, self.release.state), ('done', 'cancel', 'draft'))
        history = self.release.revisions
        self.assertEqual((history.quantity, history.built_action, history.bom_id, history.checked_by, history.approved_by),
                         (4, 'keep', self.bom, self.inspector, self.approver))
        self.assertEqual(history.order_ids, self.order | self.rest)
        self.assertEqual(self.release.remaining, 6)
        self.assertFalse(self.release.checked_by or self.release.mix_batch or self.release.check_reference)
        # The built lot stays on hold, and its own workshop evidence stays with it.
        self.refuse(lambda: self.transfer(self.lot, 4))
        self.assertEqual(self.release.lot_records.filtered(lambda row: row.lot_id == self.lot).mix_batch, 'MX-1')
        # Quantity and trade are settled once units exist. The same drawing and recipe cannot come back.
        self.refuse(lambda: self.release.write(dict(trade='steel')), AccessError)
        self.refuse(lambda: self.release.write(dict(extra_demand_ids=[Command.clear()])), AccessError)
        self.refuse(self.release.action_submit)
        other = self.next_bom('PC-X')
        other.bom_line_ids.filtered(lambda line: line.product_id == self.fitting).unlink()
        other.write(dict(product_id=self.fitting.id, product_tmpl_id=self.fitting.product_tmpl_id.id))
        self.release.bom_id = other
        self.refuse(self.release.action_submit)
        bom = self.next_bom()
        self.release.bom_id = bom
        self.release.action_submit()
        self.refuse(self.release.action_approve, AccessError)
        order = self.env['mrp.production'].with_user(self.approver).browse(self.approved.action_approve()['res_id'])
        self.assertEqual(self.approved.action_approve()['res_id'], order.id)
        self.assertEqual((order.product_qty, order.bom_id, order.production_group_id), (6, bom, self.order.production_group_id))
        self.assertEqual(order.workorder_ids.time_ids & hours, hours)
        carried = order.workorder_ids.filtered('time_ids')
        self.assertEqual((set(carried.mapped('state')), order.state, order.qty_producing), ({'cancel'}, 'confirmed', 0))
        self.assertFalse(self.rest.workorder_ids.time_ids)
        # The new components are inspected on their own, and six more panels complete the ten.
        self.supply(6, 0)
        self.checker.check_reference = 'IN-02'
        order.action_assign()
        self.checker.action_check()
        self.evidence(self.checker, mix='MX-2')
        second = self.new_lot('PC-LOT-2')
        self.produce(order, second, 6)
        self.assertEqual((self.release.completed, self.release.remaining), (10, 6))
        self.decide(self.lot, 'pass', 'QC-4')
        self.decide(second, 'pass', 'QC-6')
        self.checker.evidence = 'Batch summary'
        self.checker.action_release()
        # 4 at 100, then 6 with three bars at 30: 6 x 130, plus 30 minutes of casting already spent and the crane's seconds.
        spent = sum(hours.mapped('duration'))
        extra = sum(row.duration / 60 * row.workcenter_id.costs_hour for row in hours)
        self.assertGreaterEqual(spent, 30)
        self.assertAlmostEqual(self.release.with_user(self.approver).sudo().finished_value, 400 + 780 + extra, delta=0.05)
        self.assertAlmostEqual(self.balance(self.clearing), 0, 2)
        self.accept_at_site(self.lot | second)
        self.assertAlmostEqual(self.release.sudo().site_cost, self.release.sudo().finished_value, delta=0.05)

    def test_built_units_that_must_be_replaced(self):
        """Engineering says the built units are wrong. Quality cannot clear them, and replacements use the new revision."""
        self.part_built()
        self.supply(20, 10)
        bom = self.next_bom()
        order = self.change_to('replace', bom_id=bom.id)
        self.refuse(lambda: self.decide(self.lot, 'pass', 'QC-4'))
        rejection = self.decide(self.lot, 'reject', 'NCR-4')
        request = self.ask_replacement(rejection, cause='drawing')
        replacement = self.approve(request)
        self.assertEqual((replacement.bom_id, replacement.product_qty), (bom, 4))
        self.assertEqual(sum((order | replacement).mapped('product_qty')), 10)

    def test_released_units_cannot_be_marked_for_replacement(self):
        self.supply(20, 10)
        self.decide(self.run_batch(10)[0], 'pass', 'QC-10')
        self.release.write(dict(change_reason='Drawing revised', built_action='replace'))
        self.refuse(self.release.action_request_change)
        self.release.built_action = 'keep'
        self.release.action_request_change()

    def test_drawing_superseded_after_release(self):
        """A new drawing used to strand a finished batch. Engineering can now confirm it as built."""
        self.supply(20, 10)
        lots = self.run_batch(10)
        self.checker.evidence = 'Batch summary'
        self.checker.action_release()
        drawing = self.next_drawing()
        self.refuse(self.release.action_site)
        self.release.write(dict(change_reason='Note added to the drawing', built_action='keep'))
        self.release.action_request_change()
        self.refuse(lambda: self.transfer(lots[0], 1))
        self.approved.action_accept_change()
        self.release.revision_id = drawing
        self.release.action_submit()
        before = self.count('mrp.production', 'stock.move')
        self.approved.action_approve()
        self.assertEqual(before, self.count(*before))
        self.assertEqual((self.release.state, self.release.remaining, self.release.revisions.quantity), ('released', 0, 10))
        self.assertEqual(self.release.inspected_by, self.inspector)
        self.accept_at_site(lots[0])

    def test_change_waits_for_open_work(self):
        """A replacement under way is finished or refused first, and a second change is possible later."""
        self.supply(24, 12)
        lots = self.run_batch(9, 1)
        self.decide(lots[0], 'pass', 'QC-9')
        rejection = self.decide(lots[1], 'reject', 'NCR-1')
        request = self.ask_replacement(rejection)
        self.release.write(dict(change_reason='Drawing revised', built_action='keep'))
        self.refuse(self.release.action_request_change)
        request.with_user(self.approver).decision_note = 'Wait for the new drawing'
        request.with_user(self.approver).action_refuse()
        self.release.action_request_change()
        self.approved.action_accept_change()
        self.assertEqual(self.release.revisions.quantity, 10)
        bom = self.next_bom()
        self.release.bom_id = bom
        self.release.action_submit()
        self.approved.action_approve()
        self.assertEqual((self.release.state, self.release.remaining, self.release.to_replace), ('work', 0, 1))
        replacement = self.approve(self.ask_replacement(rejection))
        self.assertEqual(replacement.bom_id, bom)

    def test_history_is_read_only(self):
        self.supply(20, 10)
        self.change_to(bom_id=self.next_bom().id)
        history = self.release.revisions
        self.assertEqual(len(history), 1)
        for user in (self.manager, self.approver, self.inspector):
            row = history.with_user(user)
            self.refuse(lambda row=row: row.write(dict(reason='x')), AccessError)
            self.refuse(row.unlink, AccessError)
            self.refuse(lambda user=user: self.env[history._name].with_user(user).create(dict(
                release_id=self.release.id, bom_id=self.bom.id, reason='x')), AccessError)
        self.refuse(lambda: self.bom.write(dict(code='CHANGED')))
        self.refuse(lambda: self.bom.bom_line_ids[0].write(dict(product_qty=9)))


@tagged('post_install', '-at_install', 'jakh')
class TestRevisionArabic(TestRevision):
    language = 'ar_001'
    allow_inherited_tests_method = True
