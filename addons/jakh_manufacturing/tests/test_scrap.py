"""Scrap leaves stock once, with a reason, two people and one posted cost. Waste leaves the yard with evidence."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from odoo.tests.common import new_test_user
from .test_designations import DesignationCase


@tagged('post_install', '-at_install', 'jakh')
class TestScrap(DesignationCase):

    def setUp(self):
        super().setUp()
        if not self.project.account_id:
            self.project.account_id = self.env['account.analytic.account'].create(dict(
                name='Fabrication project', plan_id=self.env['account.analytic.plan'].search([], limit=1).id))
        self.quality, self.finance = self.staff('quality_hse'), self.staff('accountant')
        self.production, self.store = self.staff('production_manager'), self.staff('storekeeper')
        self.scraps = self.env['jakh.fabrication.scrap']

    def rejected_batch(self, spare=0):
        self.supply(20 + spare, 10)
        good, bad = self.run_batch(8, 2)
        self.decide(good, 'pass', 'QC-1')
        return good, self.decide(bad, 'reject', 'QC-2')

    def ask(self, user, **values):
        return self.scraps.with_user(user).create(dict(dict(
            release_id=self.release.id, cause='workmanship', note='Cracked at the lifting insert'), **values))

    def assertNoLooseStock(self):
        """Every unit still has its lot and nothing went below zero."""
        rows = self.quants.search([('product_id', 'in', (self.panel | self.profile).ids), ('location_id.usage', '=', 'internal')])
        self.assertFalse(rows.filtered(lambda row: not row.lot_id or row.quantity < 0 or row.reserved_quantity > row.quantity))

    def losses(self):
        return self.env['jakh.project.control.entry'].search([
            ('project_id', '=', self.project.id), ('entry_type', '=', 'actual_cost'), ('cost_source', '=', 'loss')])

    def compared(self):
        """The ERP's own report of posted project expense against project control."""
        self.env.flush_all()
        row = self.env['jakh.ledger.reconciliation'].search([('project_id', '=', self.project.id)])
        return sum(row.mapped('gl_cost')), sum(row.mapped('ledger_cost')), row.mapped('status')

    def test_rejected_units_are_scrapped_once_with_finance_authority(self):
        _good, rejection = self.rejected_batch()
        lot = rejection.lot_id
        for person in (self.production, self.store):
            with self.assertRaises(AccessError), self.cr.savepoint():
                self.ask(person, kind='reject', inspection_id=rejection.id)
        before = self.count('stock.move', 'account.move', 'jakh.project.control.entry')
        request = self.ask(self.quality, kind='reject', inspection_id=rejection.id)
        self.assertEqual((request.product_id, request.lot_id, request.quantity), (self.panel, lot, 2))
        self.assertEqual(before, self.count('stock.move', 'account.move', 'jakh.project.control.entry'))
        self.assertEqual(self.on_hand(lot), 2)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.ask(self.quality, kind='reject', inspection_id=rejection.id)
        with self.assertRaises(AccessError), self.cr.savepoint():
            request.action_post()
        money = request.with_user(self.finance)
        self.assertEqual(money.estimate, 200)
        with self.assertRaises(UserError), self.cr.savepoint():
            money.action_post()
        money.charge = 'project'
        stock = self.balance(self.inventory)
        money.action_post()
        self.assertEqual((request.state, request.decided_by), ('posted', self.finance))
        self.assertEqual(self.on_hand(lot), 0)
        self.assertNoLooseStock()
        self.assertEqual(money.cost, 200)
        self.assertEqual((self.balance(self.loss), self.balance(self.inventory) - stock), (200, -200))
        self.assertEqual(self.compared(), (200, 200, ['matched']))
        entry = self.losses()
        self.assertEqual((entry.amount, entry.wbs_id, entry.account_move_line_id.balance),
                         (200, self.release.demand_id.wbs_id, 200))
        self.assertEqual(entry.account_move_line_id.account_id, self.loss)
        self.assertEqual(self.release.with_user(self.finance).scrap_cost, 200)
        # A retry posts nothing. The rejection and the need for a replacement stay on record.
        posted = self.count('stock.move', 'account.move', 'jakh.project.control.entry')
        money.action_post()
        self.assertEqual(posted, self.count('stock.move', 'account.move', 'jakh.project.control.entry'))
        self.assertEqual((self.release.rejected, self.release.to_replace, self.release.cleared), (2, 2, 8))
        with self.assertRaises(UserError):
            self.checker.write(dict(evidence='Batch summary'))
            self.checker.action_release()
        for values in (dict(quantity=1), dict(charge='company'), dict(state='requested'), dict(note='Changed')):
            with self.assertRaises(AccessError), self.cr.savepoint():
                money.write(values)
        with self.assertRaises(AccessError), self.cr.savepoint():
            money.unlink()

    def test_company_can_bear_the_cost(self):
        _good, rejection = self.rejected_batch()
        request = self.ask(self.quality, kind='reject', inspection_id=rejection.id, quantity=1)
        self.assertEqual(request.quantity, 1)
        rest = self.ask(self.quality, kind='reject', inspection_id=rejection.id)
        self.assertEqual(rest.quantity, 1)
        money = request.with_user(self.finance)
        money.charge = 'company'
        money.action_post()
        self.assertEqual(self.balance(self.loss), 100)
        self.assertFalse(self.losses())
        self.assertEqual(self.compared(), (0, 0, []))
        refused = rest.with_user(self.finance)
        with self.assertRaises(UserError), self.cr.savepoint():
            refused.action_refuse()
        refused.decision_note = 'Try rework first'
        refused.action_refuse()
        self.assertEqual((refused.state, self.on_hand(rejection.lot_id)), ('refused', 1))

    def test_the_same_person_never_requests_and_posts(self):
        _good, rejection = self.rejected_batch()
        director = self.staff('director')
        request = self.ask(director, kind='reject', inspection_id=rejection.id)
        request.charge = 'project'
        with self.assertRaises(AccessError), self.cr.savepoint():
            request.action_post()
        with self.assertRaises(AccessError), self.cr.savepoint():
            request.with_user(self.quality).action_post()
        request.with_user(self.finance).action_post()
        self.assertEqual(request.state, 'posted')

    def test_a_scrap_location_without_a_loss_account_posts_nothing(self):
        _good, rejection = self.rejected_batch()
        self.env.company.scrap_location_id.valuation_account_id = False
        request = self.ask(self.quality, kind='reject', inspection_id=rejection.id).with_user(self.finance)
        request.charge = 'project'
        before = self.count('stock.move', 'account.move', 'jakh.project.control.entry')
        with self.assertRaises(UserError), self.cr.savepoint():
            request.action_post()
        self.assertEqual(before, self.count('stock.move', 'account.move', 'jakh.project.control.entry'))
        self.assertEqual((request.state, self.on_hand(rejection.lot_id)), ('requested', 2))

    def test_native_scrap_cannot_go_around_the_record(self):
        good, rejection = self.rejected_batch(spare=1)
        power = new_test_user(self.env, login='fab.stock', groups='stock.group_stock_manager,mrp.group_mrp_manager')
        moves = self.env['stock.move'].with_user(power)

        def place(lot):
            return self.quants.search([('lot_id', '=', lot.id), ('location_id.usage', '=', 'internal'), ('quantity', '>', 0)]).location_id.ensure_one()
        self.assertEqual(place(rejection.lot_id).jakh_quality_hold, 'quarantine')
        for lot, values in ((rejection.lot_id, dict()), (good, dict()), (self.heat, dict(production_id=self.order.id))):
            with self.subTest(lot=lot.name), self.assertRaises(UserError), self.cr.savepoint():
                moves.create(dict(values, product_id=lot.product_id.id, uom_id=lot.product_id.uom_id.id, quantity=1,
                                  lot_ids=[Command.set(lot.ids)], is_scrap=True, location_id=place(lot).id,
                                  location_dest_id=self.env.company.scrap_location_id.id)).action_scrap()
        with self.assertRaises(UserError), self.cr.savepoint():
            self.transfer(rejection.lot_id, 1)
        # A forged context is only text to the server.
        with self.assertRaises(UserError), self.cr.savepoint():
            moves.with_context(_fabrication_scrap=rejection.lot_id.id).create(dict(
                product_id=self.panel.id, uom_id=self.panel.uom_id.id, quantity=1, is_scrap=True,
                lot_ids=[Command.set(rejection.lot_id.ids)], location_id=place(rejection.lot_id).id,
                location_dest_id=self.env.company.scrap_location_id.id)).action_scrap()

    def test_a_spoiled_component_is_replaced_and_inspected_again(self):
        self.supply(22, 10)
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        for values in (dict(quantity=0), dict(quantity=-1), dict(quantity=99), dict(quantity=1, lot_id=False),
                       dict(quantity=1, product_id=self.panel.id, lot_id=False)):
            with self.subTest(values=values), self.assertRaises((AccessError, UserError)), self.cr.savepoint():
                self.ask(self.store, **dict(dict(kind='component', product_id=self.profile.id, lot_id=self.heat.id), **values))
        request = self.ask(self.production, kind='component', product_id=self.profile.id, lot_id=self.heat.id,
                           quantity=2, cause='cutting', note='Cut 40 mm short')
        self.assertTrue(self.release.checked_by)
        money = request.with_user(self.finance)
        money.charge = 'project'
        money.action_post()
        self.assertEqual((money.cost, self.balance(self.loss)), (60, 60))
        self.assertEqual(self.on_hand(self.heat), 20)
        self.assertNoLooseStock()
        # Reserved material changed, so its inspection is repeated. The first one stays on record.
        self.assertFalse(self.release.checked_by)
        self.assertEqual(self.release.check_log[0]['reference'], 'IN-01')
        lot = self.new_lot('PC-LOT-1')
        self.order.action_assign()
        with self.assertRaises(UserError), self.cr.savepoint():
            self.produce(self.order, lot, 10)
        self.checker.check_reference = 'IN-02'
        self.checker.action_check()
        self.evidence(self.checker)
        self.produce(self.order, lot, 10)
        self.assertEqual(self.release.with_user(self.finance).finished_value, 1000)
        self.assertEqual(self.release.with_user(self.finance).scrap_cost, 60)
        self.assertAlmostEqual(request.scrap_rate, 100 * 2 / 20, 2)

    def test_a_spoiled_component_without_lots_is_scrapped(self):
        self.supply(20, 11)
        request = self.ask(self.production, kind='component', product_id=self.fitting.id, lot_id=False,
                           quantity=1, cause='handling', note='Thread damaged')
        request.with_user(self.finance).charge = 'project'
        request.with_user(self.finance).action_post()
        self.assertEqual((request.with_user(self.finance).cost, self.balance(self.loss)), (10, 10))
        self.assertNoLooseStock()

    def test_a_spoiled_component_without_spare_stock_is_bought_again(self):
        self.supply(20, 10)
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        request = self.ask(self.store, kind='component', product_id=self.profile.id, lot_id=self.heat.id, quantity=2)
        money = request.with_user(self.finance)
        money.charge = 'company'
        money.action_post()
        self.assertEqual((self.on_hand(self.heat), request.sudo().move_id.move_line_ids.lot_id), (18, self.heat))
        self.assertNoLooseStock()
        buyer = request.with_user(self.manager)
        requisition = self.env['jakh.purchase.request'].browse(buyer.action_shortage()['res_id'])
        self.assertEqual((requisition.line_ids.product_id, requisition.line_ids.quantity), (self.profile, 2))
        self.assertEqual(buyer.action_shortage()['res_id'], requisition.id)
        self.checker.check_reference = 'IN-02'
        with self.assertRaises(UserError):
            self.checker.action_check()

    def test_waste_leaves_with_evidence_and_an_independent_close(self):
        _good, rejection = self.rejected_batch()
        request = self.ask(self.quality, kind='reject', inspection_id=rejection.id)
        waste = self.env['jakh.fabrication.waste']
        carrier = self.env['res.partner'].create(dict(name='Waste carrier', is_company=True))
        values = dict(project_id=self.project.id, stream='concrete', route='recycle', mass_kg=1440,
                      carrier_id=carrier.id, manifest='WTN-1', destination='Crushing yard')
        with self.assertRaises(UserError), self.cr.savepoint():
            waste.with_user(self.store).create(dict(values, scrap_ids=[Command.set(request.ids)]))
        money = request.with_user(self.finance)
        money.charge = 'project'
        money.action_post()
        for wrong in (dict(mass_kg=0), dict(mass_kg=-5), dict(stream='hazardous'), dict(state='closed')):
            with self.subTest(wrong=wrong), self.assertRaises((AccessError, UserError)), self.cr.savepoint():
                waste.with_user(self.store).create(dict(values, **wrong))
        for person in (self.finance, self.staff('technical_engineer')):
            with self.assertRaises(AccessError), self.cr.savepoint():
                waste.with_user(person).create(values)
        note = waste.with_user(self.store).create(dict(values, scrap_ids=[Command.set(request.ids)]))
        note.action_dispatch()
        with self.assertRaises(UserError), self.cr.savepoint():
            waste.with_user(self.production).create(dict(values, manifest='WTN-2', scrap_ids=[Command.set(request.ids)]))
        with self.assertRaises(UserError), self.cr.savepoint():
            waste.with_user(self.production).create(dict(values, manifest=' wtn-1 '))
        checker = note.with_user(self.quality)
        with self.assertRaises(UserError), self.cr.savepoint():
            checker.action_close()
        self.env['ir.attachment'].with_user(self.store).create(dict(
            name='Weighbridge.txt', raw=b'1440 kg', res_model=note._name, res_id=note.id))
        with self.assertRaises(AccessError), self.cr.savepoint():
            note.action_close()
        checker.action_close()
        self.assertEqual((note.state, note.closed_by, note.diverted_kg), ('closed', self.quality, 1440))
        for change in (dict(mass_kg=1), dict(scrap_ids=[Command.clear()])):
            with self.assertRaises(AccessError), self.cr.savepoint():
                note.write(change)
        # Hazardous waste needs a permit that is still valid on the day it leaves.
        today = fields.Date.context_today(note)
        oily = dict(values, stream='hazardous', route='treatment', manifest='WTN-H', permit='LIC-7', mass_kg=20)
        for until in (False, fields.Date.subtract(today, days=1)):
            with self.assertRaises(UserError), self.cr.savepoint():
                waste.with_user(self.store).create(dict(oily, permit_until=until)).action_dispatch()
        waste.with_user(self.store).create(dict(oily, permit_until=today)).action_dispatch()
        with Form(waste.with_user(self.store)) as form:
            form.stream = 'hazardous'
            form.route = 'treatment'
            form.carrier_id = carrier
            self.assertEqual((form.permit, form.permit_until), ('LIC-7', today))
            form.manifest, form.destination, form.mass_kg = 'WTN-H2', 'Treatment plant', 5
        landfill = waste.with_user(self.production).create(dict(values, manifest='WTN-3', route='landfill', mass_kg=60))
        self.assertEqual(landfill.diverted_kg, 0)
        # The transfer itself never touches stock, journals or project cost.
        self.assertEqual(self.balance(self.loss), 200)
        lost = self.env['jakh.quality.cost'].with_user(self.finance).search([('source_model', '=', request._name), ('source_id', '=', request.id)])
        self.assertEqual((lost.kind, lost.amount, lost.project_id), ('scrap', 200, self.project))
        for user in (self.store, self.quality, self.production, self.finance, self.staff('auditor')):
            Form(note.with_user(user))
            Form(request.with_user(user))
            Form(self.release.with_user(user))

    def test_evidence_is_fixed_once_decided(self):
        """The signed note a transfer was closed on cannot be swapped, renamed, moved or published later."""
        files, waste = self.env['ir.attachment'], self.env['jakh.fabrication.waste'].with_user(self.store)
        carrier = self.env['res.partner'].create(dict(name='Waste carrier', is_company=True))
        note, other = (waste.create(dict(
            project_id=self.project.id, stream='concrete', route='recycle', mass_kg=1440, carrier_id=carrier.id,
            manifest=name)) for name in ('WTN-1', 'WTN-2'))
        proof = files.with_user(self.store).create(dict(
            name='Weighbridge.txt', raw=b'1440 kg', res_model=note._name, res_id=note.id))
        proof.raw = b'1440 kg net'  # Still being prepared.
        note.action_dispatch()
        note.with_user(self.quality).action_close()
        _good, rejection = self.rejected_batch()
        request = self.ask(self.quality, kind='reject', inspection_id=rejection.id)
        photo = files.with_user(self.quality).create(dict(
            name='Crack.txt', raw=b'photo', res_model=request._name, res_id=request.id))
        money = request.with_user(self.finance)
        money.charge = 'company'
        money.action_post()
        for user, proof, spare in ((self.store, proof, other), (self.quality, proof, other), (self.quality, photo, other)):
            mine = proof.with_user(user)
            for name, change in (
                    ('content', lambda: mine.write(dict(raw=b'9 kg'))), ('name', lambda: mine.write(dict(name='Other.txt'))),
                    ('record', lambda: mine.write(dict(res_model=spare._name, res_id=spare.id))),
                    ('public', lambda: mine.write(dict(public=True))), ('delete', mine.unlink),
                    ('add', lambda: files.with_user(user).create(dict(
                        name='Late.txt', raw=b'x', res_model=mine.res_model, res_id=mine.res_id)))):
                with self.subTest(user=user.login, file=proof.name, change=name), \
                        self.assertRaises((AccessError, UserError)), self.cr.savepoint():
                    change()

    def test_scrap_sale_and_haulage_use_posted_accounting_lines(self):
        carrier = self.env['res.partner'].create(dict(name='Scrap buyer', is_company=True))
        note = self.env['jakh.fabrication.waste'].with_user(self.store).create(dict(
            project_id=self.project.id, stream='steel', route='sale', mass_kg=500, carrier_id=carrier.id, manifest='WTN-9'))
        income = self.env['account.account'].create(dict(code='RP907', name='Scrap sales', account_type='income_other'))
        journal = self.env['account.journal'].search([('type', '=', 'sale'), ('company_id', '=', self.env.company.id)], limit=1)
        invoice = self.env['account.move'].create(dict(
            move_type='out_invoice', partner_id=carrier.id, journal_id=journal.id, invoice_date=fields.Date.today(),
            invoice_line_ids=[Command.create(dict(name='Scrap steel', quantity=1, price_unit=750,
                                                  account_id=income.id, tax_ids=[Command.clear()]))]))
        line = invoice.invoice_line_ids
        money = note.with_user(self.finance)
        with self.assertRaises(UserError), self.cr.savepoint():
            money.sale_line_id = line
        invoice.partner_id.property_account_receivable_id = self.env['account.account'].search(
            [('code', '=', 'FAB901')], limit=1) or invoice.partner_id.property_account_receivable_id
        invoice.action_post()
        with self.assertRaises(AccessError), self.cr.savepoint():
            note.write(dict(sale_line_id=line.id))
        money.sale_line_id = line
        self.assertEqual(money.sale_amount, 750)
        other = self.env['jakh.fabrication.waste'].with_user(self.store).create(dict(
            project_id=self.project.id, stream='steel', route='sale', mass_kg=5, carrier_id=carrier.id, manifest='WTN-10'))
        with self.assertRaises(UserError), self.cr.savepoint():
            other.with_user(self.finance).sale_line_id = line

    def scrap_good_unit(self, lot, quantity=1):
        request = self.ask(self.store, kind='finished', lot_id=lot.id, quantity=quantity, cause='handling',
                           note='Dropped in the yard')
        money = request.with_user(self.finance)
        money.charge = 'project'
        money.action_post()
        return request

    def replace_unit(self, request, reference, name):
        """Ask, approve, check, make and pass one replacement."""
        again = self.ask_replacement(request)
        order = self.approve(again)
        self.check_components(again, 'IN-' + reference)
        lot = self.new_lot(name)
        self.produce(order, lot, again.quantity)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.transfer(lot, 1)
        self.evidence(again.with_user(self.inspector), 'MX-' + reference)
        self.decide(lot, 'pass', reference)
        return again, lot

    def test_a_damaged_good_unit_blocks_release_until_replaced(self):
        self.supply(24, 12)
        first, second = self.run_batch(8, 2)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.ask(self.store, kind='finished', lot_id=first.id, quantity=1)
        self.decide(first, 'pass', 'QC-1')
        self.decide(second, 'pass', 'QC-2')
        self.checker.evidence = 'Batch summary'
        self.assertEqual((self.release.cleared, self.release.to_replace), (10, 0))
        request = self.ask(self.store, kind='finished', lot_id=first.id, quantity=1, cause='handling')
        # A request alone changes nothing, and cannot order a replacement.
        self.assertEqual(self.release.cleared, 10)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.ask_replacement(request)
        request.with_user(self.finance).charge = 'project'
        request.with_user(self.finance).action_post()
        self.assertEqual((self.release.cleared, self.release.to_replace, self.release.pending), (9, 1, 0))
        with self.assertRaises(UserError):
            self.checker.action_release()
        self.assertEqual(self.checker.action_replacement()['context']['default_scrap_id'], request.id)
        _again, fresh = self.replace_unit(request, 'QC-3', 'PC-R1')
        with self.assertRaises(UserError), self.cr.savepoint():
            self.ask_replacement(request)
        self.assertEqual((self.release.cleared, self.release.to_replace, self.release.pending), (10, 0, 0))
        self.checker.action_release()
        self.accept_at_site(first | second | fresh)
        self.assertEqual(self.balance(self.loss), 100)
        self.assertEqual(self.release.with_user(self.finance).scrap_cost, 100)
        self.assertNoLooseStock()

    def test_a_unit_damaged_after_release_is_replaced_before_acceptance(self):
        self.supply(24, 12)
        lot, = self.run_batch(10)
        self.checker.evidence = 'Batch summary'
        self.decide(lot, 'pass', 'QC-1')
        self.checker.action_release()
        request = self.scrap_good_unit(lot)
        self.assertEqual((self.release.state, self.release.cleared, self.release.to_replace), ('released', 9, 1))
        with self.assertRaises(UserError), self.cr.savepoint():
            self.decide(lot, 'reject', 'QC-9')
        _again, fresh = self.replace_unit(request, 'QC-2', 'PC-R1')
        self.assertEqual((self.release.cleared, self.release.to_replace, self.release.pending), (10, 0, 0))
        self.accept_at_site(lot | fresh)
        # Accepted work is closed to further replacement.
        with self.assertRaises(UserError):
            self.checker.action_replacement()

    def test_a_batch_released_as_a_whole_counts_the_same(self):
        self.supply(24, 12)
        lot, = self.run_batch(10)
        self.checker.evidence = 'Batch summary'
        self.checker.action_release()
        self.assertEqual((self.release.cleared, self.release.pending), (10, 0))
        with self.assertRaises(UserError), self.cr.savepoint():
            self.decide(lot, 'pass', 'QC-0')
        request = self.scrap_good_unit(lot, 2)
        self.assertEqual((self.release.cleared, self.release.to_replace, self.release.pending), (8, 2, 0))
        self.replace_unit(request, 'QC-2', 'PC-R1')
        self.assertEqual((self.release.cleared, self.release.to_replace, self.release.pending), (10, 0, 0))

    def test_stock_below_the_workshop_location_keeps_its_lot(self):
        """Six bars in the rack and sixteen in the store. No location goes below zero."""
        rack = self.env['stock.location'].create(dict(name='Rack', usage='internal', location_id=self.stock.id))
        self.supply(16, 10)
        self.quants._update_available_quantity(self.profile, rack, 6, lot_id=self.heat)
        request = self.ask(self.store, kind='component', product_id=self.profile.id, lot_id=self.heat.id, quantity=18)
        money = request.with_user(self.finance)
        money.charge = 'company'
        money.action_post()
        self.assertEqual((money.cost, self.on_hand(self.heat)), (540, 4))
        self.assertEqual(set(request.sudo().move_id.move_line_ids.location_id.ids), {self.stock.id, rack.id})
        self.assertNoLooseStock()

    def test_zero_value_stock_needs_a_second_person_only(self):
        self.profile.standard_price = 0
        self.heat.standard_price = 0
        self.supply(22, 10)
        request = self.ask(self.production, kind='component', product_id=self.profile.id, lot_id=self.heat.id, quantity=1)
        self.assertFalse(request.needs_finance)
        with self.assertRaises(AccessError), self.cr.savepoint():
            request.action_post()
        request.with_user(self.store).action_post()
        self.assertEqual((request.state, request.with_user(self.finance).cost, self.on_hand(self.heat)), ('posted', 0, 21))
        self.assertFalse(self.losses())
        self.assertEqual(self.balance(self.loss), 0)

    def test_a_recalled_batch_is_disposed_by_quality(self):
        self.supply(20, 10)
        lot, = self.run_batch(10)
        self.checker.evidence = 'Batch summary'
        self.checker.action_release()
        hold = self.checker.env['jakh.fabrication.recall'].browse(self.checker.action_recall()['res_id'])
        hold.reference = 'RC-1'
        hold.action_apply()
        with self.assertRaises(UserError), self.cr.savepoint():
            self.ask(self.store, kind='finished', lot_id=lot.id, quantity=1)
        request = self.ask(self.quality, kind='finished', lot_id=lot.id, quantity=1)
        request.with_user(self.finance).charge = 'company'
        request.with_user(self.finance).action_post()
        self.assertEqual(self.on_hand(lot), 9)
        # The hold itself stays: nothing else may move, and no replacement starts under it.
        with self.assertRaises(UserError), self.cr.savepoint():
            self.transfer(lot, 1)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.ask_replacement(request)

    def open_form(self, user, action):
        """The dialog a button opens, filled and saved the way the browser does it."""
        self.assertEqual(action['type'], 'ir.actions.act_window')
        return Form(self.env[action['res_model']].with_user(user).with_context(**action['context']))

    def test_every_step_works_from_its_screen(self):
        self.supply(26, 13)
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        form = self.open_form(self.production, self.release.with_user(self.production).action_scrap())
        self.assertEqual((form.kind, form.release_id), ('component', self.release))
        form.product_id = self.profile
        form.lot_id = self.heat
        form.quantity = 1
        form.cause = 'cutting'
        form.note = 'Cut short'
        part = form.save()
        self.assertEqual((part.state, part.quantity, part.create_uid), ('requested', 1, self.production))
        with Form(part.with_user(self.finance)) as decision:
            decision.charge = 'project'
        part.with_user(self.finance).action_post()

        good, bad = self.run_again(8, 2)
        self.decide(good, 'pass', 'QC-1')
        rejection = self.decide(bad, 'reject', 'QC-2')
        form = self.open_form(self.quality, self.release.with_user(self.quality).action_scrap())
        self.assertEqual((form.kind, form.inspection_id, form.lot_id, form.quantity), ('reject', rejection, bad, 2))
        form.cause = 'workmanship'
        form.note = 'Honeycombing'
        reject = form.save()
        self.assertEqual((reject.kind, reject.quantity, reject.lot_id), ('reject', 2, bad))
        form = self.open_form(self.store, self.release.with_user(self.store).action_scrap())
        form.kind = 'finished'
        form.lot_id = good
        self.assertEqual((form.product_id, form.quantity), (self.panel, 8))
        form.quantity = 1
        form.cause = 'handling'
        form.note = 'Dropped'
        broken = form.save()
        for request in (reject, broken):
            with Form(request.with_user(self.finance)) as decision:
                decision.charge = 'company'
            request.with_user(self.finance).action_post()
        self.assertEqual((self.release.cleared, self.release.to_replace), (7, 3))

        for source in (rejection, broken):
            action = self.release.with_user(self.quality).action_replacement()
            form = self.open_form(self.quality, action)
            self.assertEqual(form.inspection_id if source == rejection else form.scrap_id, source)
            form.cause = 'workmanship'
            form.reason = 'Make again'
            self.assertEqual(form.save().quantity, source.quantity)
        self.assertEqual(self.release.to_replace, 0)

        form = Form(self.env['jakh.fabrication.waste'].with_user(self.store))
        form.stream = 'concrete'
        form.route = 'recycle'
        form.mass_kg = 1080
        form.project_id = self.project
        form.carrier_id = self.env['res.partner'].create(dict(name='Carrier', is_company=True))
        form.manifest = 'WTN-1'
        form.scrap_ids.add(reject)
        form.scrap_ids.add(broken)
        note = form.save()
        self.assertEqual((note.scrap_ids, note.diverted_kg), (reject | broken, 1080))
        with Form(note) as change:
            change.mass_kg = 1090
        self.assertEqual(note.mass_kg, 1090)
        note.action_dispatch()

    def run_again(self, *quantities):
        """Material was lost after the first check, so components are checked again before production."""
        self.checker.check_reference = 'IN-02'
        self.order.action_assign()
        self.checker.action_check()
        self.evidence(self.checker)
        order, lots = self.order, []
        for index, quantity in enumerate(quantities, 1):
            lots.append(self.new_lot('PC-LOT-%s' % index))
            order = self.produce(order, lots[-1], quantity, keep_open=index < len(quantities))
        return lots

    def test_material_entered_as_used_is_taken_back(self):
        """The bars are already on the saw. Losing one must not leave the order holding stock that is gone."""
        self.supply(20, 10)
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        self.evidence(self.checker)
        lot = self.new_lot('PC-LOT-1')
        self.order.write(dict(lot_producing_ids=[Command.set(lot.ids)], qty_producing=10))
        self.order._set_qty_producing()
        self.assertTrue(self.order.move_raw_ids.filtered('picked'))
        request = self.ask(self.production, kind='component', product_id=self.profile.id, lot_id=self.heat.id, quantity=1)
        money = request.with_user(self.finance)
        money.charge = 'project'
        money.action_post()
        self.assertNoLooseStock()
        self.assertEqual(self.order.qty_producing, 0)
        self.checker.check_reference = 'IN-02'
        with self.assertRaises(UserError), self.cr.savepoint():
            self.checker.action_check()
        self.quants._update_available_quantity(self.profile, self.stock, 1, lot_id=self.heat)
        self.order.action_assign()
        self.checker.action_check()
        self.produce(self.order, lot, 10)
        self.assertEqual(sum(self.order.move_raw_ids.filtered(lambda move: move.product_id == self.profile).mapped('quantity')), 20)
        self.assertEqual(self.on_hand(self.heat), 0)
        self.assertNoLooseStock()

    def test_material_picked_on_another_document_is_not_available(self):
        self.supply(24, 10)
        self.order.action_assign()
        other = self.env['stock.move'].create(dict(
            product_id=self.profile.id, product_uom_qty=4, uom_id=self.profile.uom_id.id, location_id=self.stock.id,
            location_dest_id=self.env['stock.location'].create(dict(name='Bench', usage='internal')).id))
        other._action_confirm()
        other._action_assign()
        request = self.ask(self.store, kind='component', product_id=self.profile.id, lot_id=self.heat.id, quantity=22)
        other.picked = True
        with self.assertRaises(UserError), self.cr.savepoint():
            self.ask(self.store, kind='component', product_id=self.profile.id, lot_id=self.heat.id, quantity=1)
        money = request.with_user(self.finance)
        money.charge = 'company'
        with self.assertRaises(UserError), self.cr.savepoint():
            money.action_post()
        self.assertEqual((request.state, self.on_hand(self.heat)), ('requested', 24))

    def test_scope(self):
        _good, rejection = self.rejected_batch()
        request = self.ask(self.quality, kind='reject', inspection_id=rejection.id)
        other = self.env_manager['project.project'].create(dict(
            name='Other project', company_id=self.env.company.id, user_id=self.manager.id, privacy_visibility='employees'))
        outside = self.staff('quality_hse', 'quality.out', project_scope='assigned', project_ids=[Command.set(other.ids)])
        note = self.env['jakh.fabrication.waste'].with_user(self.store).create(dict(
            project_id=self.project.id, stream='general', route='landfill', mass_kg=10, manifest='WTN-1',
            carrier_id=self.env['res.partner'].create(dict(name='Carrier')).id))
        self.assertFalse(self.scraps.with_user(outside).search([('id', '=', request.id)]))
        self.assertFalse(note.with_user(outside).search([('id', '=', note.id)]))
        for row in (request, note):
            with self.assertRaises(AccessError):
                row.with_user(outside).read(['state'])
        for code in ('hr_manager', 'ap_clerk', 'document_controller'):
            with self.assertRaises(AccessError):
                request.with_user(self.staff(code)).read(['state'])
        for person in (self.quality, self.store, self.production):
            with self.assertRaises(AccessError):
                request.with_user(person).read(['estimate'])


@tagged('post_install', '-at_install', 'jakh')
class TestScrapArabic(TestScrap):
    language = 'ar_001'
    allow_inherited_tests_method = True
