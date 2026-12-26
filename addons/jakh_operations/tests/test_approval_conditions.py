"""Approval step conditions (1 November 2026, plan E4; critique 7, 8, 9, 12, 13 and 66).

A step may run only when its document meets a condition, checked when the route reaches it, and a skipped
step is written to the history. A step nobody else may decide waits for a Construction Director instead of
being skipped; a route never approves at once; and the final decision needs the document's own approval
rights. Documents without conditions route exactly as before, and name nobody but their submitter for separation
of duties."""
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestApprovalConditions(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        user = lambda login, groups: new_test_user(cls.env, login='qa.condition.' + login, groups=groups, context=context)
        cls.director = user('director', 'jakh_core.group_manager')
        cls.director_two = user('director.two', 'jakh_core.group_manager')
        cls.pm = user('pm', 'jakh_core.group_project_manager')
        cls.pm_two = user('pm.two', 'jakh_core.group_project_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.buyer = user('buyer', 'jakh_core.group_procurement')
        cls.planner = user('planner', 'jakh_core.group_planner')
        cls.project = cls.env['project.project'].with_user(cls.director).create({
            'name': 'QA condition project', 'company_id': cls.env.company.id, 'user_id': cls.pm.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.director).create({
            'name': 'QA condition WBS', 'code': 'QA-CND-01', 'project_id': cls.project.id, 'budget_amount': 100000})
        cls.wbs.action_release()
        cls.supplier = cls.env['res.partner'].create({'name': 'QA condition supplier'})
        cls.product = cls.env['product.product'].create({'name': 'QA condition hire', 'type': 'service'})
        group = lambda xmlid: cls.env.ref(xmlid).id
        cls.rule = cls.env['jakh.approval.rule'].with_user(cls.director).create({
            'name': 'QA requisitions', 'document_model': 'jakh.purchase.request', 'step_ids': [
                Command.create({'name': 'Project manager', 'sequence': 1, 'approver_kind': 'group',
                                'group_id': group('jakh_core.group_project_manager'), 'condition_code': 'requisition_direct'}),
                Command.create({'name': 'Finance approval', 'sequence': 2, 'approver_kind': 'group',
                                'group_id': group('jakh_core.group_finance'), 'condition_code': 'requisition_from_request'})]})

    def requisition(self, need_approved=False, user=None):
        request = self.env['jakh.purchase.request'].with_user(user or self.director).create({
            'name': 'QA condition requisition', 'project_id': self.project.id, 'wbs_id': self.wbs.id,
            'material_plan_reference': 'QA plan', 'supplier_id': self.supplier.id,
            'line_ids': [Command.create({'name': 'QA hire', 'product_id': self.product.id, 'quantity': 1,
                                         'uom_id': self.product.uom_id.id})]})
        self.env['jakh.purchase.request.cost'].with_user(self.buyer).create({'line_id': request.line_ids.id, 'unit_price': 900})
        if need_approved:
            request.sudo().jakh_need_approved = True
        request.with_user(user or self.director).action_submit()
        return request

    def route(self, document):
        return self.env['jakh.approval.request'].sudo().search([('res_model', '=', document._name), ('res_id', '=', document.id)],
                                                                order='id desc', limit=1)

    def test_a_condition_skips_its_step_and_the_history_says_so(self):
        # Raised for an approved equipment request, the requisition skips the project manager (critique 12).
        from_request = self.requisition(need_approved=True)
        route = self.route(from_request)
        self.assertEqual(route.step_id.name, 'Finance approval')
        skipped = route.decision_ids.filtered(lambda decision: decision.decision == 'skipped')
        self.assertEqual(skipped.step_name, 'Project manager')
        self.assertIn(self.finance, route._current_approvers())
        with self.assertRaises(AccessError):
            from_request.with_user(self.pm_two).action_approve()
        from_request.with_user(self.finance).action_approve()
        self.assertEqual((from_request.state, route.state), ('approved', 'approved'))
        # Raised directly, the project manager approves it and the Finance step is not needed.
        direct = self.requisition()
        route = self.route(direct)
        self.assertEqual(route.step_id.name, 'Project manager')
        direct.with_user(self.pm_two).action_approve()
        self.assertEqual((direct.state, route.state), ('approved', 'approved'))
        self.assertEqual(route.decision_ids.mapped('decision'), ['approved', 'skipped'])

    def test_a_route_never_approves_at_once(self):
        # Only the last step remains, and its condition does not apply: nobody but the submitter has approved,
        # so it still runs (critique 8).
        self.rule.step_ids.filtered(lambda step: step.sequence == 1).condition_code = 'requisition_from_request'
        direct = self.requisition()
        route = self.route(direct)
        self.assertEqual((direct.state, route.state, route.step_id.name), ('submitted', 'pending', 'Finance approval'))
        self.assertEqual(route.decision_ids.mapped('step_name'), ['Project manager'])
        with self.assertRaises(AccessError):
            direct.with_user(self.director).action_approve()  # the submitter
        direct.with_user(self.finance).action_approve()
        self.assertEqual(direct.state, 'approved')

    def test_a_step_nobody_may_decide_waits_for_a_director(self):
        # The project's manager raises the budget revision their own step would approve (critique 7).
        rule = self.env['jakh.approval.rule'].with_user(self.director).create({
            'name': 'QA revisions', 'document_model': 'jakh.project.budget.revision', 'step_ids': [
                Command.create({'name': 'The project manager', 'sequence': 1, 'approver_kind': 'project_manager'}),
                Command.create({'name': 'Finance approval', 'sequence': 2, 'approver_kind': 'group',
                                'group_id': self.env.ref('jakh_core.group_finance').id})]})
        revision = self.env['jakh.project.budget.revision'].with_user(self.pm).create({
            'name': 'QA escalated revision', 'wbs_id': self.wbs.id, 'proposed_budget': 120000, 'reason': 'QA escalation'})
        revision.action_submit()
        route = self.route(revision)
        self.assertEqual((route.rule_id, route.step_id.name), (rule, 'The project manager'))
        self.assertTrue(route._step_escalated())
        approvers = set(route._current_approvers())
        self.assertLessEqual({self.director, self.director_two}, approvers)
        self.assertNotIn(self.pm, approvers)
        with self.assertRaises(AccessError):
            revision.with_user(self.pm).action_approve()
        revision.with_user(self.director).action_approve()
        self.assertEqual(route.step_id.name, 'Finance approval', 'One Director decides an escalated step')
        # Nobody decides two steps: the Director who stood in is not a Finance approver of this revision.
        self.assertNotIn(self.director, route._current_approvers())
        revision.with_user(self.finance).action_approve()
        self.assertEqual(revision.state, 'approved')

    def test_the_final_decision_needs_the_documents_own_rights(self):
        # A Finance approver away delegates to a project manager, who may not approve budget revisions (critique 9).
        self.env['jakh.approval.rule'].with_user(self.director).create({
            'name': 'QA delegated revisions', 'document_model': 'jakh.project.budget.revision', 'step_ids': [
                Command.create({'name': 'Finance approval', 'approver_kind': 'users', 'user_ids': [Command.set(self.finance.ids)]})]})
        self.env['jakh.approval.delegation'].with_user(self.finance).create({
            'user_id': self.finance.id, 'delegate_id': self.pm_two.id, 'date_to': fields.Date.today() + timedelta(days=2)})
        revision = self.env['jakh.project.budget.revision'].with_user(self.pm).create({
            'name': 'QA delegated revision', 'wbs_id': self.wbs.id, 'proposed_budget': 110000, 'reason': 'QA delegation'})
        revision.action_submit()
        route = self.route(revision)
        self.assertIn(self.pm_two, route._current_approvers())
        with self.assertRaisesRegex(AccessError, ('الاعتماد النهائي' if self.env.lang == 'ar_001' else 'final approval')):
            revision.with_user(self.pm_two).action_approve()
        self.assertEqual((revision.state, route.state), ('submitted', 'pending'))
        revision.with_user(self.finance).action_approve()
        self.assertEqual(revision.state, 'approved')
        # Earlier in a route, a decider without those rights sends it on to the last step, whatever its condition.
        self.env['jakh.approval.delegation'].with_user(self.pm_two).create({
            'user_id': self.pm_two.id, 'delegate_id': self.planner.id, 'date_to': fields.Date.today() + timedelta(days=2)})
        self.rule.step_ids.filtered(lambda step: step.sequence == 1).write({'approver_kind': 'users', 'group_id': False,
                                                                            'user_ids': [Command.set(self.pm_two.ids)]})
        direct = self.requisition()
        direct.with_user(self.planner).action_approve()
        route = self.route(direct)
        self.assertEqual((direct.state, route.step_id.name), ('submitted', 'Finance approval'))
        direct.with_user(self.finance).action_approve()
        self.assertEqual(direct.state, 'approved')

    def test_documents_without_conditions_route_as_before(self):
        Step = self.env['jakh.approval.step']
        offered = {code for code, _label in Step._selection_condition_code()}
        self.assertLessEqual({'requisition_direct', 'requisition_from_request'}, offered)
        # Mobilisation plans (jakh_workflow, plan M3) skip the project manager's review of a plan they prepared.
        conditional = {'jakh.purchase.request', 'jakh.equipment.request', 'jakh.mobilisation.plan'}
        for name in self.env['jakh.approval.rule']._fields['document_model'].get_values(self.env):
            with self.subTest(document=name):
                document = self.env[name]
                if name in conditional:
                    self.assertTrue(document._jakh_approval_conditions())
                    continue
                self.assertEqual(document._jakh_approval_conditions(), [], 'Only requisitions, equipment requests and mobilisation plans offer conditions')
                self.assertTrue(document._jakh_approval_step_applies('requisition_direct'))
                # Separation of duties excludes nobody but the submitter unless a document names who raised it.
                self.assertFalse(document._jakh_approval_originators())
        # A step cannot take a condition its document does not offer.
        with self.assertRaises(ValidationError):
            self.env['jakh.approval.rule'].with_user(self.director).create({
                'name': 'QA wrong condition', 'document_model': 'jakh.project.budget.revision', 'step_ids': [
                    Command.create({'name': 'Finance', 'approver_kind': 'group', 'group_id': self.env.ref('jakh_core.group_finance').id,
                                    'condition_code': 'requisition_direct'})]})
        # The recommended requisition rules skip the project manager only for requisitions raised for a request.
        recommended = self.env['jakh.approval.rule']._jakh_recommended_rules()['jakh.purchase.request']
        small = [values for _command, _id, values in recommended[0]['step_ids']]
        self.assertEqual([(step['name'], step['condition_code']) for step in small],
                         [('مدير المشروع', 'requisition_direct'), ('الاعتماد المالي', 'requisition_from_request')]
                         if self.env.lang == 'ar_001' else
                         [('Project manager', 'requisition_direct'), ('Finance approval', 'requisition_from_request')])
        large = [values for _command, _id, values in recommended[1]['step_ids']]
        self.assertEqual([step['condition_code'] for step in large], ['requisition_direct', False])
