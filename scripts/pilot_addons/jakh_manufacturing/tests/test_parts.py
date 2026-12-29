"""Approved alternates and sub-assemblies made inside the batch."""
from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from .common import BatchCase


class PartCase(BatchCase):
    """A wall panel whose reinforcement cage is made in the same batch."""

    def refuse(self, call, error=UserError):
        with self.assertRaises(error), self.cr.savepoint():
            call()

    def bought(self, request, product):
        return sum(request.sudo().line_ids.filtered(lambda line: line.product_id == product).mapped('quantity'))

    def add_alternate(self, bom=None, ratio=1.5):
        bom = bom or self.bom
        self.mesh = self.env['product.product'].create(dict(
            name='Mesh', type='consu', is_storable=True, standard_price=20, tracking='lot', categ_id=self.profile.categ_id.id))
        self.mesh_lot = self.env['stock.lot'].create(dict(name='MESH-1', product_id=self.mesh.id))
        return self.env['jakh.fabrication.alternate'].create(dict(
            bom_id=bom.id, bom_line_id=bom.bom_line_ids.filtered(lambda line: line.product_id == self.profile).id,
            product_id=self.mesh.id, ratio=ratio, note='Structural approval ALT-7'))

    def cage_bom(self, code='CG-R1', bars=2):
        """Two bars per cage, tied at their own work centre."""
        if not hasattr(self, 'cage'):
            self.cage = self.env['product.product'].create(dict(
                name='Cage', type='consu', is_storable=True, tracking='lot', categ_id=self.panel.categ_id.id))
            self.cage.property_stock_production.valuation_account_id = self.clearing
            self.bench = self.env['mrp.workcenter'].create(dict(
                name='Cage bench', costs_hour=60, expense_account_id=self.labour.id))
        return self.env['mrp.bom'].create(dict(
            product_id=self.cage.id, product_tmpl_id=self.cage.product_tmpl_id.id, code=code, uom_id=self.cage.uom_id.id,
            product_qty=1, type='normal', bom_line_ids=[Command.create(dict(product_id=self.profile.id, product_qty=bars))],
            operation_ids=[Command.create(dict(name='Tie cage', workcenter_id=self.bench.id, time_mode='manual',
                                               time_cycle_manual=6, cost_mode='actual'))]))

    def panel_with_cage(self, child, code='PC-R2'):
        bom = self.bom.copy(dict(code=code, product_id=self.panel.id, product_tmpl_id=self.panel.product_tmpl_id.id))
        bom.bom_line_ids.filtered(lambda line: line.product_id == self.profile).write(dict(
            product_id=self.cage.id, product_qty=1, fabrication_bom_id=child.id))
        return bom

    def use(self, bom, **values):
        """Move the approved batch to another recipe before anything is built."""
        self.order = self.change_to(bom_id=bom.id, **values)
        return self.order

    def plan_shares(self, release, *quantities):
        shares = release.share_ids.sorted('id')
        release.write(dict(share_ids=[Command.update(share.id, dict(quantity=quantity))
                                      for share, quantity in zip(shares, quantities, strict=True)]))

    def make_part(self, part, *quantities, reference='IN-CG'):
        part = part.with_user(self.inspector)
        part.check_reference = reference
        part.production_id.sudo().action_assign()
        part.action_check()
        order, lots = part.production_id.with_user(self.approver), []
        for index, quantity in enumerate(quantities, 1):
            lots.append(self.env['stock.lot'].create(dict(name='%s-%s' % (reference, index), product_id=order.product_id.id)))
            order.action_assign()
            order.write(dict(lot_producing_ids=[Command.set(lots[-1].ids)], qty_producing=quantity))
            order._set_qty_producing()
            for work in order.workorder_ids.with_user(self.operator):
                work.duration = quantity * 6
                work.button_finish()
            action = order.button_mark_done()
            if index < len(quantities):
                self.env[action['res_model']].with_user(self.approver).with_context(**action['context']).create({}).action_backorder()
                order = part.sudo()._workshop_orders().filtered(lambda row: row.state != 'done').with_user(self.approver)
        return lots


@tagged('post_install', '-at_install', 'jakh')
class TestParts(PartCase):

    def test_alternate_is_engineering(self):
        """Alternates belong to the approved recipe. They freeze with it, and copies carry them forward."""
        self.refuse(lambda: self.add_alternate())  # The first recipe is already in production.
        alternate = self.add_alternate(self.next_bom('PC-ALT'))
        bom = alternate.bom_id
        self.refuse(lambda: alternate.copy(dict(product_id=self.profile.id)), ValidationError)
        self.refuse(lambda: alternate.copy(dict(ratio=0, product_id=self.fitting.id)), ValidationError)
        copy = bom.copy(dict(code='PC-ALT2'))
        self.assertEqual((copy.fabrication_alternate_ids.product_id, copy.fabrication_alternate_ids.ratio), (self.mesh, 1.5))
        self.assertEqual(copy.fabrication_alternate_ids.bom_line_id.bom_id, copy)
        self.ask_change()
        self.approved.action_accept_change()
        self.release.bom_id = bom
        self.release.action_submit()
        alternate.ratio = 1.6
        self.refuse(self.approved.action_approve)  # The approver signs exactly what was submitted.
        alternate.ratio = 1.5
        self.release.action_revise()
        self.release.action_submit()
        self.approved.action_approve()
        for call in (lambda: alternate.write(dict(ratio=2)), alternate.unlink,
                     lambda: alternate.copy(dict(product_id=self.cage_bom().product_id.id))):
            self.refuse(call)

    def test_substitute_part_of_the_steel(self):
        """Six panels keep their bars, four take the approved mesh. The recipe still balances to the unit."""
        alternate = self.add_alternate(self.next_bom('PC-ALT', profiles=2))
        self.use(alternate.bom_id)
        self.supply(12, 10)
        self.quants._update_available_quantity(self.mesh, self.stock, 12, lot_id=self.mesh_lot)
        use = self.env['jakh.fabrication.substitution']
        values = dict(release_id=self.release.id, production_id=self.order.id, alternate_id=alternate.id,
                      quantity=8, reason='Bars delayed')
        for user in (self.inspector, self.receiver, self.operator):
            self.refuse(lambda user=user: use.with_user(user).create(values), AccessError)
        self.refuse(lambda: use.with_user(self.manager).create(dict(values, quantity=21)))
        self.refuse(lambda: use.with_user(self.manager).create(dict(values, quantity=0)))
        row = use.with_user(self.manager).create(values)
        moves = self.order.move_raw_ids.filtered(lambda move: move.state != 'cancel')
        self.assertEqual({(move.product_id, move.product_uom_qty) for move in moves},
                         {(self.profile, 12), (self.mesh, 12), (self.fitting, 10)})
        row.with_user(self.manager).action_undo()
        self.assertEqual(sum(self.order.move_raw_ids.filtered(
            lambda move: move.state != 'cancel' and move.product_id == self.profile).mapped('product_uom_qty')), 20)
        self.refuse(row.with_user(self.manager).action_undo)
        row = use.with_user(self.manager).create(values)
        # The marker is proof of an approved swap, so nobody can write it.
        swapped = self.order.move_raw_ids.filtered('fabrication_alternate_id')
        self.refuse(lambda: swapped.write(dict(fabrication_alternate_id=False)), AccessError)
        self.refuse(lambda: swapped.copy(dict(fabrication_alternate_id=alternate.id)), AccessError)
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        self.refuse(row.with_user(self.manager).action_undo)
        self.refuse(lambda: use.with_user(self.manager).create(dict(values, quantity=1)))
        self.evidence(self.checker)
        rest = self.produce(self.order, self.new_lot('PC-LOT-1'), 4, keep_open=True)
        self.produce(rest, self.new_lot('PC-LOT-2'), 6)
        # 12 bars at 30, 12 mesh at 20, 10 inserts at 10 and 10 x 30 of labour.
        self.assertAlmostEqual(self.release.sudo().finished_value, 360 + 240 + 100 + 300, 2)
        self.assertAlmostEqual(self.balance(self.clearing), 0, 2)
        self.assertIn(self.mesh_lot, self.release.input_lots)
        self.assertNotIn(alternate.product_id, self.order.bom_id.bom_line_ids.product_id)

    def test_full_substitution_buys_only_the_alternate(self):
        alternate = self.add_alternate(self.next_bom('PC-ALT', profiles=2))
        self.use(alternate.bom_id)
        self.env['jakh.fabrication.substitution'].with_user(self.manager).create(dict(
            release_id=self.release.id, production_id=self.order.id, alternate_id=alternate.id, quantity=20, reason='No bars'))
        request = self.env['jakh.purchase.request'].browse(self.approved.action_shortage()['res_id'])
        self.assertEqual((self.bought(request, self.mesh), self.bought(request, self.profile)), (30, 0))

    def test_recipe_levels(self):
        """A sub-assembly names its own approved recipe. Loops and loose recipes are refused."""
        child = self.cage_bom()
        bom = self.panel_with_cage(child)
        line = bom.bom_line_ids.filtered('fabrication_bom_id')
        self.refuse(lambda: line.write(dict(fabrication_bom_id=self.bom.id)), ValidationError)
        self.ask_change()
        self.approved.action_accept_change()
        self.release.bom_id = bom
        child.code = False
        self.refuse(self.release.action_submit)
        child.code = 'CG-R1'
        # Odoo follows only the first recipe of a product. This loop runs through second ones.
        second, loop = self.cage_bom('CG-LOOP'), self.next_bom('PC-LOOP')
        loop.bom_line_ids[0].write(dict(product_id=self.cage.id, fabrication_bom_id=second.id))
        self.env['mrp.bom.line'].create(dict(
            bom_id=second.id, product_id=self.panel.id, product_qty=1, fabrication_bom_id=loop.id))
        self.release.bom_id = loop
        self.refuse(self.release.action_submit)
        second.bom_line_ids.filtered('fabrication_bom_id').unlink()
        self.release.bom_id = bom
        self.release.action_submit()
        child.bom_line_ids.product_qty = 3
        self.refuse(self.approved.action_approve)
        self.release.action_revise()
        self.release.action_submit()
        self.approved.action_approve()
        self.refuse(lambda: child.bom_line_ids.write(dict(product_qty=2)))
        self.refuse(lambda: child.write(dict(code='CG-X')))

    def test_sub_assembly_is_made_checked_and_consumed(self):
        self.use(self.panel_with_cage(self.cage_bom()))
        self.supply(17, 10)
        self.refuse(self.release.with_user(self.inspector).action_parts, AccessError)
        self.release.action_parts()
        part = self.release.parts
        self.assertEqual((part.quantity, part.bom_id.product_id, part.production_id.state), (10, self.cage, 'confirmed'))
        self.release.action_parts()
        self.assertEqual(self.release.parts, part, 'Asking again starts nothing twice')
        self.assertEqual(part.production_id.production_group_id, self.order.production_group_id)
        # The batch buys bars for the cages. It never buys the cage itself.
        request = self.env['jakh.purchase.request'].browse(self.approved.action_shortage()['res_id'])
        self.assertEqual((self.bought(request, self.profile), self.bought(request, self.cage)), (3, 0))
        self.assertEqual(part.shortage_id, request.sudo())
        # Panels wait for their cages, and cages wait for their bars.
        self.checker.check_reference = 'IN-01'
        self.refuse(self.checker.action_check)
        self.refuse(lambda: self.make_part(part, 10))
        self.receive(request)
        for user in (self.manager, self.approver):
            self.refuse(lambda user=user: part.with_user(user).action_check(), AccessError)
        cages = self.make_part(part, 4, 6)
        self.assertEqual(part.sudo().done, 10)
        # A cage is a component. It needs no finished unit decision and it is not held.
        self.refuse(lambda: self.decide(cages[0], 'pass', 'QC-CG'))
        self.assertEqual(self.release.completed, 0)
        lots = self.run_batch(10)
        self.decide(lots[0], 'pass', 'QC-10')
        self.checker.evidence = 'Batch summary'
        self.checker.action_release()
        # Cage: 2 x 30 + 6 minutes at 60 an hour. Panel: cage 66 + insert 10 + labour 30.
        self.assertAlmostEqual(self.release.sudo().finished_value, 1060, 2)
        self.assertAlmostEqual(self.balance(self.clearing), 0, 2)
        self.assertIn(self.heat, self.release.input_lots)
        self.assertAlmostEqual(self.release.sudo().hours, 10 * 24 / 60 + 1, 2)
        self.accept_at_site(lots[0])

    def test_only_cages_of_the_approved_recipe_are_used(self):
        """Cages left from another recipe stay in stock. They are not reserved, and an inspector cannot accept them."""
        old, child = self.cage_bom('CG-OLD'), self.cage_bom('CG-R1')
        self.supply(60, 10)
        stray = self.env['stock.lot'].create(dict(name='OLD-CAGE', product_id=self.cage.id))
        order = self.env['mrp.production'].create(dict(product_id=self.cage.id, bom_id=old.id, product_qty=10))
        order.action_confirm()
        order.action_assign()
        order.write(dict(lot_producing_ids=[Command.set(stray.ids)], qty_producing=10))
        order._set_qty_producing()
        order.button_mark_done()
        self.use(self.panel_with_cage(child))
        self.release.action_parts()
        part = self.release.parts
        self.assertEqual(part.quantity, 10)
        cages = self.make_part(part, 10)
        self.order.action_assign()
        line = self.order.move_raw_ids.move_line_ids.filtered(lambda row: row.product_id == self.cage)
        self.assertEqual(line.lot_id, cages[0])
        line.lot_id = stray
        self.checker.check_reference = 'IN-01'
        self.refuse(self.checker.action_check)
        line.lot_id = cages[0]
        self.checker.action_check()

    def test_a_damaged_cage_is_made_again(self):
        self.use(self.panel_with_cage(self.cage_bom()))
        self.supply(30, 10)
        self.release.action_parts()
        cages = self.make_part(self.release.parts, 10)
        scrap = self.env['jakh.fabrication.scrap'].with_user(self.manager).create(dict(
            release_id=self.release.id, kind='component', product_id=self.cage.id, lot_id=cages[0].id, quantity=1,
            cause='handling', note='Bent on the crane'))
        self.env.company.scrap_location_id.valuation_account_id = self.expense
        finance = self.env['res.users'].create(dict(
            name='Finance', login='parts.finance', group_ids=[Command.set(self.env.ref('jakh_core.group_finance').ids)]))
        scrap.with_user(finance).charge = 'project'
        scrap.with_user(finance).action_post()
        self.release.action_parts()
        again = self.release.parts.filtered(lambda row: row.production_id.state != 'done')
        self.assertEqual(again.quantity, 1)
        self.make_part(again, 1, reference='IN-CG2')
        self.run_batch(10)
        self.assertEqual(self.release.completed, 10)

    def test_change_stops_open_sub_assemblies(self):
        """An engineering change cancels cages not finished, keeps their hours, and remakes on the new recipe."""
        self.use(self.panel_with_cage(self.cage_bom()))
        self.supply(60, 10)
        self.release.action_parts()
        part = self.release.parts
        self.make_part(part, 4, 6)
        self.assertEqual(part.sudo().done, 10)
        child = self.cage_bom('CG-R2', bars=3)
        order = self.use(self.panel_with_cage(child, 'PC-R3'))
        self.assertEqual(order.production_group_id, part.production_id.production_group_id)
        self.assertAlmostEqual(self.release.sudo().hours, 1, 2)
        self.release.action_parts()
        fresh = self.release.parts.filtered(lambda row: row.bom_id == child)
        self.assertEqual(fresh.quantity, 10)
        tie = fresh.production_id.workorder_ids
        tie.with_user(self.operator).duration = 30
        order = self.use(self.panel_with_cage(self.cage_bom('CG-R3', bars=1), 'PC-R4'))
        self.assertEqual(fresh.production_id.state, 'cancel')
        self.assertEqual(sum(order.workorder_ids.time_ids.mapped('duration')), 30)

    def test_replacement_needs_its_own_cage(self):
        self.use(self.panel_with_cage(self.cage_bom()))
        self.supply(20, 11)
        self.release.action_parts()
        self.make_part(self.release.parts, 10)
        lots = self.run_batch(9, 1)
        self.decide(lots[0], 'pass', 'QC-9')
        request = self.ask_replacement(self.decide(lots[1], 'reject', 'NCR-1'))
        order = self.approve(request)
        purchase = self.env['jakh.purchase.request'].browse(request.with_user(self.approver).action_shortage()['res_id'])
        self.assertEqual(self.bought(purchase, self.profile), 2)
        self.receive(purchase)
        extra = self.release.parts.filtered(lambda row: row.production_id.state != 'done')
        self.make_part(extra, 1, reference='IN-CG2')
        self.check_components(request)
        self.evidence(request.with_user(self.inspector), 'MX-R')
        self.produce(order, self.new_lot('PC-LOT-R'), 1)
        self.assertEqual(self.release.completed, 11)


@tagged('post_install', '-at_install', 'jakh')
class TestPartsArabic(TestParts):
    language = 'ar_001'
    allow_inherited_tests_method = True
