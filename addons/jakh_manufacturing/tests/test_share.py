"""One approved request made in several batches."""
from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from .test_parts import PartCase


@tagged('post_install', '-at_install', 'jakh')
class TestPartialDemand(PartCase):
    """Ten approved panels: six for East and four for West."""

    def first_batch(self, east, west):
        """Return the approved batch to engineering and plan only part of the request."""
        self.ask_change()
        self.approved.action_accept_change()
        self.release.action_plan_part()
        self.plan_shares(self.release, east, west)
        self.release.action_submit()
        self.order = self.env['mrp.production'].with_user(self.approver).browse(self.approved.action_approve()['res_id'])

    def next_batch(self, mark='PC-11'):
        demand = self.release.demand_id
        values = demand.with_user(self.manager).action_plan_remaining()
        fresh = self.env_manager[values['res_model']].with_context(**values['context'])
        return fresh.create(dict(
            consumption_id=self.site.id, bom_id=self.release.bom_id.id, revision_id=self.release.revision_id.id,
            specification='C40', mark=mark, trade='precast', depth_mm=150, width_mm=1000, height_mm=2000))

    def test_two_batches_share_one_request(self):
        """The first batch takes half. The second can take what is left and not one panel more."""
        demand = self.release.demand_id
        self.assertEqual((demand.planned, demand.remaining), (10, 0))
        self.refuse(demand.with_user(self.manager).action_plan_remaining)
        self.ask_change()
        self.approved.action_accept_change()
        self.release.with_user(self.manager).action_plan_part()
        self.assertEqual(self.release.share_ids.sorted('id').mapped('quantity'), [6, 4])
        for bad in ((7, 0), (0, 0), (-1, 4), (2.5, 1)):
            self.refuse(lambda bad=bad: self.plan_shares(self.release, *bad))
        self.plan_shares(self.release, 5, 0)
        self.assertEqual((self.release.batch_quantity, demand.planned, demand.remaining), (5, 5, 5))
        self.assertEqual(self.release.area, 10)
        self.release.action_submit()
        self.refuse(lambda: self.plan_shares(self.release, 4, 0), AccessError)
        self.refuse(lambda: self.release.share_ids[0].with_user(self.manager).write(dict(quantity=4)), AccessError)
        self.refuse(lambda: self.release.share_ids[0].with_user(self.manager).unlink(), AccessError)
        order = self.env['mrp.production'].browse(self.approved.action_approve()['res_id'])
        self.assertEqual(order.product_qty, 5)
        second = self.next_batch()
        self.assertEqual(second.share_ids.sorted('id').mapped('quantity'), [1, 4])
        self.assertEqual((second.batch_quantity, demand.remaining), (5, 0))
        self.refuse(lambda: self.plan_shares(second, 2, 4))
        self.refuse(lambda: self.next_batch('PC-12'))
        self.plan_shares(second, 1, 3)
        third = self.next_batch('PC-12')
        self.assertEqual((third.batch_quantity, demand.remaining), (1, 0))
        self.assertEqual(demand.batch_ids, self.release | second | third)
        self.assertEqual(len(set(demand.batch_ids.mapped('display_name'))), 3, 'Batches of one drawing have their own names')
        self.assertEqual(second.display_name, 'PC-11')

    def test_each_batch_is_issued_accepted_and_costed_on_its_own(self):
        self.first_batch(5, 0)
        second = self.next_batch()
        self.supply(20, 10)
        first_lot = self.run_batch(5)[0]
        self.decide(first_lot, 'pass', 'QC-5')
        self.checker.evidence = 'First batch'
        self.checker.action_release()
        self.accept_at_site(first_lot)
        issues = self.release.issues
        self.assertEqual([(issue.location_id.code, issue.quantity) for issue in issues], [('East', 5)])
        self.assertTrue(self.release.accepted_by)
        # The second batch follows on its own, with its own demands at the same place.
        first, self.release = self.release, second
        self.approved, self.checker = second.with_user(self.approver), second.with_user(self.inspector)
        second.action_submit()
        self.order = self.env['mrp.production'].with_user(self.approver).browse(self.approved.action_approve()['res_id'])
        self.checker.check_reference = 'IN-02'
        self.order.action_assign()
        self.checker.action_check()
        self.evidence(self.checker, 'MX-2')
        lot = self.new_lot('PC-SECOND')
        self.produce(self.order, lot, 5)
        self.decide(lot, 'pass', 'QC-6')
        self.checker.evidence = 'Second batch'
        self.checker.action_release()
        self.accept_at_site(lot)
        self.assertEqual(sorted((issue.location_id.code, issue.quantity) for issue in second.issues), [('East', 1), ('West', 4)])
        self.assertFalse(first.issues & second.issues)
        for batch in (first, second):
            self.assertAlmostEqual(batch.sudo().site_cost, 500, 2)
            self.assertEqual([row[1] for row in batch._batch_cost_rows()], [5])
            costs = {row.kind: row for row in batch.sudo().cost_ids}
            self.assertEqual((costs['site'].stock_value, costs['site'].project_value, costs['finished'].journal_value), (500, 500, 500))
            self.assertEqual(batch.sudo().cost_status, 'matched')
        self.assertAlmostEqual(self.balance(self.clearing), 0, 2)

    def test_resizing_never_revives_a_replaced_drawing(self):
        """The current engineering may continue for fewer panels. An older one may not return with a new quantity."""
        self.first_batch(5, 0)
        old = dict(bom_id=self.release.bom_id.id, revision_id=self.release.revision_id.id)
        self.assertEqual(self.release.revisions.planned, 10)
        self.change_to(bom_id=self.next_bom('PC-R2').id)
        self.ask_change()
        self.approved.action_accept_change()
        self.release.write(old)
        self.plan_shares(self.release, 4, 0)
        self.refuse(self.release.action_submit)

    def test_whole_requests_work_as_before(self):
        """A batch that takes everything needs no shares, and a second batch stays refused."""
        self.assertFalse(self.release.share_ids)
        self.refuse(lambda: self.env_manager['jakh.fabrication.release'].create(dict(
            demand_id=self.release.demand_id.id, bom_id=self.bom.id, mark='X', width_mm=1, height_mm=1)))

    def test_quantity_is_settled_once_units_exist(self):
        self.supply(20, 10)
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        self.evidence(self.checker)
        self.produce(self.order, self.new_lot('PC-LOT-1'), 4, keep_open=True)
        self.ask_change('keep')
        self.approved.action_accept_change()
        self.refuse(self.release.action_plan_part)

    def test_shares_are_private_to_the_workflow(self):
        self.ask_change()
        self.approved.action_accept_change()
        self.release.action_plan_part()
        share = self.release.share_ids[0]
        for user in (self.receiver, self.operator, self.inspector):
            self.refuse(lambda user=user: share.with_user(user).write(dict(quantity=1)), AccessError)
        self.refuse(lambda: self.env[share._name].with_user(self.manager).create(dict(
            release_id=self.release.id, line_id=share.line_id.id, quantity=1)), AccessError)
        self.refuse(lambda: share.with_user(self.manager).write(dict(release_id=self.release.id)), AccessError)


@tagged('post_install', '-at_install', 'jakh')
class TestPartialDemandArabic(TestPartialDemand):
    language = 'ar_001'
    allow_inherited_tests_method = True
