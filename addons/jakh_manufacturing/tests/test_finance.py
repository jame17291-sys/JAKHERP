"""Phase 6. One batch, checked against stock, journals, project control and the project's analytic account."""
import time
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from .test_designations import DesignationCase
from .test_parts import PartCase
from .test_rework import ReworkCase

KINDS = ('material', 'labour', 'finished', 'wip', 'site', 'scrap_project', 'scrap_company')


class FinanceCase(PartCase):
    """Components bought at an average cost, so a late price reaches units that are already built."""
    input_method, input_prices = 'average', (0, 0)

    def setUp(self):
        super().setUp()
        self.finance, self.clerk = (new_test_user(self.env, login=login, groups='jakh_core.group_finance')
                                    for login in ('fab.finance', 'fab.clerk'))
        self.books = self.release.with_user(self.finance)
        self.analytic = self.project.sudo().account_id
        self.assertTrue(self.analytic)
        self.payable = self.env['account.account'].create(dict(
            code='RP910', name='Suppliers', account_type='liability_payable', reconcile=True,
            company_ids=[Command.set(self.env.company.ids)]))
        self.supplier = self.env['res.partner'].create(dict(name='Steel supplier', property_account_payable_id=self.payable.id))
        self.bills = self.env['account.journal'].create(dict(
            name='Bills', code='RPB', type='purchase', default_account_id=self.expense.id))

    def time_passes(self, minutes=1):
        """Odoo dates stock to the second and orders equal dates by record number. An order is numbered before
        the steel bought for it, so a test that receives and uses steel in one second would use it first."""
        self.env.flush_all()
        products = self.env['product.product'].search([('categ_id', 'in', (self.panel | self.profile).categ_id.ids)])
        for table in ('stock_move', 'stock_move_line'):
            self.env.cr.execute("UPDATE %s SET date = date - %%s * INTERVAL '1 minute' WHERE product_id = ANY(%%s) AND state = 'done'"
                                % table, [minutes, products.ids])
        self.env.invalidate_all()

    # Purchases of ordinary stock, without a project requisition. Only these can be billed at another price.
    def buy(self, product, quantity, price, currency=None, lot=None):
        order = self.env['purchase.order'].create(dict(
            partner_id=self.supplier.id, currency_id=(currency or self.env.company.currency_id).id,
            order_line=[Command.create(dict(product_id=product.id, product_qty=quantity, price_unit=price,
                                            tax_ids=[Command.clear()]))]))
        order.button_confirm()
        move = order.picking_ids.move_ids
        move.write(dict(quantity=quantity, picked=True, location_dest_id=self.stock.id))
        if product.tracking == 'lot':
            move.move_line_ids.write(dict(lot_id=(lot or self.heat).id))
        move._action_done()
        self.time_passes()
        return order

    def bill(self, order, price, quantity=None):
        action = order.with_context(default_journal_id=self.bills.id).action_create_invoice()
        bill = self.env['account.move'].browse(action['res_id'])
        bill.invoice_date = fields.Date.context_today(bill)
        bill.invoice_line_ids.write(dict(price_unit=price, quantity=quantity or bill.invoice_line_ids.quantity))
        bill.action_post()
        self.assertEqual(bill.state, 'posted')
        return bill

    def credit(self, bill, price, quantity=None):
        """The supplier's credit note, made from its bill like an accountant does."""
        note = bill._reverse_moves([dict(invoice_date=bill.invoice_date, date=bill.date, journal_id=bill.journal_id.id)])
        note.invoice_line_ids.write(dict(price_unit=price, quantity=quantity or bill.invoice_line_ids.quantity))
        note.action_post()
        self.assertEqual(note.state, 'posted')
        return note

    def stock_up(self, profiles=20, fittings=10):
        return self.buy(self.profile, profiles, 30), self.buy(self.fitting, fittings, 10)

    def supply(self, profiles, fittings):
        self.steel, self.inserts = self.stock_up(profiles, fittings)

    def make_and_release(self, *quantities):
        lots = self.run_batch(*(quantities or (10,)))
        self.checker.evidence = 'Batch summary'
        for index, lot in enumerate(lots, 1):
            self.decide(lot, 'pass', 'QC-%s' % index)
        self.checker.action_release()
        return self.env['stock.lot'].union(lots)

    def prepare_return(self, quantity=1):
        """An approved return of units from site, ready to receive."""
        original = self.env['stock.move'].search([
            ('jakh_material_request_id', 'in', self.release.issues.ids), ('state', '=', 'done'),
            ('jakh_material_return_id', '=', False)], order='id', limit=1)
        document = self.env_manager['jakh.material.return'].create(dict(
            name='Panel return', issue_move_id=original.id, quantity=quantity, reason='Unused panel'))
        proof = self.env_manager['ir.attachment'].create(dict(
            name='Return.txt', raw=b'Unused unit', res_model=document._name, res_id=document.id))
        document.write(dict(evidence_attachment_ids=[Command.set(proof.ids)]))
        document.action_submit()
        document.action_approve()
        picking = self.env_manager['stock.picking'].browse(document.action_prepare_picking()['res_id'])
        picking.move_ids.write(dict(quantity=quantity, picked=True))
        picking.move_ids.move_line_ids.write(dict(lot_id=original.move_line_ids.lot_id.id))
        return original.jakh_material_request_id, picking

    def give_back(self, quantity=1):
        request, picking = self.prepare_return(quantity)
        picking.move_ids._action_done()
        return request

    def issue_again(self, request):
        request = self.env_manager['jakh.material.request'].browse(request.id)
        picking = self.env_manager['stock.picking'].browse(request.action_prepare_issue()['res_id'])
        picking.move_ids.picked = True
        picking.move_ids._action_done()

    # What each record says.
    def costs(self):
        self.env.flush_all()
        self.env.invalidate_all()
        return {row.kind: row for row in self.books.cost_ids}

    def check(self, kind, stock, journal, project=0, analytic=0, status='matched'):
        row = self.costs()[kind]
        self.assertEqual(
            (row.stock_value, row.journal_value, row.project_value, row.analytic_value, row.status),
            (stock, journal, project, analytic, status), kind)

    def ledger(self, account):
        """The account's whole posted balance, in any journal."""
        self.env.flush_all()
        lines = self.env['account.move.line'].search([('parent_state', '=', 'posted'), ('account_id', '=', account.id)])
        return self.env.company.currency_id.round(sum(lines.mapped('balance')))

    def stock_value(self):
        products = self.panel | self.profile | self.fitting
        self.env.invalidate_all()
        return self.env.company.currency_id.round(sum(products.mapped('total_value')))

    def project_ledger(self):
        entries = self.env['jakh.project.control.entry'].sudo().search([
            ('project_id', '=', self.project.id), ('entry_type', '=', 'actual_cost')])
        self.assertEqual(sum(entries.mapped('amount')), sum(entries.account_move_line_id.mapped('balance')))
        return sum(entries.mapped('amount'))

    def project_analytic(self):
        self.env.flush_all()
        lines = self.env['account.analytic.line'].sudo().search([('account_id', '=', self.analytic.id)])
        return -sum(lines.mapped('amount'))

    def erp_reconciliation(self):
        self.env.flush_all()
        return self.env['jakh.ledger.reconciliation'].sudo().search([('project_id', '=', self.project.id)])

    def correct(self, user=None, **values):
        record = self.env['jakh.fabrication.adjustment'].with_user(user or self.clerk).create(dict(
            dict(release_id=self.release.id, reason='Steel billed above the order price'), **values))
        record = record.with_user(user or self.finance)
        record.action_post()
        return record


@tagged('post_install', '-at_install', 'jakh')
class TestCosts(FinanceCase):

    def test_stock_journals_project_and_analytic_agree_through_delivery_and_return(self):
        self.stock_up()
        self.make_and_release()
        # Made, not delivered: the project carries nothing yet, in any record.
        self.check('material', 700, 700)
        self.check('labour', 300, 300)
        self.check('finished', 1000, 1000)
        self.check('wip', 0, 0)
        self.assertEqual((self.ledger(self.clearing), self.ledger(self.expense)), (0, 0))
        self.assertEqual((self.project_ledger(), self.project_analytic()), (0, 0))
        self.issue_to_site(self.release.output_lots)
        self.check('site', 1000, 1000, 1000, 1000)
        self.assertEqual((self.ledger(self.expense), self.project_ledger(), self.project_analytic()), (1000, 1000, 1000))
        self.assertEqual((self.ledger(self.labour), self.ledger(self.overhead)), (-200, -100))
        request = self.give_back()
        self.check('site', 900, 900, 900, 900)
        self.assertEqual((self.ledger(self.expense), self.project_ledger(), self.project_analytic()), (900, 900, 900))
        self.issue_again(request)
        self.check('site', 1000, 1000, 1000, 1000)
        self.assertEqual(self.books.cost_difference, 0)
        self.assertEqual(set(self.erp_reconciliation().mapped('status')), {'matched'})

    def test_a_price_credit_lowers_the_cost_and_a_cancelled_bill_does_not(self):
        """The order price is 30. A credit for the price alone must not bring it back."""
        steel, fittings = self.stock_up()
        self.make_and_release()
        self.bill(fittings, 10)
        bill = self.bill(steel, 36)
        move = steel.picking_ids.move_ids
        self.credit(bill, 2)
        self.env.invalidate_all()
        self.assertEqual(move.value, 680)
        self.check('material', 780, 700, status='correct')
        self.credit(bill, 1, quantity=10)
        self.env.invalidate_all()
        self.assertEqual(move.value, 670)
        self.correct()
        self.check('material', 770, 770)
        self.assertEqual(self.ledger(self.inventory), self.stock_value())
        # A bill that is cancelled and sent again keeps Odoo's own result.
        self.credit(bill, 36)
        again = self.bill(steel, 34, quantity=20)
        self.env.invalidate_all()
        self.assertEqual((again.amount_total, move.value), (680, 630))

    def test_a_late_bill_reaches_the_project_that_used_the_steel(self):
        steel, fittings = self.stock_up()
        self.make_and_release()
        self.issue_to_site(self.release.output_lots)
        self.give_back()
        self.bill(fittings, 10)
        self.bill(steel, 36)
        # Stock already knows the new price. The journals and the project do not.
        self.check('material', 820, 700, status='correct')
        self.check('finished', 1120, 1000, status='correct')
        self.check('labour', 300, 300)
        self.assertEqual(self.costs()['site'].status, 'correct')
        self.assertGreater(self.books.cost_difference, 0)
        self.assertNotEqual(self.ledger(self.inventory), self.stock_value())
        record = self.correct()
        self.assertEqual(record.state, 'posted')
        self.check('material', 820, 820)
        self.check('finished', 1120, 1120)
        self.check('wip', 0, 0)
        self.check('site', 1008, 1008, 1008, 1008)
        self.assertEqual(self.books.cost_difference, 0)
        # Independent of the batch report: whole accounts against the whole stock value.
        self.assertEqual(self.ledger(self.inventory), self.stock_value())
        self.assertEqual((self.ledger(self.clearing), self.ledger(self.expense)), (0, 1008))
        self.assertEqual((self.project_ledger(), self.project_analytic(), self.books.site_cost), (1008, 1008, 1008))
        self.assertEqual(set(self.erp_reconciliation().mapped('status')), {'matched'})
        with self.assertRaises(UserError):
            self.correct()

    def test_loose_steel_follows_the_bill_and_the_batch_waits_for_finance(self):
        """The same steel goes into a batch and straight to the site. The ERP corrects the loose steel with the bill.
        The batch keeps its own cost check, so nothing is charged twice."""
        steel, inserts = self.stock_up(profiles=25)
        self.issue_to_site(self.make_and_release())
        demand = self.env_manager['jakh.material.request'].create(dict(
            name='Loose steel', project_id=self.project.id, wbs_id=self.boq.wbs_id.id, contract_line_id=self.boq.id,
            location_id=self.locations[0].id, product_id=self.profile.id, quantity=3, source_location_id=self.stock.id,
            consumption_location_id=self.release.consumption_id.id, reason='Site bracing'))
        demand.action_submit()
        demand.action_approve()
        move = self.env_manager['stock.picking'].browse(demand.action_prepare_issue()['res_id']).move_ids
        move.write(dict(quantity=3, picked=True))
        move.move_line_ids.lot_id = self.heat
        move._action_done()
        self.time_passes()
        self.bill(inserts, 10)
        before = self.project_ledger()
        self.bill(steel, 36)
        self.assertEqual((before, self.project_ledger(), self.ledger(self.expense)), (1090, 1108, 1108))
        self.assertEqual((self.costs()['site'].difference, self.books.cost_status), (120, 'correct'))
        self.correct()
        self.assertEqual((self.project_ledger(), self.ledger(self.expense)), (1228, 1228))
        self.assertEqual((self.ledger(self.inventory), self.stock_value(), self.ledger(self.clearing)), (72, 72, 0))

    def test_a_supplier_credit_lowers_the_cost(self):
        steel, _fittings = self.stock_up()
        self.make_and_release()
        self.accept_at_site(self.release.output_lots)
        bill = self.bill(steel, 36)
        self.correct()
        self.assertEqual(self.project_ledger(), 1120)
        credit = bill._reverse_moves([dict(invoice_date=fields.Date.context_today(bill))])
        credit.invoice_line_ids.write(dict(quantity=20, price_unit=6))
        credit.action_post()
        self.check('material', 700, 820, status='correct')
        self.correct(reason='Supplier credit for the price')
        self.check('material', 700, 700)
        self.check('site', 1000, 1000, 1000, 1000)
        self.assertEqual((self.ledger(self.clearing), self.project_ledger(), self.project_analytic()), (0, 1000, 1000))

    def test_exchange_rates_change_the_cost_only_through_the_bill(self):
        euro = self.env.ref('base.EUR')
        euro.active = True
        today = fields.Date.context_today(self.release)
        self.env['res.currency.rate'].search([('currency_id', '=', euro.id)]).unlink()
        rate = self.env['res.currency.rate'].create(dict(currency_id=euro.id, name=fields.Date.subtract(today, days=30),
                                                         company_id=self.env.company.id, inverse_company_rate=4))
        steel = self.buy(self.profile, 20, 7.5, currency=euro)
        self.buy(self.fitting, 10, 10)
        self.make_and_release()
        self.check('material', 700, 700)
        # Odoo applies a rate from the day after its date.
        rate.copy(dict(name=fields.Date.subtract(today, days=1))).inverse_company_rate = 4.4
        self.bill(steel, 7.5)
        self.check('material', 760, 700, status='correct')
        self.correct(reason='Exchange rate on the bill date')
        self.check('material', 760, 760)
        self.assertEqual((self.ledger(self.clearing), self.ledger(self.inventory)), (0, self.stock_value() - 100))


@tagged('post_install', '-at_install', 'jakh')
class TestCorrection(FinanceCase, DesignationCase):

    def test_steel_received_and_used_in_one_second(self):
        """A scanner can receive a part and use it at once. Its cost must still reach the unit."""
        self.stock_up()
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        self.evidence(self.checker)
        lot = self.new_lot('PC-LOT-1')
        self.env.flush_all()
        time.sleep(1.01 - time.time() % 1)
        parts = (self.profile | self.fitting).ids
        self.env.cr.execute("UPDATE stock_move SET date = %s WHERE product_id = ANY(%s) AND state = 'done'", [fields.Datetime.now(), parts])
        self.env.invalidate_all()
        self.produce(self.order, lot, 10)
        moves = self.env['stock.move'].sudo().search([('product_id', 'in', parts), ('state', '=', 'done')])
        used = moves.filtered('raw_material_production_id')
        self.assertGreater(min(used.mapped('date')), max((moves - used).mapped('date')))
        self.assertEqual(self.panel.sudo().total_value, 1000)
        self.check('finished', 1000, 1000)

    def late_batch(self):
        steel, _fittings = self.stock_up()
        self.make_and_release()
        self.accept_at_site(self.release.output_lots)
        self.bill(steel, 36)

    def test_only_finance_corrects_and_the_record_stays(self):
        self.late_batch()
        for user in (self.pm, self.inspector, self.operator, self.receiver):
            self.refuse(lambda user=user: self.correct(user), AccessError)
        self.refuse(lambda: self.release.with_user(self.pm).read(['cost_difference']), AccessError)
        self.assertFalse(self.env['jakh.fabrication.adjustment'].search([]).filtered(lambda row: row.state == 'posted'))
        self.refuse(lambda: self.correct(reason=' '), UserError)
        self.refuse(lambda: self.env['jakh.fabrication.adjustment'].with_user(self.finance).create(dict(
            release_id=self.release.id, reason='Direct', state='posted')), AccessError)
        # One finance user prepares it and another posts it, unless the company allows small amounts.
        self.refuse(lambda: self.correct(self.finance), AccessError)
        self.env.company.fabrication_solo_limit = 119
        self.refuse(lambda: self.correct(self.finance), AccessError)
        record = self.correct()
        self.assertEqual((record.create_uid, record.posted_by, record.project_cost), (self.clerk, self.finance, 120))
        self.assertEqual(sorted(record.line_ids.mapped('kind')), ['finished', 'material', 'site', 'site'])
        for change in (lambda: record.write(dict(reason='Other')), record.unlink, record.action_post,
                       lambda: record.line_ids[0].write(dict(amount=1)), lambda: record.line_ids[0].unlink()):
            self.refuse(change, (AccessError, UserError))
        journal = record.sudo().move_id
        self.assertEqual(journal.state, 'posted')
        for change in (journal.button_draft, journal.button_cancel, journal.unlink, journal._reverse_moves):
            self.refuse(change, UserError)

    def test_a_closed_project_is_reopened_first(self):
        self.late_batch()
        self.project.sudo().with_user(self.manager)._jakh_set_closed(True)
        self.refuse(self.correct, UserError)
        self.assertEqual(self.costs()['site'].status, 'correct')
        self.project.sudo().with_user(self.manager)._jakh_set_closed(False)
        self.correct()
        self.check('site', 1120, 1120, 1120, 1120)

    def test_read_only_and_audit_staff_see_and_change_nothing(self):
        self.late_batch()
        auditor = self.staff('auditor')
        record = self.env['jakh.fabrication.adjustment'].with_user(self.finance).create(dict(release_id=self.release.id, reason='Bill'))
        self.assertEqual(self.release.with_user(auditor).cost_status, 'correct')
        self.assertTrue(self.release.with_user(auditor).cost_ids.filtered(lambda row: row.kind == 'site').action_journals()['domain'])
        self.assertEqual(record.with_user(auditor).state, 'draft')
        for call in (record.with_user(auditor).action_post, record.with_user(auditor).unlink,
                     lambda: record.with_user(auditor).write(dict(reason='x')), lambda: self.correct(auditor)):
            self.refuse(call, AccessError)
        self.env.flush_all()
        self.env.cr.execute('UPDATE res_users SET jakh_access_managed = TRUE, jakh_access_readonly = TRUE WHERE id = %s', [self.finance.id])
        self.env.invalidate_all()
        self.env['ir.access']._clear_caches()
        self.refuse(record.action_post, AccessError)
        self.refuse(self.correct, AccessError)

    def test_another_company_sees_no_cost(self):
        self.late_batch()
        other = self.env['res.company'].create(dict(name='Other fabricator'))
        stranger = new_test_user(self.env, login='fab.stranger', groups='jakh_core.group_finance', company_id=other.id,
                                 company_ids=[Command.set(other.ids)])
        self.assertFalse(self.env['jakh.fabrication.cost'].with_user(stranger).search([('release_id', '=', self.release.id)]))
        self.refuse(lambda: self.correct(stranger), AccessError)

    def test_production_journals_cannot_be_reversed_by_hand(self):
        self.late_batch()
        journals = (self.order.move_raw_ids | self.order.move_finished_ids).account_move_id
        journals |= self.order.workorder_ids.time_ids.account_move_line_id.move_id
        self.assertEqual(len(journals), 3)
        for journal in journals:
            self.refuse(lambda journal=journal: journal._reverse_moves(), UserError)

    def test_a_locked_period_is_never_changed(self):
        self.late_batch()
        today = fields.Date.context_today(self.release)
        self.env.company.sudo().fiscalyear_lock_date = today
        self.refuse(self.correct, UserError)
        self.refuse(lambda: self.correct(date=fields.Date.add(today, days=1)), UserError)
        # Reopened by an accounting administrator, then corrected inside the reopened period.
        admin = new_test_user(self.env, login='fab.cfo', groups='jakh_core.group_finance,account.group_account_manager')
        self.env['jakh.lock.dates'].with_user(admin).create(dict(
            fiscalyear_lock_date=fields.Date.subtract(today, days=1), reason='Late steel bill')).action_apply()
        self.refuse(lambda: self.correct(date=fields.Date.subtract(today, days=1)), UserError)
        record = self.correct()
        self.assertEqual(record.sudo().move_id.date, today)
        self.assertEqual(set(record.sudo().line_ids.entry_id.mapped('date')), {today})
        self.check('site', 1120, 1120, 1120, 1120)
        # Locking the period again leaves the correction as posted.
        self.env.company.sudo().fiscalyear_lock_date = today
        self.refuse(record.sudo().move_id.button_draft, UserError)

    def test_work_finished_in_a_locked_period_posts_on_the_next_open_day(self):
        self.stock_up()
        today = fields.Date.context_today(self.release)
        self.env.company.sudo().fiscalyear_lock_date = today
        self.make_and_release()
        self.accept_at_site(self.release.output_lots)
        following = fields.Date.add(today, days=1)
        orders = self.release.orders
        journals = (orders.move_raw_ids | orders.move_finished_ids).account_move_id
        journals |= orders.workorder_ids.time_ids.account_move_line_id.move_id
        self.assertEqual((set(journals.mapped('date')), set(journals.mapped('state'))), ({following}, {'posted'}))
        entries = self.env['jakh.project.control.entry'].sudo().search([
            ('project_id', '=', self.project.id), ('entry_type', '=', 'actual_cost')])
        self.assertEqual(set(entries.mapped('date')), {following})
        self.check('site', 1000, 1000, 1000, 1000)


@tagged('post_install', '-at_install', 'jakh')
class TestCostPaths(FinanceCase, ReworkCase):
    """The same agreement when units are split, scrapped, repaired, built in levels or bought in other ways."""

    def agree(self, *others):
        """Whole accounts against whole stock and project records, without using the batch report."""
        stock = self.stock_value() + sum(product.total_value for product in others)
        self.assertAlmostEqual(self.ledger(self.inventory), stock, 2)
        self.assertAlmostEqual(self.ledger(self.clearing), 0, 2)
        self.assertAlmostEqual(self.project_ledger(), self.project_analytic(), 2)
        self.assertEqual(set(self.costs()[kind].status for kind in self.costs()), {'matched'})
        self.assertLessEqual(set(self.erp_reconciliation().mapped('status')), {'matched'})

    def test_split_lots_and_backorders(self):
        self.supply(20, 10)
        lots = self.make_and_release(3, 4, 3)
        self.issue_to_site(lots)
        self.bill(self.inserts, 10)
        self.bill(self.steel, 30.37)
        self.correct()
        self.assertEqual(self.project_ledger(), 1007.4)
        self.agree()

    def test_scrap_follows_a_late_bill(self):
        loss = self.loss
        self.supply(20, 10)
        good, bad, worse = self.run_batch(8, 1, 1)
        self.decide(good, 'pass', 'QC-1')
        scraps = self.env['jakh.fabrication.scrap']
        for lot, charge in ((bad, 'project'), (worse, 'company')):
            request = self.env['jakh.fabrication.scrap'].with_user(self.inspector).create(dict(
                release_id=self.release.id, cause='workmanship', note='Cracked', kind='reject',
                inspection_id=self.decide(lot, 'reject', 'QC-%s' % lot.name).id))
            request.with_user(self.finance).charge = charge
            request.with_user(self.finance).action_post()
            scraps |= request
        self.check('scrap_project', 100, 100, 100, 100)
        self.check('scrap_company', 100, 100)
        self.bill(self.inserts, 10)
        self.bill(self.steel, 36)
        self.correct()
        self.check('scrap_project', 112, 112, 112, 112)
        self.check('scrap_company', 112, 112)
        self.assertEqual(scraps.sudo().mapped('cost'), [112, 112])
        self.assertEqual((self.ledger(loss), self.project_ledger()), (224, 112))
        self.agree()

    def test_repair_cost_and_a_late_bill(self):
        decision, lots = self.send_to_rework()
        grout = self.grout_product(stock=0)
        order = self.buy(grout, 5, 15, lot=self.grout_lot)
        self.env.company.fabrication_rework_cost = 'keep'
        self.do_rework(self.ask_rework(decision))
        self.decide(lots[0], 'pass', 'QC-2', correction='Pull test PT-9')
        self.decide(lots[1], 'pass', 'QC-3')
        self.check('finished', 1130, 1130)
        self.check('material', 730, 730)
        self.check('labour', 400, 400)
        self.assertFalse(self.books.losses)
        self.bill(self.steel, 36)
        self.bill(self.inserts, 10)
        self.bill(order, 20)
        self.correct()
        self.check('material', 860, 860)
        self.check('finished', 1260, 1260)
        self.assertEqual(self.project_ledger(), 0)
        self.agree(grout)

    def test_sub_assemblies_and_a_late_bill(self):
        self.use(self.panel_with_cage(self.cage_bom()))
        self.supply(20, 10)
        self.release.action_parts()
        self.make_part(self.release.parts, 4, 6)
        self.time_passes()
        self.assertEqual(self.books.remaining_value, 660 + 100 + 300)
        self.issue_to_site(self.make_and_release())
        self.check('parts', 0, 0)
        self.check('site', 1060, 1060, 1060, 1060)
        self.bill(self.steel, 36)
        self.bill(self.inserts, 10)
        self.correct()
        self.check('site', 1180, 1180, 1180, 1180)
        self.agree(self.cage)

    def landed(self, moves, amount=50):
        freight = self.env['account.account'].search([('code', '=', 'RP907')]) or self.env['account.account'].create(dict(
            code='RP907', name='Freight', account_type='expense', company_ids=[Command.set(self.env.company.ids)]))
        service = self.env['product.product'].create(dict(name='Freight', type='service', property_account_expense_id=freight.id))
        landed = self.env['stock.landed.cost'].create(dict(
            picking_ids=[Command.set(moves.picking_id.ids)], account_journal_id=self.journal.id,
            cost_lines=[Command.create(dict(product_id=service.id, price_unit=amount, split_method='equal'))]))
        landed.compute_landed_cost()
        return landed

    def test_landed_cost_joins_stock_only_before_production(self):
        self.supply(20, 10)
        self.landed(self.steel.picking_ids.move_ids).button_validate()
        late = self.landed(self.steel.picking_ids.move_ids)
        self.issue_to_site(self.make_and_release())
        self.check('site', 1050, 1050, 1050, 1050)
        # The steel is in the panels now. Odoo would leave this freight in the expense account and in the units.
        self.refuse(late.button_validate)
        order = self.env['stock.landed.cost'].create(dict(
            target_model='manufacturing', mrp_production_ids=[Command.set(self.order.ids)], account_journal_id=self.journal.id,
            cost_lines=[Command.create(dict(product_id=late.cost_lines.product_id.id, price_unit=5, split_method='equal'))]))
        order.compute_landed_cost()
        self.refuse(order.button_validate)
        self.bill(self.steel, 30)
        self.bill(self.inserts, 10)
        self.assertEqual(self.project_ledger(), 1050)
        self.agree()

    def test_a_stock_closing_before_the_correction_is_not_counted_twice(self):
        """Odoo's closing moves the difference to its own account. The next closing gives it back."""
        variation = self.env['account.account'].create(dict(
            code='RP909', name='Stock variation', account_type='expense', company_ids=[Command.set(self.env.company.ids)]))
        self.inventory.account_stock_variation_id = variation
        self.supply(20, 10)
        self.issue_to_site(self.make_and_release())
        self.bill(self.inserts, 10)
        self.bill(self.steel, 36)
        company, today = self.env.company, fields.Date.context_today(self.release)
        company.action_close_stock_valuation(at_date=today, auto_post=True)
        self.assertEqual((self.ledger(self.inventory), self.ledger(variation)), (0, 120))
        self.refuse(lambda: self.correct(date=fields.Date.subtract(today, days=1)))
        self.correct()
        company.action_close_stock_valuation(at_date=today, auto_post=True)
        self.assertEqual((self.ledger(self.inventory), self.ledger(variation), self.ledger(self.expense)), (0, 0, 1120))
        self.agree()

    def test_open_work_is_shown_and_reversed(self):
        """Month end in the middle of a batch: Odoo's own work in progress entry, then its reversal."""
        self.supply(20, 10)
        self.bill(self.steel, 30)
        self.bill(self.inserts, 10)
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        self.evidence(self.checker)
        self.produce(self.order, self.new_lot('PC-LOT-1'), 6, keep_open=True)
        self.assertEqual((self.books.waiting_value, self.books.remaining_value), (600, 400))
        self.assertEqual(self.books.cost_status, 'matched')
        rest = self.release.orders.filtered(lambda order: order.state != 'done')
        rest.action_assign()
        rest.move_raw_ids.picked = True
        rest.move_raw_ids.move_line_ids.date = fields.Datetime.now()  # The balance may be planned for tomorrow.
        rest.workorder_ids.with_user(self.operator).duration = 48
        accountant = new_test_user(self.env, login='fab.cfo', groups='jakh_core.group_finance,account.group_account_manager,mrp.group_mrp_user')
        self.env.company.account_production_wip_account_id = self.env['account.account'].create(dict(
            code='RP908', name='WIP', account_type='asset_current', company_ids=[Command.set(self.env.company.ids)]))
        self.env.company.account_production_wip_overhead_account_id = self.clearing
        today = fields.Date.context_today(self.release)
        wizard = self.env['mrp.account.wip.accounting'].with_user(accountant).with_context(active_ids=rest.ids).create(dict(
            date=today, reversal_date=fields.Date.add(today, days=1), journal_id=self.journal.id))
        self.assertEqual(sum(wizard.line_ids.mapped('debit')), 400)
        wizard.confirm()
        account = self.env.company.account_production_wip_account_id
        self.assertEqual(self.ledger(account), 400)
        # The reversal waits for its own date. Posted then, it leaves nothing behind.
        entry = self.env['account.move'].search([('line_ids.account_id', '=', account.id)]).filtered(lambda row: row.state == 'draft')
        self.assertEqual((entry.date, entry.auto_post), (fields.Date.add(today, days=1), 'at_date'))
        entry.auto_post = 'no'
        entry._post(soft=False)
        self.assertEqual(self.ledger(account), 0)
        self.assertEqual(self.ledger(self.inventory), self.stock_value())
        self.assertEqual(self.project_ledger(), 0)

    def test_requisitions_show_what_is_ordered_received_and_billed(self):
        self.bill(self.buy(self.fitting, 10, 10), 10)
        request = self.env['jakh.purchase.request'].browse(self.approved.action_shortage()['res_id'])
        self.receive(request)
        self.time_passes()
        facts = lambda: (self.books.gross_commitment, self.books.received_value, self.books.open_commitment,
                         self.books.billed_value, self.books.unbilled_value)
        self.env.invalidate_all()
        self.assertEqual(facts(), (600, 600, 0, 0, 600))
        order = request.sudo().purchase_order_id
        order.partner_id.property_account_payable_id = self.payable
        action = order.with_context(default_journal_id=self.bills.id).action_create_invoice()
        bill = self.env['account.move'].browse(action['res_id'])
        bill.invoice_date = fields.Date.context_today(bill)
        bill.action_post()
        self.env.invalidate_all()
        self.assertEqual(facts(), (600, 600, 0, 600, 0))
        self.make_and_release()
        self.agree()

    def test_what_a_supplier_will_not_deliver_is_bought_again(self):
        self.bill(self.buy(self.fitting, 10, 10), 10)
        request = self.env['jakh.purchase.request'].browse(self.approved.action_shortage()['res_id'])
        bought = {line.product_id: line.quantity for line in request.line_ids}
        self.receive(request, share=0.5)
        facts = lambda: (self.books.gross_commitment, self.books.received_value, self.books.open_commitment, self.books.cancelled_commitment)
        self.env.invalidate_all()
        self.assertEqual(facts(), (600, 300, 300, 0))
        self.assertEqual(self.approved.action_shortage()['res_id'], request.id)
        order = request.sudo().purchase_order_id.with_user(self.manager)
        order._jakh_close_rest(order.order_line, 'The supplier has no more stock')
        self.env.invalidate_all()
        self.assertEqual(facts(), (600, 300, 0, 300))
        again = self.env['jakh.purchase.request'].browse(self.approved.action_shortage()['res_id'])
        self.assertNotEqual(again, request)
        self.assertEqual({line.product_id: line.quantity for line in again.line_ids}, {product: quantity / 2 for product, quantity in bought.items()})
        self.assertIn(request, self.release.sudo().earlier_requests)
        self.receive(again)
        self.time_passes()
        self.make_and_release()

    def test_the_forecast_shows_what_fabrication_will_still_charge(self):
        self.supply(20, 10)
        wbs = self.release.demand_id.wbs_id

        def ahead():
            self.env.flush_all()
            self.env.invalidate_all()
            forecast = self.env['jakh.project.forecast'].new(dict(wbs_id=wbs.id))
            return forecast.fabrication_value, forecast.current_actual_cost
        self.assertEqual(ahead(), (1000, 0))
        lots = self.make_and_release()
        self.assertEqual(ahead(), (1000, 0))
        self.issue_to_site(lots)
        self.assertEqual(ahead(), (0, 1000))

    def test_data_checks_name_the_batch(self):
        issues = lambda: self.env['jakh.data.quality.issue'].sudo().search([('kind', '=like', 'fabrication_%')])
        self.supply(20, 10)
        self.issue_to_site(self.make_and_release())
        self.bill(self.inserts, 10)
        self.assertFalse(issues())
        self.bill(self.steel, 36)
        self.env.flush_all()
        row = issues()
        self.assertEqual((row.kind, row.project_id, row.amount), ('fabrication_correct', self.project, 120))
        self.correct()
        self.env.flush_all()
        self.assertFalse(issues())

    def test_a_changed_account_is_flagged_not_corrected(self):
        """A cost with no journal is a setup fault. Nobody can post it away here."""
        self.site.valuation_account_id = False
        self.supply(20, 10)
        self.refuse(lambda: self.issue_to_site(self.make_and_release()))


@tagged('post_install', '-at_install', 'jakh')
class TestFifoCosts(FinanceCase):
    input_method = 'fifo'

    def test_a_late_bill_with_first_in_first_out(self):
        first, fittings = self.buy(self.profile, 12, 30), self.buy(self.fitting, 10, 10)
        second = self.buy(self.profile, 12, 40)
        self.issue_to_site(self.make_and_release())
        self.check('material', 780, 780)
        self.bill(fittings, 10)
        self.bill(first, 33)
        self.bill(second, 41)
        self.correct()
        # Twelve at 33 and eight at 41. Four at 41 stay in stock.
        self.check('material', 824, 824)
        self.check('site', 1124, 1124, 1124, 1124)
        self.assertEqual((self.ledger(self.inventory), self.stock_value(), self.ledger(self.clearing)), (164, 164, 0))
