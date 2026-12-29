"""Submitting, approving, rejecting and cancelling always leave a history entry with the person and the time, with or
without an approval rule (jakh.approval.mixin, release R44, 18 November 2026); the approval itself is unchanged.
And a document's missing history is rebuilt from its approval request, business events and approval fields."""
from datetime import timedelta

from odoo import Command, fields
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import SQL

from odoo.addons.jakh_core import chatter_history as history

SEEDED = {'tracking_disable': True, 'mail_create_nolog': True, 'mail_create_nosubscribe': True}


@tagged('post_install', '-at_install', 'jakh')
class TestApprovalHistory(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        cls.manager = new_test_user(cls.env, login='jakh.r44hist.manager', groups='jakh_core.group_manager', context=context)
        cls.pm_one = new_test_user(cls.env, login='jakh.r44hist.pm1', groups='jakh_core.group_project_manager', context=context)
        cls.pm_two = new_test_user(cls.env, login='jakh.r44hist.pm2', groups='jakh_core.group_project_manager', context=context)
        cls.finance = new_test_user(cls.env, login='jakh.r44hist.finance', groups='jakh_core.group_finance', context=context)
        cls.project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'History approvals project', 'company_id': cls.env.company.id, 'user_id': cls.manager.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({
            'name': 'History approvals WBS', 'code': 'R44H-01', 'project_id': cls.project.id, 'budget_amount': 1000})
        cls.wbs.action_release()
        cls.rule = cls.env['jakh.approval.rule'].with_user(cls.manager).create({
            'name': 'Budget revisions over 5,000', 'document_model': 'jakh.project.budget.revision', 'amount_min': 5000,
            'step_ids': [
                Command.create({'name': 'Project manager review', 'sequence': 1, 'approver_kind': 'group',
                                'group_id': cls.env.ref('jakh_core.group_project_manager').id}),
                Command.create({'name': 'Finance approval', 'sequence': 2, 'approver_kind': 'group',
                                'group_id': cls.env.ref('jakh_core.group_finance').id})]})

    def revision(self, amount, context=None):
        return self.env['jakh.project.budget.revision'].with_user(self.pm_one).with_context(**(context or {})).create({
            'name': 'Revision %s' % amount, 'wbs_id': self.wbs.id, 'proposed_budget': amount, 'reason': 'History route'})

    def notes(self, record):
        return [(message.author_id, history.plain(message.body)) for message in history.messages_by_record(record)[record.id]
                if message.message_type != 'tracking']

    def test_without_a_rule_each_step_names_its_person(self):
        revision = self.revision(1200)
        revision.action_submit()
        revision.with_user(self.manager).action_approve()
        self.assertEqual(revision.state, 'approved', 'the approval is unchanged')
        notes = self.notes(revision)
        self.assertIn((self.pm_one.partner_id, ('قدّمه %s.' if self.env.lang == 'ar_001' else 'Submitted by %s.') % self.pm_one.name), notes)
        self.assertIn((self.manager.partner_id, ('اعتمده %s.' if self.env.lang == 'ar_001' else 'Approved by %s.') % self.manager.name), notes)
        for message in history.messages_by_record(revision)[revision.id]:
            self.assertTrue(message.date and message.author_id, 'every entry has its person and time')

    def test_rejection_without_a_rule_names_its_person(self):
        revision = self.revision(1300)
        revision.action_submit()
        revision.with_user(self.finance).action_reject()
        self.assertEqual(revision.state, 'rejected')
        self.assertIn((self.finance.partner_id, ('رفضه %s.' if self.env.lang == 'ar_001' else 'Rejected by %s.') % self.finance.name), self.notes(revision))

    def test_a_routed_document_keeps_the_engine_notes_only(self):
        revision = self.revision(6000)
        revision.action_submit()
        revision.with_user(self.pm_two).action_approve()
        revision.with_user(self.finance).action_approve()
        self.assertEqual(revision.state, 'approved')
        bodies = [body for _author, body in self.notes(revision)]
        self.assertTrue(any(body.startswith(('قُدّم للاعتماد وفق' if self.env.lang == 'ar_001' else 'Submitted for approval under')) for body in bodies))
        self.assertEqual(sum(body.startswith(('معتمد في الخطوة' if self.env.lang == 'ar_001' else 'Approved at step')) for body in bodies), 2)
        self.assertFalse([body for body in bodies if body.startswith((('قدّمه' if self.env.lang == 'ar_001' else 'Submitted by'), ('اعتمده' if self.env.lang == 'ar_001' else 'Approved by')))], 'no second entry')

    def test_tracked_status_changes_are_not_noted_twice(self):
        """A document created in an earlier transaction: the status tracking is its entry."""
        revision = self.revision(1400)
        self.env.flush_all()
        self.env.cr.precommit.run()  # the creation transaction ends
        self.env.cr.execute(SQL('UPDATE jakh_project_budget_revision SET create_date = create_date - interval %s WHERE id = %s',
                                '1 hour', revision.id))
        revision.invalidate_recordset(['create_date'])
        revision.action_submit()
        self.env.flush_all()
        self.env.cr.precommit.run()
        messages = history.messages_by_record(revision)[revision.id]
        label = revision._fields['state']._description_string(self.env)
        tracked = [message for message in messages if message.message_type == 'tracking']
        self.assertEqual([(message.author_id, history.plain(message.body)) for message in tracked],
                         [(self.pm_one.partner_id, (
            'مسودة → مقدّم للاعتماد (%s)'
            if self.env.lang == 'ar_001' else
            'Draft → Submitted (%s)') % label)])
        self.assertFalse([body for _author, body in self.notes(revision) if body.startswith(('قدّمه' if self.env.lang == 'ar_001' else 'Submitted by'))])

    def test_tracking_switched_off_still_leaves_the_entry(self):
        revision = self.revision(1500, SEEDED)
        revision.with_context(**SEEDED).action_submit()
        self.assertIn((self.pm_one.partner_id, ('قدّمه %s.' if self.env.lang == 'ar_001' else 'Submitted by %s.') % self.pm_one.name), self.notes(revision))

    def test_cancellation_names_its_person(self):
        forecast = self.env['jakh.project.cash.forecast'].with_user(self.manager).create({
            'project_id': self.project.id, 'wbs_id': self.wbs.id, 'source_reference': 'R44H-CASH', 'cash_direction': 'out',
            'expected_date': fields.Date.today() + timedelta(days=30), 'amount': 500, 'basis': 'History cancellation'})
        forecast.action_submit()
        forecast.action_approve()
        forecast.write({'cancellation_reason': 'Plan withdrawn'})
        forecast.action_cancel()
        self.assertEqual(forecast.state, 'cancelled')
        notes = self.notes(forecast)
        for text in (('قدّمه %s.' if self.env.lang == 'ar_001' else 'Submitted by %s.'), ('اعتمده %s.' if self.env.lang == 'ar_001' else 'Approved by %s.'), ('ألغاه %s.' if self.env.lang == 'ar_001' else 'Cancelled by %s.')):
            self.assertIn((self.manager.partner_id, text % self.manager.name), notes)

    def test_documents_without_a_cancel_action_get_none(self):
        with self.assertRaises(AttributeError):
            self.revision(1600).action_cancel()

    def test_missing_history_from_request_events_and_approval_fields(self):
        revision = self.revision(7000, SEEDED)
        revision.with_context(**SEEDED).action_submit()
        revision.with_user(self.pm_two).with_context(**SEEDED).action_approve()
        revision.with_user(self.finance).with_context(**SEEDED).action_approve()
        self.assertEqual((revision.state, revision.approved_by), ('approved', self.finance))
        planned = history.plan(revision)[revision.id]
        self.assertEqual(planned['created'][1], self.pm_one)
        self.assertEqual([(row[1], row[2], row[3]) for row in planned['statuses']],
                         [(self.pm_one, 'draft', 'submitted'), (self.finance, 'submitted', 'approved')])
        self.assertIn('field:approved_by', planned['statuses'][1][4])
        self.assertTrue(any(source.startswith('request:') for source in planned['statuses'][0][4]))
        self.assertIsNone(planned['setup'])
        # The approval decisions are the engine's: the pm's step approval is not turned into a status change.
        request = self.env['jakh.approval.request'].sudo().search([('res_model', '=', revision._name), ('res_id', '=', revision.id)])
        self.assertEqual(request.decision_ids.mapped('user_id'), self.pm_two | self.finance)
        history.apply(revision, {revision.id: planned}, self.manager, lambda record, label: label)
        self.assertEqual(history.plan(revision), {})

    def test_service_entry_acceptance_is_its_approval(self):
        self.assertEqual(history.EXTRA_PAIRS['jakh.subcontract.service.entry'], (('accepted_by', 'accepted_at', 'approved'),))
        Entry = self.env['jakh.subcontract.service.entry']
        self.assertEqual(Entry._fields['wbs_id'].string, 'WBS')
        self.assertEqual(self.env['jakh.purchase.request']._fields['wbs_id'].string, 'WBS')
