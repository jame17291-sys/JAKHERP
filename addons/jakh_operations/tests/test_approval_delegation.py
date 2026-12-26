"""Approval delegation explained and announced (R44, 18 November 2026).

The owner asked whether delegation really works and whether people understand it. The engine itself is
unchanged (test_approvals and test_approval_conditions keep proving it); these tests cover what R44 adds:
the stand-in is told (a to-do on saving, the to-dos of the steps already waiting while it runs, closed when it
ends, also when only the dates pass), the warning when the stand-in may not give the final approval, every
row's status with ended rows hidden by default, and the explanation generated from the engine's bindings.
"""
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.addons.jakh_core.models.approvals import _models_with_approval, delegation_kinds
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestApprovalDelegation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Delegation days follow the UAE calendar: every reader and the scheduled job see the same "today".
        cls.env = cls.env(context=dict(cls.env.context, tz='Asia/Dubai'))
        context = {'no_reset_password': True, 'mail_create_nolog': True}

        def user(login, group):
            return new_test_user(cls.env, login=login, groups=group, context=context, tz='Asia/Dubai')
        cls.manager = user('jakh.delegation.manager', 'jakh_core.group_manager')
        cls.pm = user('jakh.delegation.pm', 'jakh_core.group_project_manager')
        cls.away = user('jakh.delegation.away', 'jakh_core.group_finance')
        cls.deputy = user('jakh.delegation.deputy', 'jakh_core.group_finance')
        cls.other = user('jakh.delegation.other', 'jakh_core.group_finance')
        cls.site = user('jakh.delegation.site', 'jakh_core.group_project_manager')
        cls.project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Delegation project', 'company_id': cls.env.company.id, 'user_id': cls.manager.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({
            'name': 'Delegation WBS', 'code': 'DLG-01', 'project_id': cls.project.id, 'budget_amount': 1000})
        cls.wbs.action_release()
        # One named finance reviewer approves budget revisions (the final step, the document's own approval).
        cls.rule = cls.env['jakh.approval.rule'].with_user(cls.manager).create({
            'name': 'Delegation revisions', 'sequence': 1, 'document_model': 'jakh.project.budget.revision', 'step_ids': [
                Command.create({'name': 'Finance review', 'approver_kind': 'users', 'user_ids': [Command.set(cls.away.ids)]})]})
        cls.today = fields.Date.context_today(cls.env['jakh.approval.delegation'])

    def revision(self):
        revision = self.env['jakh.project.budget.revision'].with_user(self.pm).create({
            'name': 'Delegated revision', 'wbs_id': self.wbs.id, 'proposed_budget': 1500, 'reason': 'Synthetic delegation route'})
        revision.action_submit()
        return revision

    def request(self, revision):
        return self.env['jakh.approval.request'].sudo().search([('res_model', '=', revision._name), ('res_id', '=', revision.id)], limit=1)

    def delegate(self, date_from, date_to, delegate=None, away=None):
        away = away or self.away
        return self.env['jakh.approval.delegation'].with_user(away).create({
            'user_id': away.id, 'delegate_id': (delegate or self.deputy).id, 'date_from': date_from, 'date_to': date_to,
            'note': 'Annual leave'})

    def todos(self, request, user):
        return request.activity_ids.exists().filtered(lambda activity: activity.user_id == user)

    def set_dates(self, row, date_from, date_to):
        """Let the calendar pass without saving the delegation (as the days go by)."""
        row.env.flush_all()
        self.env.cr.execute('UPDATE jakh_approval_delegation SET date_from = %s, date_to = %s WHERE id = %s', (date_from, date_to, row.id))
        self.env.invalidate_all()

    def test_the_stand_in_is_told_when_a_delegation_is_saved_or_changed(self):
        mails = self.env['mail.mail'].sudo().search_count([])
        row = self.delegate(self.today + timedelta(days=3), self.today + timedelta(days=10))
        notice = row.sudo().notice_activity_id
        self.assertEqual((row.status, notice.user_id, notice.res_model, notice.res_id), ('upcoming', self.deputy, row._name, row.id))
        self.assertIn(self.away.name, notice.summary)
        self.assertEqual(notice.date_deadline, row.date_from)
        # The stand-in reads their to-do, although the delegation itself stays the away person's (least privilege).
        self.assertTrue(self.env['mail.activity'].with_user(self.deputy).search([('id', '=', notice.id)]))
        self.assertFalse(self.env['jakh.approval.delegation'].with_user(self.deputy).search([('id', '=', row.id)]))
        # Changed: the to-do is replaced; another stand-in: the first one's to-do goes.
        row.write({'date_to': self.today + timedelta(days=12)})
        self.assertFalse(notice.exists())
        notice = row.sudo().notice_activity_id
        self.assertEqual(notice.user_id, self.deputy)
        row.write({'delegate_id': self.other.id})
        self.assertFalse(notice.exists())
        self.assertEqual(row.sudo().notice_activity_id.user_id, self.other)
        # The note alone is not announced again; an ended delegation has no to-do.
        notice = row.sudo().notice_activity_id
        row.write({'note': 'Back on Monday'})
        self.assertTrue(notice.exists())
        row.write({'date_from': self.today - timedelta(days=5), 'date_to': self.today - timedelta(days=1)})
        self.assertEqual(row.status, 'ended')
        self.assertFalse(notice.exists())
        self.assertFalse(row.sudo().notice_activity_id)
        self.assertEqual(self.env['mail.mail'].sudo().search_count([]), mails, 'Nothing is emailed')

    def test_steps_already_waiting_get_the_stand_in_a_to_do_until_it_ends(self):
        revision = self.revision()
        request = self.request(revision)
        self.assertEqual(set(request._current_approvers()), {self.away})
        self.assertFalse(self.todos(request, self.deputy))
        row = self.delegate(self.today - timedelta(days=1), self.today + timedelta(days=7))
        self.assertEqual(row.status, 'active')
        todo = self.todos(request, self.deputy)
        self.assertEqual(len(todo), 1, 'The stand-in gets the to-do of the step already waiting')
        self.assertEqual((todo.res_model, todo.res_id), (revision._name, revision.id))
        self.assertIn(self.away.name, todo.summary)
        self.assertTrue(self.todos(request, self.away), "The away person's own to-do stays")
        # My Approvals shows it to the stand-in, on behalf of the away person; the history says so on decision.
        waiting = self.env['jakh.approval.inbox'].with_user(self.deputy).get_inbox()['waiting']
        row_of = next(item for item in waiting if (item['model'], item['id']) == (revision._name, revision.id))
        self.assertEqual(row_of['on_behalf_of'], self.away.name)
        # Saving again changes nothing twice.
        row.write({'note': 'Reachable by phone'})
        row.write({'date_to': self.today + timedelta(days=8)})
        self.assertEqual(len(self.todos(request, self.deputy)), 1)
        # Ended (saved): the stand-in's to-do closes; the away person's stays.
        row.write({'date_to': self.today - timedelta(days=1), 'date_from': self.today - timedelta(days=3)})
        self.assertFalse(self.todos(request, self.deputy))
        self.assertTrue(self.todos(request, self.away))
        # Archived or deleted while active: closed too.
        again = self.delegate(self.today, self.today + timedelta(days=2))
        self.assertTrue(self.todos(request, self.deputy))
        again.write({'active': False})
        self.assertFalse(self.todos(request, self.deputy))
        third = self.delegate(self.today, self.today + timedelta(days=2))
        self.assertTrue(self.todos(request, self.deputy))
        # Only the ERP administrator deletes (R44 rule): the away person archives instead; an administrator's delete
        # closes the stand-in's to-do too.
        with self.assertRaises(AccessError):
            third.unlink()
        self.assertTrue(self.todos(request, self.deputy), 'The refused delete changed nothing')
        third.sudo().unlink()
        self.assertFalse(self.todos(request, self.deputy))

    def test_the_scheduled_job_follows_the_dates(self):
        revision = self.revision()
        request = self.request(revision)
        row = self.delegate(self.today + timedelta(days=1), self.today + timedelta(days=5))
        Delegation = self.env['jakh.approval.delegation']
        self.assertFalse(self.todos(request, self.deputy), 'Upcoming: no to-do of a step yet')
        self.assertTrue(row.sudo().notice_activity_id)
        # The first day comes.
        self.set_dates(row, self.today, self.today + timedelta(days=4))
        Delegation._cron_keep_todos()
        self.assertEqual(len(self.todos(request, self.deputy)), 1)
        Delegation._cron_keep_todos()
        self.assertEqual(len(self.todos(request, self.deputy)), 1, 'The job never duplicates a to-do')
        # The last day passes: the step's to-do and the to-do about the delegation close.
        notice = row.sudo().notice_activity_id
        self.set_dates(row, self.today - timedelta(days=6), self.today - timedelta(days=1))
        Delegation._cron_keep_todos()
        self.assertFalse(self.todos(request, self.deputy))
        self.assertFalse(notice.exists())
        self.assertTrue(self.todos(request, self.away))

    def test_expired_todo_does_not_break_the_next_delegate(self):
        request = self.request(self.revision())
        row = self.delegate(self.today, self.today + timedelta(days=4))
        Delegation = self.env['jakh.approval.delegation']
        Delegation._jakh_sync_todos(self.deputy)
        self.assertTrue(self.todos(request, self.deputy))
        self.set_dates(row, self.today - timedelta(days=6), self.today - timedelta(days=1))
        Delegation._jakh_sync_todos(self.deputy | self.other)
        self.assertFalse(self.todos(request, self.deputy))
        self.assertTrue(self.todos(request, self.away))

    def test_one_hop_and_the_away_person_still_decides(self):
        revision = self.revision()
        request = self.request(revision)
        self.delegate(self.today, self.today + timedelta(days=3))
        self.delegate(self.today, self.today + timedelta(days=3), delegate=self.other, away=self.deputy)
        approvers = request._current_approvers()
        self.assertEqual(approvers[self.deputy], self.away)
        self.assertNotIn(self.other, approvers, "A stand-in's stand-in never decides for the first person")
        revision.with_user(self.away).action_approve()
        self.assertEqual((revision.state, request.state), ('approved', 'approved'))
        self.assertFalse(request.activity_ids.exists(), 'Every to-do of the route closes with the final approval')

    def test_a_stand_in_without_the_final_rights_is_warned_not_blocked(self):
        Delegation = self.env['jakh.approval.delegation'].with_user(self.away)
        draft = Delegation.new({'user_id': self.away.id, 'delegate_id': self.site.id, 'date_from': self.today,
                                'date_to': self.today + timedelta(days=2)})
        label = self.env['jakh.project.budget.revision']._jakh_approval_label()
        self.assertIn(('الاعتماد النهائي' if self.env.lang == 'ar_001' else 'final approval'), draft.rights_warning)
        self.assertIn(label, draft.rights_warning)
        self.assertIn(self.site.name, draft.rights_warning)
        warning = draft._onchange_rights_warning()
        self.assertEqual(warning['warning']['message'], draft.rights_warning)
        row = self.delegate(self.today, self.today + timedelta(days=2), delegate=self.site)
        self.assertTrue(row.rights_warning, 'Saved, and the warning stays on the delegation')
        self.assertFalse(self.delegate(self.today, self.today + timedelta(days=2), delegate=self.other).rights_warning)
        # The engine's own safeguard is unchanged: the stand-in without those rights cannot give the final approval.
        revision = self.revision()
        self.assertIn(self.site, self.request(revision)._current_approvers())
        with self.assertRaisesRegex(Exception, ('الاعتماد النهائي' if self.env.lang == 'ar_001' else 'final approval')):
            revision.with_user(self.site).action_approve()
        self.assertEqual(revision.state, 'submitted')

    def test_rights_warning_reads_with_another_company_selected(self):
        """Demo test 18 Dec 2026, item 7: the Delegations page opened with a second company selected that the
        stand-in is not in failed with an access error; the warning now checks the stand-in in their own companies."""
        second = self.env['res.company'].create({'name': 'Delegation second company'})
        self.manager.company_ids = [Command.link(second.id)]
        row = self.delegate(self.today, self.today + timedelta(days=2))
        companies = (self.env.company | second).ids
        reader = row.with_user(self.manager).with_context(allowed_company_ids=companies)
        reader.invalidate_recordset(['rights_warning'])
        self.assertFalse(reader.rights_warning)
        self.assertEqual(reader.search([('id', '=', row.id)]), reader)

    def test_rejection_keeps_the_reason_given(self):
        """Demo test 18 Dec 2026, item 16: My Approvals asks for a reason before rejecting; it is kept."""
        revision = self.revision()
        revision.with_user(self.away).with_context(jakh_reject_reason='Quantities not measured yet').action_reject()
        decision = self.request(revision).decision_ids.filtered(lambda row: row.decision == 'rejected')
        self.assertEqual(decision.comment, 'Quantities not measured yet')
        self.assertTrue(any('Quantities not measured yet' in (message.body or '') for message in revision.message_ids))

    def test_status_filter_and_explanation(self):
        current = self.delegate(self.today - timedelta(days=1), self.today + timedelta(days=1))
        upcoming = self.delegate(self.today + timedelta(days=5), self.today + timedelta(days=6))
        ended = self.delegate(self.today - timedelta(days=9), self.today - timedelta(days=8))
        rows = current | upcoming | ended
        self.assertEqual(rows.mapped('status'), ['active', 'upcoming', 'ended'])
        Delegation = self.env['jakh.approval.delegation'].with_user(self.away)
        mine = [('id', 'in', rows.ids)]
        self.assertEqual(Delegation.search(mine + [('status', 'in', ['active', 'upcoming'])]), current | upcoming)
        self.assertEqual(Delegation.search(mine + [('status', '=', 'ended')]), ended)
        self.assertEqual(Delegation.search(mine + [('status', '!=', 'ended')]), current | upcoming)
        self.assertEqual(Delegation.search(mine + [('status', 'not in', ['active'])]), upcoming | ended)
        # The screen opens on "Active now or upcoming"; ended rows stay findable with the "Ended" filter.
        action = self.env.ref('jakh_core.action_approval_delegations')
        self.assertIn("'search_default_current': 1", action.context)
        search = self.env['jakh.approval.delegation'].get_view(view_type='search')['arch']
        self.assertIn('name="current"', search)
        self.assertIn('name="ended"', search)
        lists = self.env['jakh.approval.delegation'].get_view(view_type='list')['arch']
        self.assertIn('jakh_delegation_list', lists)
        self.assertIn('name="note"', lists)
        # The explanation's kinds come from the engine's bindings; the stand-in sees whom they stand in for.
        guide = self.env['jakh.approval.delegation'].with_user(self.deputy).get_guide()
        names = _models_with_approval(self.env, rules_only=True)
        self.assertEqual(guide['covered'], [self.env[name]._jakh_approval_label() for name in names])
        self.assertIn(self.env['jakh.project.budget.revision']._jakh_approval_label(), guide['covered'])
        self.assertIn(self.env['jakh.payment.certificate']._jakh_approval_label(), guide['own_route'])
        self.assertEqual({row['away'] for row in guide['standing_in']}, {self.away.name})
        self.assertEqual({row['status'] for row in guide['standing_in']}, {'active', 'upcoming'})
        self.assertEqual(guide['article']['key'], 'approvals')
        self.assertEqual(delegation_kinds(self.env)['covered'], guide['covered'])
        self.assertEqual(current.display_name, ('%s نيابةً عن %s' if self.env.lang == 'ar_001' else '%s for %s') % (self.deputy.name, self.away.name))
        # In Arabic: the columns, the statuses and the kinds (from the engine's own Arabic labels).
        if self.env['res.lang']._lang_get('ar_001'):
            arabic = self.env['jakh.approval.delegation'].with_context(lang='ar_001')
            described = arabic.fields_get(['date_from', 'date_to', 'status'])
            self.assertEqual((described['date_from']['string'], described['date_to']['string']), ('من', 'إلى'))
            self.assertEqual(dict(described['status']['selection'])['active'], 'سارٍ الآن')
            translated = arabic.get_guide()
            self.assertEqual(len(translated['covered']), len(guide['covered']))
            english = arabic.with_context(lang='en_US').get_guide()
            self.assertNotEqual(translated['covered'], english['covered'])
            self.assertEqual(translated['article']['title'], 'الموافقات والتفويض والسجلات المقفلة')
