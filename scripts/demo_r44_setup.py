"""Project set-up teams name the people who do the work (release R44, 18 November 2026).

The owner found the project set-up checklist of "Marina Gate Residences G+4" hard to read; R44 lays it out as
one card per step (jakh_workflow 20.0.2.12.0). Its team (jakh.project.onboarding.team) still named View-as
accounts ("Demo · Project Manager", "Demo · Storekeeper", ...): the seed built the team from the View-as
accounts, and R43 (walkthrough finding 6) moved the project's manager and the other assignments to named
colleagues (staff.<designation>) but not these lines. Pressing "Apply team" would have put "Demo · Project
Manager" back as the project's manager and subscribed the View-as accounts. R44 refuses a View-as account on a
project team; this phase aligns the demonstration's set-up teams:

- a line naming a View-as account names that designation's colleague instead: the one R44's View-as phase
  recorded (jakh_branding.view_as_colleagues), else the account with login staff.<designation>; only a plain
  internal, active account that is not a View-as account is used;
- a project-manager line names the project's actual manager (project.project.user_id) when that is such a
  person, so the team and the project agree.

Only the team lines' person changes, in SQL: no tracking message claims that someone changed the set-up, and a
set-up whose team was applied stays applied (its project's manager is already the colleague R43 set). The
project is never written; chatter, approvals and followers are not rewritten. As the platform owner (never
superuser), demonstration database and sales-demo company only, offline, no mail. Accounting and
project-control facts are compared before and after and must be unchanged. Default rolls back. Recorded in
jakh.sales_demo.r44_setup.v1; a replay finds it and changes nothing. verify() is read-only.
"""
import json
from unittest.mock import patch

from odoo.exceptions import UserError, ValidationError
from odoo.tools import SQL
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.r44_setup.v1'
STAGE = 'setup'
COLLEAGUES = 'jakh_branding.view_as_colleagues'
STAFF_LOGIN = 'staff.'
# The designation whose colleague takes a team role when the View-as account's own designation has none.
ROLE_DESIGNATIONS = {'project_manager': 'project_manager', 'quantity_surveyor': 'quantity_surveyor',
                     'site_engineer': 'site_engineer', 'storekeeper': 'storekeeper', 'planner': 'planner',
                     'quality': 'quality_hse'}


def plain(user, code=None):
    """One active internal account that is not a View-as account (with login staff.<code> when given)."""
    return bool(len(user) == 1 and user.active and not user.share and not user.jakh_view_as_demo
                and (code is None or user.login == STAFF_LOGIN + code))


def recorded_colleagues(env):
    try:
        recorded = json.loads(env['ir.config_parameter'].sudo().get_str(COLLEAGUES) or '{}')
    except ValueError:
        return {}
    return recorded if isinstance(recorded, dict) else {}


def colleague(env, code, recorded):
    """The named colleague of a designation: the recorded one, else login staff.<code>; nothing if not plain."""
    Users = env['res.users'].sudo().with_context(active_test=False)
    user_id = recorded.get(code)
    user = Users.browse(user_id).exists() if isinstance(user_id, int) and not isinstance(user_id, bool) else Users
    if not plain(user, code):
        user = Users.search([('login', '=', STAFF_LOGIN + (code or ''))], limit=1)
    return user if code and plain(user, code) else Users


def person_for(env, line, recorded):
    """Who a team line naming a View-as account names instead."""
    manager = line.onboarding_id._jakh_project().user_id
    if line.role == 'project_manager' and plain(manager):
        return manager
    for code in (line.user_id.jakh_access_preset_id.code, ROLE_DESIGNATIONS.get(line.role)):
        user = colleague(env, code, recorded)
        if user:
            return user
    raise UserError('Project set-up team: %s (%s) on "%s" has no named colleague; nothing was changed.'
                    % (line.user_id.login, line.role, line.onboarding_id.name))


def view_as_lines(env, company):
    """Set-up team lines of this company that name a View-as account."""
    return env['jakh.project.onboarding.team'].sudo().with_context(active_test=False).search(
        [('onboarding_id.company_id', '=', company.id), ('user_id.jakh_view_as_demo', '=', True)], order='id')


def align(env, company):
    """Each line naming a View-as account names its colleague (the project's manager on a project-manager line)."""
    recorded = recorded_colleagues(env)
    lines = view_as_lines(env, company)
    changes = [{'line': line.id, 'set_up': line.onboarding_id.name, 'role': line.role, 'from': line.user_id.login,
                'to': person.login, 'to_name': person.name, 'to_id': person.id}
               for line in lines for person in [person_for(env, line, recorded)]]
    env.flush_all()
    for change in changes:
        env.cr.execute(SQL('UPDATE jakh_project_onboarding_team SET user_id = %s WHERE id = %s', change['to_id'], change['line']))
    env.invalidate_all()
    return changes


def refusal_in_place(env, persona):
    """The team check refuses this View-as account (read-only: it raises before anything is written)."""
    try:
        with env.cr.savepoint():
            env['jakh.project.onboarding.team']._jakh_refuse_view_as(persona)
    except ValidationError:
        return True
    return False


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        return dict(json.loads(prior), already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        changes = align(env, company)
        env.flush_all()
        if financial_baseline(env) != before:
            raise UserError('Project set-up team: accounting or project-control facts changed; the transaction is refused.')
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('Project set-up team: the phase queued mail; the transaction is refused.')
        if view_as_lines(env, company):
            raise UserError('Project set-up team: a team line still names a View-as account.')
        result = {'stage': STAGE, 'company': company.name, 'lines_aligned': changes,
                  'set_ups': sorted({change['set_up'] for change in changes}),
                  'project_manager_lines': sum(1 for change in changes if change['role'] == 'project_manager'),
                  'accounting_and_project_facts_unchanged': True, 'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: no set-up team line names a View-as account, each aligned line still names its person (a
    project-manager line the project's manager), a View-as account is refused, and a replay changes nothing.
    The caller rolls back."""
    params, manifest = require_demo(env)
    if not params.get_str(KEY):
        raise UserError('Project set-up team: the phase has not been applied; verification never applies it.')
    company = env['res.company'].browse(manifest['company_id'])
    left = view_as_lines(env, company)
    if left:
        raise UserError('Project set-up team: lines still name View-as accounts: %s' % left.mapped('user_id.login'))
    stored = json.loads(params.get_str(KEY))
    Line = env['jakh.project.onboarding.team'].sudo()
    moved = []
    for change in stored['lines_aligned']:
        line = Line.browse(change['line']).exists()
        if not line:
            continue  # a set-up removed since; nothing of it remains to check
        if line.user_id.id != change['to_id']:
            moved.append(change['line'])
        elif line.role == 'project_manager' and line.onboarding_id._jakh_project().user_id not in (line.user_id, env['res.users']):
            moved.append(change['line'])
    if moved:
        raise UserError('Project set-up team: aligned lines no longer name their person or the project manager: %s' % moved)
    personas = env['res.users'].sudo().with_context(active_test=False).search(
        [('jakh_view_as_demo', '=', True), ('share', '=', False)], limit=1)
    if personas and not refusal_in_place(env, personas):
        raise UserError('Project set-up team: a View-as account is not refused on a project team.')
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('Project set-up team: the replay must change nothing.')
    return {'stage': STAGE + '-verification', 'view_as_lines_left': 0, 'lines_checked': len(stored['lines_aligned']),
            'view_as_refused': bool(personas), 'read_only_transaction': True, 'new_rows_created': 0,
            'browser_acceptance_completed': False}
