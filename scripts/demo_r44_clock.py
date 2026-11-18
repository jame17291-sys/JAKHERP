"""The activity clock reads every screen: View-as positions see their own to-dos (release R44, 18 November 2026).

R44 makes View as open each designation's named colleague (staff.<designation>, recorded in
jakh_branding.view_as_colleagues by R44's View-as phase). R43 deliberately left the demonstration's planned
activities (time off approvals, project exceptions, RFIs, submittals...) with the View-as accounts
("Demo · HR Manager", "Demo · Project Manager"...), so the colleague View as now opens had none of them in its
activity clock. This phase gives the open activities still assigned to a View-as account to that designation's
recorded colleague: only the assignee changes (due dates, notes, summaries and types stay), never an activity of
any other user, never a View-as account without a recorded colleague, no notification, no follower.

As the platform owner (never superuser), demonstration database and sales-demo company only, offline, no
mail. Accounting and project-control facts are compared before and after and must be unchanged. Default
rolls back. Recorded in jakh.sales_demo.r44_clock.v1; a replay finds it and changes nothing. verify() is
read-only: no open activity is assigned to a View-as account whose designation has a colleague, and for every
View-as position the colleague's clock shows its own activities (mine) and the others' it may read, equal to
the activities it can read; it ends with a replay.
"""
import json
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tools import SQL
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.r44_clock.v1'
COLLEAGUES = 'jakh_branding.view_as_colleagues'
VIEW_AS_LOGIN = 'view-as.'
TIMINGS = (('overdue', '<'), ('today', '='), ('planned', '>'))


def pairs(env):
    """{designation: (View-as account, named colleague)} where View as opens a recorded colleague (checked by
    View as itself: the plain account R43 made) and the designation's internal View-as account exists."""
    params = env['ir.config_parameter'].sudo()
    try:
        recorded = json.loads(params.get_str(COLLEAGUES) or '{}')
    except ValueError:
        recorded = {}
    if not isinstance(recorded, dict):
        recorded = {}
    Users = env['res.users'].sudo().with_context(active_test=False)
    out = {}
    for preset in env['jakh.access.preset'].sudo().with_context(active_test=False).search([('code', 'in', sorted(recorded))]):
        colleague = env['jakh.view.as']._colleague(preset)
        account = Users.search([('login', '=', VIEW_AS_LOGIN + preset.code), ('jakh_view_as_demo', '=', True), ('share', '=', False)])
        if colleague and len(account) == 1 and account != colleague:
            out[preset.code] = (account, colleague)
    return out


def stranded(env, found):
    """Open activities still assigned to those View-as accounts."""
    accounts = env['res.users'].union(*(account for account, _colleague in found.values()))
    return env['mail.activity'].sudo().search([('user_id', 'in', accounts.ids)], order='id')


def move(env, found):
    """Give each View-as account's open activities to its colleague: the assignee only (and the assignee's time
    zone the activity stores with it). No ORM write: an assignment through the activity would notify the
    colleague and make it follow the documents."""
    moved = {}
    env.flush_all()
    for code, (account, colleague) in sorted(found.items()):
        activities = env['mail.activity'].sudo().search([('user_id', '=', account.id)], order='id')
        if activities:
            env.cr.execute(SQL('UPDATE mail_activity SET user_id = %s, user_tz = %s WHERE id = ANY(%s) AND user_id = %s AND active',
                               colleague.id, colleague.tz or None, activities.ids, account.id))
            if env.cr.rowcount != len(activities):
                raise UserError('The clock phase found activities changing under it; nothing was changed.')
        moved[code] = {'from': account.login, 'to': colleague.login, 'activities': len(activities), 'ids': activities.ids}
    env.invalidate_all()
    return moved


def expected(env, user):
    """{'mine': {timing: n}, 'all': {timing: n}}: the activities the user can read, counted with the activity
    access rule itself in every company the user has (independent of the clock's own grouping)."""
    Activity = env['mail.activity'].with_user(user).with_context(allowed_company_ids=user.company_ids.ids, tz=user.tz or 'Asia/Dubai')
    today = env['res.users'].with_user(user).with_context(tz=user.tz or 'Asia/Dubai')._jakh_activity_today()
    return {'mine': {timing: Activity.search_count([('user_id', '=', user.id), ('date_deadline', op, today)]) for timing, op in TIMINGS},
            'all': {timing: Activity.search_count([('date_deadline', op, today)]) for timing, op in TIMINGS}}


def clock(env, user):
    """What the user's activity clock shows, summed, and whether it equals what the user can read."""
    env.invalidate_all()  # every account computes its own figures
    shown = env['res.users'].with_user(user).with_context(tz=user.tz or 'Asia/Dubai')._jakh_activity_clock_totals()
    wanted = expected(env, user)
    equal = (shown['mine'] == wanted['mine']
             and all(shown['mine'][timing] + shown['others'][timing] == wanted['all'][timing] for timing, _op in TIMINGS))
    return {'mine': shown['mine'], 'others': shown['others'], 'badge': shown['badge'], 'equal_to_readable': equal}


def run(env, *, commit=False):
    params, _manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        return dict(json.loads(prior), already_present=True)
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        found = pairs(env)
        others_before = env['mail.activity'].sudo().search_count([('user_id', 'not in', [account.id for account, _c in found.values()])])
        moved = move(env, found)
        if env['mail.activity'].sudo().search_count([('user_id', 'not in', [account.id for account, _c in found.values()])]) \
                != others_before + sum(row['activities'] for row in moved.values()):
            raise UserError('The clock phase would change activities of other users; the transaction is refused.')
        if stranded(env, found):
            raise UserError('Activities are still assigned to View-as accounts; the transaction is refused.')
        accounts = env['res.users'].sudo().with_context(active_test=False).search([('jakh_view_as_demo', '=', True), ('share', '=', False)])
        left = {account.login: count for account, count in (
            (account, env['mail.activity'].sudo().search_count([('user_id', '=', account.id)])) for account in accounts) if count}
        env.flush_all()
        if financial_baseline(env) != before:
            raise UserError('Accounting or project-control facts changed; the transaction is refused.')
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('The clock phase queued mail; the transaction is refused.')
        result = {'stage': 'clock', 'moved': moved, 'activities_moved': sum(row['activities'] for row in moved.values()),
                  'positions_with_colleague': len(found), 'left_on_view_as_without_colleague': left,
                  'accounting_and_project_facts_unchanged': True, 'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: no open activity on a View-as account whose designation has a colleague; every View-as
    position's clock (its colleague's) shows its own activities and equals what it can read; the moved
    activities still open are in their colleague's clock; a replay changes nothing. The caller rolls back."""
    params, _manifest = require_demo(env)
    prior = params.get_str(KEY)
    if not prior:
        raise UserError('The activity clock phase has not been applied; verification never applies it.')
    applied = json.loads(prior)
    found = pairs(env)
    left = stranded(env, found)
    if left:
        raise UserError('Activity clock: %d open activities are still assigned to View-as accounts with a colleague: %s'
                        % (len(left), sorted(set(left.mapped('user_id.login')))))
    positions = {}
    for code, (_account, colleague) in sorted(found.items()):
        row = clock(env, colleague)
        if not row['equal_to_readable']:
            raise UserError('Activity clock: the clock of %s (%s) differs from the activities it can read: %s'
                            % (colleague.login, code, row))
        moved_ids = (applied['moved'].get(code) or {}).get('ids') or []
        still_open = env['mail.activity'].sudo().search([('id', 'in', moved_ids)])
        if still_open.filtered(lambda activity: activity.user_id != colleague):
            raise UserError('Activity clock: activities moved to %s are assigned elsewhere again.' % colleague.login)
        mine = env['res.users'].with_user(colleague).with_context(tz=colleague.tz or 'Asia/Dubai')._jakh_activity_clock()[0]
        listed = {ident for group in mine if group.get('type') == 'activity' for ident in group['activity_ids']}
        if set(still_open.ids) - listed:
            raise UserError('Activity clock: %s does not show its moved activities.' % colleague.login)
        positions[code] = dict(row, account=colleague.login, moved_still_open=len(still_open))
    env.invalidate_all()
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('The activity clock replay must change nothing.')
    return {'stage': 'clock-verification', 'positions': positions, 'positions_checked': len(positions),
            'activities_on_view_as_with_colleague': 0, 'clocks_equal_to_readable': len(positions),
            'read_only_transaction': True, 'new_rows_created': 0, 'browser_acceptance_completed': False}
