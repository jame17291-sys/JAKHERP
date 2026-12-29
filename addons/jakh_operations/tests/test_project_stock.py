"""Stock bought for one project is kept for it when the company asks for that."""
from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_core.models.access_setup import _APPLY_TOKEN
from odoo.tests import Form, tagged

from .test_late_prices import LatePriceCase


class KeptStockCase(LatePriceCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.jakh_keep_project_stock = True
        user = cls.env['res.users'].with_context(no_reset_password=True)
        groups = {name: cls.env.ref('jakh_core.' + name).id for name in ('group_project_manager', 'group_storekeeper', 'group_manager')}
        make = lambda name, group: user.create({'name': name, 'login': 'kept-' + name, 'company_id': cls.company.id,
                                                'company_ids': [Command.set(cls.company.ids)], 'group_ids': [Command.link(groups[group])]})
        cls.giver, cls.asker = make('giver', 'group_project_manager'), make('asker', 'group_project_manager')
        cls.keeper, cls.director = make('keeper', 'group_storekeeper'), make('director', 'group_manager')
        cls.project.user_id, cls.other.user_id = cls.giver, cls.asker

    def words(self, text):
        """The message in English. In Arabic the refusal itself is what counts."""
        return text if (self.env.user.lang or 'en_US').startswith('en') else '.'

    def demand(self, quantity, project=None, store=None):
        project = project or self.project
        contract = self.contract if project == self.project else self.other_contract
        demand = self.env['jakh.material.request'].with_user(self.manager).create({
            'name': 'Kept stock demand', 'project_id': project.id, 'wbs_id': contract.line_ids.wbs_id.id, 'contract_line_id': contract.line_ids.id,
            'location_id': contract.line_ids.location_id.id, 'product_id': self.steel.id, 'quantity': quantity,
            'source_location_id': (store or self.store).id, 'consumption_location_id': self.consumption.id, 'reason': 'Steelwork'})
        demand.action_submit()
        demand.action_approve()
        return demand

    def issue(self, quantity, project=None, store=None):
        move = self.env['stock.picking'].with_user(self.manager).browse(
            self.demand(quantity, project, store).action_prepare_issue()['res_id']).move_ids
        move.write({'quantity': quantity, 'picked': True})
        move._action_done()
        return move.sudo()

    def carry(self, quantity, source, target):
        move = self.env['stock.move'].create({
            'product_id': self.steel.id, 'uom_id': self.steel.uom_id.id, 'product_uom_qty': quantity, 'company_id': self.company.id,
            'location_id': source.id, 'location_dest_id': target.id})
        move._action_confirm()
        move.write({'quantity': quantity, 'picked': True})
        move._action_done()
        return move

    def kept(self, project=None, lot=False):
        self.env.invalidate_all()
        rows = self.env['jakh.project.stock'].search([('project_id', '=', (project or self.project).id), ('product_id', '=', self.steel.id)])
        return sum((rows.filtered(lambda row: row.lot_id == lot) if lot else rows).mapped('quantity'))

    def in_one_second(self):
        """Everything so far as if it had happened within the same second."""
        self.env.flush_all()
        self.env.cr.execute("UPDATE stock_move_line SET date = '2026-12-01 08:00:00' WHERE product_id = %s", [self.steel.id])
        self.env.cr.execute("UPDATE jakh_project_stock_release SET approved_at = '2026-12-01 08:00:00' WHERE product_id = %s", [self.steel.id])

    def ask(self, quantity, giver=None, taker=None, user=None, submit=True, **values):
        row = self.env['jakh.project.stock.release'].with_user(user or self.keeper).create(dict({
            'from_project_id': (giver or self.project).id, 'to_project_id': (self.other if taker is None else taker).id, 'product_id': self.steel.id,
            'location_id': self.store.id, 'quantity': quantity, 'reason': 'Urgent slab'}, **values))
        if submit:
            row.action_submit()
        return row


@tagged('post_install', '-at_install', 'jakh')
class TestProjectStock(KeptStockCase):
    def test_off_changes_nothing(self):
        self.assertFalse(self.env['res.company'].new({}).jakh_keep_project_stock)
        self.company.jakh_keep_project_stock = False
        self.buy(10, 10, jakh_wbs_id=self.wbs.id)
        self.assertEqual(self.kept(), 0)
        demand = self.demand(8, self.other)
        self.assertEqual((demand.available_quantity, demand.kept_quantity, demand.shortage_quantity), (10, 0, 0))
        self.issue(8, self.other)
        with self.assertRaisesRegex(UserError, self.words('No release is needed')):
            self.ask(1)

    def test_another_project_takes_only_what_nobody_holds(self):
        self.buy(10, 10, jakh_wbs_id=self.wbs.id)
        self.buy(5, 10)
        demand = self.demand(8, self.other)
        self.assertEqual((demand.available_quantity, demand.kept_quantity, demand.shortage_quantity), (5, 10, 3))
        with self.assertRaisesRegex(UserError, self.words('kept for other projects')):
            demand.with_user(self.manager).action_prepare_issue()
        self.issue(5, self.other)
        self.assertEqual((self.kept(), self.kept(self.other)), (10, 0))
        # The project itself uses what it holds, and nothing is left behind.
        self.issue(10)
        self.assertEqual(self.kept(), 0)

    def test_a_quantity_typed_by_hand_is_checked_too(self):
        self.buy(10, 10, jakh_wbs_id=self.wbs.id)
        self.buy(5, 10)
        demand = self.demand(8, self.other)
        demand.issue_quantity = 4
        picking = self.env['stock.picking'].browse(demand.action_prepare_issue()['res_id'])
        picking.move_ids.write({'quantity': 6, 'picked': True})
        with self.assertRaisesRegex(UserError, self.words('kept for other')), self.cr.savepoint():
            picking.move_ids._action_done()
        picking.move_ids.write({'quantity': 4, 'picked': True})
        picking.move_ids._action_done()
        self.assertEqual(demand.issued_quantity, 4)

    def test_reserved_stock_is_not_kept_twice(self):
        self.buy(10, 10, jakh_wbs_id=self.wbs.id)
        self.buy(5, 10)
        mine = self.demand(6)
        picking = self.env['stock.picking'].browse(mine.action_prepare_issue()['res_id'])
        self.assertEqual(picking.state, 'assigned')
        demand = self.demand(8, self.other)
        # Nine are not reserved. Four of them are still kept for the first project.
        self.assertEqual((demand.available_quantity, demand.kept_quantity), (5, 4))
        with self.assertRaisesRegex(UserError, self.words('has not reserved')), self.cr.savepoint():
            self.ask(5)
        self.ask(4)

    def test_returns_and_overuse(self):
        self.buy(4, 10)
        order = self.buy(10, 10, jakh_wbs_id=self.wbs.id)
        issue = self.issue(12)
        self.assertEqual(self.kept(), 0)
        self.time_passes()
        self.give_back(issue, 3)
        self.assertEqual(self.kept(), 3)
        # What it took beyond its own is no debt: its next delivery is kept in full.
        self.issue(5)
        self.time_passes()
        self.buy(6, 10, jakh_wbs_id=self.wbs.id)
        self.assertEqual(self.kept(), 6)
        back = self.env['stock.picking'].browse(order.picking_ids.action_return()['res_id'])
        back.move_ids.product_uom_qty = 2
        back.action_confirm()
        back.move_ids.write({'quantity': 2, 'picked': True})
        back.move_ids._action_done()
        self.assertEqual(self.kept(), 4)

    def test_a_release_moves_the_right_and_no_money(self):
        self.bill(self.buy(10, 10, jakh_wbs_id=self.wbs.id))
        demand = self.demand(4, self.other)
        action = demand.with_user(self.keeper).action_use_project_stock()
        with Form(self.env['jakh.project.stock.release'].with_user(self.keeper).with_context(action['context'])) as form:
            self.assertEqual(form.quantity, 4)
            self.assertEqual(form.holder_ids.ids, self.project.ids)
            form.from_project_id = self.project
            self.assertEqual(form.held_quantity, 10)
        row = form.record
        row.action_submit()
        self.assertEqual((row.activity_ids.user_id, row.material_request_id), (self.giver, demand))
        for person in (self.keeper, self.asker):
            with self.assertRaises(AccessError), self.cr.savepoint():
                row.with_user(person).action_approve()
        self.assertTrue(row.with_user(self.giver).can_decide)
        row.with_user(self.giver).action_approve()
        self.assertEqual((row.state, row.approved_by, len(row.activity_ids)), ('approved', self.giver, 0))
        self.assertEqual((self.kept(), self.kept(self.other)), (6, 4))
        self.check(tower=0, stock=100)
        self.issue(4, self.other)
        self.check(tower=0, stock=60, villa=40)
        self.assertEqual((self.kept(), self.kept(self.other)), (6, 0))

    def test_surplus_for_everyone(self):
        self.buy(10, 10, jakh_wbs_id=self.wbs.id)
        row = self.ask(7, taker=self.env['project.project'], user=self.giver)
        # The project's manager asked, so a Director decides.
        self.assertIn(self.director, row.sudo().activity_ids.user_id)
        self.assertNotIn(self.giver, row.sudo().activity_ids.user_id)
        with self.assertRaises(AccessError), self.cr.savepoint():
            row.with_user(self.giver).action_approve()
        row.with_user(self.director).action_approve()
        self.assertEqual(self.kept(), 3)
        self.issue(7, self.other)

    def test_refuse_cancel_and_evidence(self):
        self.buy(10, 10, jakh_wbs_id=self.wbs.id)
        row = self.ask(2)
        with self.assertRaisesRegex(UserError, self.words('Record why')), self.cr.savepoint():
            row.with_user(self.giver).action_refuse()
        with self.assertRaises(UserError), self.cr.savepoint():
            row.with_user(self.keeper).write({'decision_note': 'Yes'})
        row.with_user(self.giver).decision_note = 'We pour on Monday'
        row.with_user(self.giver).action_refuse()
        with self.assertRaises(UserError), self.cr.savepoint():
            row.with_user(self.giver).action_approve()
        with self.assertRaises(UserError), self.cr.savepoint():
            row.with_user(self.keeper).unlink()
        with self.assertRaises(AccessError), self.cr.savepoint():
            row.with_user(self.director).write({'state': 'approved'})
        self.assertEqual(self.kept(), 10)
        other = self.ask(2)
        with self.assertRaises(UserError), self.cr.savepoint():
            other.with_user(self.asker).action_cancel()
        other.action_cancel()
        self.assertEqual(other.state, 'cancelled')
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.ask(1, submit=False, state='approved')
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.ask(1, submit=False, material_request_id=self.demand(1).id)

    def test_the_stock_is_checked_again_at_approval(self):
        self.buy(10, 10, jakh_wbs_id=self.wbs.id)
        row = self.ask(8)
        self.issue(5)
        with self.assertRaisesRegex(UserError, self.words('holds only')), self.cr.savepoint():
            row.with_user(self.giver).action_approve()

    def test_the_own_site_store_belongs_to_the_project(self):
        self.buy(10, 10)
        site = self.env['stock.warehouse'].create({'name': 'Villa store', 'code': 'VLST', 'company_id': self.company.id})
        self.other.jakh_warehouse_id = site
        self.buy(6, 10, jakh_wbs_id=self.wbs.id)
        self.carry(7, self.store, site.lot_stock_id)
        self.assertEqual((self.kept(), self.kept(self.other)), (6, 7))
        with self.assertRaisesRegex(UserError, self.words('kept for other')), self.cr.savepoint():
            self.carry(4, self.store, site.lot_stock_id)
        with self.assertRaisesRegex(UserError, self.words('kept for other')), self.cr.savepoint():
            self.issue(1, store=site.lot_stock_id)
        with self.assertRaisesRegex(ValidationError, self.words('own site store')), self.cr.savepoint():
            self.ask(1, giver=self.other, taker=self.env['project.project'], location_id=site.lot_stock_id.id)
        self.ask(2, giver=self.other, taker=self.project, location_id=site.lot_stock_id.id).with_user(self.asker).action_approve()
        self.assertEqual((self.kept(), self.kept(self.other)), (8, 5))
        self.issue(2, store=site.lot_stock_id)
        # Back in the general store it is still the project's.
        self.carry(5, site.lot_stock_id, self.store)
        self.assertEqual((self.kept(), self.kept(self.other)), (6, 5))
        self.in_one_second()
        self.assertEqual((self.kept(), self.kept(self.other)), (6, 5))

    def test_movements_of_the_same_second_keep_their_order(self):
        self.buy(10, 10)
        self.issue(4)  # Nobody's stock, so the project owes nothing for it.
        self.buy(6, 10, jakh_wbs_id=self.wbs.id)
        self.ask(2).with_user(self.giver).action_approve()
        self.issue(3)
        self.assertEqual((self.kept(), self.kept(self.other)), (1, 2))
        self.in_one_second()
        self.assertEqual((self.kept(), self.kept(self.other)), (1, 2))

    def test_a_loan_from_the_workshop_keeps_its_order_too(self):
        """Counted before the delivery, a loan of the same second would leave the lender with everything."""
        self.buy(20, 10, jakh_wbs_id=self.wbs.id)
        self.env['jakh.project.stock.release'].with_user(self.director)._grant(
            self.project, self.other, self.steel, self.store, 8, 'Agreed by two managers', self.asker)
        self.in_one_second()
        self.assertEqual((self.kept(), self.kept(self.other)), (12, 8))

    def test_a_closed_project_holds_nothing(self):
        self.buy(10, 10, jakh_wbs_id=self.wbs.id)
        self.env.flush_all()
        self.env.cr.execute('UPDATE project_project SET jakh_workflow_closed = TRUE WHERE id = %s', [self.project.id])
        self.assertEqual(self.kept(), 0)
        self.issue(10, self.other)

    def test_people_see_only_their_projects(self):
        self.buy(10, 10, jakh_wbs_id=self.wbs.id)
        self.asker.sudo().with_context(_jakh_access_apply=_APPLY_TOKEN).write({'jakh_access_managed': True, 'jakh_project_scope': 'assigned',
                                 'jakh_allowed_project_ids': [Command.set(self.other.ids)]})
        self.assertFalse(self.env['jakh.project.stock'].with_user(self.asker).search([('project_id', '=', self.project.id)]))
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.ask(1, user=self.asker, submit=False)


@tagged('post_install', '-at_install', 'jakh')
class TestLotStock(KeptStockCase):
    tracking = 'lot'

    def test_the_lots_of_another_project_are_passed_over(self):
        self.buy(10, 10, 'L1', jakh_wbs_id=self.wbs.id)
        self.buy(5, 10, 'L2')
        demand = self.demand(5, self.other)
        self.assertEqual((demand.available_quantity, demand.kept_quantity), (5, 10))
        picking = self.env['stock.picking'].browse(demand.action_prepare_issue()['res_id'])
        self.assertEqual(picking.move_ids.move_line_ids.lot_id, self.lot('L2'))
        picking.move_ids.move_line_ids.lot_id = self.lot('L1')
        picking.move_ids.picked = True
        with self.assertRaisesRegex(UserError, self.words('kept for other')), self.cr.savepoint():
            picking.move_ids._action_done()
        with self.assertRaisesRegex(UserError, self.words('Choose the lot')), self.cr.savepoint():
            self.ask(1)
        self.ask(3, lot_id=self.lot('L1').id).with_user(self.giver).action_approve()
        self.assertEqual((self.kept(lot=self.lot('L1')), self.kept(self.other, self.lot('L1'))), (7, 3))
