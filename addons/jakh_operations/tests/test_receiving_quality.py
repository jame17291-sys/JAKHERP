"""Goods are checked at the receiving deck; what fails goes back, is accepted, or is scrapped, and the money follows."""
import base64
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, tagged

from .test_project_stock import KeptStockCase

PIXEL = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')


class QualityCase(KeptStockCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.jakh_keep_project_stock = False
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        make = lambda name, group: Users.create({
            'name': name, 'login': 'quality-' + name, 'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)],
            'group_ids': [Command.link(cls.env.ref('jakh_core.' + group).id)]})
        cls.inspector, cls.buyer, cls.engineer = make('inspector', 'group_quality'), make('buyer', 'group_procurement'), make('engineer', 'group_technical')
        cls.env['jakh.quality.point'].search([]).active = False
        cls.point = cls.env['jakh.quality.point'].with_user(cls.inspector).create({'name': 'All goods', 'photo_required': False})
        cls.warehouse = cls.store.warehouse_id

    def checks(self, order):
        return self.env['jakh.quality.check'].with_user(self.inspector).search([('picking_id', 'in', order.picking_ids.ids)], order='id')

    def reject(self, order, quantity, cause='damaged', check=None):
        check = check or self.checks(order)
        check.write({'rejected_quantity': quantity, 'cause': cause, 'note': 'Bent'})
        check.action_complete()
        return check.rejection_ids

    def decide(self, row, decision, approver, proposer=None):
        row = row.with_user(proposer or self.inspector)
        row.write({'decision': decision, 'decision_reason': 'Agreed on the phone'})
        row.action_propose()
        row.with_user(approver).action_approve()
        return row

    def send_back(self, row):
        row = row.with_user(self.keeper)
        row.delivery_reference = 'DN-7'
        row.action_send_back()
        self.time_passes()
        return row

    def free(self, place=None):
        self.env.invalidate_all()
        return self.env['stock.quant']._get_available_quantity(self.steel, place or self.store)

    def on_hand(self, kind):
        self.env.invalidate_all()
        place = self.warehouse._jakh_quality_place(kind)
        return sum(self.env['stock.quant'].search([('location_id', '=', place.id), ('product_id', '=', self.steel.id)]).mapped('quantity'))


@tagged('post_install', '-at_install', 'jakh')
class TestReceivingQuality(QualityCase):
    def test_without_a_control_point_nothing_changes(self):
        self.point.active = False
        order = self.buy(10, 10)
        self.assertFalse(self.checks(order))
        self.assertEqual(self.free(), 10)

    def test_goods_wait_and_then_go_to_their_shelf(self):
        shelf = self.env['stock.location'].create({'name': 'Rack 1', 'location_id': self.store.id, 'usage': 'internal'})
        self.env['stock.putaway.rule'].create({'product_id': self.steel.id, 'location_in_id': self.store.id, 'location_out_id': shelf.id})
        order = self.buy(10, 10, jakh_wbs_id=self.wbs.id)
        check = self.checks(order)
        self.assertEqual((check.quantity, check.state, check.project_id, check.partner_id), (10, 'waiting', self.project, self.vendor))
        self.assertEqual((self.free(), self.on_hand('inspection')), (0, 10))
        # Received and owned, but not usable.
        self.assertEqual((order.order_line.qty_received, self.steel.total_value), (10, 100))
        demand = self.demand(4)
        self.assertEqual((demand.available_quantity, demand.shortage_quantity), (0, 4))
        check.action_complete()
        self.assertEqual((check.result, check.pass_rate, self.on_hand('inspection')), ('pass', 100, 0))
        self.assertEqual(self.free(shelf), 10)
        self.issue(4)
        self.assertEqual(self.steel.total_value, 60)

    def test_nobody_moves_goods_out_of_a_hold(self):
        self.buy(10, 10)
        place = self.warehouse._jakh_quality_place('inspection')
        with self.assertRaisesRegex(UserError, self.words('move only through')):
            self.carry(1, place, self.store)
        with self.assertRaisesRegex(UserError, self.words('move only through')):
            self.carry(0.5, self.store, self.warehouse._jakh_quality_place('quarantine'))
        with self.assertRaises(AccessError):
            place.jakh_quality_hold = False
        with self.assertRaises(AccessError):
            self.env['jakh.quality.check'].create({'point_id': self.point.id, 'company_id': self.company.id, 'product_id': self.steel.id, 'quantity': 1})

    def test_who_checks(self):
        self.manager.group_ids += self.env.ref('stock.group_stock_manager')
        order = self.env['purchase.order'].create({'partner_id': self.vendor.id, 'order_line': [Command.create({
            'product_id': self.steel.id, 'product_qty': 5, 'price_unit': 10, 'tax_ids': [Command.clear()]})]})
        order.button_confirm()
        move = order.picking_ids.move_ids.with_user(self.manager)
        move.write({'quantity': 5, 'picked': True})
        move._action_done()
        check = self.checks(order)
        self.assertEqual(check.received_by, self.manager)
        with self.assertRaisesRegex(UserError, self.words('Someone else checks it')):
            check.with_user(self.manager).action_complete()
        with self.assertRaises(AccessError):
            check.with_user(self.keeper).action_complete()
        check.action_complete()
        with self.assertRaises(UserError):
            check.action_complete()
        with self.assertRaises(AccessError):
            check.state = 'waiting'
        with self.assertRaises(UserError):
            check.note = 'Later'
        with self.assertRaises(UserError):
            check.unlink()

    def test_the_closest_point_is_used(self):
        Point = self.env['jakh.quality.point']
        category = Point.create({'name': 'Category', 'category_ids': [Command.set(self.category.ids)]})
        supplier = Point.create({'name': 'Supplier', 'partner_ids': [Command.set(self.vendor.ids)]})
        product = Point.create({'name': 'Product', 'product_ids': [Command.set(self.steel.ids)]})
        elsewhere = Point.create({'name': 'Other supplier', 'product_ids': [Command.set(self.steel.ids)], 'partner_ids': [Command.set(self.project.partner_id.ids or self.env.ref('base.partner_admin').ids)]})
        find = lambda: Point._find('receipt', self.company, self.steel, self.vendor)
        self.assertEqual(find(), product)
        product.active = False
        self.assertEqual(find(), category)
        category.active = False
        self.assertEqual(find(), supplier)
        (supplier | elsewhere).active = False
        self.assertEqual(find(), self.point)

    def test_questions_limits_and_measuring_tools(self):
        self.point.line_ids = [Command.create({'name': 'Certificate received', 'kind': 'yes_no'}),
                               Command.create({'name': 'Thickness', 'kind': 'between', 'minimum': 9.5, 'maximum': 10.5, 'unit': 'mm', 'gauge_required': True}),
                               Command.create({'name': 'Remark', 'kind': 'record', 'required': False})]
        check = self.checks(self.buy(10, 10))
        first, second, third = check.line_ids
        with self.assertRaises(UserError):
            check.action_pass_selected()
        with self.assertRaisesRegex(UserError, self.words('Answer this question first')):
            check.action_complete()
        first.answer = 'yes'
        with Form(check) as form, form.line_ids.edit(1) as line:
            line.value = 9.2
        self.assertEqual((second.outcome, check.failed), ('fail', True))
        with self.assertRaisesRegex(UserError, self.words('Choose the measuring tool')):
            check.action_complete()
        gauge = self.env['jakh.quality.gauge'].with_user(self.inspector).create({
            'name': 'Caliper', 'serial': 'C-1', 'valid_until': fields.Date.today() - timedelta(days=1)})
        self.assertTrue(gauge.expired)
        self.assertIn(gauge, gauge.search([('expired', 'in', [True])]))
        second.gauge_id = gauge
        with self.assertRaisesRegex(UserError, self.words('has expired')):
            check.action_complete()
        gauge.valid_until = fields.Date.today() + timedelta(days=30)
        with self.assertRaisesRegex(UserError, self.words('Enter the rejected quantity')):
            check.action_complete()
        # A rule that changes later leaves this check as it was.
        self.point.line_ids[1].minimum = 1
        self.assertEqual(second.minimum, 9.5)
        with self.assertRaises(AccessError):
            second.minimum = 1
        check.rejected_quantity = 2
        with self.assertRaisesRegex(UserError, self.words('Choose the reason')):
            check.action_complete()
        check.write({'cause': 'measure', 'note': 'Too thin'})
        self.point.photo_required = True
        with self.assertRaisesRegex(UserError, self.words('Add a photo')):
            check.action_complete()
        photo = self.env['ir.attachment'].with_user(self.inspector).create({'name': 'plate.png', 'raw': PIXEL})
        check.evidence_ids = [Command.link(photo.id)]
        check.action_complete()
        self.assertEqual((check.result, check.pass_rate, self.free(), self.on_hand('quarantine')), ('part', 80, 8, 2))
        self.assertEqual(len(check.rejection_ids.evidence_ids), 1)
        with self.assertRaises(UserError):
            second.value = 10

    def test_limits_are_checked(self):
        with self.assertRaises(ValidationError):
            self.point.line_ids = [Command.create({'name': 'Width', 'kind': 'between', 'minimum': 5, 'maximum': 5})]
        with self.assertRaises(ValidationError):
            self.point.line_ids = [Command.create({'name': 'Clean', 'kind': 'yes_no', 'gauge_required': True})]

    def test_returned_before_the_bill(self):
        order = self.buy(10, 10)
        row = self.reject(order, 3)
        self.assertEqual((row.state, row.quantity, row.partner_id), ('open', 3, self.vendor))
        self.decide(row, 'credit', self.buyer)
        self.assertEqual(row.state, 'return')
        with self.assertRaisesRegex(UserError, self.words('delivery note')):
            row.with_user(self.keeper).action_send_back()
        self.send_back(row)
        self.assertEqual((row.state, row.settlement, order.order_line.qty_received, self.steel.total_value), ('done', 'not_billed', 7, 70))
        self.assertEqual((self.free(), self.on_hand('quarantine')), (7, 0))
        bill = self.bill(order)
        self.assertEqual(bill.invoice_line_ids.quantity, 7)
        self.check(tower=0, stock=70)

    def test_returned_after_the_bill(self):
        order = self.buy(10, 10)
        self.bill(order)
        row = self.send_back(self.decide(self.reject(order, 3), 'credit', self.buyer))
        self.assertEqual((row.state, row.settlement, row.credit_quantity), ('settling', 'credit_due', 3))
        with self.assertRaises(AccessError):
            row.with_user(self.keeper).action_prepare_credit()
        row.with_user(self.finance).action_prepare_credit()
        note = row.sudo().credit_ids
        self.assertEqual((note.state, note.move_type, note.invoice_line_ids.quantity, note.invoice_line_ids.price_unit), ('draft', 'in_refund', 3, 10))
        row.invalidate_recordset()
        self.assertEqual(row.settlement, 'credit_draft')
        with self.assertRaisesRegex(UserError, self.words('Nothing is left to credit')):
            row.with_user(self.finance).action_prepare_credit()
        note.with_user(self.finance).write({'invoice_date': fields.Date.today()})
        note.with_user(self.finance).action_post()
        self.assertEqual((row.state, row.settlement), ('done', 'credited'))
        self.check(tower=0, stock=70)

    def test_credit_for_a_bill_of_part_of_the_order(self):
        """Only what was billed and is no longer covered by goods is credited."""
        order = self.buy(10, 10)
        self.bill(order, quantity=8)
        row = self.send_back(self.decide(self.reject(order, 3), 'credit', self.buyer))
        self.assertEqual(row.credit_quantity, 1)
        row.with_user(self.finance).action_prepare_credit()
        self.assertEqual(row.sudo().credit_ids.invoice_line_ids.quantity, 1)

    def test_replacement(self):
        order = self.buy(10, 10)
        self.bill(order)
        row = self.send_back(self.decide(self.reject(order, 4), 'replace', self.buyer))
        self.assertEqual((row.settlement, order.order_line.qty_received), ('replacement', 6))
        move = row.sudo().replacement_picking_id.move_ids
        self.assertEqual((move.product_uom_qty, move.purchase_line_id), (4, order.order_line))
        # It comes in two parts, and each part is checked again.
        move.write({'quantity': 1, 'picked': True})
        move.picking_id.with_context(skip_backorder=True, picking_ids_not_to_create_backorder=[])._action_done()
        self.assertEqual((row.state, row.replaced_quantity), ('settling', 1))
        rest = row.sudo().stock_move_ids.filtered(lambda item: item.state not in ('done', 'cancel'))
        rest.write({'quantity': 3, 'picked': True})
        rest.picking_id._action_done()
        self.assertEqual((row.state, row.settlement, order.order_line.qty_received), ('done', 'replaced', 10))
        checks = self.checks(order).filtered(lambda check: check.state == 'waiting')
        self.assertEqual(sorted(checks.mapped('quantity')), [1, 3])
        checks.action_pass_selected()
        self.assertEqual(self.free(), 10)
        self.check(tower=0, stock=100)

    def test_replacement_that_never_comes(self):
        order = self.buy(10, 10)
        self.bill(order)
        row = self.send_back(self.decide(self.reject(order, 4), 'replace', self.buyer))
        row.with_user(self.buyer).action_change_to_credit()
        self.assertEqual((row.decision, row.credit_quantity, row.sudo().replacement_picking_id.state), ('credit', 4, 'cancel'))
        row.with_user(self.finance).action_prepare_credit()
        note = row.sudo().credit_ids
        note.invoice_date = fields.Date.today()
        note.with_user(self.finance).action_post()
        self.assertEqual(row.state, 'done')
        self.check(tower=0, stock=60)

    def test_receipt_in_two_steps(self):
        """Goods that pass go to the input place, and from there the usual next step takes them to the shelf."""
        self.warehouse.reception_steps = 'two_steps'
        order = self.buy(10, 10)
        check = self.checks(order)
        self.assertEqual((self.on_hand('inspection'), check.target_location_id), (10, self.warehouse.wh_input_stock_loc_id))
        check.action_complete()
        step = self.env['stock.move'].search([('product_id', '=', self.steel.id), ('location_id', '=', self.warehouse.wh_input_stock_loc_id.id)])
        self.assertEqual((step.product_uom_qty, step.state, step.location_dest_id), (10, 'assigned', self.store))

    def test_two_people_decide(self):
        row = self.reject(self.buy(10, 10), 2)
        with self.assertRaisesRegex(UserError, self.words('Choose what happens')):
            row.action_propose()
        mine = row.with_user(self.buyer)
        mine.write({'decision': 'credit', 'decision_reason': 'Bent'})
        mine.action_propose()
        self.assertFalse(mine.can_approve)
        for user in (self.buyer, self.engineer, self.keeper):
            with self.assertRaises(AccessError):
                row.with_user(user).action_approve()
        boss = row.with_user(self.director)
        self.assertTrue(boss.can_approve)
        with self.assertRaisesRegex(UserError, self.words('reason for the refusal')):
            boss.action_refuse()
        boss.refusal = 'Ask for a replacement'
        boss.action_refuse()
        self.assertEqual(row.state, 'open')
        with self.assertRaises(UserError):
            row.quantity = 1
        with self.assertRaises(UserError):
            row.unlink()

    def test_accept_as_it_is(self):
        row = self.reject(self.buy(10, 10), 2)
        row.write({'decision': 'concession', 'decision_reason': 'Strong enough'})
        row.action_propose()
        with self.assertRaises(AccessError):
            row.with_user(self.buyer).action_approve()
        row.with_user(self.engineer).action_approve()
        self.assertEqual((row.state, row.settlement, self.free()), ('done', 'accepted', 10))
        self.assertEqual(self.steel.total_value, 100)

    def test_scrap_is_a_loss(self):
        self.company.scrap_location_id.valuation_account_id = self.expense
        order = self.buy(10, 10)
        self.bill(order)
        row = self.decide(self.reject(order, 2), 'scrap', self.finance)
        self.assertEqual((row.state, row.sudo().loss_amount, self.steel.total_value), ('done', 20, 80))
        self.assertEqual((self.ledger(self.expense), self.ledger(self.inventory)), (20, 80))

    def test_scrap_without_an_account_is_refused(self):
        self.company.scrap_location_id.valuation_account_id = False
        row = self.reject(self.buy(10, 10), 2)
        with self.assertRaisesRegex(UserError, self.words('expense account')):
            self.decide(row, 'scrap', self.finance)
        self.assertEqual(self.on_hand('quarantine'), 2)

    def test_correct_and_check_again(self):
        row = self.reject(self.buy(10, 10), 2)
        self.decide(row, 'rework', self.engineer)
        self.assertEqual((row.state, row.settlement, self.on_hand('quarantine')), ('rework', 'rework', 2))
        with self.assertRaisesRegex(UserError, self.words('Describe what was corrected')):
            row.with_user(self.keeper).action_corrected()
        row.with_user(self.keeper).correction = 'Straightened'
        row.with_user(self.keeper).action_corrected()
        check = row.recheck_ids
        self.assertEqual((row.state, row.settlement, check.state, check.quantity, check.first_time), ('done', 'checked_again', 'waiting', 2, False))
        # It fails once more, is corrected again, and then passes.
        again = self.reject(self.env['purchase.order'], 2, check=check)
        self.assertEqual((self.on_hand('quarantine'), again.state), (2, 'open'))
        self.decide(again, 'rework', self.engineer)
        again.with_user(self.keeper).correction = 'Replaced a part'
        again.with_user(self.keeper).action_corrected()
        again.recheck_ids.action_complete()
        self.assertEqual((self.free(), self.on_hand('quarantine'), self.steel.total_value), (10, 0, 100))

    def test_recycle(self):
        """The loss is posted, and the recovered material goes to the place its put-away rule gives."""
        self.company.scrap_location_id.valuation_account_id = self.expense
        order = self.buy(10, 10)
        self.bill(order)
        row = self.decide(self.reject(order, 2), 'recycle', self.finance)
        self.assertEqual((row.state, row.settlement, row.sudo().loss_amount), ('settling', 'recovery', 20))
        yard = self.env['stock.location'].create({'name': 'Recycling yard', 'location_id': self.store.id, 'usage': 'internal'})
        metal = self.env['product.product'].create({'name': 'Scrap metal', 'type': 'consu', 'is_storable': True, 'categ_id': self.category.id,
                                                    'uom_id': self.env.ref('uom.product_uom_kgm').id})
        self.env['stock.putaway.rule'].create({'product_id': metal.id, 'location_in_id': self.store.id, 'location_out_id': yard.id})
        paper = row.recovery_ids.with_user(self.keeper)
        with self.assertRaisesRegex(UserError, self.words('Enter what was recovered')):
            paper.action_done()
        with self.assertRaises(AccessError):
            paper.state = 'done'
        with Form(paper) as form, form.line_ids.new() as line:
            line.product_id, line.quantity = self.steel, 1
        with self.assertRaisesRegex(UserError, self.words('without value')):
            paper.action_done()
        paper.line_ids.write({'product_id': metal.id, 'quantity': 35})
        paper.action_done()
        self.assertEqual((paper.line_ids.location_id, self.env['stock.quant']._get_available_quantity(metal, yard)), (yard, 35))
        self.assertEqual((row.state, row.settlement, paper.sudo().value, metal.total_value), ('done', 'recovered', 0, 0))
        self.assertEqual((self.ledger(self.expense), self.ledger(self.inventory)), (20, 80))
        with self.assertRaises(UserError):
            paper.line_ids.quantity = 1

    def test_split(self):
        row = self.reject(self.buy(10, 10), 5)
        row.split_quantity = 2
        other = row.browse(row.action_split()['res_id'])
        self.assertEqual((row.quantity, other.quantity, other.state), (3, 2, 'open'))
        self.send_back(self.decide(row, 'credit', self.buyer))
        self.decide(other, 'concession', self.engineer)
        self.assertEqual((self.free(), self.on_hand('quarantine')), (7, 0))

    def test_damage_found_in_the_store(self):
        order = self.buy(10, 10)
        self.checks(order).action_complete()
        row = self.env['jakh.quality.rejection'].with_user(self.keeper).create({
            'product_id': self.steel.id, 'quantity': 11, 'source_location_id': self.store.id, 'cause': 'damaged', 'note': 'Dropped',
            'receipt_move_id': order.picking_ids.move_ids.id})
        with self.assertRaises(UserError):
            row.action_quarantine()
        row.quantity = 1
        row.action_quarantine()
        self.assertEqual((row.state, row.partner_id, self.free()), ('open', self.vendor, 9))
        self.send_back(self.decide(row, 'credit', self.buyer, proposer=self.keeper))
        self.assertEqual((row.state, order.order_line.qty_received), ('done', 9))
        # Without a receipt nothing can go back to a supplier.
        lone = self.env['jakh.quality.rejection'].with_user(self.keeper).create({
            'product_id': self.steel.id, 'quantity': 1, 'source_location_id': self.store.id, 'cause': 'expired', 'note': 'Old'})
        lone.action_quarantine()
        lone.write({'decision': 'credit', 'decision_reason': 'Try'})
        with self.assertRaisesRegex(UserError, self.words('only against the receipt')):
            lone.action_propose()

    def test_reserved_goods_are_not_taken(self):
        order = self.buy(10, 10)
        self.checks(order).action_complete()
        demand = self.demand(10)
        demand.with_user(self.manager).action_prepare_issue()
        row = self.env['jakh.quality.rejection'].with_user(self.keeper).create({
            'product_id': self.steel.id, 'quantity': 1, 'source_location_id': self.store.id, 'cause': 'damaged', 'note': 'Dropped'})
        with self.assertRaisesRegex(UserError, self.words('no longer holds')):
            row.action_quarantine()

    def test_repeated_rejections(self):
        self.company.jakh_quality_repeat = 2
        first = self.reject(self.buy(5, 10, jakh_wbs_id=self.wbs.id), 1)
        self.assertFalse(first.repeated)
        second = self.reject(self.buy(5, 10, jakh_wbs_id=self.wbs.id), 1)
        self.assertTrue(second.repeated)
        second.action_corrective()
        self.assertEqual((second.case_id.kind, second.case_id.severity, second.case_id.project_id), ('ncr', 'high', self.project))

    def test_reminders(self):
        self.point.responsible_id = self.inspector
        check = self.checks(self.buy(5, 10))
        check.sudo()._set(due_at=fields.Datetime.now() - timedelta(hours=1))
        for _turn in range(2):
            self.env['jakh.quality.check']._cron_remind()
        self.assertEqual(check.sudo().activity_ids.user_id, self.inspector)
        self.assertEqual(len(check.sudo().activity_ids), 1)
        row = self.reject(self.env['purchase.order'], 1, check=check)
        self.assertFalse(check.sudo().activity_ids)
        row._set(due_date=fields.Date.today() - timedelta(days=1))
        self.assertIn(row, row.search([('late', 'in', [True])]))
        self.assertNotIn(row, row.search([('late', 'in', [False])]))
        self.env['jakh.quality.check']._cron_remind()
        self.assertEqual(len(row.sudo().activity_ids), 2)

    def test_goods_held_for_a_project(self):
        """What waits for quality or is rejected is not on hand, so it is taken from nobody."""
        self.company.jakh_keep_project_stock = True
        order = self.buy(10, 10, jakh_wbs_id=self.wbs.id)
        self.point.active = False
        self.buy(5, 10)
        self.assertEqual((self.kept(),) + self._seen(self.other), (10, 5, 0))
        self.reject(order, 4)
        self.assertEqual(self._seen(self.other), (5, 6))
        self.assertEqual(self._seen(self.project), (11, 0))

    def _seen(self, project):
        demand = self.demand(20, project)
        return demand.available_quantity, demand.kept_quantity

    def test_direct_and_other_receipts_are_left_alone(self):
        """Stock counts, transfers and goods from the customer's site are no purchase receipt."""
        self.env['stock.quant'].with_context(inventory_mode=True).create({
            'product_id': self.steel.id, 'location_id': self.store.id, 'inventory_quantity': 3}).action_apply_inventory()
        self.assertEqual(self.free(), 3)
        self.assertFalse(self.env['jakh.quality.check'].search([('product_id', '=', self.steel.id)]))

    def test_forms_for_each_role(self):
        row = self.reject(self.buy(10, 10), 2)
        for user in (self.inspector, self.buyer, self.engineer, self.keeper, self.finance, self.manager, self.giver):
            with self.subTest(user=user.login):
                Form(row.with_user(user))
                Form(row.check_id.with_user(user))
        with Form(self.env['jakh.quality.rejection'].with_user(self.keeper)) as form:
            form.product_id, form.quantity, form.source_location_id, form.cause, form.note = self.steel, 1, self.store, 'damaged', 'Dropped'


@tagged('post_install', '-at_install', 'jakh')
class TestReceivingQualityLots(QualityCase):
    cost_method, tracking = 'fifo', 'lot'

    def test_each_lot_has_its_own_check(self):
        order = self.env['purchase.order'].create({'partner_id': self.vendor.id, 'order_line': [Command.create({
            'product_id': self.steel.id, 'product_qty': 10, 'price_unit': 10, 'tax_ids': [Command.clear()]})]})
        order.button_confirm()
        move = order.picking_ids.move_ids
        move.write({'picked': True, 'move_line_ids': [Command.clear(), *(Command.create({
            'product_id': self.steel.id, 'quantity': quantity, 'lot_id': self.lot(name).id, 'uom_id': self.steel.uom_id.id, 'picked': True,
            'location_id': move.location_id.id, 'location_dest_id': move.location_dest_id.id}) for name, quantity in (('A', 6), ('B', 4)))]})
        move._action_done()
        self.time_passes()
        self.bill(order)
        checks = self.checks(order)
        self.assertEqual([(check.lot_id.name, check.quantity) for check in checks], [('A', 6), ('B', 4)])
        checks[0].action_complete()
        row = self.send_back(self.decide(self.reject(order, 4, check=checks[1]), 'credit', self.buyer))
        self.assertEqual((row.lot_id.name, row.credit_quantity, self.free(), order.order_line.qty_received), ('B', 4, 6, 6))
        row.with_user(self.finance).action_prepare_credit()
        note = row.sudo().credit_ids
        note.invoice_date = fields.Date.today()
        note.with_user(self.finance).action_post()
        self.check(tower=0, stock=60)


@tagged('post_install', '-at_install', 'jakh')
class TestQualityReports(QualityCase):
    def test_the_supplier_report_shows_facts_and_no_cost(self):
        row = self.reject(self.buy(10, 1234), 2)
        photo = self.env['ir.attachment'].create({'name': 'photo.png', 'raw': PIXEL, 'res_model': row._name, 'res_id': row.id})
        row.sudo().evidence_ids = photo
        Report = self.env['ir.actions.report']
        name = 'jakh_operations.quality_rejection_document'
        html = Report.with_user(self.inspector)._render_qweb_html(name, row.ids)[0].decode()
        for text in (row.name, row.sudo().order_id.name, self.steel.name, 'data:image/'):
            self.assertIn(text, html)
        self.assertNotIn('1234', html.replace(',', ''))
        self.env['res.lang']._activate_lang('ar_001')
        self.vendor.lang = 'ar_001'
        self.assertIn('dir="rtl"', Report._render_qweb_html(name, row.ids)[0].decode())
        self.assertIn(name, Report._jakh_governed_reports())

    def test_the_cost_of_poor_quality(self):
        self.company.scrap_location_id.valuation_account_id = self.expense
        Cost = self.env['jakh.quality.cost'].with_user(self.manager)
        row = self.decide(self.reject(self.buy(10, 10), 2), 'scrap', self.finance)
        self.assertEqual(row.sudo().loss_amount, 20)
        self.env.flush_all()
        cost = Cost.search([('product_id', '=', self.steel.id)])
        self.assertEqual((cost.kind, cost.amount, cost.partner_id, cost.action_open_source()['res_id']), ('rejected', 20, self.vendor, row.id))
        self.assertEqual(Cost._read_group([('product_id', '=', self.steel.id)], [], ['amount:sum']), [(20,)])
        for user in (self.inspector, self.keeper, self.buyer):
            with self.assertRaises(AccessError):
                self.env['jakh.quality.cost'].with_user(user).search([])
        credit = self.decide(self.reject(self.buy(10, 10), 2), 'credit', self.buyer)
        self.assertNotIn(credit.id, Cost.search([('kind', '=', 'rejected')]).mapped('source_id'))
