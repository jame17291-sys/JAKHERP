"""Checks during operations and on finished goods, and every route for what fails."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from .test_scrap import TestScrap as _Scrap
from .test_designations import DesignationCase


class QualityCase(DesignationCase):
    def setUp(self):
        super().setUp()
        self.Point, self.Check = self.env['jakh.quality.point'], self.env['jakh.quality.check']
        self.Point.search([]).active = False
        self.quality, self.production = self.staff('quality_hse'), self.staff('production_manager')
        self.store, self.finance = self.staff('storekeeper'), self.staff('accountant')
        self.technical, self.worker = self.staff('technical_engineer'), self.staff('production_operator')
        self.warehouse = self.stock.warehouse_id

    def point(self, stage, **values):
        return self.Point.create(dict({'name': 'Rule ' + stage, 'stage': stage, 'photo_required': False}, **values))

    def ordinary(self, quantity=10, product=None):
        """An order that no project batch controls, with everything in stock."""
        self.supply(2 * quantity, quantity)
        order = self.env['mrp.production'].create({'product_id': (product or self.panel).id, 'bom_id': self.bom.id, 'product_qty': quantity})
        order.action_confirm()
        order.action_assign()
        return order

    def make(self, order, lot=None, quantity=10):
        self.produce(order.with_user(self.approver), lot or self.new_lot('STD-%s' % order.id), quantity)
        return order.move_finished_ids.move_line_ids.lot_id

    def answer(self, check, user=None, reject=0, **values):
        check = check.with_user(user or self.quality)
        if reject:
            values.update(rejected_quantity=reject, cause='damaged', note='Cracked')
        if values:
            check.write(values)
        check.action_complete()
        return check

    def held(self, lot, kind):
        self.env.invalidate_all()
        return sum(self.quants.search([('lot_id', '=', lot.id), ('location_id.jakh_quality_hold', '=', kind)]).mapped('quantity'))

    def decided(self, row, decision, approver, proposer=None):
        row = row.with_user(proposer or self.quality)
        row.write({'decision': decision, 'decision_reason': 'Agreed'})
        row.action_propose()
        row.with_user(approver).action_approve()
        return row


@tagged('post_install', '-at_install', 'jakh')
class TestOperationChecks(QualityCase):
    def test_an_operation_waits_for_its_check(self):
        casting = self.order.workorder_ids[0]
        self.supply(20, 10)
        self.point('operation', workcenter_ids=[Command.set(casting.workcenter_id.ids)], line_ids=[
            Command.create({'name': 'Cover', 'kind': 'minimum', 'minimum': 25, 'unit': 'mm'})])
        work = casting.with_user(self.worker)
        self.assertEqual(work.quality_state, 'waiting')
        self.assertEqual(self.order.workorder_ids[1].quality_state, 'none')
        work.button_start()
        check = casting.quality_check_ids
        self.assertEqual((len(check), check.received_by, check.project_id, check.quantity), (1, self.worker, self.project, 10))
        work.button_start()
        self.assertEqual(len(casting.quality_check_ids), 1)
        with self.assertRaises(UserError), self.cr.savepoint():
            work.button_finish()
        with self.assertRaises(AccessError), self.cr.savepoint():
            check.with_user(self.worker).action_complete()
        # Too little cover: the work is corrected and checked again. Both checks stay.
        check.line_ids.with_user(self.quality).value = 20
        self.answer(check, cause='measure', note='20 mm only')
        self.assertEqual((check.result, check.state, casting.quality_state), ('fail', 'done', 'failed'))
        again = casting.quality_check_ids - check
        self.assertEqual((again.previous_id, again.first_time), (check, False))
        with self.assertRaises(UserError), self.cr.savepoint():
            work.button_finish()
        again.line_ids.with_user(self.quality).value = 30
        with self.assertRaises(UserError), self.cr.savepoint():
            self.answer(again)
        self.answer(again, correction='Spacers added')
        self.assertEqual(casting.quality_state, 'passed')
        work.button_finish()
        self.assertEqual(casting.state, 'done')
        self.assertFalse(self.env['stock.move'].search([('origin', 'in', (check.name, again.name))]))
        self.assertFalse(self.env['jakh.quality.rejection'].search([('check_id', 'in', (check | again).ids)]))

    def test_completing_the_order_does_not_skip_a_check(self):
        order = self.ordinary()
        self.point('operation')
        lot = self.new_lot('STD-A')
        order.write({'lot_producing_ids': [Command.set(lot.ids)], 'qty_producing': 10})
        order._set_qty_producing()
        with self.assertRaises(UserError), self.cr.savepoint():
            order.with_user(self.approver).button_mark_done()
        for work in order.workorder_ids:
            work.with_user(self.worker).button_start()
            self.answer(work.quality_check_ids)
        order.with_user(self.approver).button_mark_done()
        self.assertEqual(order.state, 'done')

    def test_a_trusted_operator_checks_his_own_work(self):
        order = self.ordinary()
        self.point('operation', operation_name='cast', operator_checks=True)
        casting, crane = order.workorder_ids
        self.assertEqual((casting.quality_state, crane.quality_state), ('waiting', 'none'))
        casting.with_user(self.worker).button_start()
        action = casting.with_user(self.worker).action_quality_check()
        check = self.Check.with_user(self.worker).browse(action['res_id'])
        self.assertTrue(check.may_decide)
        with Form(check) as form:
            form.evidence_ids
        check.action_complete()
        casting.with_user(self.worker).button_finish()
        self.assertEqual(check.checked_by, self.worker)
        check.point_id.sudo().operator_checks = False
        self.assertEqual((check.with_user(self.production).may_decide, check.with_user(self.quality).may_decide), (False, True),
                         'who may not decide sees no buttons for it')

    def test_operators_see_operation_checks_only(self):
        order = self.ordinary()
        self.point('operation')
        self.point('finished')
        for work in order.workorder_ids:
            work.with_user(self.worker).button_start()
            self.answer(work.quality_check_ids)
        self.make(order)
        checks = order.quality_check_ids
        self.assertEqual(sorted(checks.mapped('stage')), ['finished', 'operation', 'operation'])
        self.assertEqual(self.Check.with_user(self.worker).search([('production_id', '=', order.id)]), checks.filtered(lambda row: row.stage == 'operation'))
        for user in (self.quality, self.production):
            Form(checks[-1:].with_user(user))


@tagged('post_install', '-at_install', 'jakh')
class TestFinishedGoods(QualityCase):
    def finished(self, quantity=10):
        self.point('finished')
        order = self.ordinary(quantity)
        lot = self.make(order, quantity=quantity)
        return order, lot, order.quality_check_ids

    def test_good_units_are_put_away_after_the_check(self):
        shelf = self.env['stock.location'].create({'name': 'Rack', 'location_id': self.stock.id, 'usage': 'internal'})
        self.env['stock.putaway.rule'].create({'product_id': self.panel.id, 'location_in_id': self.stock.id, 'location_out_id': shelf.id})
        order, lot, check = self.finished()
        self.assertEqual((check.stage, check.quantity, check.lot_id, self.held(lot, 'inspection')), ('finished', 10, lot, 10))
        self.assertEqual(order.move_finished_ids.value, 1000)
        self.answer(check)
        self.assertEqual((self.held(lot, 'inspection'), self.quants._get_available_quantity(self.panel, shelf, lot_id=lot)), (0, 10))

    def test_failed_units_are_corrected_and_checked_again(self):
        _order, lot, check = self.finished()
        self.answer(check, reject=2)
        row = check.rejection_ids
        self.assertEqual((row.quantity, self.held(lot, 'quarantine'), self.quants._get_available_quantity(self.panel, self.stock, lot_id=lot)), (2, 2, 8))
        with self.assertRaises(UserError), self.cr.savepoint():
            self.decided(row, 'credit', self.approver)
        row = self.decided(row, 'rework', self.technical)
        row.with_user(self.production).correction = 'Edge repaired'
        row.with_user(self.production).action_corrected()
        again = row.recheck_ids
        self.assertEqual((again.stage, again.production_id, again.quantity), ('finished', check.production_id, 2))
        self.answer(again)
        self.assertEqual((row.state, self.quants._get_available_quantity(self.panel, self.stock, lot_id=lot)), ('done', 10))

    def test_dismantling_gives_back_only_what_was_used(self):
        order, lot, check = self.finished()
        self.answer(check, reject=2)
        value = lambda: sum((self.panel | self.profile | self.fitting).mapped('total_value'))
        before = value()
        row = self.decided(check.rejection_ids, 'dismantle', self.finance)
        self.env.invalidate_all()
        self.assertAlmostEqual(before - value(), 200, 2)
        recovery = row.recovery_ids
        self.assertEqual((recovery.kind, recovery.quantity, sorted(recovery.line_ids.mapped('expected'))), ('dismantle', 2, [2, 4]))
        self.assertEqual(recovery._made_by(), order)
        bars = recovery.line_ids.filtered(lambda line: line.product_id == self.profile).with_user(self.production)
        self.assertEqual(bars.lot_id, self.heat)
        bars.quantity = 5
        with self.assertRaises(UserError), self.cr.savepoint():
            recovery.with_user(self.production).action_done()
        bars.quantity = 3
        recovery.with_user(self.production).action_done()
        self.env.invalidate_all()
        self.assertAlmostEqual(before - value(), 110, 2)
        self.assertEqual((recovery.state, recovery.sudo().value, row.state), ('done', 90, 'done'))
        self.assertEqual(self.on_hand(self.heat), 3)


@tagged('post_install', '-at_install', 'jakh')
class TestBatchRoutes(QualityCase):
    ask, losses = _Scrap.ask, _Scrap.losses

    def setUp(self):
        super().setUp()
        self.scraps = self.env['jakh.fabrication.scrap']
        if not self.project.account_id:
            self.project.account_id = self.env['account.analytic.account'].create(dict(
                name='Fabrication project', plan_id=self.env['account.analytic.plan'].search([], limit=1).id))

    def rejected(self):
        self.supply(20, 10)
        good, bad = self.run_batch(8, 2)
        self.decide(good, 'pass', 'QC-1')
        return bad, self.decide(bad, 'reject', 'QC-2')

    def test_finished_batches_are_not_checked_twice(self):
        self.point('finished')
        bad, _row = self.rejected()
        self.assertFalse(self.Check.search([('lot_id', '=', bad.id)]))

    def test_rejected_units_leave_the_shelf(self):
        bad, _row = self.rejected()
        self.assertEqual((self.held(bad, 'quarantine'), self.on_hand(bad)), (2, 2))
        place = self.quants.search([('lot_id', '=', bad.id), ('quantity', '>', 0)]).location_id
        self.assertEqual(place.location_id, self.stock)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.env['jakh.quality.rejection'].with_user(self.store).create({
                'product_id': self.panel.id, 'lot_id': bad.id, 'quantity': 1, 'source_location_id': self.stock.id, 'cause': 'damaged',
                'note': 'Cracked'}).action_quarantine()

    def test_dismantling_a_rejected_unit_lowers_the_project_loss(self):
        bad, rejection = self.rejected()
        request = self.ask(self.quality, kind='reject', inspection_id=rejection.id, route='dismantle')
        Form(request.with_user(self.quality))
        request.with_user(self.finance).charge = 'project'
        request.with_user(self.finance).action_post()
        self.assertEqual((request.state, self.on_hand(bad)), ('posted', 0))
        self.assertAlmostEqual(sum(self.losses().mapped('amount')), 200, 2)
        recovery = request.recovery_ids
        self.assertEqual((recovery.kind, recovery.scrap_id, sorted(recovery.line_ids.mapped('expected'))), ('dismantle', request, [2, 4]))
        recovery.line_ids.filtered(lambda line: line.product_id == self.profile).with_user(self.store).quantity = 4
        recovery.with_user(self.store).action_done()
        self.assertAlmostEqual(sum(self.losses().mapped('amount')), 80, 2)
        self.assertEqual(self.on_hand(self.heat), 4)
        self.assertEqual(self.project.id, self.losses().project_id.id)

    def test_recycling_gives_material_without_value(self):
        _bad, rejection = self.rejected()
        rubble = self.env['product.product'].create({'name': 'Crushed concrete', 'type': 'consu', 'is_storable': True, 'categ_id': self.panel.categ_id.id})
        request = self.ask(self.quality, kind='reject', inspection_id=rejection.id, route='recycle')
        request.with_user(self.finance).charge = 'project'
        request.with_user(self.finance).action_post()
        recovery = request.recovery_ids.with_user(self.store)
        self.assertFalse(recovery.line_ids)
        with self.assertRaises(UserError), self.cr.savepoint():
            recovery.line_ids = [Command.create({'product_id': self.fitting.id, 'quantity': 1})]
            recovery.action_done()
        recovery.line_ids = [Command.create({'product_id': rubble.id, 'quantity': 300})]
        recovery.action_done()
        self.assertEqual((rubble.qty_available, recovery.sudo().value), (300, 0))
        self.assertAlmostEqual(sum(self.losses().mapped('amount')), 200, 2)

    def test_only_finished_units_are_dismantled(self):
        self.supply(20, 10)
        self.run_batch(10)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.ask(self.production, kind='component', product_id=self.fitting.id, quantity=1, route='dismantle')

    def test_an_engineer_accepts_a_unit_as_it_is(self):
        self.supply(20, 10)
        lot = self.run_batch(10)[0]
        ask = dict(release_id=self.release.id, lot_id=lot.id, deviation='Edge 3 mm short', reason='Covered by the joint')
        Concession = self.env['jakh.fabrication.concession']
        with self.assertRaises(AccessError), self.cr.savepoint():
            Concession.with_user(self.store).create(ask)
        with self.assertRaises(AccessError), self.cr.savepoint():
            Concession.with_user(self.quality).create(dict(ask, state='approved'))
        row = Concession.with_user(self.production).create(ask)
        for user in (self.production, self.quality):
            with self.assertRaises(AccessError), self.cr.savepoint():
                row.with_user(user).action_approve()
        self.assertFalse(self.release._accepted_as_is(lot, False))
        with self.assertRaises(UserError), self.cr.savepoint():
            row.with_user(self.technical).action_refuse()
        Form(row.with_user(self.technical))
        row.with_user(self.technical).action_approve()
        self.assertEqual((row.state, row.decided_by), ('approved', self.technical))
        self.assertTrue(self.release._accepted_as_is(lot, False))
        # A later repair or measurement needs a new decision.
        self.assertFalse(self.release._accepted_as_is(lot, fields.Datetime.add(row.decided_at, seconds=1)))
        with self.assertRaises(AccessError), self.cr.savepoint():
            row.with_user(self.quality).deviation = 'Other'


@tagged('post_install', '-at_install', 'jakh')
class TestFinishedGoodsArabic(TestFinishedGoods):
    allow_inherited_tests_method = True
    language = 'ar_001'
