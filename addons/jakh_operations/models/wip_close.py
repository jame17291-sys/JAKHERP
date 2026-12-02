"""Finance-configured WIP drafts; approved snapshot targets, posted ledger deltas.

Never posts automatically. Reversals retain the project/policy attribution, so
the next draft reconciles real balances rather than assuming a prior proposal
was posted. Ordinary native period locks and posting rights remain in force.
"""
import math
from odoo import api, Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_core.workflow import has_server_defaults
from .procurement import form_action, lock_records, require_role
from .access_policy import _deny_settlement

TOKEN = object()
MOVE_MARKER = 'jakh_wip_snapshot_id'
MOVE_MARKERS = {MOVE_MARKER, 'jakh_wip_project_id'}
LINE_MARKERS = {'jakh_wip_project_id', 'jakh_wip_policy_id'}


def finance(env):
    require_role(env, ['group_manager', 'group_finance'])
    _deny_settlement(env)


def trusted(env):
    return env.context.get('jakh_wip_internal') is TOKEN


class WipPolicy(models.Model):
    _name = 'jakh.wip.policy'
    _description = 'Finance WIP adjustment policy'
    _inherit = ['mail.thread']
    _check_company_auto = True

    name = fields.Char(required=True)
    company_id = fields.Many2one('res.company', string='Company', required=True, index=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id', string='Currency')
    state = fields.Selection([('draft', 'Configuration'), ('active', 'Approved by Finance'), ('retired', 'Retired')], default='draft', readonly=True, tracking=True, string='Status')
    basis = fields.Text(required=True, help='Finance-approved accounting basis, assumptions and permitted use of the approved WIP snapshot. This configuration does not determine statutory revenue-recognition policy.')
    journal_id = fields.Many2one('account.journal', string='Journal', required=True, check_company=True, domain="[('type', '=', 'general')]")
    under_account_id = fields.Many2one('account.account', required=True, check_company=True, string='Under-billing asset account')
    over_account_id = fields.Many2one('account.account', required=True, check_company=True, string='Over-billing liability account')
    counterpart_account_id = fields.Many2one('account.account', required=True, check_company=True, string='Revenue adjustment account')
    approved_by = fields.Many2one('res.users', readonly=True)
    approved_at = fields.Datetime(readonly=True)

    @api.model_create_multi
    def create(self, values_list):
        finance(self.env)
        protected = {'state', 'approved_by', 'approved_at'}
        if has_server_defaults(self.env, protected) or any(set(v) & protected for v in values_list):
            raise AccessError(self.env._('Approve the WIP policy through its Finance action.'))
        return super().create(values_list)

    def write(self, values):
        finance(self.env)
        if set(values) & {'state', 'approved_by', 'approved_at'}:
            raise AccessError(self.env._('Use the WIP policy workflow actions.'))
        if any(p.state != 'draft' for p in self):
            raise UserError(self.env._('Approved WIP policy mappings are frozen. Retire the policy after its balances are cleared.'))
        return super().write(values)

    def unlink(self):
        finance(self.env)
        if any(p.state != 'draft' for p in self):
            raise UserError(self.env._('Keep approved WIP policies for the audit trail.'))
        return super().unlink()

    def _validate_mapping(self):
        self.ensure_one(); self.check_access('read')
        if self.company_id not in self.env.companies:
            raise AccessError(self.env._('Select the WIP policy company.'))
        accounts = self.under_account_id | self.over_account_id | self.counterpart_account_id
        accounts.check_access('read'); self.journal_id.check_access('read')
        if (len(accounts) != 3 or self.journal_id.company_id != self.company_id
                or self.journal_id.type != 'general'
                or self.journal_id.currency_id and self.journal_id.currency_id != self.currency_id
                or any(self.company_id not in a.company_ids for a in accounts)
                or any(a.currency_id and a.currency_id != self.currency_id for a in accounts)
                or any(not a.active for a in accounts)
                or self.under_account_id.account_type not in ('asset_current', 'asset_non_current')
                or self.over_account_id.account_type not in ('liability_current', 'liability_non_current')
                or self.counterpart_account_id.account_type not in ('income', 'income_other')
                or not (self.basis or '').strip()):
            raise ValidationError(self.env._('Use distinct active company-currency asset, liability and income accounts, a general journal, and a documented Finance policy.'))

    def action_approve(self):
        finance(self.env)
        for policy in self:
            policy.check_access('write'); lock_records(policy.company_id, budget=True)
            if policy.state != 'draft':
                raise UserError(self.env._('Only a configuration draft can be approved.'))
            policy._validate_mapping()
            if self.env['account.move.line'].search_count([
                    ('company_id', '=', policy.company_id.id), ('parent_state', '=', 'posted'),
                    ('account_id', 'in', (policy.under_account_id | policy.over_account_id).ids),
                    ('jakh_wip_policy_id', '=', False)]):
                raise UserError(self.env._('Choose dedicated WIP accounts without unattributed posted history. Reconcile legacy balances separately before activating this policy.'))
            if self.search_count([('company_id', '=', policy.company_id.id), ('state', '=', 'active')]):
                raise UserError(self.env._('The company already has an active WIP policy.'))
            super(WipPolicy, policy).write({'state': 'active', 'approved_by': self.env.user.id, 'approved_at': fields.Datetime.now()})
        return True

    def action_retire(self):
        finance(self.env)
        for policy in self:
            policy.check_access('write'); lock_records(policy.company_id, budget=True)
            if policy.state != 'active':
                raise UserError(self.env._('Only an active WIP policy can be retired.'))
            domain = [('jakh_wip_policy_id', '=', policy.id)]
            # Retirement is a company-wide invariant: assigned-project Finance
            # users must not retire a policy while hidden projects have drafts
            # or balances. Elevate only this blocking check; never return values.
            Line = self.env['account.move.line'].sudo()
            if Line.search_count(domain + [('parent_state', '=', 'draft')]):
                raise UserError(self.env._('Resolve the policy’s draft journals before retiring it.'))
            balances = Line._read_group(domain + [('parent_state', '=', 'posted'),
                ('account_id', 'in', (policy.under_account_id | policy.over_account_id).ids)],
                ['jakh_wip_project_id', 'account_id'], ['balance:sum'])
            if any(not policy.currency_id.is_zero(balance) for _project, _account, balance in balances):
                raise UserError(self.env._('Reconcile and clear every project WIP balance before retiring this policy.'))
            super(WipPolicy, policy).write({'state': 'retired'})
        return True

    def _delta(self, snapshot):
        """Read posted, attributed ledger balances; never sum proposed snapshots."""
        self._validate_mapping()
        snapshot.check_access('read')
        if snapshot.company_id != self.company_id or snapshot.state != 'approved' or not snapshot.history_detail:
            raise UserError(self.env._('Use an approved snapshot with WIP detail in the policy company.'))
        if snapshot.period > fields.Date.context_today(snapshot):
            raise UserError(self.env._('Complete the snapshot period before preparing its WIP adjustment.'))
        targets = (snapshot.under_billing, snapshot.over_billing)
        if any(not math.isfinite(v) or v < 0 for v in targets):
            raise ValidationError(self.env._('WIP targets must be finite, non-negative amounts.'))
        Line = self.env['account.move.line']
        if Line.search_count([('company_id', '=', self.company_id.id), ('parent_state', '=', 'posted'),
                ('account_id', 'in', (self.under_account_id | self.over_account_id).ids),
                ('jakh_wip_policy_id', '=', False)]):
            raise UserError(self.env._('Reconcile unattributed postings in the dedicated WIP accounts before preparing or posting this adjustment.'))
        domain = [('jakh_wip_policy_id', '=', self.id), ('jakh_wip_project_id', '=', snapshot.project_id.id),
                  ('company_id', '=', self.company_id.id)]
        if Line.search_count(domain + [('parent_state', '=', 'posted'), ('date', '>', snapshot.period)]):
            raise UserError(self.env._('A later WIP adjustment is posted. Review the close sequence before preparing an earlier period.'))
        balances = dict((account.id, amount) for account, amount in Line._read_group(
            domain + [('parent_state', '=', 'posted'), ('date', '<=', snapshot.period)], ['account_id'], ['balance:sum']))
        under = self.currency_id.round(snapshot.under_billing - balances.get(self.under_account_id.id, 0))
        over = self.currency_id.round(-snapshot.over_billing - balances.get(self.over_account_id.id, 0))
        return {self.under_account_id.id: under, self.over_account_id.id: over,
                self.counterpart_account_id.id: self.currency_id.round(-under - over)}


class WipSnapshot(models.Model):
    _inherit = 'jakh.cost.snapshot'

    def action_prepare_wip_draft(self):
        self.ensure_one(); self.check_access('read'); finance(self.env)
        self.project_id.check_access('read')
        if self.company_id not in self.env.companies:
            raise AccessError(self.env._('Select the snapshot company.'))
        lock_records(self.company_id, budget=True)
        lock_records(self.project_id, budget=True)
        Move = self.env['account.move']
        existing = Move.search([(MOVE_MARKER, '=', self.id)], limit=1)
        if existing:
            return form_action(existing)
        policy = self.env['jakh.wip.policy'].search([('company_id', '=', self.company_id.id), ('state', '=', 'active')])
        if len(policy) != 1:
            raise UserError(self.env._('Finance must configure and approve one WIP policy before preparing adjustment drafts.'))
        pending = self.env['account.move.line'].search_count([
            ('jakh_wip_project_id', '=', self.project_id.id), ('parent_state', '=', 'draft')])
        if pending:
            raise UserError(self.env._('Review the project’s existing WIP draft before preparing another period.'))
        delta = policy._delta(self)
        lines = [Command.create({'name': self.env._('WIP adjustment · %s', self.project_id.display_name),
            'account_id': account, 'debit': max(0, amount), 'credit': max(0, -amount),
            'tax_ids': [Command.clear()], 'analytic_distribution': {}, 'jakh_wip_project_id': self.project_id.id,
            'jakh_wip_policy_id': policy.id}) for account, amount in delta.items() if not self.currency_id.is_zero(amount)]
        if not lines:
            raise UserError(self.env._('Posted WIP balances already match this approved snapshot. No adjustment is needed.'))
        move = Move.with_context(jakh_wip_internal=TOKEN).create({
            'move_type': 'entry', 'journal_id': policy.journal_id.id, 'company_id': self.company_id.id,
            'date': self.period, 'ref': self.env._('WIP · %(project)s · %(period)s', project=self.project_id.display_name, period=self.period),
            'auto_post': 'no', MOVE_MARKER: self.id, 'jakh_wip_project_id': self.project_id.id, 'line_ids': lines})
        self.env['jakh.audit.event']._append(self.company_id, 'wip.draft_prepared', self,
            {'journal': move.id, 'policy': policy.id, 'project': self.project_id.id, 'period': str(self.period)})
        return form_action(move)


class WipMove(models.Model):
    _inherit = 'account.move'
    jakh_wip_snapshot_id = fields.Many2one('jakh.cost.snapshot', string='WIP source snapshot', readonly=True, copy=False, check_company=True)
    jakh_wip_project_id = fields.Many2one('project.project', string='WIP source project', readonly=True, copy=True, check_company=True, index=True)
    _wip_once = models.Constraint('UNIQUE(jakh_wip_snapshot_id)', 'A snapshot can prepare only one WIP journal.')

    @api.model_create_multi
    def create(self, values_list):
        if not trusted(self.env) and (has_server_defaults(self.env, MOVE_MARKERS) or any(any(v.get(k) for k in MOVE_MARKERS) for v in values_list)):
            raise AccessError(self.env._('Prepare WIP journals from an approved snapshot.'))
        return super().create(values_list)

    def write(self, values):
        if set(values) & MOVE_MARKERS:
            raise AccessError(self.env._('The WIP source snapshot cannot be reassigned.'))
        return super().write(values)

    def _reverse_moves(self, default_values_list=None, cancel=False):
        # Standard native reversal keeps attribution on copied lines. The source
        # marker itself is copy=False; there is still one proposal per snapshot.
        context = dict(self.env.context)
        for key in MOVE_MARKERS | LINE_MARKERS:
            context.pop('default_' + key, None)
        context['jakh_wip_internal'] = TOKEN
        return super(WipMove, self.with_context(context))._reverse_moves(default_values_list, cancel)

    def _post(self, soft=True):
        # Configuration metadata only. This gate must also protect ordinary
        # accounting users who cannot browse the Finance policy configuration.
        policies = self.env['jakh.wip.policy'].sudo().search([
            ('company_id', 'in', self.company_id.ids), ('state', '=', 'active')])
        protected_accounts = {(policy.company_id.id, account.id) for policy in policies
                              for account in (policy.under_account_id | policy.over_account_id)}
        if any((line.company_id.id, line.account_id.id) in protected_accounts and not line.jakh_wip_policy_id for line in self.line_ids):
            raise UserError(self.env._('Use an approved snapshot or native WIP reversal for policy-controlled WIP accounts.'))
        guarded = self.filtered('jakh_wip_snapshot_id')
        attributed = self.filtered(lambda move: move.line_ids.filtered('jakh_wip_project_id'))
        if attributed:
            finance(self.env)
            lock_records(attributed.company_id, budget=True)
            lock_records(attributed.line_ids.jakh_wip_project_id, budget=True)
            if any(policy.state != 'active' for policy in attributed.line_ids.jakh_wip_policy_id):
                raise UserError(self.env._('Review the Finance policy before posting adjustments or reversals.'))
            if any(not move.jakh_wip_project_id or any(line.jakh_wip_project_id != move.jakh_wip_project_id for line in move.line_ids) for move in attributed):
                raise UserError(self.env._('Every WIP line must keep the source project.'))
        for move in guarded:
            snapshot = move.jakh_wip_snapshot_id
            policy = move.line_ids.jakh_wip_policy_id
            if len(policy) != 1 or policy.state != 'active' or move.journal_id != policy.journal_id or move.date != snapshot.period:
                raise UserError(self.env._('Keep the approved WIP policy, journal and snapshot period before posting.'))
            if any(line.jakh_wip_project_id != snapshot.project_id or line.currency_id != policy.currency_id for line in move.line_ids):
                raise UserError(self.env._('Every WIP line must keep the source project.'))
            expected = policy._delta(snapshot)
            actual = {}
            for line in move.line_ids:
                actual[line.account_id.id] = actual.get(line.account_id.id, 0) + line.balance
            if set(actual) - set(expected) or any(not policy.currency_id.is_zero(actual.get(account, 0) - amount) for account, amount in expected.items()):
                raise UserError(self.env._('The WIP draft no longer matches approved targets and posted balances. Review it before posting.'))
        if not guarded:
            return super()._post(soft=soft)
        # Roll back even when an internal caller catches the validation error.
        with self.env.cr.savepoint():
            result = super()._post(soft=soft)
            if any(move.date != move.jakh_wip_snapshot_id.period for move in guarded):
                raise UserError(self.env._('The snapshot period is locked. Resolve the close policy instead of moving this adjustment to another date.'))
            return result


class WipLine(models.Model):
    _inherit = 'account.move.line'
    jakh_wip_project_id = fields.Many2one('project.project', string='WIP source project', readonly=True, copy=True, check_company=True, index=True)
    jakh_wip_policy_id = fields.Many2one('jakh.wip.policy', string='WIP policy', readonly=True, copy=True, check_company=True, index=True)

    @api.model_create_multi
    def create(self, values_list):
        if not trusted(self.env) and (has_server_defaults(self.env, LINE_MARKERS) or any(any(v.get(k) for k in LINE_MARKERS) for v in values_list)):
            raise AccessError(self.env._('WIP line attribution comes from snapshot preparation or native reversal.'))
        return super().create(values_list)

    def write(self, values):
        if set(values) & LINE_MARKERS and not trusted(self.env):
            raise AccessError(self.env._('WIP line attribution cannot be reassigned.'))
        return super().write(values)
