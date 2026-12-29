"""Realistic jobs for each trade, precast first. Every quantity, limit and price is made up for the test."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from .test_rework import ReworkCase


class TradeCase(ReworkCase):
    """A second project with its own contract, so each job starts from an approved request."""

    def setUp(self):
        super().setUp()
        self.payer = new_test_user(self.env, login='fab.payer', groups='jakh_core.group_finance')

    def job(self, title, bom, east, west, criteria=(), **values):
        """Request, engineer and approve one batch. Returns it as a manager."""
        manager, unit = self.env_manager, bom.product_id.uom_id
        project = manager['project.project'].create(dict(
            name=title, company_id=self.env.company.id, user_id=self.manager.id, privacy_visibility='employees'))
        wbs = manager['jakh.wbs'].create(dict(name=title, code='T01', project_id=project.id, budget_amount=100000))
        wbs.action_release()
        places = manager['jakh.project.location'].create([
            dict(name=name, code=name, project_id=project.id) for name in ('East', 'West')])
        first = self.release.demand_id.sudo().allocation_id.contract_id
        contract = manager['jakh.project.contract'].create(dict(
            name=title, project_id=project.id, partner_id=first.partner_id.id, journal_id=first.journal_id.id,
            income_account_id=first.income_account_id.id, line_ids=[Command.create(dict(
                code='T10', name=title, wbs_id=wbs.id, quantity=east + west, unit_price=2000, uom_id=unit.id))]))
        contract.action_activate()
        plan = manager['jakh.boq.location.budget'].create(dict(
            contract_line_id=contract.line_ids.id, reason='Approved distribution by building',
            line_ids=[Command.create(dict(location_id=place.id, quantity=quantity, budget_amount=quantity * 1000))
                      for place, quantity in zip(places, (east, west)) if quantity]))
        plan.action_submit()
        plan.action_approve()
        document = manager['jakh.document'].create(dict(
            name=title, code='T-101', project_id=project.id, wbs_id=wbs.id, kind='drawing'))
        self.project, self.release = project, manager['jakh.fabrication.release']
        revision = manager['jakh.document.revision'].create(dict(
            name='R1', document_id=document.id, summary=title, due_date=fields.Date.today(),
            reviewer_id=self.approver.id, issued_for_construction=True))
        manager['ir.attachment'].create(dict(name='R1.txt', raw=b'Synthetic', res_model=revision._name, res_id=revision.id))
        revision.action_submit()
        revision.with_user(self.approver).action_approve()
        self.release = manager['jakh.fabrication.release'].create(dict(dict(
            demand_id=plan.action_fabrication_demand()['res_id'], consumption_id=self.site.id, bom_id=bom.id,
            revision_id=revision.id, mark='T-10'), **values))
        manager['jakh.fabrication.criterion'].create([dict(row, release_id=self.release.id) for row in criteria])
        self.approved, self.checker = self.release.with_user(self.approver), self.release.with_user(self.inspector)
        self.panel = bom.product_id
        return self.release

    def start(self):
        self.release.action_submit()
        self.order = self.env['mrp.production'].with_user(self.approver).browse(self.approved.action_approve()['res_id'])
        return self.order

    def item(self, name, price=0, tracking='lot', stock=0, unit=None, finished=False):
        unit = unit or self.env.ref('uom.product_uom_unit')
        product = self.env['product.product'].create(dict(
            name=name, type='consu', is_storable=True, standard_price=price, tracking=tracking, uom_id=unit.id,
            categ_id=(self.panel if finished else self.profile).categ_id.id))
        if finished:
            product.property_stock_production.valuation_account_id = self.clearing
        return self.stocked(product, stock)

    def stocked(self, product, quantity, lot=None):
        if quantity:
            lot = product.tracking == 'lot' and self.env['stock.lot'].create(dict(
                name=lot or 'LOT-%s' % product.name, product_id=product.id))
            self.quants._update_available_quantity(product, self.stock, quantity, lot_id=lot or None)
        return product

    def recipe(self, product, code, parts, steps):
        """parts: (product, quantity, sub-assembly recipe or None). steps: (name, AED an hour, minutes)."""
        centres = self.env['mrp.workcenter'].create([dict(
            name=name, costs_hour=rate, expense_account_id=self.labour.id) for name, rate, _minutes in steps])
        return self.env['mrp.bom'].create(dict(
            product_id=product.id, product_tmpl_id=product.product_tmpl_id.id, code=code, uom_id=product.uom_id.id,
            product_qty=1, type='normal',
            bom_line_ids=[Command.create(dict(product_id=part.id, product_qty=quantity, uom_id=part.uom_id.id,
                                              fabrication_bom_id=child.id if child else False))
                          for part, quantity, child in parts],
            operation_ids=[Command.create(dict(name=centre.name, workcenter_id=centre.id, time_mode='manual', sequence=index,
                                               time_cycle_manual=minutes, cost_mode='actual'))
                           for index, (centre, (_name, _rate, minutes)) in enumerate(zip(centres, steps), 1)]))

    def finish(self, order, lot, quantity, more=False):
        """Book the planned minutes of every operation and post the quantity to one lot."""
        order = order.with_user(self.approver)
        order.action_assign()
        order.write(dict(lot_producing_ids=[Command.set(lot.ids)], qty_producing=quantity))
        order._set_qty_producing()
        for work in order.workorder_ids.filtered(lambda row: row.state != 'cancel').with_user(self.operator):
            work.duration = quantity * work.sudo().operation_id.time_cycle_manual
            work.button_finish()
        action = order.button_mark_done()
        if not more:
            return self.assertEqual(order.state, 'done')
        self.env[action['res_model']].with_user(self.approver).with_context(**action['context']).create({}).action_backorder()
        return order.production_group_id.production_ids.filtered(
            lambda row: row.state not in ('done', 'cancel') and row.product_id == order.product_id
            and row.fabrication_part_id == order.fabrication_part_id)

    def check(self, holder, reference):
        holder = holder.with_user(self.inspector)
        holder.check_reference = reference
        (holder.production_id if holder._name != self.release._name else self.order).sudo().action_assign()
        holder.action_check()

    def lot(self, name, product=None):
        return self.env['stock.lot'].create(dict(name=name, product_id=(product or self.panel).id))

    def measure(self, lot, value, name=None, reference='LAB-1'):
        criterion = self.release._criteria_of(lot).filtered(lambda row: not name or row.name == name)
        return self.env['jakh.fabrication.measurement'].with_user(self.inspector).create(dict(
            release_id=self.release.id, lot_id=lot.id, criterion_id=criterion.id, value=value, reference=reference))

    def close(self, lots, cost, repair=0):
        """Release, install and accept. The stock value, clearing account and site cost must agree."""
        for request in self.release.reworks:
            self.close_report(request)
        # A repair is a loss. It waits in the clearing account until Finance says who bears it.
        self.assertAlmostEqual(self.balance(self.clearing), repair, 2)
        for loss in self.release.sudo().losses:
            finance = loss.with_user(self.payer)
            finance.charge = 'company'
            finance.action_post()
        self.assertAlmostEqual(self.balance(self.loss), repair, 2)
        self.checker.evidence = 'Dossier complete'
        self.checker.action_release()
        self.assertEqual((self.release.cleared, self.release.pending), (self.release.batch_quantity, 0))
        self.assertAlmostEqual(self.release.sudo().finished_value, cost, 2)
        self.assertAlmostEqual(self.balance(self.clearing), 0, 2)
        self.accept_at_site(lots)
        self.assertAlmostEqual(self.release.sudo().site_cost, cost, 2)
        self.assertAlmostEqual(self.release.sudo().site_gl, cost, 2)


class PrecastCase(TradeCase):
    """Load-bearing wall panels of 3.0 x 2.4 x 0.2 m with a tied cage, ready-mixed concrete and lifting anchors."""
    STRENGTH = dict(name='Cube strength at 28 days', unit='MPa', limit='min', lower=40, source='Specification 03 45 00, 2.3')
    CURING = dict(name='Curing before lifting', unit='h', limit='min', lower=48, source='Drawing note 7')

    def setUp(self):
        super().setUp()
        kg, m3 = self.env.ref('uom.product_uom_kgm'), self.env.ref('uom.product_uom_cubic_meter')
        self.bar = self.item('Rebar T12', 3, stock=1200, unit=kg)
        self.wire = self.item('Tie wire', 5, tracking=False, stock=50, unit=kg)
        self.concrete = self.item('Concrete C40', 320, unit=m3)
        self.anchor = self.item('Lifting anchor 5 t', 45, stock=60)
        self.wall_cage = self.item('Wall cage', finished=True)
        self.wall = self.item('Wall panel W1', finished=True)
        self.cages = self.recipe(self.wall_cage, 'CG-W1-A', [(self.bar, 85, None), (self.wire, 0.5, None)],
                                 [('Cut and bend', 80, 30), ('Tie', 60, 45)])
        self.walls = self.recipe(self.wall, 'W1-A', [
            (self.wall_cage, 1, self.cages), (self.concrete, 1.44, None), (self.anchor, 2, None)],
            [('Mould and cast', 120, 60), ('Strip and finish', 60, 30)])
        # Cage: 255 bar + 2.50 wire + 40 + 45. Wall: cage 342.50 + 460.80 concrete + 90 anchors + 120 + 30.
        self.cage_cost, self.wall_cost = 342.5, 1043.3

    def cast_record(self, lot, days, mix):
        """One evidence record for each cast. Moulds and curing differ by day."""
        now = fields.Datetime.now()
        self.env['jakh.fabrication.lot'].with_user(self.inspector).create(dict(
            release_id=self.release.id, lot_id=lot.id, process_ref='POUR-' + mix, mix_batch=mix, mould='TILT-2',
            strength_ref='CUBE-' + mix, lift_ref='LIFT-' + mix,
            cast_at=fields.Datetime.subtract(now, days=days), cure_at=fields.Datetime.subtract(now, days=days - 3)))

    def walls_job(self, east=6, west=4):
        return self.job('Precast walls', self.walls, east, west, (self.STRENGTH, self.CURING), trade='precast',
                        specification='C40/50, fair face', depth_mm=200, width_mm=3000, height_mm=2400)

    def make_cages(self, quantity, name='CG-1'):
        self.release.action_parts()
        part = self.release.parts.filtered('open')
        self.check(part, 'IN-' + name)
        self.finish(part.production_id, self.lot(name, self.wall_cage), quantity)
        return part


@tagged('post_install', '-at_install', 'jakh')
class TestPrecastJob(PrecastCase):

    def test_three_casts_one_weak_and_one_chipped(self):
        """Ten walls in three casts. One cast is weak on the first cube test, and one chipped panel is repaired."""
        self.walls_job()
        self.start()
        self.assertAlmostEqual(self.release.volume, 14.4, 3)
        self.make_cages(10)
        for ticket, volume in (('TRUCK-1', 5.76), ('TRUCK-2', 4.32), ('TRUCK-3', 4.32)):
            self.stocked(self.concrete, volume, ticket)
        self.check(self.release, 'IN-W')
        lots = [self.lot('W1-' + name) for name in ('MON', 'TUE', 'WED', 'P10')]
        order = self.order
        for lot, quantity in zip(lots, (4, 3, 2, 1)):
            order = self.finish(order, lot, quantity, more=lot != lots[-1])
        for lot, days, mix in zip(lots, (33, 32, 31, 31), ('MX-101', 'MX-102', 'MX-103', 'MX-103')):
            self.cast_record(lot, days, mix)
        # The cast cannot pass without its tests, and a paper reference does not replace a value.
        self.refuse(lambda: self.decide(lots[0], 'pass', 'QC-MON'))
        self.refuse(lambda: self.env['jakh.fabrication.measurement'].with_user(self.manager).create(dict(
            release_id=self.release.id, lot_id=lots[0].id, criterion_id=self.release.criteria[0].id, value=60,
            reference='OWN')), AccessError)
        for lot, strength in zip(lots, (46.5, 43, 38.2, 44)):
            self.measure(lot, strength, self.STRENGTH['name'], 'CUBE-%s' % lot.name)
            self.measure(lot, 72, self.CURING['name'], 'LOG-%s' % lot.name)
        self.decide(lots[0], 'pass', 'QC-MON')
        self.decide(lots[1], 'pass', 'QC-TUE')
        self.refuse(lambda: self.decide(lots[2], 'pass', 'QC-WED'))
        self.decide(lots[2], 'hold', 'QC-WED')
        self.refuse(lambda: self.transfer(lots[2], 2))
        # Cores were taken from the weak cast. The low result stays on record beside the new one.
        self.measure(lots[2], 41.4, self.STRENGTH['name'], 'CORE-7')
        self.decide(lots[2], 'pass', 'QC-WED2')
        self.assertEqual(self.release.measurements.filtered(lambda row: not row.accepted).value, 38.2)
        # The tenth panel lost a corner in the yard.
        mortar = self.item('Repair mortar', 12, stock=5)
        self.do_rework(self.ask_rework(
            self.decide(lots[3], 'rework', 'QC-P10'), defect='Chipped corner 60 x 40 mm', method='MS-PC-11',
            material_ids=[Command.create(dict(product_id=mortar.id, quantity=1.5))],
            step_ids=[Command.create(dict(name='Patch and cure', minutes=90,
                                          workcenter_id=self.walls.operation_ids[1].workcenter_id.id))]), minutes=90)
        # Values from before the repair describe another state of the panel. The inspector confirms each one.
        self.refuse(lambda: self.decide(lots[3], 'pass', 'QC-P10B', correction='Bond test BT-3'))
        self.measure(lots[3], 44, self.STRENGTH['name'], 'CUBE-W1-P10')
        self.refuse(lambda: self.decide(lots[3], 'pass', 'QC-P10B', correction='Bond test BT-3'))
        self.measure(lots[3], 72, self.CURING['name'], 'LOG-W1-P10')
        self.decide(lots[3], 'pass', 'QC-P10B', correction='Bond test BT-3')
        self.assertEqual(len(self.release.input_lots), 7)
        self.assertEqual(self.release.input_lots.product_id,
                         self.bar | self.wall_cage | self.concrete | self.anchor | mortar)
        self.close(lots[0] | lots[1] | lots[2] | lots[3], 10 * self.wall_cost, 18 + 90)

    def test_two_buildings_and_a_late_revision(self):
        """East is cast first. The drawing then adds an anchor, so built walls stay and West follows the new recipe."""
        release = self.walls_job()
        release.action_plan_part()
        self.plan_shares(release, 6, 0)
        self.start()
        self.make_cages(6)
        self.stocked(self.concrete, 14.4, 'TRUCK-1')
        self.check(release, 'IN-W')
        first = self.lot('W1-EAST-1')
        self.finish(self.order, first, 4, more=True)
        three = self.recipe(self.wall, 'W1-B', [
            (self.wall_cage, 1, self.cages), (self.concrete, 1.44, None), (self.anchor, 3, None)],
            [('Mould and cast', 120, 60), ('Strip and finish', 60, 30)])
        self.order = self.change_to('keep', bom_id=three.id, revision_id=self.next_drawing().id)
        self.assertEqual(self.order.product_qty, 2)
        self.assertFalse(release._part_needs(), 'Two cages are already on the shelf')
        self.check(release, 'IN-W2')
        second = self.lot('W1-EAST-2')
        self.finish(self.order, second, 2)
        for lot, mix in ((second, 'MX-2'),):
            self.cast_record(lot, 30, mix)
        built = release.lot_records.filtered(lambda row: row.lot_id == first)
        built.with_user(self.inspector).write(dict(
            process_ref='POUR-1', mix_batch='MX-1', mould='TILT-1', strength_ref='CUBE-1', lift_ref='LIFT-1',
            cast_at=fields.Datetime.subtract(fields.Datetime.now(), days=30),
            cure_at=fields.Datetime.subtract(fields.Datetime.now(), days=27)))
        for lot in (first, second):
            self.measure(lot, 45, self.STRENGTH['name'])
            self.measure(lot, 72, self.CURING['name'])
            self.decide(lot, 'pass', 'QC-' + lot.name)
        self.close(first | second, 6 * self.wall_cost + 2 * 45)
        # West is planned from what is left, on the revised drawing.
        demand = release.demand_id
        self.assertEqual(demand.remaining, 4)
        action = demand.with_user(self.manager).action_plan_remaining()
        west = self.env_manager[action['res_model']].with_context(**action['context']).create(dict(
            consumption_id=self.site.id, bom_id=three.id, revision_id=release.revision_id.id, trade='precast',
            specification='C40/50, fair face', mark='T-11', depth_mm=200, width_mm=3000, height_mm=2400))
        self.assertEqual([(share.location_id.code, share.quantity) for share in west.share_ids if share.quantity], [('West', 4)])

    def test_anchor_alternate_is_traced(self):
        """The approved 7.5 t anchor covers a shortage. Two do the work of three, and only on the walls that used it."""
        heavy = self.item('Lifting anchor 7.5 t', 70, stock=8)
        self.quants._update_available_quantity(self.anchor, self.stock, -48, lot_id=self.env['stock.lot'].search(
            [('product_id', '=', self.anchor.id)]))
        self.walls.bom_line_ids.filtered(lambda line: line.product_id == self.anchor).product_qty = 3
        alternate = self.env['jakh.fabrication.alternate'].create(dict(
            bom_id=self.walls.id, bom_line_id=self.walls.bom_line_ids.filtered(lambda line: line.product_id == self.anchor).id,
            product_id=heavy.id, ratio=2 / 3, note='RFI-31'))
        self.walls_job(8, 0)
        self.start()
        self.make_cages(8)
        self.stocked(self.concrete, 11.52, 'TRUCK-1')
        self.env['jakh.fabrication.substitution'].with_user(self.manager).create(dict(
            release_id=self.release.id, production_id=self.order.id, alternate_id=alternate.id, quantity=12, reason='Late delivery'))
        self.check(self.release, 'IN-W')
        lot = self.lot('W1-ALL')
        self.finish(self.order, lot, 8)
        self.cast_record(lot, 30, 'MX-1')
        self.measure(lot, 45, self.STRENGTH['name'])
        self.measure(lot, 50, self.CURING['name'])
        self.decide(lot, 'pass', 'QC-1')
        self.assertIn(heavy, self.release.input_lots.product_id)
        # 8 walls without anchors, 12 standard and 8 heavy.
        self.close(lot, 8 * (self.wall_cost - 90) + 12 * 45 + 8 * 70)

    def test_criteria_are_engineering(self):
        """Limits are signed with the drawing. Afterwards only an inspector adds values, and nobody edits them."""
        release = self.walls_job()
        criterion = release.criteria[0]
        self.refuse(lambda: criterion.write(dict(limit='range', lower=50, upper=40)))
        self.refuse(lambda: criterion.with_user(self.inspector).write(dict(lower=1)), AccessError)
        release.action_submit()
        self.refuse(lambda: criterion.write(dict(lower=30)), AccessError)
        self.refuse(lambda: criterion.copy(), AccessError)
        self.refuse(criterion.unlink, AccessError)
        self.env.cr.execute('UPDATE jakh_fabrication_criterion SET lower=30 WHERE id=%s', [criterion.id])
        criterion.invalidate_recordset()
        self.refuse(self.approved.action_approve)


@tagged('post_install', '-at_install', 'jakh')
class TestPrecastJobArabic(TestPrecastJob):
    language = 'ar_001'
    allow_inherited_tests_method = True


@tagged('post_install', '-at_install', 'jakh')
class TestTradeJobs(TradeCase):

    def record(self, **values):
        self.checker.write(dict(process_ref='WS-1', **values))

    def test_steel_beams_with_welded_end_plates(self):
        """Four beams of 5.8 m from 6 m bars by heat, with welded end plates, offcuts and coating thickness."""
        mm, kg = self.env.ref('uom.product_uom_millimeter'), self.env.ref('uom.product_uom_kgm')
        section = self.item('IPE 300', 0.15, stock=24000, unit=mm)
        plate = self.item('Plate S355 20 mm', 4, stock=200, unit=kg)
        electrode = self.item('Electrode E7018', 9, stock=20, unit=kg)
        offcut, end = self.item('IPE 300 offcut', unit=mm), self.item('End plate', finished=True)
        beam = self.item('Beam B1', finished=True)
        plates = self.recipe(end, 'EP-A', [(plate, 12, None)], [('Cut and drill', 90, 10)])
        beams = self.recipe(beam, 'B1-A', [(section, 6000, None), (end, 2, plates), (electrode, 0.75, None)],
                            [('Saw', 60, 15), ('Weld', 110, 60), ('Blast and coat', 80, 30)])
        beams.byproduct_ids = [Command.create(dict(product_id=offcut.id, product_qty=190, uom_id=mm.id))]
        self.job('Steel frame', beams, 4, 0, [
            dict(name='Coating thickness', unit='µm', limit='range', lower=120, upper=300, source='Specification 05 12 00')],
            trade='steel', specification='IPE 300, S355', mass_kg=252, width_mm=300, height_mm=5800)
        order = self.start()
        self.release.action_parts()
        part = self.release.parts
        self.assertEqual(part.quantity, 8)
        self.check(part, 'IN-EP')
        self.finish(part.production_id, self.lot('EP-1', end), 8)
        self.check(self.release, 'IN-B')
        remnant = self.env['stock.lot'].create(dict(name='OFF-1', product_id=offcut.id))
        lot = self.lot('B1-1')
        order.action_assign()
        order.write(dict(lot_producing_ids=[Command.set(lot.ids)], qty_producing=4))
        order._set_qty_producing()
        order.move_byproduct_ids.quantity = 760
        order.move_byproduct_ids.move_line_ids.lot_id = remnant
        for work, minutes in zip(order.workorder_ids.sorted('sequence').with_user(self.operator), (60, 240, 120)):
            work.duration = minutes
            work.button_finish()
        order.button_mark_done()
        self.record(cut_ref='CUT-1', stock_mm=24000, parts_mm=23200, remnant_mm=760, loss_mm=30, finish_ref='DFT-1')
        self.measure(lot, 160)
        self.refuse(lambda: self.decide(lot, 'pass', 'QC-1'))  # Ten millimetres are missing from the cut record.
        self.record(loss_mm=40)
        self.decide(lot, 'pass', 'QC-1')
        self.assertEqual(self.release.recovered_mm, 760)
        self.assertAlmostEqual(self.release.material_yield, 96.67, 2)
        # Beam: 900 section + 2 plates at 63 + 6.75 electrode + 15 + 110 + 40.
        self.close(lot, 4 * (900 + 126 + 6.75 + 165))

    def test_aluminium_units_share_two_buildings(self):
        """Curtain-wall units use cut profiles, sealed glass and gasket, and pass an air-leakage limit."""
        mm, metre = self.env.ref('uom.product_uom_millimeter'), self.env.ref('uom.product_uom_meter')
        mullion = self.item('Mullion profile', 0.04, stock=78000, unit=mm)
        glass, gasket = self.item('Sealed glass unit', 380, stock=12), self.item('EPDM gasket', 2.5, tracking=False, stock=200, unit=metre)
        unit = self.item('Curtain-wall unit', finished=True)
        units = self.recipe(unit, 'CW-A', [(mullion, 6500, None), (glass, 1, None), (gasket, 7.2, None)],
                            [('Cut and machine', 70, 24), ('Assemble and glaze', 65, 48)])
        self.job('Curtain wall', units, 7, 5, [
            dict(name='Air leakage', unit='m³/h/m²', limit='max', upper=1.5, source='Specification 08 44 13')],
            trade='aluminium', specification='6063-T6, powder coated', width_mm=1500, height_mm=1700)
        self.start()
        self.check(self.release, 'IN-CW')
        lots = [self.lot('CW-1'), self.lot('CW-2')]
        rest = self.finish(self.order, lots[0], 7, more=True)
        self.finish(rest, lots[1], 5)
        self.record(cut_ref='CUT-CW', stock_mm=78000, parts_mm=74400, remnant_mm=2400, loss_mm=1200, finish_ref='PC-9')
        self.measure(lots[0], 1.1)
        self.measure(lots[1], 1.9)
        self.decide(lots[0], 'pass', 'QC-1')
        self.refuse(lambda: self.decide(lots[1], 'pass', 'QC-2'))
        decision = self.decide(lots[1], 'rework', 'QC-2')
        self.do_rework(self.ask_rework(
            decision, defect='Gasket corner open', method='MS-CW-2',
            material_ids=[Command.create(dict(product_id=gasket.id, quantity=4))],
            step_ids=[Command.create(dict(name='Reseal corners', minutes=50,
                                          workcenter_id=units.operation_ids[1].workcenter_id.id))]), minutes=60)
        self.measure(lots[1], 1.2, reference='AIR-2')
        self.decide(lots[1], 'pass', 'QC-3', correction='Corners resealed')
        # Unit: 260 profile + 380 glass + 18 gasket + 28 + 52. Rework: 10 gasket + 65.
        self.close(lots[0] | lots[1], 12 * 738, 75)

    def test_joinery_doors_by_room(self):
        """Veneered doors keep their grain, ironmongery and room tags for each lot, within a moisture range."""
        m2 = self.env.ref('uom.product_uom_square_meter')
        board = self.item('Oak veneered board', 90, stock=60, unit=m2)
        core, lock = self.item('Fire core FD30', 110, stock=16), self.item('Mortice lock set', 140, tracking=False, stock=16)
        door = self.item('Door D1', finished=True)
        doors = self.recipe(door, 'D1-A', [(board, 4.5, None), (core, 1, None), (lock, 1, None)],
                            [('Press and trim', 75, 40), ('Hang hardware', 60, 30)])
        self.job('Joinery', doors, 4, 4, [
            dict(name='Moisture content', unit='%', limit='range', lower=8, upper=12, source='Specification 08 14 16')],
            trade='joinery', specification='Oak, FD30', depth_mm=44, width_mm=900, height_mm=2100)
        self.start()
        self.check(self.release, 'IN-D')
        lots = [self.lot('D1-L1'), self.lot('D1-L2')]
        rest = self.finish(self.order, lots[0], 4, more=True)
        self.finish(rest, lots[1], 4)
        records = self.env['jakh.fabrication.lot'].with_user(self.inspector)
        common = dict(release_id=self.release.id, process_ref='WS-D', sheet_m2=18, usable_m2=15.12, hardware_ref='HW-1')
        records.create(dict(common, lot_id=lots[0].id, grain='Vertical, book matched', room='L1-01 to L1-04'))
        second = records.create(dict(common, lot_id=lots[1].id, grain='Vertical, book matched'))
        for lot, moisture in zip(lots, (9.5, 10.1)):
            self.measure(lot, moisture)
        self.decide(lots[0], 'pass', 'QC-1')
        self.refuse(lambda: self.decide(lots[1], 'pass', 'QC-2'))  # No room tags yet.
        second.room = 'L2-01 to L2-04'
        self.decide(lots[1], 'pass', 'QC-2')
        # Door: 405 board + 110 + 140 + 50 + 30.
        self.close(lots[0] | lots[1], 8 * 735)

    def test_mep_spools_fail_and_pass_pressure(self):
        """A spool leaks at the first pressure test. It is re-welded, tested again and released."""
        metre = self.env.ref('uom.product_uom_meter')
        pipe = self.item('Pipe DN100', 48, stock=40, unit=metre)
        flange, elbow = self.item('Flange PN16', 55, stock=24), self.item('Elbow DN100', 32, stock=12)
        spool = self.item('Chilled-water spool', finished=True)
        spools = self.recipe(spool, 'SP-A', [(pipe, 3.2, None), (flange, 2, None), (elbow, 1, None)],
                             [('Cut and bevel', 60, 20), ('Weld', 110, 60)])
        self.job('MEP spools', spools, 6, 4, [
            dict(name='Pressure held for two hours', unit='bar', limit='min', lower=24, source='Method statement ME-12')],
            trade='mep', specification='CS sch 40, PN16', width_mm=2400, height_mm=600)
        self.start()
        self.check(self.release, 'IN-SP')
        lots = [self.lot('SP-1'), self.lot('SP-2')]
        rest = self.finish(self.order, lots[0], 9, more=True)
        self.finish(rest, lots[1], 1)
        self.refuse(lambda: self.decide(lots[0], 'pass', 'QC-1'))
        self.record(system_test='HT-1')
        self.measure(lots[0], 24)
        self.measure(lots[1], 17.5)
        self.decide(lots[0], 'pass', 'QC-1')
        self.refuse(lambda: self.decide(lots[1], 'pass', 'QC-2'))
        request = self.ask_rework(
            self.decide(lots[1], 'rework', 'QC-2'), defect='Pinhole at flange weld', method='WPS-7 repair',
            material_ids=[Command.create(dict(product_id=flange.id, quantity=1))],
            step_ids=[Command.create(dict(name='Gouge and re-weld', minutes=45,
                                          workcenter_id=spools.operation_ids[1].workcenter_id.id))])
        self.do_rework(request, minutes=45)
        # The first value still counts until the spool is tested again.
        self.refuse(lambda: self.decide(lots[1], 'pass', 'QC-3', correction='Re-welded'))
        self.measure(lots[1], 24.6, reference='HT-2')
        self.decide(lots[1], 'pass', 'QC-3', correction='Re-welded')
        # Spool: 153.60 pipe + 110 + 32 + 20 + 110. Rework: 55 + 82.50.
        self.close(lots[0] | lots[1], 10 * 425.6, 137.5)


@tagged('post_install', '-at_install', 'jakh')
class TestTradeJobsArabic(TestTradeJobs):
    language = 'ar_001'
    allow_inherited_tests_method = True
