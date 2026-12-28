"""Lots split, numbered and joined before they are judged."""
from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from .test_reversal import LossCase


class RelabelCase(LossCase):

    def draft(self, kind='split', user=None, **values):
        return self.env['jakh.fabrication.relabel'].with_user(user or self.inspector).create(dict(dict(
            release_id=self.release.id, kind=kind, reason='One panel is chipped', reference='TAG-1'), **values))

    def split(self, lot, parts, **values):
        row = self.draft(lot_id=lot.id, line_ids=[Command.create(dict(name=name, quantity=quantity)) for name, quantity in parts], **values)
        row.action_post()
        self.assertEqual(row.state, 'done')
        return row.line_ids.lot_id

    def join(self, lots, name, **values):
        row = self.draft('merge', lot_ids=[Command.set(lots.ids)], new_name=name, **values)
        row.action_post()
        return row.line_ids.lot_id

    def lots_now(self):
        self.env.invalidate_all()
        return {lot.name: quantity for lot, quantity in self.release.sudo()._current_lots().items()}


@tagged('post_install', '-at_install', 'jakh')
class TestRelabel(RelabelCase):

    def test_one_bad_unit_does_not_decide_the_lot(self):
        self.supply(20, 10)
        lot, = self.run_batch(10)
        self.time_passes()
        before = self.count('jakh.project.control.entry', 'jakh.fabrication.loss')
        self.assertEqual(self.checker.action_relabel()['context']['default_lot_id'], lot.id)
        bad = self.split(lot, [('PC-CHIP', 1)])
        self.assertEqual(self.lots_now(), {'PC-LOT-1': 9, 'PC-CHIP': 1})
        self.assertEqual(self.release.output_lots, lot | bad)
        self.assertEqual((self.release.completed, self.release.pending, self.books.finished_value), (10, 10, 1000))
        self.assertEqual(before, self.count(*before))
        self.assertEqual((self.panel.sudo().total_value, self.panel.sudo().standard_price), (1000, 100))
        self.agree()
        self.check('finished', 1000, 1000)
        # Both numbers stay on hold until each is judged on its own quantity.
        lines = self.env['stock.move.line'].sudo()
        self.assertEqual(lines._held_fabrication_lots(lot | bad), set((lot | bad).ids))
        self.assertEqual(self.decide(lot, 'pass', 'QC-1').quantity, 9)
        self.assertEqual(self.decide(bad, 'reject', 'NCR-1').quantity, 1)
        self.assertEqual((self.release.cleared, self.release.rejected, self.release.pending, self.release.to_replace), (9, 1, 0, 1))
        self.refuse(lambda: self.split(lot, [('PC-LATE', 1)]))  # Judged lots keep their number.
        # The trace runs from the new number to the steel it was cast with.
        output = lines.search([('lot_id', '=', bad.id), ('move_id.production_id', '!=', False)])
        self.assertEqual(output.consume_line_ids.lot_id, lot)
        html = self.env_manager['ir.actions.report'].with_context(force_report_rendering=True)._render_qweb_html(
            'jakh_manufacturing.print_batch', self.release.ids)[0].decode()
        self.assertIn('PC-CHIP', html)

        # A replacement lot is split too, and stays on hold after the release of the rest.
        request = self.ask_replacement(self.release.inspections.filtered(lambda row: row.result == 'reject'))
        order = self.approve(request)
        self.supply(2, 1)
        self.check_components(request)
        self.evidence(request.with_user(self.inspector), 'MX-R')
        spare = self.new_lot('PC-SPARE')
        self.produce(order, spare, 1)
        self.time_passes()
        named = self.split(spare, [('PC-SPARE-A', 1)])
        self.assertEqual((request.output_lots, self.lots_now()), (named, {'PC-LOT-1': 9, 'PC-CHIP': 1, 'PC-SPARE-A': 1}))
        self.assertEqual(lines._held_fabrication_lots(named), {named.id})
        self.decide(named, 'pass', 'QC-2')
        self.checker.evidence = 'Batch summary'
        self.checker.action_release()
        self.assertEqual((self.release.state, self.release.cleared), ('released', 10))
        self.accept_at_site(lot | named)
        self.assertEqual(self.project_ledger(), 1000)

    def test_a_replacement_lot_stays_held_after_release(self):
        """The batch is released, then a good unit is lost. Its replacement is renumbered before it is judged."""
        self.supply(20, 10)
        lots = self.make_and_release()
        scrap = self.env['jakh.fabrication.scrap'].with_user(self.inspector).create(dict(
            release_id=self.release.id, kind='finished', lot_id=lots.id, product_id=self.panel.id, quantity=1,
            cause='handling', note='Dropped in the yard'))
        money = scrap.with_user(self.finance)
        money.charge = 'company'
        self.time_passes()
        money.action_post()
        request = self.ask_replacement(scrap)
        order = self.approve(request)
        self.supply(2, 1)
        self.check_components(request)
        self.evidence(request.with_user(self.inspector), 'MX-R')
        spare = self.new_lot('PC-SPARE')
        self.produce(order, spare, 1)
        self.time_passes()
        self.assertEqual(self.release.sudo()._undecided_lots(), spare)
        named = self.split(spare, [('PC-SPARE-A', 1)])
        self.assertEqual(self.env['stock.move.line'].sudo()._held_fabrication_lots(named | lots), {named.id})
        self.decide(named, 'pass', 'QC-2')
        self.assertFalse(self.env['stock.move.line'].sudo()._held_fabrication_lots(named | lots))
        self.assertEqual(self.release.cleared, 10)
        self.accept_at_site(lots | named)

    def test_every_unit_gets_a_number(self):
        self.supply(20, 10)
        lot, = self.run_batch(10)
        self.time_passes()
        row = self.draft(lot_id=lot.id)
        row.action_number_units()
        self.assertEqual(row.line_ids.mapped('name')[:2] + row.line_ids.mapped('name')[-1:], ['PC-LOT-1-01', 'PC-LOT-1-02', 'PC-LOT-1-10'])
        row.action_post()
        self.assertTrue(row.action_post())
        self.assertEqual(len(row.line_ids.lot_id), 10)
        self.assertEqual((len(self.release.output_lots), self.release.completed), (10, 10))
        self.assertFalse(self.release.sudo()._units_on_hand(lot))
        self.agree()
        # Two units travel as one set, and the rest are judged one by one.
        self.time_passes()
        pair = self.join(row.line_ids.lot_id[:2], 'PC-SET')
        self.assertEqual(self.lots_now()['PC-SET'], 2)
        self.agree()
        for index, unit in enumerate(self.release.output_lots.sorted('name'), 1):
            self.decide(unit, 'pass', 'QC-%s' % index)
        self.assertEqual((self.release.cleared, self.release.pending), (10, 0))
        self.checker.evidence = 'Batch summary'
        self.checker.action_release()
        self.accept_at_site(self.release.output_lots)
        self.assertIn(pair, self.release.installations.lot_ids)
        self.assertEqual(self.project_ledger(), 1000)

    def test_refusals(self):
        self.supply(20, 10)
        first, second = self.run_batch(6, 4)
        self.time_passes()
        chip = [Command.create(dict(name='PC-CHIP', quantity=1))]
        for user in (self.manager, self.operator, self.finance, self.receiver):
            self.refuse(lambda user=user: self.draft(user=user, lot_id=first.id, line_ids=chip), AccessError)
        self.refuse(lambda: self.draft(lot_id=first.id, line_ids=chip, state='done'), AccessError)

        def post(**values):
            return lambda: self.draft(**values).action_post()

        def named(*parts):
            return [Command.create(dict(name=name, quantity=quantity)) for name, quantity in parts]
        for lines in ([], named(('A', 0)), named(('A', -1)), named(('A', 7)), named(('A', 4), ('B', 3)), named(('A', 1), ('A', 1)),
                      named(('PC-LOT-2', 1)), named((' ', 1))):
            self.refuse(post(lot_id=first.id, line_ids=lines))
        self.refuse(post(lot_id=self.heat.id, line_ids=chip))
        self.refuse(post(lot_id=first.id, line_ids=chip, reference=' '))
        self.refuse(post(lot_id=first.id, line_ids=chip, reason=' '))
        self.refuse(post(kind='merge', lot_ids=[Command.set(first.ids)], new_name='PC-ONE'))
        self.refuse(post(kind='merge', lot_ids=[Command.set((first | second).ids)], new_name=''))
        # A request that waits for the lot comes first.
        request = self.ask_reversal(self.order)
        self.refuse(post(lot_id=first.id, line_ids=chip))
        money = request.with_user(self.finance)
        money.decision_note = 'Not needed'
        money.action_refuse()
        row = self.draft(lot_id=first.id, line_ids=chip)
        self.refuse(lambda: row.with_user(self.manager).action_post(), AccessError)
        row.action_post()
        for change in (dict(state='draft'), dict(reference='TAG-2'), dict(line_ids=[Command.clear()]), dict(release_id=False)):
            self.refuse(lambda change=change: row.write(change), AccessError)
        self.refuse(row.unlink, AccessError)
        self.refuse(lambda: row.line_ids.write(dict(quantity=3)), AccessError)
        self.refuse(row.action_cancel)
        # Orders and lots of a relabelling cannot be made or edited from outside.
        order = row.sudo().production_id
        maker = self.env['mrp.production'].with_user(self.approver)
        self.refuse(lambda: maker.create(dict(product_id=self.panel.id, product_qty=1, fabrication_relabel_id=row.id)), AccessError)
        self.refuse(lambda: order.with_user(self.approver).action_reset_to_progress())
        self.refuse(lambda: row.line_ids.lot_id.sudo().write(dict(name='PC-OTHER')))
        # Units with new numbers cannot be reversed as if nothing had happened.
        self.assertNotIn(order, self.release.sudo()._reversible_orders())
        self.refuse(lambda: self.ask_reversal(self.order))
        draft = self.draft(lot_id=second.id, line_ids=named(('PC-Z', 1)))
        draft.action_cancel()
        self.refuse(draft.action_post)

    def test_new_lots_keep_their_revision_and_evidence(self):
        """A lot built on the first revision is split after the change. It is still judged on that revision."""
        self.supply(20, 10)
        first, _rest = self.run_batch(6, 4)[:1], None
        lot = first[0]
        self.time_passes()
        self.checker.env['jakh.fabrication.lot'].create(dict(
            release_id=self.release.id, lot_id=lot.id, mix_batch='MX-9', mould='M-2', strength_ref='LAB-9', lift_ref='LFT-9',
            cast_at=self.checker.cast_at, cure_at=self.checker.cure_at, process_ref='QA-9'))
        new = self.split(lot, [('PC-A', 2)])
        records = self.release.lot_records
        self.assertEqual(records.filtered(lambda row: row.lot_id == new).mix_batch, 'MX-9')
        self.assertEqual(records.mapped('bom_id'), self.bom)
        # A lot with its own evidence is not joined with others.
        self.refuse(lambda: self.join(lot | new, 'PC-B'))
        self.decide(new, 'pass', 'QC-1')
        self.assertEqual(self.release.cleared, 2)

    def test_the_screen_guides_the_split(self):
        self.supply(20, 10)
        lot, = self.run_batch(10)
        action = self.checker.action_relabel()
        with Form(self.env['jakh.fabrication.relabel'].with_user(self.inspector).with_context(**action['context'])) as form:
            self.assertEqual((form.lot_id, form.free), (lot, 10))
            form.reason = 'Chipped corner'
            form.reference = 'TAG-7'
            with form.line_ids.new() as line:
                line.name, line.quantity = 'PC-X', 1
        form.record.action_post()
        self.assertEqual(self.lots_now(), {'PC-LOT-1': 9, 'PC-X': 1})


@tagged('post_install', '-at_install', 'jakh')
class TestRelabelArabic(TestRelabel):
    language = 'ar_001'
    allow_inherited_tests_method = True
