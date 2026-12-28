"""Units and components sent to a subcontractor and back."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import Form, tagged
from odoo.tests.common import new_test_user
from .test_relabel import RelabelCase


class CustodyCase(RelabelCase):

    def setUp(self):
        super().setUp()
        self.store = new_test_user(self.env, login='fab.store', groups='jakh_core.group_storekeeper')
        self.coater = self.env['res.partner'].create(dict(name='Coating works'))

    def outgoing(self, product, quantity=1, lot=False, user=None, **values):
        return self.env['jakh.fabrication.custody'].with_user(user or self.store).create(dict(dict(
            release_id=self.release.id, partner_id=self.coater.id, work='Protective coating', product_id=product.id, lot_id=lot and lot.id,
            kind='units' if product == self.panel else 'component', quantity=quantity, reference='DN-1', due_on=fields.Date.today()), **values))

    def send(self, *args, **values):
        row = self.outgoing(*args, **values)
        row.action_send()
        self.assertEqual((row.state, row.away), ('out', row.quantity))
        return row

    def bring_back(self, row, quantity, reference):
        row.write(dict(back_quantity=quantity, back_reference=reference))
        row.action_receive()
        self.env.invalidate_all()

    def at(self, location, lot):
        return sum(self.quants.search([('location_id', '=', location.id), ('lot_id', '=', lot.id)]).mapped('quantity'))

    def lose(self, row, user=None, **values):
        action = row.with_user(user or self.store).action_loss()
        values = {**{key[8:]: value for key, value in action['context'].items() if key.startswith('default_')}, 'note': 'Fell in transport', **values}
        return self.env['jakh.fabrication.scrap'].with_user(user or self.store).create(values)


@tagged('post_install', '-at_install', 'jakh')
class TestCustody(CustodyCase):

    def test_units_go_out_for_coating_and_return(self):
        self.supply(20, 10)
        lot, = self.run_batch(10)
        self.time_passes()
        before = self.count('account.move', 'jakh.project.control.entry')
        row = self.send(self.panel, 10, lot)
        place = row.sudo().location_id
        self.assertEqual((self.at(place, lot), self.at(self.stock, lot), row.sudo().picking_id.partner_id), (10, 0, self.coater))
        self.assertEqual((self.release.outside, self.panel.sudo().total_value), (1, 1000))
        # Away from the workshop they are neither inspected, split, scrapped, moved by hand nor counted.
        self.refuse(lambda: self.decide(lot, 'pass', 'QC-1'))
        self.refuse(lambda: self.split(lot, [('PC-A', 1)]))
        self.refuse(lambda: self.outgoing(self.panel, 1, lot).action_send())

        def by_hand():
            move = self.env['stock.move'].create(dict(product_id=self.panel.id, product_uom_qty=1, uom_id=self.panel.uom_id.id,
                                                      location_id=place.id, location_dest_id=self.stock.id))
            move._action_confirm()
            move.write(dict(quantity=1, picked=True))
            move.move_line_ids.write(dict(lot_id=lot.id))
            move._action_done()
        self.refuse(by_hand)
        quant = self.quants.search([('location_id', '=', place.id), ('lot_id', '=', lot.id)])
        self.refuse(lambda: quant.with_context(inventory_mode=True).write(dict(inventory_quantity=9)) and quant.action_apply_inventory())
        row.write(dict(back_quantity=11, back_reference='CW-1'))
        self.refuse(row.action_receive)
        self.bring_back(row, 6, 'CW-1')
        self.assertEqual((row.state, row.returned, row.away, row.back_quantity), ('out', 6, 4, 4))
        row.back_reference = 'CW-1'
        self.refuse(row.action_receive)
        self.bring_back(row, 4, 'CW-2')
        self.assertEqual((row.state, row.away, self.at(self.stock, lot)), ('back', 0, 10))
        self.assertEqual(before, self.count(*before))  # No journal and no project cost.
        self.agree()
        self.decide(lot, 'pass', 'QC-1')
        self.checker.evidence = 'Batch summary'
        again = self.send(self.panel, 2, lot, reference='DN-2')
        self.assertEqual(again.sudo().location_id, place)
        self.refuse(self.checker.action_release)
        self.bring_back(again, 2, 'CW-3')
        self.checker.action_release()
        self.accept_at_site(lot)
        self.assertEqual(self.project_ledger(), 1000)

    def test_components_are_reserved_again_after_their_return(self):
        self.supply(20, 10)
        self.order.action_assign()
        self.checker.check_reference = 'IN-01'
        self.checker.action_check()
        row = self.send(self.profile, 8, self.heat)

        def reserved():
            return sum(self.order.move_raw_ids.filtered(lambda move: move.product_id == self.profile).mapped('quantity'))
        self.assertEqual((reserved(), bool(self.release.checked_by), self.release.sudo()._component_right(self.profile)), (12, False, -8))
        self.bring_back(row, 5, 'CW-1')
        self.assertEqual(reserved(), 17)
        loss = self.lose(row)
        self.assertEqual((loss.quantity, loss.kind, loss.location_id), (3, 'component', row.sudo().location_id))
        row.write(dict(back_quantity=1, back_reference='CW-2'))
        self.refuse(row.action_receive)  # Those three wait for a decision.
        self.refuse(lambda: self.lose(row, quantity=1))
        money = loss.with_user(self.finance)
        self.assertEqual(money.usual, 'company')
        money.charge = 'company'
        self.time_passes()
        money.action_post()
        self.env.invalidate_all()
        self.assertEqual((row.state, row.returned, row.lost, row.away, money.cost), ('back', 5, 3, 0, 90))
        self.assertEqual(self.ledger(self.loss), 90)
        self.bill(self.buy(self.profile, 3, 30), 30)
        self.order.action_assign()
        self.checker.check_reference = 'IN-02'
        self.checker.action_check()
        self.evidence(self.checker)
        lot = self.new_lot('PC-LOT-1')
        self.produce(self.order, lot, 10)
        self.agree()

    def test_lost_units_are_rejected_then_written_off(self):
        self.supply(20, 10)
        lot, = self.run_batch(10)
        self.time_passes()
        row = self.send(self.panel, 10, lot)
        self.bring_back(row, 8, 'CW-1')
        self.refuse(row.action_loss)
        good = self.split(lot, [('PC-BACK', 8)])
        self.decide(good, 'pass', 'QC-1')
        self.assertEqual(self.decide(lot, 'reject', 'NCR-1').quantity, 2)
        loss = self.lose(row, self.inspector)
        self.assertEqual((loss.kind, loss.quantity), ('reject', 2))
        money = loss.with_user(self.finance)
        money.charge = 'company'
        self.time_passes()
        money.action_post()
        self.env.invalidate_all()
        self.assertEqual((row.state, row.lost, money.cost, self.release.to_replace), ('back', 2, 200, 2))
        self.agree()

    def test_a_recall_does_not_keep_goods_away(self):
        self.supply(20, 10)
        lot, = self.run_batch(10)
        self.time_passes()
        row = self.send(self.panel, 10, lot)
        notice = self.env['jakh.fabrication.notice'].with_user(self.inspector).create(dict(
            supplier_id=self.supplier.id, reference='SR-1', reason='Weak bars', lot_ids=[Command.set(self.heat.ids)]))
        notice.action_raise()
        self.bring_back(row, 10, 'CW-1')
        self.assertEqual(self.at(self.stock, lot), 10)
        self.refuse(lambda: self.send(self.panel, 1, lot, reference='DN-2'))
        self.assertEqual(self.env['stock.move.line'].sudo()._held_fabrication_lots(lot), {lot.id})

    def test_refusals(self):
        self.supply(20, 10)
        lot, = self.run_batch(10)
        self.time_passes()
        for user in (self.finance, self.receiver, self.inspector):
            self.refuse(lambda user=user: self.outgoing(self.panel, 1, lot, user=user), AccessError)
        self.refuse(lambda: self.outgoing(self.panel, 1, lot, state='out'), AccessError)
        for quantity in (0, -1, float('nan'), float('inf')):
            self.refuse(lambda quantity=quantity: self.outgoing(self.panel, quantity, lot))
        stranger = self.env['purchase.order'].create(dict(partner_id=self.supplier.id))
        for values in (dict(reference=' '), dict(work=' '), dict(due_on='2020-01-01'), dict(order_id=stranger.id),
                       dict(lot_id=self.heat.id), dict(lot_id=False), dict(kind='component'),
                       dict(kind='component', product_id=self.fitting.id, lot_id=False)):
            self.refuse(lambda values=values: self.outgoing(self.panel, 1, lot, **values).action_send())
        self.refuse(lambda: self.outgoing(self.panel, 11, lot).action_send())
        row = self.outgoing(self.panel, 4, lot)
        row.quantity = 3
        self.refuse(row.action_receive)
        self.refuse(lambda: row.write(dict(state='out')), AccessError)
        row.action_send()
        self.assertTrue(row.action_send())
        for change in (dict(quantity=2), dict(partner_id=self.supplier.id), dict(lot_id=False)):
            self.refuse(lambda change=change: row.write(change), AccessError)
        self.refuse(row.action_cancel)
        self.refuse(row.unlink, AccessError)
        self.refuse(lambda: self.env['jakh.fabrication.custody.receipt'].sudo().create(dict(custody_id=row.id, quantity=1, reference='X')), AccessError)
        row.due_on = fields.Date.subtract(fields.Date.today(), days=1)
        self.env.invalidate_all()
        self.assertTrue(row.overdue)
        self.assertEqual(row.search([('overdue', '=', True)]), row)
        action = self.release.with_user(self.store).action_custody()
        with Form(self.env['jakh.fabrication.custody'].with_user(self.store).with_context(**action['context'])) as form:
            form.partner_id = self.coater
            form.work = 'Glazing'
            form.lot_id = lot
            self.assertEqual((form.product_id, form.quantity), (self.panel, 7))
            form.due_on = fields.Date.today()
        self.refuse(form.record.action_send)  # No delivery note yet.


@tagged('post_install', '-at_install', 'jakh')
class TestCustodyArabic(TestCustody):
    language = 'ar_001'
    allow_inherited_tests_method = True
