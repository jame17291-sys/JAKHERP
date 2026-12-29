"""Rework as its own order, tied to the non-conformance report."""
from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from .test_parts import PartCase


class ReworkCase(PartCase):

    def send_to_rework(self, quantity=4):
        """Four panels have honeycombing. Six are good."""
        self.supply(20, 10)
        lots = self.run_batch(quantity, 10 - quantity)
        return self.decide(lots[0], 'rework', 'QC-1'), lots

    def grout_product(self, stock=5):
        self.grout = self.env['product.product'].create(dict(
            name='Repair grout', type='consu', is_storable=True, standard_price=15, tracking='lot',
            categ_id=self.profile.categ_id.id))
        self.grout_lot = self.env['stock.lot'].create(dict(name='GROUT-1', product_id=self.grout.id))
        if stock:
            self.quants._update_available_quantity(self.grout, self.stock, stock, lot_id=self.grout_lot)
        return self.grout

    def ask_rework(self, decision, user=None, **values):
        grout = getattr(self, 'grout', None) or self.grout_product()
        return self.env['jakh.fabrication.rework'].with_user(user or self.manager).create(dict(dict(
            inspection_id=decision.id, defect='Honeycombing at the lifting insert', cause='workmanship', method='MS-REP-04',
            due_date=fields.Date.today(), severity='high',
            material_ids=[Command.create(dict(product_id=grout.id, quantity=2))],
            step_ids=[Command.create(dict(name='Cut back and grout', minutes=60,
                                          workcenter_id=self.bom.operation_ids[0].workcenter_id.id))]), **values))

    def close_report(self, request):
        case = request.case_id.with_user(self.approver)
        case.resolution = 'Repaired and inspected again'
        case.action_resolve()
        self.env['ir.attachment'].create(dict(name='Repair.txt', raw=b'Repaired', res_model=case._name, res_id=case.id))
        case.action_close()

    def do_rework(self, request, minutes=60, reference='IN-RW'):
        order = self.env['mrp.production'].with_user(self.approver).browse(
            request.with_user(self.approver).action_approve()['res_id'])
        checker = request.with_user(self.inspector)
        checker.check_reference = reference
        order.action_assign()
        checker.action_check()
        order.qty_producing = request.quantity
        order._set_qty_producing()
        order.workorder_ids.with_user(self.operator).duration = minutes
        order.workorder_ids.with_user(self.operator).button_finish()
        order.button_mark_done()
        self.assertEqual(order.state, 'done')
        return order


@tagged('post_install', '-at_install', 'jakh')
class TestRework(ReworkCase):

    def test_rework_is_requested_and_approved_by_different_people(self):
        decision, lots = self.send_to_rework()
        grout = self.grout_product()
        self.assertEqual(self.release.to_rework, 1)
        self.assertEqual(self.release.action_rework()['context']['default_inspection_id'], decision.id)
        for user in (self.receiver, self.operator):
            self.refuse(lambda user=user: self.ask_rework(decision, user), AccessError)
        for bad in (dict(step_ids=[]), dict(method=' '), dict(due_date=False), dict(severity=False),
                    dict(material_ids=[Command.create(dict(product_id=self.panel.id, quantity=1))]),
                    dict(material_ids=[Command.create(dict(product_id=grout.id, quantity=0))])):
            self.refuse(lambda bad=bad: self.ask_rework(decision, **bad))
        self.refuse(lambda: self.ask_rework(decision, state='approved'), AccessError)
        request = self.ask_rework(decision)
        self.assertEqual((request.quantity, request.state), (4, 'requested'))
        self.refuse(lambda: self.ask_rework(decision))
        self.refuse(lambda: request.material_ids.write(dict(quantity=9)), AccessError)
        self.refuse(lambda: request.step_ids.unlink(), AccessError)
        self.refuse(lambda: request.write(dict(method='Other')), AccessError)
        self.refuse(request.action_approve, AccessError)  # Whoever asked does not decide.
        self.refuse(request.with_user(self.inspector).action_approve, AccessError)
        # While the request is open, nobody can judge the lot around it.
        for result in ('pass', 'reject', 'rework'):
            self.refuse(lambda result=result: self.decide(lots[0], result, 'QC-X', correction='Touched up'))
        self.refuse(request.with_user(self.approver).action_refuse)
        request.with_user(self.approver).decision_note = 'Use method MS-REP-05'
        request.with_user(self.approver).action_refuse()
        self.assertEqual(self.release.to_rework, 1)
        again = self.ask_rework(decision, method='MS-REP-05')
        self.assertEqual(again.case_id, request.case_id, 'One lot keeps one report')

    def test_reworked_lot_returns_to_inspection(self):
        """The same four panels go in and come out. A company may still add the repair to their value."""
        self.env.company.fabrication_rework_cost = 'keep'
        decision, lots = self.send_to_rework()
        request = self.ask_rework(decision)
        case = request.case_id
        self.assertEqual((case.kind, case.state, case.project_id, case.fabrication_lot_id),
                         ('ncr', 'submitted', self.project, lots[0]))
        self.assertEqual(self.release.open_cases, 1)
        self.refuse(lambda: self.transfer(lots[0], 4))
        action = request.with_user(self.approver).action_approve()
        order = self.env['mrp.production'].with_user(self.approver).browse(action['res_id'])
        self.assertEqual(case.state, 'in_progress')
        self.assertEqual((order.product_qty, order.lot_producing_ids, order.bom_id.id), (4, lots[0], False))
        self.assertEqual(order.production_group_id, self.order.production_group_id)
        self.refuse(lambda: order.copy(dict(fabrication_rework_id=request.id)), AccessError)
        self.refuse(lambda: order.write(dict(fabrication_rework_id=False)), AccessError)
        order.action_assign()
        self.assertEqual(order.move_raw_ids.move_line_ids.lot_id, lots[0] | self.grout_lot)
        order.qty_producing = 4
        order._set_qty_producing()
        self.refuse(order.button_mark_done)  # Materials are not inspected yet.
        self.refuse(request.with_user(self.approver).action_check, AccessError)
        checker = request.with_user(self.inspector)
        checker.check_reference = 'IN-RW'
        checker.action_check()
        self.refuse(lambda: self.transfer(lots[0], 4))  # The pass covers this order only.
        order.workorder_ids.with_user(self.operator).duration = 60
        order.workorder_ids.with_user(self.operator).button_finish()
        order.button_mark_done()
        self.assertTrue(request.done)
        self.assertEqual((self.release.completed, self.release.cleared, self.release.pending), (10, 0, 10))
        self.assertEqual(self.release._units_on_hand(lots[0]), 4)
        self.assertEqual(self.release.output_lots, lots[0] | lots[1])
        self.assertNotIn(lots[0], self.release.input_lots)
        self.assertIn(self.grout_lot, self.release.input_lots)
        raw = order.move_raw_ids.filtered(lambda move: move.product_id == self.panel)
        self.assertLess(raw.id, order.move_finished_ids.id)
        # The books and the stock value agree: 1,000 made, 400 taken in and 530 returned.
        self.assertAlmostEqual(self.panel.sudo().total_value, 1130, 2)
        self.assertAlmostEqual(self.panel.sudo().standard_price, 113, 2)
        # 2 grout at 15 and one hour at 100.
        self.assertAlmostEqual(self.release.sudo().rework_cost, 130, 2)
        self.assertAlmostEqual(self.release.sudo().finished_value, 1130, 2)
        self.assertAlmostEqual(self.balance(self.clearing), 0, 2)
        # Still on hold until an inspector decides, and the report waits for that decision.
        self.refuse(lambda: self.transfer(lots[0], 4))
        case = case.with_user(self.approver)
        case.resolution = 'Repaired to MS-REP-04 and inspected again'
        self.refuse(case.action_resolve)
        self.refuse(lambda: self.decide(lots[0], 'pass', 'QC-2'))
        self.decide(lots[0], 'pass', 'QC-2', correction='Pull test PT-9')
        self.decide(lots[1], 'pass', 'QC-3')
        case.action_resolve()
        self.refuse(case.action_close)  # Evidence first.
        self.env['ir.attachment'].create(dict(name='pull.txt', raw=b'PT-9', res_model=case._name, res_id=case.id))
        self.refuse(case.with_user(self.manager).action_close, Exception)  # The author cannot verify.
        case.action_close()
        self.assertEqual((case.state, self.release.open_cases), ('closed', 0))
        self.checker.evidence = 'Final'
        self.checker.action_release()
        self.accept_at_site(lots[0] | lots[1])
        self.assertAlmostEqual(self.release.sudo().site_cost, 1130, 2)
        self.assertFalse(self.release.sudo().losses)

    def test_a_batch_is_not_accepted_with_an_open_report(self):
        decision, lots = self.send_to_rework()
        request = self.ask_rework(decision)
        self.do_rework(request)
        self.decide(lots[0], 'pass', 'QC-2', correction='Pull test PT-9')
        self.decide(lots[1], 'pass', 'QC-3')
        self.checker.evidence = 'Final'
        self.checker.action_release()
        self.assertEqual((self.release.open_cases, self.release.state), (1, 'released'))
        self.refuse(lambda: self.accept_at_site(lots[0] | lots[1]))
        self.close_report(request)
        self.accept_at_site(lots[0] | lots[1])

    def test_failed_rework_is_repeated_or_replaced(self):
        decision, lots = self.send_to_rework()
        self.do_rework(self.ask_rework(decision))
        second = self.decide(lots[0], 'rework', 'QC-2')
        request = self.ask_rework(second, due_date=False, severity=False)
        self.assertEqual(request.case_id, decision.case_ids)
        self.do_rework(request, reference='IN-RW2')
        rejection = self.decide(lots[0], 'reject', 'QC-3')
        self.assertEqual((self.release.completed, self.release.rejected), (10, 4))
        replacement = self.ask_replacement(rejection)
        self.assertEqual(replacement.quantity, 4)
        self.approve(replacement)
        self.assertAlmostEqual(self.release.sudo().rework_cost, 260, 2)
        case = request.case_id.with_user(self.approver)
        case.resolution = 'Rejected and replaced'
        case.action_resolve()

    def test_missing_repair_material_is_bought(self):
        decision, lots = self.send_to_rework()
        self.grout_product(stock=0)
        request = self.ask_rework(decision)
        request.with_user(self.approver).action_approve()
        purchase = self.env['jakh.purchase.request'].browse(request.with_user(self.approver).action_shortage()['res_id'])
        self.assertEqual([(line.product_id, line.quantity) for line in purchase.sudo().line_ids], [(self.grout, 2)])
        self.assertIn(purchase, self.release.sudo()._requisitions())
        checker = request.with_user(self.inspector)
        checker.check_reference = 'IN-RW'
        self.refuse(checker.action_check)
        request.with_user(self.approver).decision_note = 'Supplier cannot deliver'
        request.with_user(self.approver).action_cancel()
        self.assertEqual((request.state, request.production_id.state), ('cancelled', 'cancel'))
        self.decide(lots[0], 'reject', 'QC-2')

    def test_rework_with_recorded_work_cannot_vanish(self):
        decision, _lots = self.send_to_rework()
        request = self.ask_rework(decision)
        request.with_user(self.approver).action_approve()
        request.production_id.workorder_ids.with_user(self.operator).duration = 15
        request.with_user(self.approver).decision_note = 'Stop'
        self.refuse(request.with_user(self.approver).action_cancel)
        self.release.change_reason = 'Drawing revised'
        self.release.built_action = 'keep'
        self.refuse(self.release.action_request_change)

    def test_existing_report_is_used(self):
        decision, _lots = self.send_to_rework()
        self.grout_product()
        reports = self.env['jakh.assurance.case'].with_user(self.inspector)
        values = dict(name='NCR 12', kind='ncr', project_id=self.project.id, due_date=fields.Date.today(),
                      description='Honeycombing', responsible_id=self.inspector.id)
        report, snag = reports.create([values, dict(values, kind='snag')])
        self.refuse(lambda: reports.create(dict(values, fabrication_inspection_id=decision.id)), AccessError)
        self.refuse(lambda: self.ask_rework(decision, case_id=snag.id))
        request = self.ask_rework(decision, case_id=report.id, due_date=False, severity=False)
        self.assertEqual((request.case_id, report.state, report.fabrication_lot_id), (report, 'submitted', decision.lot_id))
        self.refuse(lambda: report.write(dict(fabrication_inspection_id=False)), AccessError)
        self.refuse(report.with_user(self.manager).action_cancel)


@tagged('post_install', '-at_install', 'jakh')
class TestReworkArabic(TestRework):
    language = 'ar_001'
    allow_inherited_tests_method = True
