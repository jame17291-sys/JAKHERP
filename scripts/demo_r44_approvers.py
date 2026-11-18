"""Approval steps name the colleagues View as opens (release R44, 18 November 2026).

R44 makes View as open each designation's named colleague (staff.<designation>), recorded in
jakh_branding.view_as_colleagues by R44's View-as phase. One approval step of the demonstration still named a View-as
account ("Project budget review" -> "Finance review" -> view-as.cfo), so budget approvals waited for an account nobody
opens and the CFO's My Approvals stayed empty for them. This phase replaces, in every approval step, a View-as account
that has a recorded colleague by that colleague: only who the step names changes (the rule, its order, conditions and
other approvers stay), as R44's set-up phase did for project teams. It runs before every other R44 feature phase, so
the delegation phase and the activity clock see the colleague.

As the platform owner (never superuser), demonstration database and sales-demo company only, offline, no mail.
Accounting and project-control facts are compared before and after and must be unchanged. Default rolls back.
Recorded in jakh.sales_demo.r44_approvers.v1; a replay finds it and changes nothing. verify() is read-only.
"""
import json
from unittest.mock import patch

from odoo.exceptions import UserError
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.r44_approvers.v1'
COLLEAGUES = 'jakh_branding.view_as_colleagues'


def colleagues(env):
    """{View-as account: named colleague} for every designation whose colleague View as opens."""
    try:
        recorded = json.loads(env['ir.config_parameter'].sudo().get_str(COLLEAGUES) or '{}')
    except ValueError:
        recorded = {}
    Users = env['res.users'].sudo().with_context(active_test=False)
    out = {}
    for preset in env['jakh.access.preset'].sudo().with_context(active_test=False).search([('code', 'in', sorted(recorded))]):
        colleague = env['jakh.view.as']._colleague(preset)
        account = Users.search([('login', '=', 'view-as.' + preset.code), ('jakh_view_as_demo', '=', True), ('share', '=', False)])
        if colleague and len(account) == 1 and account != colleague:
            out[account] = colleague
    return out


def steps_naming(env, accounts):
    """Approval steps that name one of these accounts."""
    if not accounts:
        return env['jakh.approval.step']
    return env['jakh.approval.step'].sudo().with_context(active_test=False).search([('user_ids', 'in', [account.id for account in accounts])])


def run(env, *, commit=False):
    params, _manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        return dict(json.loads(prior), already_present=True)
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        mapping = colleagues(env)
        changed = []
        for step in steps_naming(env, list(mapping)):
            replaced = {account: colleague for account, colleague in mapping.items() if account in step.user_ids}
            commands = [(3, account.id) for account in replaced] + [(4, colleague.id) for colleague in replaced.values()]
            step.write({'user_ids': commands})
            changed.append({'rule': step.rule_id.name, 'step': step.name,
                            'from': sorted(account.login for account in replaced),
                            'to': sorted(colleague.login for colleague in replaced.values())})
        if steps_naming(env, list(mapping)):
            raise UserError('Approval steps still name View-as accounts; the transaction is refused.')
        env.flush_all()
        if financial_baseline(env) != before:
            raise UserError('Accounting or project-control facts changed; the transaction is refused.')
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('The approvers phase queued mail; the transaction is refused.')
        result = {'stage': 'approvers', 'steps_changed': changed, 'positions_with_colleague': len(mapping),
                  'accounting_and_project_facts_unchanged': True, 'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: no approval step names a View-as account that has a colleague; each changed step names its colleague;
    a replay changes nothing. The caller rolls back."""
    params, _manifest = require_demo(env)
    prior = params.get_str(KEY)
    if not prior:
        raise UserError('The approvers phase has not been applied; verification never applies it.')
    applied = json.loads(prior)
    mapping = colleagues(env)
    left = steps_naming(env, list(mapping))
    if left:
        raise UserError('Approval steps still name View-as accounts: %s' % sorted(left.mapped('name')))
    named = {colleague.login for colleague in mapping.values()}
    for row in applied.get('steps_changed') or []:
        if not set(row['to']) <= named:
            raise UserError('A changed approval step no longer names its colleague: %s' % row)
    steps_before = env['jakh.approval.step'].sudo().with_context(active_test=False).search_count([])
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('The approvers replay must change nothing.')
    if env['jakh.approval.step'].sudo().with_context(active_test=False).search_count([]) != steps_before:
        raise UserError('The approvers replay changed approval steps.')
    return {'stage': 'approvers-verification', 'steps_changed': len(applied.get('steps_changed') or []),
            'view_as_accounts_named': 0, 'new_rows_created': 0, 'read_only_transaction': True,
            'browser_acceptance_completed': False}
