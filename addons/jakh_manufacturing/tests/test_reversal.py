"""Cost that made nothing: repairs and reversed production. Finance decides who bears it."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from .test_finance import FinanceCase
from .test_rework import ReworkCase


class LossCase(FinanceCase, ReworkCase):
    late = False

    def stock_up(self, profiles=20, fittings=10):
        """Odoo books purchased stock with the supplier's bill, so a test that compares whole accounts needs one."""
        orders = super().stock_up(profiles, fittings)
        if not self.late:
            for order in orders:
                self.bill(order, order.order_line.price_unit)
        return orders

    def agree(self, *others, waiting=0):
        """Whole accounts against whole stock and project records. A loss waits in the clearing account."""
        stock = self.stock_value() + sum(product.total_value for product in others)
        self.assertAlmostEqual(self.ledger(self.inventory), stock, 2)
        self.assertAlmostEqual(self.ledger(self.clearing), waiting, 2)
        self.assertAlmostEqual(self.project_ledger(), self.project_analytic(), 2)
        found = {kind: row.status for kind, row in self.costs().items()}
        self.assertEqual(found.pop('loss_open', None), 'charge' if waiting else None)
        self.assertEqual(set(found.values()), {'matched'}, found)
        self.assertLessEqual(set(self.erp_reconciliation().mapped('status')), {'matched'})

    def ask_reversal(self, order, user=None, **values):
        return self.env['jakh.fabrication.reversal'].with_user(user or self.manager).create(dict(dict(
            release_id=self.release.id, production_id=order.id, reason='dismantled', cause='workmanship',
            note='Inserts set on the wrong face'), **values))

    def reverse(self, order, charge='company', **values):
        request = self.ask_reversal(order, **values).with_user(self.finance)
        request.charge = charge
        request.decision_note = 'Agreed with the workshop'
        self.time_passes()
        request.action_post()
        self.assertEqual(request.state, 'posted')
        return request

    def make_new(self, request, name, quantity, reference='IN-N'):
        order = request.sudo().new_order_id.with_user(self.approver)
        order.action_assign()
        self.checker.check_reference = reference
        self.checker.action_check()
        lot = self.new_lot(name)
        self.produce(order, lot, quantity)
        return lot


@tagged('post_install', '-at_install', 'jakh')
class TestLoss(LossCase):

    def repaired(self):
        decision, lots = self.send_to_rework()
        self.grout_product(stock=0)
        self.mortar = self.buy(self.grout, 5, 15, lot=self.grout_lot)
        if not self.late:
            self.bill(self.mortar, 15)
        request = self.ask_rework(decision)
        self.do_rework(request)
        return request, lots

    def test_a_repair_leaves_the_unit_value_alone(self):
        request, lots = self.repaired()
        loss = self.books.losses
        self.assertEqual((loss.state, loss.amount, loss.usual, loss.charge), ('open', 130, 'company', False))
        self.assertEqual((self.panel.sudo().total_value, self.panel.sudo().standard_price), (1000, 100))
        self.assertEqual((self.books.finished_value, self.books.rework_cost, self.books.open_losses), (1000, 130, 1))
        self.check('finished', 1000, 1000)
        self.check('loss_open', 130, 0, status='charge')
        self.check('wip', 130, 130)  # It really is still in the clearing account.
        self.agree(self.grout, waiting=130)
        self.assertEqual(self.books.cost_status, 'charge')
        self.assertEqual(self.books.action_losses()['res_id'], loss.id)
        issues = self.env['jakh.data.quality.issue'].sudo()
        self.assertEqual(issues.search([('kind', '=', 'fabrication_charge')]).project_id, self.project)
        # Nobody outside Finance decides, and Finance changes nothing but the decision.
        for user in (self.manager, self.approver, self.inspector, self.operator):
            self.refuse(loss.with_user(user).action_post, AccessError)
        for change in (dict(state='posted'), dict(posted_amount=1), dict(release_id=False)):
            self.refuse(lambda change=change: loss.write(change), AccessError)
        self.refuse(loss.unlink, AccessError)
        self.refuse(lambda: loss.create(dict(release_id=self.release.id)), AccessError)
        self.refuse(loss.action_post, UserError)
        loss.charge = 'project'
        self.refuse(loss.action_post, UserError)  # Not the usual side, so it needs a reason.
        loss.note = 'Client changed the lifting method'
        loss.action_post()
        self.assertEqual((loss.state, loss.posted_amount, loss.posted_by), ('posted', 130, self.finance))
        self.check('loss_project', 130, 130, 130, 130)
        self.assertEqual((self.ledger(self.loss), self.project_ledger()), (130, 130))
        self.agree(self.grout)
        self.refuse(lambda: loss.write(dict(note='Later')), AccessError)
        journal = loss.sudo().journal_id
        for change in (journal.button_draft, journal.button_cancel, journal._reverse_moves):
            self.refuse(change, UserError)
        for lot, reference in ((lots[0], 'QC-2'), (lots[1], 'QC-3')):
            self.decide(lot, 'pass', reference, correction='Pull test PT-9' if lot == lots[0] else False)
        self.close_report(request)
        self.checker.evidence = 'Final'
        self.checker.action_release()
        self.accept_at_site(lots[0] | lots[1])
        self.check('site', 1000, 1000, 1000, 1000)
        self.assertEqual(self.project_ledger(), 1130)
        self.agree(self.grout)

    def test_a_late_bill_reaches_a_posted_loss(self):
        self.late = True
        _request, lots = self.repaired()
        loss = self.books.losses
        loss.charge = 'company'
        loss.action_post()
        self.check('loss_company', 130, 130)
        self.bill(self.steel, 30)
        self.bill(self.inserts, 10)
        self.bill(self.mortar, 20)
        self.check('loss_company', 140, 130, status='correct')
        self.correct(reason='Grout billed above the order price')
        self.check('loss_company', 140, 140)
        self.assertEqual((loss.posted_amount, self.ledger(self.loss), self.project_ledger()), (140, 140, 0))
        self.agree(self.grout)
        self.assertEqual(self.panel.sudo().total_value, 1000)

    def test_a_late_bill_reaches_an_open_loss(self):
        self.late = True
        self.repaired()
        self.bill(self.steel, 36)
        self.bill(self.inserts, 10)
        self.bill(self.mortar, 20)
        self.assertEqual(self.books.losses.amount, 130)
        self.correct()
        loss = self.books.losses
        self.assertEqual(loss.amount, 140)
        loss.charge = 'company'
        loss.action_post()
        self.assertEqual((self.ledger(self.loss), self.panel.sudo().total_value), (140, 1120))
        self.agree(self.grout)

    def test_a_loss_needs_an_open_period_a_loss_account_and_an_open_project(self):
        self.repaired()
        loss, company, today = self.books.losses, self.env.company, fields.Date.context_today(self.release)
        loss.charge = 'company'
        self.refuse(lambda: loss.write(dict(date=fields.Date.add(today, days=1))) and loss.action_post(), UserError)
        company.scrap_location_id.valuation_account_id = False
        self.refuse(loss.action_post, UserError)
        company.scrap_location_id.valuation_account_id = self.loss
        self.project.sudo().with_user(self.manager)._jakh_set_closed(True)
        self.refuse(loss.action_post, UserError)
        self.project.sudo().with_user(self.manager)._jakh_set_closed(False)
        company.fiscalyear_lock_date = today
        self.refuse(loss.action_post, UserError)
        company.fiscalyear_lock_date = False
        loss.action_post()
        self.assertTrue(loss.action_post(), 'A second click changes nothing')
        self.assertEqual(self.ledger(self.loss), 130)

    def test_rejected_units_stay_visible_until_they_are_written_off(self):
        self.supply(20, 10)
        lots = self.run_batch(8, 2)
        self.decide(lots[0], 'pass', 'QC-1')
        rejection = self.decide(lots[1], 'reject', 'QC-2')
        issue = lambda: self.env['jakh.data.quality.issue'].sudo().search([('kind', '=', 'fabrication_reject')])
        self.env.flush_all()
        self.assertEqual((self.books.rejected_value, issue().amount, issue().project_id), (200, 200, self.project))
        scrap = self.env['jakh.fabrication.scrap'].with_user(self.inspector).create(dict(
            release_id=self.release.id, cause='workmanship', note='Cracked', kind='reject', inspection_id=rejection.id))
        self.assertEqual(scrap.with_user(self.finance).usual, 'company')
        scrap.with_user(self.finance).charge = 'company'
        scrap.with_user(self.finance).action_post()
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertEqual(self.books.rejected_value, 0)
        self.assertFalse(issue())

    def test_settings_hold_the_two_policies(self):
        settings = self.env['res.config.settings'].create({})
        self.assertEqual((settings.fabrication_rework_cost, settings.fabrication_solo_limit), ('expense', 0))
        settings.fabrication_rework_cost, settings.fabrication_solo_limit = 'keep', 25
        settings.execute()
        self.assertEqual((self.env.company.fabrication_rework_cost, self.env.company.fabrication_solo_limit), ('keep', 25))
        self.refuse(lambda: self.env.company.write(dict(fabrication_solo_limit=-1)) or self.env.flush_all(), Exception)


@tagged('post_install', '-at_install', 'jakh')
class TestReversal(LossCase):

    def test_units_go_back_to_components_and_the_batch_is_made_again(self):
        self.stock_up()
        lots = self.run_batch(10)
        self.time_passes()
        first = self.order
        request = self.reverse(first)
        self.assertEqual(request.usual, 'company')
        self.assertEqual((self.profile.sudo().qty_available, self.fitting.sudo().qty_available, self.panel.sudo().qty_available),
                         (20, 10, 0))
        self.assertEqual((self.release.completed, self.release.state, self.release.checked_by.id), (0, 'work', False))
        self.assertFalse(self.release.output_lots)
        self.assertEqual((first.state, first.fabrication_reversal_id), ('done', request))
        again = request.new_order_id
        self.assertEqual((self.release.production_id, again.product_qty, again.bom_id, again.production_group_id),
                         (again, 10, first.bom_id, first.production_group_id))
        # 700 of components return. AED 300 of labour and overhead is lost.
        self.check('material', 0, 0)
        self.check('labour', 300, 300)
        self.check('finished', 0, 0)
        self.check('loss_company', 300, 300)
        self.assertEqual((self.ledger(self.loss), self.project_ledger()), (300, 0))
        self.agree()
        self.refuse(lambda: self.decide(lots[0], 'pass', 'QC-1'))
        self.refuse(lambda: self.make_new(request, 'PC-LOT-1', 10), Exception)
        lot = self.make_new(request, 'PC-NEW', 10)
        self.assertEqual(self.release.completed, 10)
        self.decide(lot, 'pass', 'QC-9')
        self.checker.evidence = 'Final'
        self.checker.action_release()
        self.accept_at_site(lot)
        self.check('site', 1000, 1000, 1000, 1000)
        self.agree()

    def test_the_project_can_bear_the_lost_work(self):
        self.stock_up()
        self.run_batch(10)
        request = self.ask_reversal(self.order, cause='drawing', note='Client revised the insert').with_user(self.finance)
        self.assertEqual(request.usual, 'project')
        request.charge = 'project'
        self.time_passes()
        request.action_post()
        self.check('loss_project', 300, 300, 300, 300)
        self.assertEqual((self.ledger(self.loss), self.project_ledger()), (300, 300))
        self.agree()

    def test_only_one_backorder_is_taken_back(self):
        self.stock_up()
        lots = self.run_batch(6, 4)
        self.time_passes()
        orders = self.release.orders.sorted('id')
        request = self.reverse(orders[1])
        self.assertEqual((self.release.completed, self.release.output_lots), (6, lots[0]))
        self.assertEqual(self.release.production_id, orders[0])
        self.assertEqual(request.new_order_id.product_qty, 4)
        self.check('finished', 600, 600)
        self.check('loss_company', 120, 120)
        self.agree()
        self.refuse(lambda: self.decide(lots[0], 'pass', 'QC-1'))  # The batch is whole again first.
        new = self.make_new(request, 'PC-NEW', 4)
        self.decide(lots[0], 'pass', 'QC-1')
        self.decide(new, 'pass', 'QC-2')
        self.checker.evidence = 'Final'
        self.checker.action_release()
        self.assertEqual((self.release.completed, self.release.cleared), (10, 10))
        self.agree()

    def test_a_late_bill_after_a_reversal(self):
        self.late = True
        steel, inserts = self.stock_up()
        self.run_batch(10)
        self.time_passes()
        request = self.reverse(self.order)
        self.assertEqual(self.books.losses.posted_amount, 300)
        self.bill(inserts, 10)
        self.bill(steel, 36)
        # Steel went out and came back at the same price, whatever that price is. Nothing is left to correct.
        self.assertEqual(self.books.cost_status, 'matched')
        self.check('loss_company', 300, 300)
        self.agree()
        lot = self.make_new(request, 'PC-NEW', 10)
        self.decide(lot, 'pass', 'QC-9')
        self.assertEqual(self.panel.sudo().total_value, 1120)
        self.agree()

    def test_a_second_person_decides_and_judged_units_stay(self):
        self.supply(20, 10)
        lots = self.run_batch(6, 4)
        orders = self.release.orders.sorted('id')
        for user in (self.inspector, self.operator, self.receiver, self.finance):
            self.refuse(lambda user=user: self.ask_reversal(orders[1], user), AccessError)
        for bad in (dict(note=' '), dict(state='posted'), dict(production_id=False)):
            self.refuse(lambda bad=bad: self.ask_reversal(orders[1], **bad), (AccessError, UserError))
        both = self.manager | self.finance
        both.sudo().write(dict(group_ids=[Command.link(self.env.ref('jakh_core.group_finance').id)]))
        request = self.ask_reversal(orders[1])
        self.refuse(lambda: self.ask_reversal(orders[1]))
        own = request.with_user(self.manager)
        own.charge = 'company'
        self.refuse(own.action_post, AccessError)
        judge = request.with_user(self.finance)
        self.refuse(judge.action_refuse, UserError)
        self.refuse(lambda: judge.write(dict(state='posted')), AccessError)
        self.refuse(judge.unlink, AccessError)
        judge.decision_note = 'Sell them as seconds'
        judge.action_refuse()
        self.assertEqual(self.release.completed, 10)
        self.decide(lots[1], 'pass', 'QC-2')
        self.refuse(lambda: self.ask_reversal(orders[1]))
        # A decision that comes between the request and the approval stops it too.
        waiting = self.ask_reversal(orders[0])
        self.decide(lots[0], 'reject', 'QC-1')
        waiting.with_user(self.finance).charge = 'company'
        self.refuse(waiting.with_user(self.finance).action_post)

    def test_units_that_moved_or_were_repaired_stay(self):
        decision, lots = self.send_to_rework()
        orders = self.release.orders.sorted('id')
        self.do_rework(self.ask_rework(decision))
        self.refuse(lambda: self.ask_reversal(orders[0]))
        self.refuse(lambda: self.ask_reversal(self.release.reworks.production_id))
        request = self.ask_reversal(orders[1])
        self.quants._update_available_quantity(self.panel, self.stock, -1, lot_id=lots[1])
        request.with_user(self.finance).charge = 'company'
        self.refuse(request.with_user(self.finance).action_post)

    def test_odoo_disassembly_stays_closed(self):
        self.supply(20, 10)
        self.run_batch(10)
        native = self.env['mrp.unbuild'].with_user(self.approver).sudo()
        values = dict(mo_id=self.order.id, product_id=self.panel.id, product_qty=10,
                      lot_ids=[Command.set(self.release.output_lots.ids)])
        self.refuse(lambda: native.create(values).action_unbuild())
        self.refuse(lambda: native.with_context(_fabrication_reversal=True, _fabrication_posting=True).create(values).action_unbuild())
        self.refuse(lambda: self.order.write(dict(fabrication_reversal_id=1)), AccessError)
        self.refuse(lambda: self.order.write(dict(fabrication_loss=True)), AccessError)

    def test_sub_assemblies_are_taken_back_with_their_lots(self):
        self.use(self.panel_with_cage(self.cage_bom()))
        self.supply(20, 10)
        self.release.action_parts()
        part = self.release.parts
        self.make_part(part, 4, 6)
        self.time_passes()
        cages = part.production_id.production_group_id.production_ids.filtered('fabrication_part_id').sorted('id')
        request = self.reverse(cages[1])
        self.assertEqual((self.cage.sudo().qty_available, request.new_order_id.fabrication_part_id), (4, part))
        self.agree(self.cage)
        self.make_part_again(part, request, 6)
        self.time_passes()
        self.run_batch(10)
        self.time_passes()
        self.agree(self.cage)
        self.assertEqual(self.cage.sudo().qty_available, 0)
        used = self.order.move_raw_ids.move_line_ids.lot_id.filtered(lambda lot: lot.product_id == self.cage)
        self.refuse(lambda: self.ask_reversal(cages[0]))  # Its cages are inside the panels now.
        self.reverse(self.order)
        self.assertEqual(self.cage.sudo().qty_available, 10)
        self.assertEqual(self.env['stock.quant'].search([('lot_id', 'in', used.ids), ('location_id.usage', '=', 'internal'),
                                                         ('quantity', '>', 0)]).lot_id, used)
        self.agree(self.cage)

    def make_part_again(self, part, request, quantity):
        order = request.sudo().new_order_id.with_user(self.approver)
        checker = part.with_user(self.inspector)
        order.action_assign()
        checker.check_reference = 'IN-P2'
        checker.action_check()
        lot = self.env['stock.lot'].create(dict(name='CAGE-NEW', product_id=order.product_id.id))
        self.produce(order, lot, quantity)

    def test_a_replacement_is_taken_back(self):
        self.stock_up(22, 11)
        lots = self.run_batch(9, 1)
        self.decide(lots[0], 'pass', 'QC-1')
        replacement = self.ask_replacement(self.decide(lots[1], 'reject', 'QC-2'))
        order = self.approve(replacement)
        self.check_components(replacement)
        self.evidence(replacement.with_user(self.inspector), 'MX-R')
        self.produce(order, self.new_lot('PC-R1'), 1)
        self.time_passes()
        request = self.reverse(order)
        self.assertEqual((replacement.production_id, request.new_order_id.fabrication_replacement_id),
                         (request.new_order_id, replacement))
        self.assertFalse(replacement.checked_by)
        self.check_components(replacement, 'IN-R2')
        lot = self.new_lot('PC-R2')
        self.produce(request.new_order_id.with_user(self.approver), lot, 1)
        self.decide(lot, 'pass', 'QC-3')
        self.assertEqual((self.release.completed, self.release.cleared, self.release.pending), (11, 10, 0))
        self.agree()

    def test_the_screens_open_for_each_person(self):
        self.supply(20, 10)
        self.run_batch(10)
        action = self.release.action_reverse()
        form = Form(self.env[action['res_model']].with_user(self.manager).with_context(**action['context']))
        self.assertEqual(form.production_id, self.order)
        form.reason, form.cause, form.note = 'mistake', 'handling', 'Booked twice'
        request = form.save()
        self.assertEqual((request.lot_ids, request.quantity), (self.release.output_lots, 10))
        with Form(request.with_user(self.finance)) as form:
            form.charge = 'company'
        Form(self.release.with_user(self.finance))
        Form(self.release.with_user(self.inspector))
        request.with_user(self.finance).action_post()
        Form(self.books.losses.with_user(self.finance))
        self.assertEqual(request.with_user(self.inspector).state, 'posted')
        self.assertEqual(request.action_open_batch()['res_id'], self.release.id)


@tagged('post_install', '-at_install', 'jakh')
class TestLossArabic(TestLoss):
    language = 'ar_001'
    allow_inherited_tests_method = True


@tagged('post_install', '-at_install', 'jakh')
class TestReversalArabic(TestReversal):
    language = 'ar_001'
    allow_inherited_tests_method = True
