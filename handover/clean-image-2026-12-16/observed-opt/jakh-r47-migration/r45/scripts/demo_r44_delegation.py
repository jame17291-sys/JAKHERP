"""Approval delegation shown working on the public demo (release R44, 18 November 2026).

The owner asked about My Work > Delegations: "does delegation really work? where are the terms for it? what does
it do? does the user understand?". R44 explains the screen and tells the stand-in (jakh_core); this phase gives the
demonstration one coherent delegation that works today, so that opening the stand-in's designation through View
as shows an "on behalf of" item in My Approvals:

- The waiting step: the first approval step waiting in the sales demo's company (Sandstone Contracting LLC) for a
  person named on it (on the demo: the finance review of the budget revision "Entrance logistics allowance", which
  the rule names the CFO for).
- The stand-in: the named colleague (staff.<designation>, recorded by R44's View-as phase) of the first designation
  in STAND_INS that may give the document's own (final) approval, may open it, is in its company, and is neither
  the submitter nor already an approver of the step (on the demo: the Construction Director). The delegation is
  saved as the away person, as people set up their own: the engine tells the stand-in (a to-do about the
  delegation and the approver to-do of the waiting step), with no mail.
- The dates: from two days before to a week after the demonstration calendar's current week (jakh.demo.calendar's
  anchor), and the delegation is registered with that calendar, so the nightly reset's weekly roll keeps it active
  on every day of every later week. Other delegations (an administrator's own, the seed's planned January cover)
  are compared before and after and never change, and are never registered.

As the platform owner (never superuser), demonstration database and sales-demo company only, offline, no mail.
Accounting and project-control facts are compared before and after and must be unchanged. Default rolls back.
Recorded in jakh.sales_demo.r44_delegation.v1; a replay finds it and changes nothing. verify() is read-only: the
delegation is active today and registered, View as opens the stand-in, whose My Approvals lists the waiting step
on behalf of the away person, whose to-dos are there, without a rights warning; then a replay.
"""
import json
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.r44_delegation.v1'
COLLEAGUES = 'jakh_branding.view_as_colleagues'
CALENDAR = 'jakh_branding.demo_calendar'
# Designations whose named colleague stands in, preferred first; then every other recorded colleague.
STAND_INS = ('director', 'cfo', 'project_accountant', 'accountant')
NOTE = 'Annual leave. My stand-in decides the approvals waiting for me; urgent questions by phone.'
DATE_FIELDS = ('date_from', 'date_to')


def fail(message):
    raise UserError('Delegation demo: %s' % message)


def colleagues(env):
    """{designation: named colleague} recorded by R44's View-as phase, preferred stand-ins first."""
    recorded = json.loads(env['ir.config_parameter'].sudo().get_str(COLLEAGUES) or '{}')
    if not recorded:
        fail('the named colleagues are not recorded; run R44\'s View-as phase first. Nothing was changed.')
    Users = env['res.users'].sudo()
    order = [code for code in STAND_INS if code in recorded] + sorted(code for code in recorded if code not in STAND_INS)
    return [(code, Users.browse(recorded[code]).exists()) for code in order if Users.browse(recorded[code]).exists()]


def plan(env, company):
    """(request, away person, stand-in, designation) for the demonstration delegation, or None."""
    people = colleagues(env)
    requests = env['jakh.approval.request'].sudo().search(
        [('state', '=', 'pending'), ('company_id', '=', company.id), ('step_id', '!=', False)], order='submitted_at, id')
    for request in requests:
        record = request._record()
        if not record:
            continue
        approvers = request._current_approvers()
        for away in sorted((user for user, behalf in approvers.items() if not behalf), key=lambda user: user.id):
            for code, stand_in in people:
                if (stand_in == away or stand_in in approvers or stand_in in request._separated() or not stand_in.active
                        or company not in stand_in.company_ids or not record._jakh_approval_holds_rights(stand_in)
                        or not record.with_user(stand_in).has_access('read')):
                    continue
                return request, away, stand_in, code
    return None


def window(env, today):
    """(first day, last day): active today and, rolled by the calendar's whole weeks, on every later day."""
    anchor = json.loads(env['ir.config_parameter'].sudo().get_str(CALENDAR) or '{}').get('anchor')
    anchor = fields.Date.to_date(anchor) if anchor else today
    return min(anchor, today) - timedelta(days=2), max(anchor + timedelta(days=6), today) + timedelta(days=7)


def others(env, exclude=()):
    """Every other delegation as it is (an administrator's own, the seed's planned cover): never changed here."""
    rows = env['jakh.approval.delegation'].sudo().with_context(active_test=False).search([('id', 'not in', list(exclude))], order='id')
    return [{'id': row.id, 'away': row.user_id.login, 'stand_in': row.delegate_id.login, 'date_from': str(row.date_from),
             'date_to': str(row.date_to), 'note': row.note or '', 'active': row.active} for row in rows]


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        if not env['jakh.approval.delegation'].sudo().with_context(active_test=False).browse(result['delegation_id']).exists():
            fail('the recorded delegation is missing; inspect rather than repeat.')
        return dict(result, already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    existing = others(env)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        chosen = plan(env, company)
        fallback_revision = env['jakh.project.budget.revision']
        if not chosen:
            # Visitors may have completed every earlier request. Create one new,
            # labelled sample through the existing budget rule; never reopen or
            # change a visitor's document, its decision, or the approval rule.
            people = dict(colleagues(env))
            pm = people.get('project_manager')
            rules = env['jakh.approval.rule'].sudo().search([
                ('company_id', '=', company.id), ('document_model', '=', 'jakh.project.budget.revision'),
                ('active', '=', True)])
            wbs = env['jakh.wbs'].sudo().search([
                ('company_id', '=', company.id), ('state', '=', 'released')]
                + ([('project_id', 'in', rules.project_ids.ids)] if rules.project_ids else []), limit=1)
            sample_amount = wbs.budget_amount + 12500.47 if wbs else 0
            if not rules and pm and wbs and people.get('cfo'):
                rules = env['jakh.approval.rule'].create({
                    'name': 'Delegation walkthrough review', 'company_id': company.id,
                    'document_model': 'jakh.project.budget.revision',
                    'project_ids': [(6, 0, wbs.project_id.ids)],
                    'amount_min': sample_amount, 'amount_max': sample_amount,
                    'note': 'Fictional delegation example, limited to this project and exact example amount.',
                    'step_ids': [(0, 0, {'name': 'Finance review', 'approver_kind': 'users',
                        'user_ids': [(6, 0, people['cfo'].ids)]})]})
            if pm and wbs:
                fallback_revision = env['jakh.project.budget.revision'].with_user(pm).create({
                    'name': 'Delegation walkthrough — pending review', 'wbs_id': wbs.id,
                    'proposed_budget': sample_amount,
                    'reason': 'Fictional delegation example; awaiting finance review. No budget is approved.'})
                if not env['jakh.approval.rule'].sudo()._jakh_rule_for(fallback_revision.sudo()):
                    fail('the sample has no existing approval route; nothing was changed.')
                fallback_revision.action_submit()
                chosen = plan(env, company)
        if not chosen:
            fail('no approval step waits in %s for a person a named colleague may stand in for; nothing was changed.' % company.name)
        request, away, stand_in, code = chosen
        today = fields.Date.context_today(env['jakh.approval.delegation'])
        first, last = window(env, today)
        # Saved as the away person, as people set up their own delegation: the engine tells the stand-in.
        delegation = env['jakh.approval.delegation'].with_user(away).with_company(company).create({
            'user_id': away.id, 'delegate_id': stand_in.id, 'date_from': first, 'date_to': last, 'note': NOTE})
        registered = env['jakh.demo.calendar']._register_records(delegation, DATE_FIELDS)
        env.flush_all()
        record = request._record()
        todos = request.activity_ids.exists().filtered(lambda activity: activity.user_id == stand_in)
        if delegation.status != 'active' or not todos or not delegation.sudo().notice_activity_id:
            fail('the stand-in was not told of the waiting step; the transaction is refused.')
        if delegation.rights_warning:
            fail('the stand-in may not decide for the away person: %s' % delegation.rights_warning)
        if others(env, delegation.ids) != existing:
            fail('another delegation changed; the transaction is refused.')
        if financial_baseline(env) != before:
            fail('accounting or project-control facts changed; the transaction is refused.')
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            fail('mail was queued; the transaction is refused.')
        result = {'stage': 'delegation', 'fallback_revision_id': fallback_revision.id or False, 'delegation_id': delegation.id, 'company': company.name,
                  'away': {'login': away.login, 'name': away.name},
                  'stand_in': {'login': stand_in.login, 'name': stand_in.name, 'designation': code},
                  'date_from': str(first), 'date_to': str(last), 'note': NOTE,
                  'waiting_step': {'request_id': request.id, 'document': record._name, 'document_id': record.id,
                                   'name': request.name, 'step': request.step_id.name},
                  'stand_in_todos': len(todos), 'notice_activity_id': delegation.sudo().notice_activity_id.id,
                  'calendar_registered': registered.get(delegation._name), 'other_delegations': existing,
                  'accounting_and_project_facts_unchanged': True, 'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: the delegation is active today and rolls with the calendar, View as opens its stand-in, whose My
    Approvals lists the waiting step on behalf of the away person, with its to-dos and no rights warning; other
    delegations were never registered; a replay changes nothing. The caller rolls back."""
    params, manifest = require_demo(env)
    stored = params.get_str(KEY)
    if not stored:
        fail('the phase has not been applied; verification never applies it.')
    result = json.loads(stored)
    company = env['res.company'].browse(manifest['company_id'])
    delegation = env['jakh.approval.delegation'].sudo().browse(result['delegation_id']).exists()
    if not delegation:
        fail('the demonstration delegation is missing.')
    away, stand_in = delegation.user_id, delegation.delegate_id
    if (away.login, stand_in.login) != (result['away']['login'], result['stand_in']['login']):
        fail('the delegation is no longer between %s and %s.' % (result['away']['name'], result['stand_in']['name']))
    status = delegation.with_context(tz=env.user.tz or 'Asia/Dubai').status
    if status != 'active':
        fail('the demonstration delegation is %s today, not active.' % status)
    registered = env['jakh.demo.calendar']._registered().get(delegation._name) or {}
    if delegation.id not in registered.get('ids', []) or set(DATE_FIELDS) - set(registered.get('fields', [])):
        fail('the delegation does not roll with the demonstration calendar.')
    unregistered = [row['id'] for row in result['other_delegations'] if row['id'] in registered.get('ids', [])]
    if unregistered:
        fail('other delegations roll with the calendar: %s' % unregistered)
    preset = env['jakh.access.preset'].sudo().search([('code', '=', result['stand_in']['designation'])], limit=1)
    if env['jakh.view.as']._prepared_user(preset) != stand_in:
        fail('View as %s does not open the stand-in %s.' % (preset.name, stand_in.name))
    inbox = env['jakh.approval.inbox'].with_user(stand_in).with_context(allowed_company_ids=[company.id]).get_inbox()
    on_behalf = [row for row in inbox['waiting'] if row['on_behalf_of'] == away.name]
    if not on_behalf:
        fail('%s has nothing in My Approvals on behalf of %s.' % (stand_in.name, away.name))
    Request = env['jakh.approval.request'].sudo()
    todos = Request.search([('state', '=', 'pending'), ('company_id', '=', company.id)]).activity_ids.filtered(
        lambda activity: activity.user_id == stand_in)
    if not todos or not delegation.notice_activity_id:
        fail('%s has no to-do for the steps waiting for %s.' % (stand_in.name, away.name))
    if delegation.rights_warning:
        fail('the stand-in may not decide for the away person: %s' % delegation.rights_warning)
    current = {row['id']: row for row in others(env, delegation.ids)}
    replay = run(env)
    if replay.get('already_present') is not True:
        fail('the replay must change nothing.')
    return {'stage': 'delegation-verification', 'delegation_id': delegation.id, 'status': status,
            'away': away.name, 'stand_in': stand_in.name, 'view_as': preset.code, 'date_from': str(delegation.date_from),
            'date_to': str(delegation.date_to), 'on_behalf_items': len(on_behalf),
            'on_behalf_documents': sorted(row['name'] for row in on_behalf), 'stand_in_todos': len(todos),
            'calendar_registered': True,
            'other_delegations_as_recorded': all(current.get(row['id']) == row for row in result['other_delegations']),
            'read_only_transaction': True, 'new_rows_created': 0, 'browser_acceptance_completed': False}
