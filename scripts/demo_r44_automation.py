"""Studio part 2 on the demonstration database: a Live automation rule and saved reports with linked columns
(release R44, 18 November 2026).

The owner asked to study Studio again ("can it be improved? does it work correctly?"). R44's Automation Builder and
Report Builder are shown working in the sales demo's company (Sandstone Contracting LLC), where the demonstration
data is, instead of the "DEMO ONLY" examples in company 1 that nobody in Sandstone Contracting LLC could see:

- a Live rule "Plan the handover before a project ends": a scheduled date rule on projects, N days before a
  project's end date, for projects with a project manager whose end date is within those N days; it schedules the
  to-do "Plan the handover" for the project's manager (the named colleague staff.project_manager, Omar Farouk, on
  the demo's projects). N is the first of 30, 60, 90, 180 or 365 days that reaches one of his projects, so the rule
  visibly acts on the demonstration data (projects already in the window are acted on at once, at most 50). The rule
  runs as the platform owner, with the owner's rights; on the demonstration database it sends no email;
- two saved reports with linked columns: purchase orders by vendor (vendor, buyer, untaxed amount totalled per
  currency, status), shared with the Procurement Officer and Purchasing Manager designations; and projects with their
  client and project manager, shared with the Project Manager and Construction Director designations. Each reader
  sees only what their own rights allow.

As the platform owner (never superuser), demonstration database and sales-demo company only, offline, no mail.
Accounting and project-control facts are compared before and after and must be unchanged. Default rolls back.
Recorded in jakh.sales_demo.r44_automation.v1; a replay finds it and changes nothing. verify() is read-only: the rule
is Live with its schedule, its to-dos went to the project's manager, the reports read linked names with the reader's
own rights (also as the shared project manager), and a replay changes nothing.
"""
import json
from unittest.mock import patch

from odoo.exceptions import UserError
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.r44_automation.v1'
PM_LOGIN = 'staff.project_manager'
RULE_NAME = 'Plan the handover before a project ends'
TODO = 'Plan the handover'
WINDOWS = (30, 60, 90, 180, 365)
# Each report is shared with the designations whose own rights read its records.
SHARE_WITH = {'purchase.order': ('procurement', 'purchase_manager'), 'project.project': ('project_manager', 'director')}
PROCUREMENT_LOGIN = 'staff.procurement'
PO_REPORT = 'Purchase orders by vendor'
PROJECT_REPORT = 'Projects, clients and project managers'


def colleague(env):
    """The named demo project manager (R43's colleague), as an internal active account."""
    user = env['res.users'].sudo().search([('login', '=', PM_LOGIN), ('share', '=', False)])
    if len(user) != 1:
        raise UserError('The named project manager %s is missing; nothing was changed.' % PM_LOGIN)
    return user


def window(env, company, manager):
    """The first of 30, 60, 90, 180 or 365 days within which one of the manager's projects ends."""
    today = env['jakh.designer.automation'].with_company(company)._deadline(0)
    ends = env['project.project'].search([('company_id', '=', company.id), ('user_id', '=', manager.id),
                                          ('date', '>=', today)]).mapped('date')
    for days in WINDOWS:
        if any((end - today).days <= days for end in ends):
            return days
    raise UserError('None of the project manager\'s projects ends within a year; nothing was changed.')


def rule_spec(days):
    return {'schema': 2, 'trigger': {'kind': 'date', 'field': 'date', 'offset': -days}, 'match': 'all',
            'conditions': [{'field': 'user_id.display_name', 'operator': 'set', 'value': True},
                           {'field': 'date', 'operator': 'within_days', 'value': days}],
            'actions': [{'kind': 'todo', 'to': {'type': 'field', 'field': 'user_id'}, 'summary': TODO,
                         'note': 'Agree the handover plan with the client and the commercial team.', 'days': 7}],
            'catch_up': True}


PO_SPEC = {'columns': ['name', 'partner_id.display_name', 'user_id.display_name', 'date_order', 'amount_untaxed', 'state'],
           'group_by': 'partner_id.display_name', 'filters': [], 'order': 'amount_untaxed desc'}
PROJECT_SPEC = {'columns': ['name', 'partner_id.display_name', 'user_id.display_name', 'date_start', 'date'],
                'group_by': '', 'filters': [], 'order': 'date asc'}


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        rule = env['jakh.designer.automation'].sudo().browse(result['rule_id']).exists()
        reports = env['jakh.designer.report'].sudo().browse(result['report_ids']).exists()
        if not rule or len(reports) != len(result['report_ids']):
            raise UserError('A recorded automation example is missing; inspect rather than repeat.')
        return dict(result, already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    manager = colleague(env)
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        Rule = env['jakh.designer.automation'].with_context(allowed_company_ids=[company.id])
        days = window(env, company, manager)
        saved = Rule.save_rule(RULE_NAME, 'project.project', company.id, rule_spec(days))
        Rule.set_stage(saved['id'], 'live')
        outcome = Rule.run_rule_now(saved['id'])
        rule = Rule.sudo().browse(saved['id'])
        if rule._stage() != 'live' or outcome.get('last_error'):
            raise UserError('The demo rule did not run: %s' % outcome)
        receipts = env['jakh.designer.automation.receipt'].sudo().search([('rule_id', '=', rule.id), ('status', '=', 'done')])
        todos = env['mail.activity'].sudo().search([('res_model', '=', 'project.project'), ('res_id', 'in', receipts.mapped('resource_id')),
                                                    ('summary', '=', TODO)])
        if not receipts or manager not in todos.user_id:
            raise UserError('The demo rule did not schedule the to-do for the project manager.')
        Report = env['jakh.designer.report'].with_context(allowed_company_ids=[company.id])
        Preset = env['jakh.access.preset'].sudo()
        shares = {model: Preset.search([('code', 'in', codes), ('available', '=', True)]) for model, codes in SHARE_WITH.items()}
        po = Report.save_report(PO_REPORT, 'purchase.order', company.id, PO_SPEC, shared_with=shares['purchase.order'].ids)
        projects = Report.save_report(PROJECT_REPORT, 'project.project', company.id, PROJECT_SPEC,
                                      shared_with=shares['project.project'].ids)
        env.flush_all()
        if financial_baseline(env) != before:
            raise UserError('Accounting or project-control facts changed; the transaction is refused.')
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('The automation phase queued mail; the transaction is refused.')
        result = {'stage': 'demo-r44-automation', 'company': company.name, 'rule_id': rule.id, 'rule': RULE_NAME,
                  'window_days': days, 'projects_acted_on': sorted(env['project.project'].browse(receipts.mapped('resource_id')).mapped('name')),
                  'todos_for': sorted(todos.user_id.mapped('name')), 'todos': len(todos), 'report_ids': [po['id'], projects['id']],
                  'shared_with': {model: sorted(found.mapped('code')) for model, found in shares.items()},
                  'accounting_and_project_facts_unchanged': True,
                  'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: the Live rule and its schedule, its to-dos for the project manager, the reports' linked names (as the
    owner and as the shared project manager) and a replay that changes nothing. The caller rolls back."""
    params, manifest = require_demo(env)
    if not params.get_str(KEY):
        raise UserError('The R44 automation phase has not been applied; verification never applies it.')
    recorded = json.loads(params.get_str(KEY))
    company = env['res.company'].browse(manifest['company_id'])
    rule = env['jakh.designer.automation'].sudo().browse(recorded['rule_id']).exists()
    if not rule or rule._stage() != 'live' or not rule.cron_id.active or rule.company_id != company or rule.cron_id.user_id != rule.owner_id:
        raise UserError('The demo rule is not Live with its schedule in %s.' % company.name)
    manager = colleague(env)
    receipts = env['jakh.designer.automation.receipt'].sudo().search([('rule_id', '=', rule.id), ('status', '=', 'done')])
    people = {person for receipt in receipts for detail in receipt.details or [] for person in detail.get('people') or []}
    if not receipts or manager.name not in people:
        raise UserError('The demo rule\'s to-dos did not go to the project manager: %s' % sorted(people))
    history = env['jakh.designer.automation'].with_user(manager).get_record_history('project.project', receipts[0].resource_id)
    if not history or history[0]['rule'] != RULE_NAME:
        raise UserError('The project manager does not see the automation history on the project.')
    Report = env['jakh.designer.report'].with_context(allowed_company_ids=[company.id])
    po_id, project_id = recorded['report_ids']
    orders = Report.get_report_data(po_id, 200)
    projects = Report.get_report_data(project_id, 200)
    if not orders['rows'] or not any(row['partner_id.display_name'] for row in orders['rows']) or not orders['totals'].get('amount_untaxed'):
        raise UserError('The purchase order report shows no vendors or totals.')
    if not any(row['user_id.display_name'] == manager.name for row in projects['rows']):
        raise UserError('The project report does not name the project manager.')
    # Shared reports run with the reader's own rights: the project manager reads the projects report.
    shared = env['jakh.designer.report'].with_user(manager)
    if project_id not in [item['id'] for item in shared.get_shared_reports()]:
        raise UserError('The shared projects report is not offered to the project manager.')
    as_manager = shared.get_report_data(project_id, 200)
    buyer = env['res.users'].sudo().search([('login', '=', PROCUREMENT_LOGIN), ('share', '=', False)])
    as_buyer = env['jakh.designer.report'].with_user(buyer).get_report_data(po_id, 200)['total'] if buyer else None
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('The R44 automation replay must change nothing.')
    return {'stage': 'demo-r44-automation-verification', 'rule': RULE_NAME, 'rule_stage': 'live', 'schedule_active': True,
            'deliveries': len(receipts), 'todos_for': manager.name, 'record_history_seen_by_manager': True,
            'purchase_orders': orders['total'], 'purchase_order_vendors': len({row['partner_id.display_name'] for row in orders['rows']}),
            'projects_with_manager': sum(1 for row in projects['rows'] if row['user_id.display_name'] == manager.name),
            'shared_projects_for_manager': as_manager['total'], 'shared_orders_for_procurement': as_buyer,
            'read_only_transaction': True, 'new_rows_created': 0}
