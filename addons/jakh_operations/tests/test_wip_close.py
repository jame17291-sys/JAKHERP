from datetime import date
from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged, new_test_user
from .test_month_end import TestMonthEnd


@tagged('post_install', '-at_install', 'jakh')
class TestWipClose(TestMonthEnd):
    """Reuse the end-to-end cost/contract fixture and its reconciliation checks."""

    def policy(self, activate=True):
        def account(code, kind):
            return self.env['account.account'].create({'code': code, 'name': code, 'account_type': kind,
                'company_ids': [Command.set(self.company.ids)]})
        under = account('WIP901', 'asset_current')
        over = account('WIP902', 'liability_current')
        income = account('WIP903', 'income')
        journal = self.env['account.journal'].create({'name': 'WIP adjustments', 'code': 'WIPQ',
            'type': 'general', 'company_id': self.company.id})
        policy = self.env['jakh.wip.policy'].with_user(self.finance).create({
            'name': 'Approved construction WIP method', 'company_id': self.company.id,
            'basis': 'Synthetic approved cost-to-cost snapshot test policy.',
            'journal_id': journal.id, 'under_account_id': under.id,
            'over_account_id': over.id, 'counterpart_account_id': income.id})
        if activate:
            policy.action_approve()
        return policy

    def snapshot(self):
        snapshot = self.september()
        snapshot.with_user(self.finance).action_approve()
        return snapshot.with_user(self.finance)

    def test_no_policy_no_draft_and_no_implicit_configuration(self):
        with self.assertRaises(UserError):
            self.snapshot().action_prepare_wip_draft()
        self.assertFalse(self.env['account.move'].search([('jakh_wip_snapshot_id', '!=', False)]))

    def test_draft_is_idempotent_balanced_and_does_not_post(self):
        policy = self.policy()
        snapshot = self.snapshot()
        action = snapshot.action_prepare_wip_draft()
        move = self.env['account.move'].with_user(self.finance).browse(action['res_id'])
        self.assertEqual(move.state, 'draft')
        self.assertEqual(move.auto_post, 'no')
        self.assertEqual(move.date, snapshot.period)
        self.assertAlmostEqual(sum(move.line_ids.mapped('balance')), 0)
        self.assertEqual(snapshot.action_prepare_wip_draft()['res_id'], move.id)
        self.assertEqual(move.line_ids.jakh_wip_project_id, self.project)
        self.assertEqual(move.line_ids.jakh_wip_policy_id, policy)
        move.action_post()
        self.assertEqual(move.state, 'posted')
        self.assertTrue(all(policy.currency_id.is_zero(v) for v in policy._delta(snapshot).values()))

    def test_cannot_spoof_attribution_or_change_the_prepared_amounts(self):
        policy = self.policy()
        snapshot = self.snapshot()
        with self.assertRaises(AccessError):
            self.env['account.move'].with_user(self.finance).create({
                'journal_id': policy.journal_id.id, 'jakh_wip_snapshot_id': snapshot.id})
        move = self.env['account.move'].with_user(self.finance).browse(snapshot.action_prepare_wip_draft()['res_id'])
        with self.assertRaises(AccessError):
            move.write({'jakh_wip_snapshot_id': False})
        with self.assertRaises(AccessError):
            move.line_ids[:1].write({'jakh_wip_project_id': False})
        # Keep a balanced journal while altering the Finance-reviewed target.
        move.write({'line_ids': [Command.update(line.id, {'debit': line.debit * 2, 'credit': line.credit * 2}) for line in move.line_ids]})
        with self.assertRaises(UserError):
            move.action_post()

    def test_reversal_retains_basis_and_reopens_the_real_ledger_delta(self):
        policy = self.policy()
        snapshot = self.snapshot()
        move = self.env['account.move'].with_user(self.finance).browse(snapshot.action_prepare_wip_draft()['res_id'])
        move.action_post()
        reversal = move._reverse_moves([{'date': snapshot.period}], cancel=True)
        if reversal.state == 'draft':
            reversal.action_post()
        self.assertFalse(reversal.jakh_wip_snapshot_id)
        self.assertEqual(reversal.line_ids.jakh_wip_project_id, self.project)
        self.assertEqual(reversal.line_ids.jakh_wip_policy_id, policy)
        self.assertEqual(reversal.jakh_wip_project_id, self.project)
        delta = policy._delta(snapshot)
        self.assertAlmostEqual(delta[policy.under_account_id.id], snapshot.under_billing)
        self.assertAlmostEqual(delta[policy.over_account_id.id], -snapshot.over_billing)

    def test_policy_mapping_is_frozen_and_financial_access_required(self):
        policy = self.policy()
        with self.assertRaises(UserError):
            policy.write({'basis': 'A different policy'})
        with self.assertRaises(AccessError):
            self.snapshot().with_user(self.engineer).action_prepare_wip_draft()

    def test_next_period_uses_posted_balances_and_handles_crossing_to_over_billing(self):
        policy = self.policy()
        first = self.snapshot()
        move = self.env['account.move'].with_user(self.finance).browse(first.action_prepare_wip_draft()['res_id'])
        move.action_post()
        next_snapshot = self.october().with_user(self.finance)
        next_snapshot.action_approve()
        draft = self.env['account.move'].with_user(self.finance).browse(next_snapshot.action_prepare_wip_draft()['res_id'])
        expected_under = next_snapshot.under_billing - first.under_billing
        expected_over = first.over_billing - next_snapshot.over_billing
        self.assertAlmostEqual(sum(draft.line_ids.filtered(lambda l: l.account_id == policy.under_account_id).mapped('balance')), expected_under)
        self.assertAlmostEqual(sum(draft.line_ids.filtered(lambda l: l.account_id == policy.over_account_id).mapped('balance')), expected_over)
        draft.action_post()
        self.assertTrue(all(policy.currency_id.is_zero(v) for v in policy._delta(next_snapshot).values()))

    def manual_entry(self, policy):
        return self.env['account.move'].with_user(self.finance).create({
            'journal_id': policy.journal_id.id, 'move_type': 'entry', 'date': date(2026, 9, 30),
            'line_ids': [Command.create({'account_id': policy.under_account_id.id, 'debit': 100, 'credit': 0}),
                         Command.create({'account_id': policy.counterpart_account_id.id, 'debit': 0, 'credit': 100})]})

    def test_active_policy_accounts_refuse_unattributed_posting(self):
        policy = self.policy()
        with self.assertRaises(UserError):
            self.manual_entry(policy).action_post()

    def test_policy_cannot_adopt_unattributed_opening_history(self):
        policy = self.policy(activate=False)
        self.manual_entry(policy).action_post()
        with self.assertRaises(UserError):
            policy.action_approve()

    def test_prepare_application_opens_native_form_then_reuses_draft(self):
        project = self.project.with_user(self.director)
        before = self.env['jakh.payment.certificate'].search_count([('contract_id', '=', self.contract.id)])
        action = project.action_jakh_prepare_application(self.contract.id)
        self.assertEqual(action['res_model'], 'jakh.payment.certificate')
        self.assertEqual(action['context']['default_contract_id'], self.contract.id)
        self.assertEqual(self.env['jakh.payment.certificate'].search_count([('contract_id', '=', self.contract.id)]), before)
        draft = self.env['jakh.payment.certificate'].with_user(self.director).create({'contract_id': self.contract.id})
        self.assertEqual(project.action_jakh_prepare_application(self.contract.id)['res_id'], draft.id)

    def unrelated_entry(self, policy):
        expense = self.env['account.account'].create({'code': 'WIP904', 'name': 'Unrelated native expense',
            'account_type': 'expense', 'company_ids': [Command.set(self.company.ids)]})
        return self.env['account.move'].with_user(self.finance).create({
            'journal_id': policy.journal_id.id, 'move_type': 'entry', 'date': date(2026, 9, 30),
            'line_ids': [Command.create({'account_id': expense.id, 'debit': 100, 'credit': 0}),
                         Command.create({'account_id': policy.counterpart_account_id.id, 'debit': 0, 'credit': 100})]})

    def test_native_reversal_does_not_trust_caller_marker_defaults(self):
        policy = self.policy()
        move = self.unrelated_entry(policy)
        move.action_post()
        reversal = move.with_context(default_jakh_wip_project_id=self.project.id,
            default_jakh_wip_policy_id=policy.id, default_jakh_wip_snapshot_id=self.snapshot().id)._reverse_moves(
                [{'date': date(2026, 9, 30)}])
        self.assertFalse(reversal.jakh_wip_snapshot_id)
        self.assertFalse(reversal.jakh_wip_project_id)
        self.assertFalse(reversal.line_ids.jakh_wip_project_id)
        self.assertFalse(reversal.line_ids.jakh_wip_policy_id)

    def test_unrelated_accounting_keeps_existing_jakh_role_boundaries(self):
        policy = self.policy()
        user = new_test_user(self.env, login='wip.native.accountant', groups='account.group_account_user',
            company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        move = self.unrelated_entry(policy)
        # This ecosystem already requires access to subcontract finance checks
        # for native posting. WIP must neither bypass that nor introduce a new
        # policy-configuration ACL failure for ordinary accounting users.
        with self.assertRaisesRegex(AccessError, (
            'اتفاقية مالية لمقاول الباطن'
            if self.env.lang == 'ar_001' else
            'Subcontract finance agreement')), self.cr.savepoint():
            move.with_user(user).action_post()
        move.action_post()
        self.assertEqual(move.state, 'posted')

    def test_assigned_project_scope_hides_both_wip_journal_and_reversal(self):
        policy = self.policy()
        snapshot = self.snapshot()
        move = self.env['account.move'].with_user(self.finance).browse(snapshot.action_prepare_wip_draft()['res_id'])
        move.action_post()
        reversal = move._reverse_moves([{'date': snapshot.period}], cancel=True)
        other = self.env['project.project'].with_user(self.director).create({
            'name': 'Separate WIP project', 'company_id': self.company.id})
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'name': 'Scoped WIP finance', 'login': 'wip.scoped.finance', 'lang': 'en_US',
            'preset_id': self.env['jakh.access.preset'].search([('code', '=', 'cfo')], limit=1).id,
            'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id,
            'project_scope': 'assigned', 'project_ids': [Command.set(other.ids)],
            'reason': 'Synthetic WIP project boundary test'})
        wizard.action_preview(); wizard.action_apply()
        user = self.env['res.users'].search([('login', '=', wizard.login)], limit=1)
        self.assertFalse(self.env['account.move'].with_user(user).search([('id', 'in', (move | reversal).ids)]))
        self.assertFalse(self.env['account.move.line'].with_user(user).search([('move_id', 'in', (move | reversal).ids)]))

        later = self.october().with_user(self.finance)
        later.action_approve()
        later.action_prepare_wip_draft()
        # Configuration retirement must see blockers outside the user's project scope.
        with self.assertRaisesRegex(UserError, ('مسودات القيود' if self.env.lang == 'ar_001' else 'draft journals')):
            policy.with_user(user).action_retire()
        self.assertEqual(policy.state, 'active')
