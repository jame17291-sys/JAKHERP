"""A supplier recalls a heat. Everything made from it is found, held and decided."""
from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import Form, tagged
from odoo.tests.common import new_test_user
from .test_relabel import RelabelCase
from .test_sharing import SharingCase


class NoticeCase(SharingCase, RelabelCase):
    late = True

    def setUp(self):
        super().setUp()
        self.judge = new_test_user(self.env, login='fab.judge', groups='jakh_core.group_quality')

    def draft_notice(self, lots, user=None, **values):
        return self.env['jakh.fabrication.notice'].with_user(user or self.inspector).create(dict(dict(
            supplier_id=self.supplier.id, reference='SR-77', reason='Yield strength below certificate', lot_ids=[Command.set(lots.ids)]), **values))

    def recall(self, lots, **values):
        notice = self.draft_notice(lots, **values)
        notice.action_raise()
        self.assertEqual(notice.state, 'open')
        return notice

    def line(self, notice, lot, user=None):
        self.env.invalidate_all()
        return notice.line_ids.filtered(lambda row: row.lot_id == lot).with_user(user or self.judge)

    def judge_lot(self, notice, lot, decision, evidence='LAB-77', user=None):
        row = self.line(notice, lot, user)
        row.evidence = evidence
        getattr(row, 'action_clear' if decision == 'clear' else 'action_remove')()
        self.env.invalidate_all()
        return row

    def held(self, lots):
        return self.env['stock.move.line'].sudo()._held_fabrication_lots(lots)

    def send_back(self, order, quantity):
        """The storekeeper's ordinary return to the supplier."""
        picking = self.env['stock.picking'].browse(order.picking_ids.action_return()['res_id'])
        picking.move_ids.product_uom_qty = quantity
        picking.move_ids.to_refund = True
        picking.move_ids.location_id = self.stock
        picking.action_confirm()
        picking.action_assign()
        self.assertEqual(sum(picking.move_ids.mapped('quantity')), quantity)
        picking.move_ids.picked = True
        picking.move_ids._action_done()
        return picking


@tagged('post_install', '-at_install', 'jakh')
class TestNotice(NoticeCase):

    def test_everything_made_from_a_heat_is_found(self):
        self.supply(30, 14)
        lots = self.make_and_release(6, 4)
        first, second = lots
        self.share(first, 2)
        self.time_passes()
        before = self.count('account.move', 'stock.move')
        notice = self.recall(self.heat)
        self.assertEqual(before, self.count(*before))  # A hold moves and books nothing.
        self.assertEqual(notice.line_ids.lot_id, self.heat | lots)
        self.assertEqual(notice.line_ids.mapped('release_id'), self.first)
        self.assertEqual([(row.on_hand, row.on_site) for row in notice.line_ids], [(10, 0), (6, 0), (4, 0)])
        self.assertEqual((notice.waiting, self.release.open_notices), (3, 'PC-LOT-1, PC-LOT-2'))
        self.assertEqual(self.held(self.heat | lots), set((self.heat | lots).ids))
        self.refuse(lambda: self.transfer(first, 1))
        self.refuse(lambda: self.transfer(self.heat, 1))
        # The other project holds the same lot, so its batch is stopped as well.
        self.work_on(self.second)
        self.start()
        self.buy(self.profile, 4, 30, lot=self.env['stock.lot'].create(dict(name='HEAT-2', product_id=self.profile.id)))
        own = self.make(self.order, 'PC-B', 2)
        self.decide(own, 'pass', 'QC-B')
        self.checker.evidence = 'Batch summary'
        self.refuse(self.checker.action_release)
        self.assertFalse(self.held(own))

        # One lot is tested and safe. It is free at once, the others are not.
        self.refuse(lambda: self.line(notice, first).action_clear())  # No evidence yet.
        self.line(notice, first).evidence = 'LAB-77'
        self.refuse(self.line(notice, first, self.inspector).action_clear, AccessError)  # Who raised the hold does not lift it.
        with self.env.cr.savepoint() as undone:
            # Unless the company chose so, as another director closes the recall anyway.
            notice.sudo().company_id.jakh_recall_raiser_decides = True
            self.line(notice, first, self.inspector).action_clear()
            self.assertEqual(self.line(notice, first).decision, 'clear')
            undone.rollback()
        self.env.invalidate_all()
        self.judge_lot(notice, first, 'clear')
        self.assertEqual(self.held(self.heat | lots), set((self.heat | second).ids))
        self.checker.action_release()
        self.work_on(self.first)
        self.assertEqual(self.release.open_notices, 'PC-LOT-2')

        # The other lot is scrapped by the batch, and the bars go back to the supplier.
        manager = notice.with_user(self.approver)
        self.refuse(manager.action_close)
        self.judge_lot(notice, second, 'remove')
        self.judge_lot(notice, self.heat, 'remove')
        self.refuse(manager.action_close)
        scrap = self.env['jakh.fabrication.scrap'].with_user(self.inspector).create(dict(
            release_id=self.first.id, kind='finished', lot_id=second.id, product_id=self.panel.id, quantity=4, cause='recall', note='Weak bars'))
        money = scrap.with_user(self.finance)
        self.assertEqual(money.usual, 'company')
        money.charge = 'company'
        self.time_passes()
        money.action_post()
        self.send_back(self.steel, 10)
        manager.conclusion = 'Mill mixed two casts'
        self.refuse(lambda: notice.with_user(self.manager).with_user(self.inspector).action_close(), AccessError)
        manager.action_close()
        self.assertEqual((notice.state, notice.waiting), ('closed', 0))
        # Lots taken out of use stay blocked if they ever come back. The safe one stays free.
        self.assertEqual(self.held(self.heat | lots), set((self.heat | second).ids))
        self.refuse(lambda: manager.write(dict(conclusion='Other')), AccessError)
        self.assertEqual(self.first.to_replace, 4 + 2)

    def test_units_on_site_and_supplier_credit(self):
        self.supply(20, 10)
        lots = self.make_and_release(6, 4)
        first, second = lots
        self.accept_at_site(lots)
        notice = self.recall(self.heat, user=self.manager)
        self.assertEqual([(row.on_hand, row.on_site) for row in notice.line_ids], [(0, 0), (0, 6), (0, 4)])
        self.judge_lot(notice, first, 'clear', 'Core test CT-1')
        self.judge_lot(notice, second, 'remove', 'Core test CT-2')
        self.judge_lot(notice, self.heat, 'remove')
        closer = notice.with_user(self.approver)
        closer.conclusion = 'Four panels replaced'
        self.refuse(closer.action_close)
        self.line(notice, second, self.pm).removal_reference = 'WIR-90 cut out and destroyed'
        closer.action_close()
        bill = self.bill(self.steel, 30)
        note = self.credit(bill, 30, 8)
        books = notice.with_user(self.finance)
        self.refuse(lambda: books.write(dict(credit_ids=[Command.set(bill.ids)])))
        books.credit_ids = note
        self.refuse(lambda: books.write(dict(conclusion='x')), AccessError)
        self.refuse(lambda: notice.with_user(self.inspector).write(dict(credit_ids=[Command.clear()])), AccessError)

    def test_reserved_bars_are_replaced_before_use(self):
        self.supply(20, 10)
        self.order.action_assign()
        self.checker.check_reference = 'IN-01'
        self.checker.action_check()
        self.assertTrue(self.release.checked_by)
        good = self.env['stock.lot'].create(dict(name='HEAT-2', product_id=self.profile.id))
        self.buy(self.profile, 20, 30, lot=good)
        notice = self.recall(self.heat)
        self.assertFalse(self.release.checked_by)
        self.assertFalse(self.order.move_raw_ids.move_line_ids.lot_id)
        self.order.action_assign()
        self.assertEqual(self.order.move_raw_ids.move_line_ids.lot_id, good)
        self.checker.check_reference = 'IN-02'
        self.checker.action_check()
        self.evidence(self.checker)
        lot = self.new_lot('PC-LOT-1')
        self.produce(self.order, lot, 10)
        self.assertFalse(notice.sudo()._held_lots(lot))
        self.assertEqual(notice.line_ids.lot_id, self.heat)
        self.decide(lot, 'pass', 'QC-1')

    def test_new_numbers_and_repairs_stay_on_hold(self):
        self.supply(20, 10)
        lot, = self.run_batch(10)
        notice = self.recall(self.heat)
        self.refuse(lambda: self.decide(lot, 'pass', 'QC-1'))
        self.time_passes()
        new = self.split(lot, [('PC-A', 2)])
        self.assertEqual(self.held(lot | new), set((lot | new).ids))
        self.assertEqual(notice.waiting, 2)
        notice.action_find()
        self.env.invalidate_all()
        self.assertEqual((notice.line_ids.lot_id, notice.waiting), (self.heat | lot | new, 3))
        # When the bars themselves prove safe, so is everything made from them.
        self.judge_lot(notice, self.heat, 'clear', 'Mill certificate corrected')
        self.assertFalse(notice.sudo()._held_lots(self.heat | lot | new))
        self.assertEqual((notice.waiting, set(notice.line_ids.mapped('on_hold'))), (0, {False}))
        closer = notice.with_user(self.approver)
        closer.conclusion = 'Certificate corrected'
        closer.action_close()
        self.decide(lot, 'pass', 'QC-1')

    def test_who_may_do_what(self):
        self.supply(20, 10)
        lots = self.make_and_release(10)
        for user in (self.finance, self.operator, self.receiver, self.pm):
            self.refuse(lambda user=user: self.draft_notice(self.heat, user=user), AccessError)
        self.refuse(lambda: self.draft_notice(self.heat, state='open'), AccessError)
        self.refuse(self.draft_notice(lots).action_raise)  # Not delivered by the supplier.
        draft = self.draft_notice(self.heat)
        self.assertFalse(self.held(self.heat | lots))
        self.assertEqual(draft.choice_lots, self.heat)
        draft.action_cancel()
        self.refuse(draft.action_raise)
        notice = self.recall(self.heat)
        self.refuse(notice.action_cancel)
        self.refuse(notice.unlink, AccessError)
        self.refuse(lambda: notice.write(dict(lot_ids=[Command.clear()])), AccessError)
        row = self.line(notice, lots)
        for change in (dict(decision='clear'), dict(lot_id=self.heat.id), dict(release_id=False)):
            self.refuse(lambda change=change: row.write(change), AccessError)
        self.refuse(row.unlink, AccessError)
        self.refuse(lambda: row.create(dict(notice_id=notice.id, lot_id=lots.id)), AccessError)
        row.evidence = 'LAB-1'
        for user in (self.finance, self.operator, self.receiver, self.approver):
            self.refuse(row.with_user(user).action_clear, AccessError)
        # Staff of another project learn that more lots exist, not which ones.
        self.project.sudo().privacy_visibility = 'followers'
        outsider = self.staff('quality_hse', project_scope='assigned', project_ids=[Command.set(self.second.sudo().project_id.ids)])
        seen = notice.with_user(outsider)
        self.env.invalidate_all()
        self.assertEqual((seen.hidden_lots, self.env['jakh.fabrication.notice.line'].with_user(outsider).search([]).lot_id), (1, self.heat))
        self.refuse(row.with_user(outsider).action_clear, AccessError)
        with Form(notice.with_user(self.judge)) as form:
            self.assertEqual(form.waiting, 2)


@tagged('post_install', '-at_install', 'jakh')
class TestNoticeArabic(TestNotice):
    language = 'ar_001'
    allow_inherited_tests_method = True
