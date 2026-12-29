"""A rejected unit is replaced once, against the same approved demand."""
from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from odoo.tools import file_open
from odoo.tools.translate import code_translations, PoFileReader, TranslationModuleReader
from .common import BatchCase

LEDGERS = ('account.move', 'account.move.line', 'jakh.project.control.entry', 'jakh.purchase.request',
           'jakh.material.request', 'jakh.project.contract.line')


@tagged('post_install', '-at_install', 'jakh')
class TestReplacement(BatchCase):

    def rejected_batch(self):
        """Eight clear, one reworked and cleared, one rejected."""
        good, reworked, bad = lots = self.run_batch(8, 1, 1)
        self.decide(good, 'pass', 'QC-8')
        self.decide(reworked, 'rework', 'NCR-1')
        self.decide(reworked, 'pass', 'QC-9', 'RW-1')
        self.rejection = self.decide(bad, 'reject', 'NCR-2')
        self.checker.evidence = 'Batch summary'
        return lots

    def test_one_replacement_completes_the_batch(self):
        self.supply(20, 11)
        good, reworked, bad = self.rejected_batch()
        self.assertEqual((self.release.cleared, self.release.rejected, self.release.pending,
                          self.release.to_replace), (9, 1, 0, 1))
        with self.assertRaises(UserError):
            self.checker.action_release()

        # Request: the quantity comes from the rejection, never from the person asking.
        before = self.count(*LEDGERS, 'stock.move', 'mrp.production')
        with self.assertRaises(AccessError):
            self.ask_replacement(self.rejection, quantity=5)
        with self.assertRaises(AccessError):
            self.ask_replacement(self.rejection, state='approved')
        with self.assertRaises(AccessError):
            self.ask_replacement(self.rejection, user=self.receiver)
        with self.assertRaises(UserError):
            self.ask_replacement(self.rejection, reason='  ')
        action = self.checker.action_replacement()
        self.assertEqual(action['context']['default_inspection_id'], self.rejection.id)
        request = self.ask_replacement(self.rejection)
        self.assertEqual((request.quantity, request.lot_id, request.state, request.company_id),
                         (1, bad, 'requested', self.release.company_id))
        with self.assertRaises(UserError), self.cr.savepoint():
            self.ask_replacement(self.rejection)
        self.assertEqual(self.checker.action_replacement()['res_id'], request.id)
        self.assertEqual(self.release.to_replace, 0)
        self.assertEqual(before, self.count(*before))

        # Approval: a manager who neither asked nor rejected. Retry returns the same order.
        with self.assertRaises(AccessError):
            request.with_user(self.inspector).action_approve()
        with self.assertRaises(AccessError):
            request.with_user(self.receiver).action_approve()
        order = self.approve(request)
        self.assertEqual(self.approve(request), order)
        self.assertEqual((order.product_qty, order.bom_id, order.project_id, order.production_group_id),
                         (1, self.bom, self.project, self.order.production_group_id))
        self.assertEqual(order.fabrication_replacement_id, request)
        self.assertEqual(self.count('mrp.production')['mrp.production'], before['mrp.production'] + 1)
        self.assertEqual({name: before[name] for name in LEDGERS}, self.count(*LEDGERS))
        self.assertEqual((self.release.batch_quantity, self.release.pending), (10, 1))
        with self.assertRaises(UserError):
            self.checker.action_release()

        # Components: one requisition for the exact shortage, then an independent check.
        fresh = self.new_lot('PC-R1')
        with self.assertRaises(UserError), self.cr.savepoint():
            self.produce(order, fresh, 1)
        buyer = request.with_user(self.approver)
        purchase = buyer.action_shortage()
        self.assertEqual(buyer.action_shortage()['res_id'], purchase['res_id'])
        lines = request.shortage_id.line_ids
        self.assertEqual((lines.product_id, sum(lines.mapped('quantity'))), (self.profile, 2))
        with self.assertRaises(UserError), self.cr.savepoint():
            self.check_components(request)
        self.receive(request.shortage_id)
        with self.assertRaises(AccessError):
            buyer.check_reference = 'SELF'
        self.check_components(request)
        with self.assertRaises(AccessError):
            request.with_user(self.inspector).check_reference = 'CHANGED'

        # Production: a new lot, and never more than the rejected quantity.
        for used in (bad, good, reworked):
            with self.assertRaises(UserError), self.cr.savepoint():
                self.produce(order, used, 1)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.env['change.production.qty'].with_user(self.approver).create(dict(
                mo_id=order.id, product_qty=2)).change_prod_qty()
            self.supply(2, 1)
            self.produce(order, fresh, 2)
        self.produce(order, fresh, 1)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.transfer(fresh, 1)
        self.assertEqual(self.release.pending, 1)

        # Quality: this panel needs its own casting record. The batch record does not cover it.
        with self.assertRaises(UserError):
            self.decide(fresh, 'pass', 'QC-10')
        self.evidence(request.with_user(self.inspector), 'MX-2')
        self.assertEqual(self.release.mix_batch, 'MX-1')
        with self.assertRaises(UserError):
            self.checker.action_release()
        self.decide(fresh, 'pass', 'QC-10')
        with self.assertRaises(AccessError):
            request.with_user(self.inspector).mix_batch = 'MX-3'
        self.checker.action_release()
        self.assertEqual((self.release.state, self.release.cleared, self.release.rejected, self.release.pending),
                         ('released', 10, 1, 0))
        self.assertEqual(self.release.completed, 11)
        self.assertAlmostEqual(self.release.yield_pct, 1000 / 11)

        # The reject stays on hold after release: no move, reservation, scrap or late pass.
        with self.assertRaises(UserError), self.cr.savepoint():
            self.transfer(bad, 1)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.transfer(bad, 1, self.env.company.scrap_location_id)
        self.assertFalse(self.quants._gather(self.panel, self.stock, lot_id=bad, qty=1))
        self.assertTrue(self.quants._gather(self.panel, self.stock, lot_id=fresh, qty=1))
        with self.assertRaises(UserError):
            self.decide(bad, 'pass', 'QC-11')
        with self.assertRaises(UserError):
            self.ask_replacement(self.rejection)

        self.accept_at_site(good | reworked | fresh)
        facts = self.release._facts()
        self.assertEqual((sum(facts.mapped('amount')), sum(facts.account_move_line_id.mapped('balance'))), (1000, 1000))
        self.assertEqual(self.release.finished_value, 1100)
        self.assertEqual(self.balance(self.clearing), 0)
        left = self.quants.search([('product_id', '=', self.panel.id), ('location_id.usage', '=', 'internal'),
                                   ('quantity', '!=', 0)])
        self.assertEqual((left.lot_id, left.quantity, left.value), (bad, 1, 100))
        self.assertIn(fresh, self.release.output_lots)
        self.assertIn(order, self.release.orders)
        self.assertEqual(self.release.gross_commitment, 60)
        html, _kind = self.env_manager['ir.actions.report'].with_context(
            force_report_rendering=True)._render_qweb_html('jakh_manufacturing.print_batch', self.release.ids)
        for token in (bad.name, fresh.name, 'QC-10', 'NCR-2'):
            self.assertIn(token, html.decode())

    def test_replacement_can_be_rejected_and_replaced(self):
        self.supply(24, 12)
        *_others, bad = self.rejected_batch()
        first = self.ask_replacement(self.rejection)
        order = self.approve(first)
        self.check_components(first)
        second_lot = self.new_lot('PC-R1')
        self.produce(order, second_lot, 1)
        again = self.decide(second_lot, 'reject', 'NCR-3')
        self.assertEqual((self.release.rejected, self.release.pending, self.release.to_replace), (2, 0, 1))
        with self.assertRaises(UserError):
            self.checker.action_release()
        second = self.ask_replacement(again)
        self.assertEqual(second.quantity, 1)
        order = self.approve(second)
        self.check_components(second)
        third_lot = self.new_lot('PC-R2')
        self.produce(order, third_lot, 1)
        self.evidence(second.with_user(self.inspector), 'MX-3')
        self.decide(third_lot, 'pass', 'QC-10')
        self.checker.action_release()
        self.assertEqual((self.release.cleared, self.release.rejected, self.release.completed), (10, 2, 12))
        for lot in (bad, second_lot):
            with self.assertRaises(UserError), self.cr.savepoint():
                self.transfer(lot, 1)

    def test_refused_request(self):
        self.supply(22, 11)
        self.rejected_batch()
        request = self.ask_replacement(self.rejection)
        orders = self.count('mrp.production')
        manager = request.with_user(self.approver)
        with self.assertRaises(UserError):
            manager.action_refuse()
        manager.decision_note = 'Assess a repair first'
        with self.assertRaises(AccessError):
            request.with_user(self.inspector).action_refuse()
        manager.action_refuse()
        self.assertEqual((request.state, request.decided_by), ('refused', self.approver))
        with self.assertRaises(UserError):
            manager.action_approve()
        with self.assertRaises(AccessError):
            manager.decision_note = 'Rewritten'
        self.assertEqual(orders, self.count('mrp.production'))
        self.assertEqual(self.release.to_replace, 1)
        self.assertNotEqual(self.ask_replacement(self.rejection), request)

    def test_only_a_final_rejection_qualifies(self):
        self.supply(22, 11)
        good, held, _spare = self.run_batch(8, 1, 1)
        for decision in (self.decide(good, 'pass', 'QC-8'), self.decide(held, 'hold', 'QC-9'),
                         self.decide(held, 'rework', 'NCR-1')):
            with self.assertRaises(UserError):
                self.ask_replacement(decision)
        with self.assertRaises(UserError):
            self.checker.action_replacement()

    def test_rework_continues_beside_an_open_replacement(self):
        self.supply(22, 11)
        good, repair, bad = self.run_batch(8, 1, 1)
        self.decide(good, 'pass', 'QC-8')
        self.decide(repair, 'rework', 'NCR-1')
        request = self.ask_replacement(self.decide(bad, 'reject', 'NCR-2'))
        self.approve(request)
        self.decide(repair, 'pass', 'QC-9', 'RW-1')
        self.assertEqual((self.release.cleared, self.release.pending), (9, 1))

    def test_replacement_in_two_lots(self):
        self.supply(24, 12)
        good, bad = self.run_batch(8, 2)
        self.decide(good, 'pass', 'QC-8')
        request = self.ask_replacement(self.decide(bad, 'reject', 'NCR-2'))
        self.assertEqual(request.quantity, 2)
        order = self.approve(request)
        self.check_components(request)
        lots = [self.new_lot('PC-R1'), self.new_lot('PC-R2')]
        rest = self.produce(order, lots[0], 1, keep_open=True)
        self.assertEqual((rest.fabrication_replacement_id, rest.product_qty), (request, 1))
        self.evidence(request.with_user(self.inspector), 'MX-2')
        with self.assertRaises(UserError):
            self.decide(lots[0], 'pass', 'QC-9')
        self.produce(rest, lots[1], 1)
        self.decide(lots[0], 'pass', 'QC-9')
        self.checker.evidence = 'Batch summary'
        with self.assertRaises(UserError):
            self.checker.action_release()
        self.decide(lots[1], 'pass', 'QC-10')
        self.checker.action_release()
        self.assertEqual((self.release.cleared, self.release.completed), (10, 12))

    def test_links_cannot_be_forged(self):
        self.supply(22, 11)
        self.rejected_batch()
        request = self.ask_replacement(self.rejection)
        order = self.approve(request)
        Order = self.env['mrp.production'].with_user(self.approver)
        values = dict(product_id=self.panel.id, bom_id=self.bom.id, product_qty=1)
        for forged in (dict(fabrication_replacement_id=request.id),
                       dict(production_group_id=self.order.production_group_id.id)):
            with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
                Order.create(dict(values, **forged))
        with self.assertRaises(AccessError), self.cr.savepoint():
            Order.with_context(default_fabrication_replacement_id=request.id).create(dict(values))
        with self.assertRaises(AccessError), self.cr.savepoint():
            order.fabrication_replacement_id = False
        # Leaving the group would leave every hold, cap and trace behind.
        group = self.env['mrp.production.group'].create(dict(name='Elsewhere'))
        for target in (order, self.order):
            with self.assertRaises(UserError), self.cr.savepoint():
                target.production_group_id = group
        loose = Order.create(dict(values))
        with self.assertRaises(UserError), self.cr.savepoint():
            loose.production_group_id = self.order.production_group_id
        duplicate = order.copy()
        self.assertFalse(duplicate.fabrication_replacement_id)
        self.assertNotEqual(duplicate.production_group_id, order.production_group_id)
        with self.assertRaises(UserError), self.cr.savepoint():
            order.action_cancel()
        for values in (dict(state='refused'), dict(quantity=9), dict(production_id=False), dict(checked_by=1)):
            with self.assertRaises(AccessError):
                request.with_user(self.approver).write(values)
        with self.assertRaises(AccessError):
            request.with_user(self.manager).unlink()

    def test_company_and_role_scope(self):
        self.supply(22, 11)
        self.rejected_batch()
        request = self.ask_replacement(self.rejection)
        company = self.env['res.company'].create(dict(name='Other synthetic company'))
        outsider = new_test_user(self.env, login='replacement.other', groups='jakh_core.group_manager,mrp.group_mrp_user',
                                 company_id=company.id, company_ids=[Command.set(company.ids)])
        rows = self.env[request._name]
        self.assertFalse(rows.with_user(outsider).search([('id', '=', request.id)]))
        for user in (outsider, self.operator):
            with self.assertRaises(AccessError):
                request.with_user(user).read(['reason'])
            with self.assertRaises(AccessError):
                request.with_user(user).action_approve()
        with self.assertRaises(AccessError):
            self.ask_replacement(self.rejection, user=outsider)
        self.assertEqual(request.with_user(self.receiver).reason, 'Cracked lifting insert')


@tagged('post_install', '-at_install', 'jakh')
class TestReplacementArabic(TestReplacement):
    language = 'ar_001'
    allow_inherited_tests_method = True

    def test_one_replacement_completes_the_batch(self):
        super().test_one_replacement_completes_the_batch()
        view = self.env_manager['jakh.fabrication.replacement'].get_view(view_type='form')['arch']
        self.assertIn('اعتماد الاستبدال', view)
        self.assertEqual(self.env['jakh.fabrication.replacement'].fields_get(['cause'])['cause']['string'], 'سبب الخلل')


@tagged('post_install', '-at_install', 'jakh')
class TestCatalog(BatchCase):
    def test_every_term_has_arabic(self):
        """Labels, messages and constraint texts. Nothing reaches an Arabic user in English."""
        rows = TranslationModuleReader(self.env.cr, ['jakh_manufacturing'], lang='ar_001')
        with file_open('jakh_manufacturing/i18n/ar.po', 'rb') as source:
            entries = [row for row in PoFileReader(source) if row['value']]
        known = {row['src'] for row in entries}
        # A screen shows a translation only if the catalogue names that screen, not just the words.
        placed = {(row['src'], row['type'], row['name'], row['imd_name']) for row in entries if row['type'] != 'code'}
        rows = list(rows)
        self.assertFalse({row[4] for row in rows} - known)
        # Text in the program is shown in Arabic only if the catalogue marks it as program text.
        # The two kinds are separate: text of the browser screens is marked as such.
        browser = {row[4] for row in rows if row[1] == 'code' and '/static/' in str(row[2])}
        spoken = code_translations.get_python_translations('jakh_manufacturing', 'ar_001')
        self.assertFalse({row[4] for row in rows if row[1] == 'code' and '/static/' not in str(row[2])} - set(spoken))
        shown = {row['id'] for row in code_translations.get_web_translations('jakh_manufacturing', 'ar_001')['messages']}
        self.assertFalse(browser - shown)
        self.assertFalse({(row[4], row[1], row[2], str(row[3]).rpartition('.')[2]) for row in rows if row[1] != 'code'} - placed)
