"""Approval engine (30 October 2026): rules, steps, separation of duties, delegation, inbox."""
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestApprovalEngine(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        cls.manager = new_test_user(cls.env, login='jakh.approval.manager', groups='jakh_core.group_manager', context=context)
        cls.pm_one = new_test_user(cls.env, login='jakh.approval.pm1', groups='jakh_core.group_project_manager', context=context)
        cls.pm_two = new_test_user(cls.env, login='jakh.approval.pm2', groups='jakh_core.group_project_manager', context=context)
        cls.finance = new_test_user(cls.env, login='jakh.approval.finance', groups='jakh_core.group_finance', context=context)
        cls.deputy = new_test_user(cls.env, login='jakh.approval.deputy', groups='jakh_core.group_project_manager', context=context)
        cls.project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Approval engine project', 'company_id': cls.env.company.id, 'user_id': cls.manager.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({
            'name': 'Approval engine WBS', 'code': 'APR-01', 'project_id': cls.project.id, 'budget_amount': 1000})
        cls.wbs.action_release()
        cls.rule = cls.env['jakh.approval.rule'].with_user(cls.manager).create({
            'name': 'Budget revisions over 1,100', 'document_model': 'jakh.project.budget.revision', 'amount_min': 1100,
            'step_ids': [
                Command.create({'name': 'Project manager review', 'sequence': 1, 'approver_kind': 'group',
                                'group_id': cls.env.ref('jakh_core.group_project_manager').id}),
                Command.create({'name': 'Finance approval', 'sequence': 2, 'approver_kind': 'group',
                                'group_id': cls.env.ref('jakh_core.group_finance').id}),
            ]})

    def revision(self, amount, user=None):
        user = user or self.pm_one
        revision = self.env['jakh.project.budget.revision'].with_user(user).create({
            'name': 'Revision %s' % amount, 'wbs_id': self.wbs.id, 'proposed_budget': amount, 'reason': 'Synthetic approval route'})
        revision.action_submit()
        return revision

    def request(self, revision):
        return self.env['jakh.approval.request'].sudo().search([('res_model', '=', revision._name), ('res_id', '=', revision.id)], limit=1)

    def test_steps_run_in_order_with_separation_of_duties(self):
        revision = self.revision(1200)
        request = self.request(revision)
        self.assertEqual((request.state, request.step_id.name), ('pending', 'Project manager review'))
        self.assertIn(self.pm_two, request._current_approvers())
        self.assertNotIn(self.pm_one, request._current_approvers(), 'The submitter is not an approver')
        self.assertTrue(request.activity_ids.filtered(lambda a: a.user_id == self.pm_two), 'Approvers get an activity')
        with self.assertRaises(AccessError):
            revision.with_user(self.pm_one).action_approve()
        with self.assertRaises(AccessError):
            revision.with_user(self.finance).action_approve()  # not this step
        revision.with_user(self.pm_two).action_approve()
        self.assertEqual(revision.state, 'submitted', 'The document waits for the next step')
        self.assertEqual(request.step_id.name, 'Finance approval')
        self.assertFalse(request.activity_ids.filtered(lambda a: a.user_id == self.pm_two), 'Earlier step activities close')
        revision.with_user(self.finance).action_approve()
        self.assertEqual(revision.state, 'approved', "The last step runs the document's own approval")
        self.assertEqual(revision.approved_delta, 200)
        self.assertEqual(request.state, 'approved')
        self.assertEqual(request.decision_ids.mapped('user_id'), self.pm_two | self.finance)
        self.assertFalse(request.activity_ids.exists())

    def test_documents_outside_every_band_keep_their_own_approval(self):
        revision = self.revision(1050)
        self.assertFalse(self.request(revision))
        revision.with_user(self.manager).action_approve()
        self.assertEqual(revision.state, 'approved')

    def test_delegation_counts_for_the_absent_approver(self):
        # A named approver delegates to a colleague with the same access while away.
        self.env['jakh.approval.rule'].with_user(self.manager).create({
            'name': 'Large revisions, named reviewer', 'sequence': 1, 'document_model': 'jakh.project.budget.revision',
            'amount_min': 1300, 'step_ids': [
                Command.create({'name': 'Named review', 'sequence': 1, 'approver_kind': 'users', 'user_ids': [Command.set(self.pm_two.ids)]}),
                Command.create({'name': 'Finance approval', 'sequence': 2, 'approver_kind': 'group',
                                'group_id': self.env.ref('jakh_core.group_finance').id})]})
        self.env['jakh.approval.delegation'].with_user(self.pm_two).create({
            'user_id': self.pm_two.id, 'delegate_id': self.deputy.id, 'date_to': fields.Date.today() + timedelta(days=3)})
        revision = self.revision(1300)
        request = self.request(revision)
        self.assertEqual(request.step_id.name, 'Named review')
        self.assertEqual(request._current_approvers()[self.deputy], self.pm_two)
        revision.with_user(self.deputy).action_approve()
        decision = request.decision_ids
        self.assertEqual((decision.user_id, decision.acting_for_id), (self.deputy, self.pm_two))
        self.assertEqual(request.step_id.name, 'Finance approval')
        delegation = self.env['jakh.approval.delegation'].search([('user_id', '=', self.pm_two.id)], limit=1)
        with self.assertRaises(AccessError):
            delegation.with_user(self.deputy).write({'note': 'not mine'})

    def test_a_stand_in_never_decides_two_steps(self):
        # R44 (owner, 18 November 2026: "close it"): a stand-in who decided step 1 for one away approver could
        # decide step 2 for another away approver, so one person decided two steps of one route. Stand-ins are now
        # held to the same rule as everyone else; the away approver of step 2 still decides it.
        reviewer = new_test_user(self.env, login='jakh.approval.reviewer', groups='jakh_core.group_project_manager',
                                 context={'no_reset_password': True, 'mail_create_nolog': True})
        self.env['jakh.approval.rule'].with_user(self.manager).create({
            'name': 'Large revisions, two named reviews', 'sequence': 1, 'document_model': 'jakh.project.budget.revision',
            'amount_min': 1300, 'step_ids': [
                Command.create({'name': 'First review', 'sequence': 1, 'approver_kind': 'users', 'user_ids': [Command.set(self.pm_two.ids)]}),
                Command.create({'name': 'Second review', 'sequence': 2, 'approver_kind': 'users', 'user_ids': [Command.set(reviewer.ids)]}),
                Command.create({'name': 'Finance approval', 'sequence': 3, 'approver_kind': 'group',
                                'group_id': self.env.ref('jakh_core.group_finance').id})]})
        until = fields.Date.today() + timedelta(days=3)
        for away in (self.pm_two, reviewer):
            self.env['jakh.approval.delegation'].with_user(away).create({'user_id': away.id, 'delegate_id': self.deputy.id, 'date_to': until})
        revision = self.revision(1350)
        request = self.request(revision)
        self.assertEqual(request.step_id.name, 'First review')
        self.assertEqual(request._current_approvers()[self.deputy], self.pm_two)
        revision.with_user(self.deputy).action_approve()
        self.assertEqual(request.step_id.name, 'Second review')
        approvers = request._current_approvers()
        self.assertNotIn(self.deputy, approvers, 'The stand-in decided step 1, so it does not stand in at step 2')
        self.assertIn(reviewer, approvers, 'The away approver of step 2 still decides it')
        with self.assertRaises(AccessError):
            revision.with_user(self.deputy).action_approve()
        self.assertEqual(request.step_id.name, 'Second review', 'The refused decision changed nothing')
        revision.with_user(reviewer).action_approve()
        self.assertEqual(request.step_id.name, 'Finance approval')
        revision.with_user(self.finance).action_approve()
        self.assertEqual(revision.state, 'approved')
        self.assertEqual(request.decision_ids.mapped('user_id'), self.deputy | reviewer | self.finance)

    def test_rejection_closes_the_route(self):
        revision = self.revision(1400)
        revision.with_user(self.pm_two).action_approve()
        revision.with_user(self.finance).action_reject()
        request = self.request(revision)
        self.assertEqual((revision.state, request.state), ('rejected', 'rejected'))
        self.assertEqual(request.decision_ids[-1].decision, 'rejected')

    def test_inbox_lists_waiting_documents_and_my_submissions(self):
        revision = self.revision(1500)
        Inbox = self.env['jakh.approval.inbox']
        waiting = Inbox.with_user(self.pm_two).get_inbox()['waiting']
        self.assertIn((revision._name, revision.id), {(row['model'], row['id']) for row in waiting})
        row = next(row for row in waiting if row['id'] == revision.id and row['model'] == revision._name)
        self.assertEqual((row['step'], row['amount']), ('Project manager review', 1500))
        self.assertNotIn(revision.id, [row['id'] for row in Inbox.with_user(self.pm_one).get_inbox()['waiting']
                                        if row['model'] == revision._name])
        mine = Inbox.with_user(self.pm_one).get_inbox()['mine']
        self.assertIn(self.pm_two.name, next(row for row in mine if row['id'] == revision.id)['waiting_for'])
        # A document without a rule is listed for the people its own approval allows.
        legacy = self.revision(1050)
        self.assertIn(legacy.id, [row['id'] for row in Inbox.with_user(self.manager).get_inbox()['waiting'] if row['model'] == legacy._name])

    def test_inbox_hides_amounts_from_users_without_financial_rights(self):
        revision = self.revision(1500)
        request = self.request(revision)
        technical = new_test_user(self.env, login='jakh.approval.technical', groups='jakh_core.group_technical',
                                  context={'no_reset_password': True})
        Inbox = self.env['jakh.approval.inbox']
        self.assertEqual(Inbox.with_user(self.pm_two)._row(revision, request)['amount'], 1500)
        self.assertIs(Inbox.with_user(technical)._row(revision.with_user(technical).sudo(), request)['amount'], False)

    def test_last_step_must_be_able_to_approve_the_document(self):
        with self.assertRaises(ValidationError):
            self.env['jakh.approval.rule'].with_user(self.manager).create({
                'name': 'Invalid', 'document_model': 'jakh.project.budget.revision',
                'step_ids': [Command.create({'name': 'Project manager only', 'approver_kind': 'group',
                                             'group_id': self.env.ref('jakh_core.group_project_manager').id})]})
        with self.assertRaises(AccessError):
            self.env['jakh.approval.rule'].with_user(self.pm_one).create({
                'name': 'Not allowed', 'document_model': 'jakh.project.budget.revision',
                'step_ids': [Command.create({'name': 'Finance', 'approver_kind': 'group',
                                             'group_id': self.env.ref('jakh_core.group_finance').id})]})

    def test_recommended_rules_load_once(self):
        Rule = self.env['jakh.approval.rule'].with_user(self.manager)
        Rule.action_load_recommended()
        names = Rule.search([('document_model', '=', 'jakh.purchase.request')]).mapped('name')
        self.assertEqual(len(names), 2)
        Rule.action_load_recommended()
        self.assertEqual(len(Rule.search([('document_model', '=', 'jakh.purchase.request')])), 2)
        self.assertTrue(Rule.search([('document_model', '=', 'jakh.project.variation')]))
        self.assertNotIn('jakh.payment.certificate', dict(Rule._selection_document_model()),
                         'Certificates keep their own review route')
