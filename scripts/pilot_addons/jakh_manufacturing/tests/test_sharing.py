"""Units and components that one project's batch gives to another's."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from .test_designations import DesignationCase
from .test_reversal import LossCase


class SharingCase(LossCase, DesignationCase):

    def setUp(self):
        super().setUp()
        self.first = self.release
        self.second = self.new_batch('Second tower', 4)

    def new_batch(self, name, quantity, **values):
        """A second project with its own contract, drawing and request, for the same panel."""
        manager, first = self.env_manager, self.first
        project = manager['project.project'].create(dict(
            name=name, company_id=self.env.company.id, user_id=self.manager.id, privacy_visibility='employees'))
        wbs = manager['jakh.wbs'].create(dict(name='Panels', code='FAB', project_id=project.id, budget_amount=1000))
        wbs.action_release()
        place = manager['jakh.project.location'].create(dict(name='Core', code='Core', project_id=project.id))
        contract = self.boq.contract_id.with_user(self.manager)
        contract = manager['jakh.project.contract'].create(dict(
            name=name, project_id=project.id, partner_id=contract.partner_id.id, journal_id=contract.journal_id.id,
            income_account_id=contract.income_account_id.id, line_ids=[Command.create(dict(
                code='P', name='Panels', wbs_id=wbs.id, quantity=quantity, unit_price=200, uom_id=self.panel.uom_id.id))]))
        contract.action_activate()
        plan = manager['jakh.boq.location.budget'].create(dict(
            contract_line_id=contract.line_ids.id, reason='One building', line_ids=[Command.create(dict(
                location_id=place.id, quantity=quantity, budget_amount=100 * quantity))]))
        plan.action_submit()
        plan.action_approve()
        document = manager['jakh.document'].create(dict(
            name=name, code='PC-201', project_id=project.id, wbs_id=wbs.id, kind='drawing'))
        revision = manager['jakh.document.revision'].create(dict(
            name='R1', document_id=document.id, summary='Synthetic panel', due_date=fields.Date.today(),
            reviewer_id=self.approver.id, issued_for_construction=True))
        manager['ir.attachment'].create(dict(name='P.txt', raw=b'Panel', res_model=revision._name, res_id=revision.id))
        revision.action_submit()
        revision.with_user(self.approver).action_approve()
        return manager['jakh.fabrication.release'].create(dict(dict(
            demand_id=plan.action_fabrication_demand()['res_id'], consumption_id=self.site.id, bom_id=first.bom_id.id,
            revision_id=revision.id, specification='C40', mark='T2', trade='precast', depth_mm=150, width_mm=1000,
            height_mm=2000), **values))

    def work_on(self, release):
        self.release = release.with_user(self.manager)
        self.approved, self.checker = release.with_user(self.approver), release.with_user(self.inspector)
        self.books, self.project = release.with_user(self.finance), release.sudo().project_id.with_user(self.manager)
        self.analytic = self.project.sudo().account_id
        self.order = release.sudo().production_id.with_user(self.approver)

    def start(self):
        self.release.action_submit()
        self.approved.action_approve()
        self.work_on(self.release)
        return self.order

    def make(self, order, name, quantity):
        """Check the components and finish one order of the batch in work."""
        order.action_assign()
        self.checker.check_reference = 'IN-' + name
        self.checker.action_check()
        self.evidence(self.checker, 'MX-' + name)
        lot = self.new_lot(name)
        self.produce(order, lot, quantity)
        return lot

    def finish(self, lot):
        self.checker.evidence = 'Batch summary'
        self.decide(lot, 'pass', 'QC-' + lot.name)
        self.checker.action_release()

    def ask(self, lot=False, quantity=2, user=None, batch=None, **values):
        return self.env['jakh.fabrication.transfer'].with_user(user or self.manager).create(dict(dict(
            release_id=(batch or self.second).id, kind='units', lot_id=lot and lot.id, quantity=quantity,
            reason='Second tower is ahead'), **values))

    def share(self, *args, check=True, **values):
        request = self.ask(*args, **values)
        request.with_user(self.approver).action_approve()
        if check and request.kind == 'units':
            inspected = request.with_user(self.inspector)
            inspected.check_reference = 'RCV-1'
            inspected.action_check()
        return request

    def replace(self, source, name, quantity):
        action = self.checker.action_replacement()
        values = {key[8:]: value for key, value in action['context'].items() if key.startswith('default_')}
        self.assertEqual(values['transfer_id'], source.id)
        request = self.env['jakh.fabrication.replacement'].with_user(self.inspector).create(values)
        order = self.approve(request)
        self.assertEqual(order.product_qty, quantity)
        self.buy(self.profile, 2 * quantity, 30)
        self.buy(self.fitting, quantity, 10)
        self.check_components(request)
        self.evidence(request.with_user(self.inspector), 'MX-' + name)
        lot = self.new_lot(name)
        self.produce(order, lot, quantity)
        self.decide(lot, 'pass', 'QC-' + name)
        return lot


@tagged('post_install', '-at_install', 'jakh')
class TestSharing(SharingCase):
    late = True

    def test_finished_units_move_to_another_project(self):
        self.supply(20, 10)
        lots = self.make_and_release()
        lot = lots[:1]
        self.assertEqual((self.second.remaining, self.first.sudo()._lot_free(lot)), (4, 10))
        action = self.second.action_share()
        self.assertEqual(action['context']['default_kind'], 'units')
        form = self.env['jakh.fabrication.transfer'].with_user(self.manager).with_context(**action['context']).new(dict(lot_id=lot.id))
        form._fill_from_lot()
        self.assertEqual((form.source_id._origin, form.product_id._origin, form.quantity), (self.first, self.panel, 4))
        self.assertEqual((form.choice_lots._origin, form.choice_sources._origin), (lot, self.first))

        request = self.ask(lot)
        self.assertEqual((request.source_id, request.state), (self.first, 'requested'))
        self.assertEqual((self.second.remaining, self.first.to_replace), (4, 0))
        self.assertEqual(self.first.sudo()._lot_free(lot), 8)
        self.refuse(self.release.with_user(self.manager).browse(self.second.id).action_submit)
        self.refuse(request.with_user(self.manager).action_approve, AccessError)
        self.refuse(request.with_user(self.inspector).action_approve, AccessError)
        before = self.count('stock.move', 'account.move', 'jakh.project.control.entry')
        request.with_user(self.approver).action_approve()
        self.assertTrue(request.with_user(self.approver).action_approve())
        self.assertEqual(before, self.count(*before))  # Sharing moves no stock and no money.
        self.assertEqual((self.second.remaining, self.second.received_units, self.second.cleared), (2, 2, 0))
        self.assertEqual((self.first.given_units, self.first.to_replace, self.first.cleared), (2, 2, 8))
        self.refuse(request.with_user(self.approver).action_check, AccessError)
        inspected = request.with_user(self.inspector)
        self.refuse(inspected.action_check)
        inspected.check_reference = 'RCV-1'
        inspected.action_check()
        self.assertEqual((self.second.cleared, self.second.pending), (2, 2))

        # The second batch makes only the balance and sends both lots to its own site.
        self.work_on(self.second)
        self.assertEqual(self.start().product_qty, 2)
        self.buy(self.profile, 4, 30)
        self.buy(self.fitting, 2, 10)
        fresh = self.make(self.order, 'PC-T2', 2)
        self.finish(fresh)
        self.assertEqual((self.release.state, self.release.cleared, self.release.pending), ('released', 4, 0))
        self.accept_at_site(lot | fresh)
        moves = self.release.sudo().issues.picking_ids.move_ids.move_line_ids
        self.assertEqual({line.lot_id: line.quantity for line in moves}, {lot: 2, fresh: 2})
        self.assertEqual(self.project_ledger(), 400)
        self.check('site', 400, 400, 400, 400)

        # The first batch owes itself two units before its own site is complete.
        self.work_on(self.first)
        self.assertEqual(self.project_ledger(), 0)
        again = self.replace(request, 'PC-RP', 2)
        self.assertEqual((self.first.to_replace, self.first.cleared), (0, 10))
        self.accept_at_site(lot | again)
        self.assertEqual(self.project_ledger(), 1000)
        self.check('site', 1000, 1000, 1000, 1000)
        self.assertEqual((self.first.sudo().waiting_value, self.second.sudo().waiting_value), (0, 0))

    def test_a_batch_can_take_every_unit(self):
        self.supply(20, 10)
        lot = self.make_and_release()[:1]
        self.share(lot, 4)
        self.assertEqual(self.second.remaining, 0)
        self.work_on(self.second)
        self.release.action_submit()
        action = self.approved.action_approve()
        self.assertEqual((action['res_model'], action['res_id']), (self.second._name, self.second.id))
        self.assertFalse(self.second.production_id)
        self.refuse(self.checker.action_release)
        self.checker.evidence = 'Receiving inspection RCV-1'
        self.checker.action_release()
        self.assertEqual((self.second.state, self.second.cleared, self.second.pending), ('released', 4, 0))
        self.accept_at_site(lot)
        self.assertEqual(self.project_ledger(), 400)
        self.check('site', 400, 400, 400, 400)

    def test_units_can_be_given_back(self):
        self.supply(20, 10)
        lot = self.make_and_release()[:1]
        request = self.share(lot, 4)
        self.work_on(self.second)
        self.release.action_submit()
        self.approved.action_approve()
        self.refuse(request.with_user(self.inspector).action_return, AccessError)
        request.with_user(self.approver).action_return()
        self.assertEqual((request.state, self.first.to_replace, self.first.cleared, self.second.remaining), ('returned', 0, 10, 4))
        self.work_on(self.second)
        self.assertEqual((self.order.product_qty, self.order.state), (4, 'confirmed'))
        self.buy(self.profile, 8, 30)
        self.buy(self.fitting, 4, 10)
        self.finish(self.make(self.order, 'PC-T2', 4))
        self.assertEqual((self.second.state, self.second.cleared), ('released', 4))
        self.refuse(request.with_user(self.approver).action_return)

    def test_only_suitable_units_are_shared(self):
        self.supply(20, 10)
        good, waiting = self.run_batch(6, 4)
        self.decide(good, 'pass', 'QC-1')
        self.refuse(lambda: self.ask(good))  # The batch is not released yet.
        self.decide(waiting, 'pass', 'QC-2')
        self.checker.evidence = 'Batch summary'
        self.checker.action_release()
        for quantity in (0, -1, 7, float('nan')):
            self.refuse(lambda quantity=quantity: self.ask(good, quantity), Exception)
        self.refuse(lambda: self.ask(good, 5))  # More than the batch needs.
        self.refuse(lambda: self.ask(good, reason=' '))
        self.refuse(lambda: self.ask(good, batch=self.first))
        self.refuse(lambda: self.ask(good, user=self.receiver), AccessError)
        self.refuse(lambda: self.ask(good, state='approved'), AccessError)
        other = self.new_batch('Third tower', 4, height_mm=2500)
        self.refuse(lambda: self.ask(good, batch=other))
        self.second.write(dict(bom_id=self.next_bom().id))
        self.refuse(lambda: self.ask(good))
        self.second.write(dict(bom_id=self.bom.id))
        request = self.ask(good, 3)
        self.refuse(lambda: self.ask(waiting, 2))  # Three are already asked for.
        for change in (dict(quantity=1), dict(state='approved'), dict(source_id=self.second.id)):
            self.refuse(lambda change=change: request.write(change), AccessError)
        self.refuse(request.unlink, AccessError)
        # Refusing needs a reason. The units are then free again.
        manager = request.with_user(self.approver)
        self.refuse(manager.action_refuse)
        manager.decision_note = 'First tower comes first'
        manager.action_refuse()
        self.assertEqual((request.state, self.first.sudo()._lot_free(good)), ('refused', 6))
        self.refuse(manager.action_approve)
        # A recall of the batch that made them stops them everywhere.
        self.share(good, 3)
        self.env['jakh.fabrication.recall'].with_user(self.inspector).create(dict(
            release_id=self.first.id, sequence=0, lifting=False, reference='RC-1')).action_apply()
        self.assertTrue(self.first.recalled)
        self.assertEqual(self.env['stock.move.line'].sudo()._held_fabrication_lots(good), {good.id})
        self.refuse(lambda: self.ask(waiting, 1))

    def test_a_private_project_keeps_its_stock(self):
        self.supply(20, 10)
        lot = self.make_and_release()[:1]
        outsider = self.staff('production_manager', 'fab.second', project_scope='assigned',
                              project_ids=[Command.set(self.second.sudo().project_id.ids)])
        self.assertTrue(self.second.with_user(outsider).has_access('read'))
        self.assertFalse(self.first.with_user(outsider).has_access('read'))
        form = self.env['jakh.fabrication.transfer'].with_user(outsider).with_context(
            default_release_id=self.second.id, default_kind='units').new({})
        self.assertFalse(form.choice_lots or form.choice_sources)
        self.refuse(lambda: self.ask(lot, user=outsider), AccessError)
        # The project that receives sees the request, but not the other batch.
        request = self.ask(lot)
        self.assertTrue(request.with_user(outsider).has_access('read'))
        self.env.invalidate_all()
        seen = request.with_user(outsider)
        self.assertFalse(seen.source_id.has_access('read'))
        self.refuse(lambda: seen.source_id.read(['mark']), AccessError)
        self.refuse(request.with_user(outsider).action_approve, AccessError)
        self.assertEqual(request.state, 'requested')

    def test_components_stay_with_the_batch_that_bought_them(self):
        """Twenty profiles bought for the first batch. The second cannot reserve them unless two managers agree."""
        def reserved(order):
            order.invalidate_recordset()
            return sum(order.move_raw_ids.filtered(lambda move: move.product_id == self.profile).mapped('quantity'))
        self.buy(self.fitting, 14, 10)
        purchase = self.env_manager['jakh.purchase.request'].browse(self.release.action_shortage()['res_id'])
        self.receive(purchase)
        self.time_passes()
        moved = self.quants.search([('product_id', '=', self.profile.id), ('location_id.usage', '=', 'internal')])
        self.assertEqual(sum(moved.mapped('quantity')), 20)
        self.order.do_unreserve()
        self.work_on(self.second)
        order = self.start()
        order.action_assign()
        self.assertEqual(reserved(order), 0)
        self.assertEqual(self.first.sudo()._component_right(self.profile), 20)
        self.assertEqual(self.second.sudo()._kept_for_others(self.profile), 20)
        # Stock that nobody bought for a batch is free for all.
        self.buy(self.profile, 3, 30)
        order.action_assign()
        self.assertEqual(reserved(order), 3)
        self.refuse(lambda: self.ask(kind='component', product_id=self.profile.id, source_id=self.first.id, quantity=9, lot_id=False))
        request = self.ask(kind='component', product_id=self.profile.id, source_id=self.first.id, quantity=5, lot_id=False)
        self.refuse(request.with_user(self.manager).action_approve, AccessError)
        request.with_user(self.approver).action_approve()
        self.assertEqual((self.first.sudo()._component_right(self.profile), self.second.sudo()._component_right(self.profile)), (15, 5))
        order.action_assign()
        self.assertEqual(reserved(order), 8)
        self.refuse(lambda: self.ask(kind='component', product_id=self.profile.id, source_id=self.first.id, quantity=1, lot_id=False))
        self.finish(self.make(order, 'PC-T2', 4))
        self.accept_at_site(self.second.output_lots)
        self.assertEqual(self.project_ledger(), 400)

        # The first batch buys what it lent, and nothing more.
        self.work_on(self.first)
        again = self.env_manager['jakh.purchase.request'].browse(request.with_user(self.manager).action_shortage()['res_id'])
        self.assertEqual({line.product_id: line.quantity for line in again.line_ids}, {self.profile: 5})
        self.assertEqual(request.with_user(self.manager).action_shortage()['res_id'], again.id)
        self.refuse(lambda: self.make(self.order, 'PC-T1', 10))
        self.receive(again)
        self.time_passes()
        self.finish(self.make(self.order, 'PC-T1', 10))
        self.assertEqual(self.first.state, 'released')

    def test_lending_reserved_components_repeats_the_check(self):
        self.supply(20, 14)
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        self.work_on(self.second)
        order = self.start()
        order.action_assign()
        # General stock belongs to nobody. The first batch holds it only by reservation.
        self.refuse(lambda: self.ask(kind='component', product_id=self.profile.id, source_id=self.first.id, quantity=2, lot_id=False))
        self.assertTrue(self.first.checked_by)


@tagged('post_install', '-at_install', 'jakh')
class TestKeptStock(SharingCase):
    """The company keeps stock for the project it was bought for."""

    def setUp(self):
        super().setUp()
        self.env.company.jakh_keep_project_stock = True

    def kept(self, batch, product):
        self.env.invalidate_all()
        return sum(self.env['jakh.project.stock'].search([
            ('project_id', '=', batch.sudo().project_id.id), ('product_id', '=', product.id)]).mapped('quantity'))

    def reserved(self, order):
        return sum(order.sudo().move_raw_ids.filtered(lambda move: move.product_id == self.profile).mapped('quantity'))

    def test_the_workshop_respects_it(self):
        self.buy(self.fitting, 14, 10)
        self.receive(self.env_manager['jakh.purchase.request'].browse(self.release.action_shortage()['res_id']))
        self.assertEqual((self.kept(self.first, self.profile), self.kept(self.second, self.profile)), (20, 0))
        self.work_on(self.second)
        order = self.start()
        order.action_assign()
        self.assertEqual(self.reserved(order), 0)
        # An order outside every project cannot take it either.
        loose = self.env['mrp.production'].create(dict(product_id=self.panel.id, bom_id=self.bom.id, product_qty=1))
        loose.move_raw_ids.filtered(lambda move: move.product_id == self.profile)._action_confirm()
        self.assertFalse(sum(loose.move_raw_ids.filtered(lambda move: move.product_id == self.profile).mapped('quantity')))
        self.assertFalse(loose.project_id)
        # A loan that two managers agreed releases it, and names the lots.
        request = self.ask(kind='component', product_id=self.profile.id, source_id=self.first.id, quantity=8, lot_id=False)
        request.with_user(self.approver).action_approve()
        release = self.env['jakh.project.stock.release'].search([('product_id', '=', self.profile.id)])
        self.assertEqual((release.state, release.quantity, bool(release.lot_id), release.approved_by, release.submitted_by),
                         ('approved', 8, True, self.approver, self.manager))
        self.assertEqual((self.kept(self.first, self.profile), self.kept(self.second, self.profile)), (12, 8))
        order.action_assign()
        self.assertEqual(self.reserved(order), 8)
        self.finish(self.make(order, 'PC-T2', 4))
        self.assertEqual((self.kept(self.first, self.profile), self.kept(self.second, self.profile)), (12, 0))
        self.accept_at_site(self.second.output_lots)


@tagged('post_install', '-at_install', 'jakh')
class TestSharingArabic(TestSharing):
    language = 'ar_001'
    allow_inherited_tests_method = True
