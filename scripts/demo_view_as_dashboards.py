"""Every View-as position shows its data on its dashboard (release R44, 18 November 2026).

The owner found many designations' dashboards on the public demo showing 0 or nothing
(handover/view-as-dashboards-r44-2026-11-18). In the demonstration data:

- R43 gave the business assignments to named fictional colleagues (staff.<designation>), so a View-as
  account had no tenders, tasks or estimates of its own (the Tendering Manager's pipeline read 0: that role
  sees its own tenders only). The owner chose (18 November 2026) that View as opens the designation's
  named colleague. This phase records them (jakh_branding.view_as_colleagues = {designation: user id}) after
  checking each one is still the account R43 made: internal, active, that designation, login staff.<code>,
  no email, no password, never a View-as, lead or administrator account. jakh_branding's View as opens a
  recorded colleague, and refreshes its access through Users & Access when its designation changed.
- View-as accounts refreshed while the administrator worked in Sandstone Fit-Out LLC got that company as
  their default, where the demonstration data is not (plant figures all 0). Their default company becomes
  the sales demo's company again, when they have it (only the default changes, never their companies).
- Purchase and sales order lines still opening with an internal "[SHOW-...]" code (purchase order P00057)
  lose that prefix. The order line only: accounting lines and posted documents are never touched.

As the platform owner (never superuser), demonstration database and sales-demo company only, offline, no
mail. Accounting and project-control facts are compared before and after and must be unchanged. Default
rolls back. Recorded in jakh.sales_demo.view_as_dashboards.v1; a replay finds it and changes nothing.
verify() is read-only: each available designation opens its recorded colleague (or its View-as account
when it has none) and that account's dashboard, on its own default company and the demonstration
database's default period, has figures in English and Arabic; each portal persona has its records.
"""
import json
import re
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tools import SQL
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.view_as_dashboards.v1'
COLLEAGUES = 'jakh_branding.view_as_colleagues'
STAFF_LOGIN = 'staff.'
# Order lines whose description still opens with an internal demonstration code: "[SHOW-W01] ...".
ORDER_LINES = ('purchase.order.line', 'sale.order.line')
SHOW_PREFIX = re.compile(r'^\[SHOW-[A-Z0-9-]+\]\s*')
LANGUAGES = ('en_US', 'ar_001')


def colleague_for(env, preset):
    """R43's named colleague for this designation, if it is still that plain account; else nothing."""
    Users = env['res.users'].sudo().with_context(active_test=False)
    user = Users.search([('login', '=', STAFF_LOGIN + preset.code)])
    if not user:
        return Users
    if len(user) != 1 or user.share or not user.active or user.jakh_view_as_demo or user.jakh_demo_lead or user.email \
            or user._is_admin() or user.jakh_access_preset_id != preset:
        raise UserError('The login %s is not the named demo colleague R43 made; nothing was changed.' % user[:1].login)
    env.cr.execute(SQL("SELECT coalesce(password, '') <> '' FROM res_users WHERE id = %s", user.id))
    if env.cr.fetchone()[0]:
        raise UserError('The named demo colleague %s can sign in by itself; nothing was changed.' % user.login)
    return user


def personas_company(env, company):
    """View-as accounts whose default company is not the sales demo's, although they have it."""
    personas = env['res.users'].sudo().with_context(active_test=False).search(
        [('jakh_view_as_demo', '=', True), ('share', '=', False), ('company_id', '!=', company.id), ('company_ids', 'in', company.ids)])
    if personas:
        env.flush_all()
        env.cr.execute(SQL('UPDATE res_users SET company_id = %s WHERE id = ANY(%s)', company.id, personas.ids))
        env.invalidate_all()
    return sorted(personas.mapped('login'))


def order_lines(env, company):
    """Strip "[SHOW-...]" from order line descriptions (the order line only)."""
    cleared = {}
    env.flush_all()
    for model in ORDER_LINES:
        if model not in env:
            continue
        Line = env[model].sudo().with_context(active_test=False)
        lines = Line.search([('company_id', '=', company.id), ('name', '=like', '[SHOW-%')])
        for line in lines:
            env.cr.execute(SQL('UPDATE %s SET name = %s WHERE id = %s', SQL.identifier(Line._table),
                               SHOW_PREFIX.sub('', line.name, count=1), line.id))
        cleared[model] = sorted('%s/%s' % (line.order_id.name, line.id) for line in lines)
    env.invalidate_all()
    return cleared


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        recorded = json.loads(params.get_str(COLLEAGUES) or '{}')
        if recorded != result['colleagues']:
            raise UserError('The recorded View-as colleagues changed; inspect rather than repeat.')
        return dict(result, already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        presets = env['jakh.access.preset'].sudo().search([('available', '=', True)])
        colleagues = {}
        for preset in presets:
            user = colleague_for(env, preset)
            if user:
                colleagues[preset.code] = user.id
        params.set_str(COLLEAGUES, json.dumps(colleagues, sort_keys=True))
        ViewAs = env['jakh.view.as']
        opened = {}
        for preset in presets.filtered(lambda row: row.code in colleagues):
            # The platform owner's View as path: a colleague whose designation changed is refreshed here.
            target = ViewAs._demonstration_user(preset)
            if target.id != colleagues[preset.code]:
                raise UserError('View as does not open the named colleague for %s.' % preset.code)
            opened[preset.code] = target.name
        moved = personas_company(env, company)
        cleared = order_lines(env, company)
        env.flush_all()
        if financial_baseline(env) != before:
            raise UserError('Accounting or project-control facts changed; the transaction is refused.')
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('The View-as dashboards phase queued mail; the transaction is refused.')
        result = {'stage': 'demo-view-as-dashboards', 'colleagues': colleagues, 'opens': opened,
                  'designations_without_colleague': sorted(set(presets.mapped('code')) - set(colleagues)),
                  'persona_default_company': moved, 'company': company.name, 'order_lines_cleared': cleared,
                  'accounting_and_project_facts_unchanged': True, 'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def figures(data):
    """What a dashboard shows, counted: figures that are not 0, gauges with a value, chart points, reminders."""
    centre = data.get('role_centre') or {}
    chart = centre.get('chart') or {}
    return {'family': centre.get('family') or False, 'period': (centre.get('period') or {}).get('key') or False,
            'kpis': sum(1 for kpi in centre.get('kpis') or [] if kpi.get('value')),
            'gauges': sum(1 for gauge in centre.get('gauges') or [] if gauge.get('value') is not None),
            'chart_points': sum(1 for series in chart.get('series') or [] for point in series.get('points') or [] if point.get('value')),
            'reminders': sum(1 for reminder in centre.get('reminders') or [] if reminder.get('count')),
            'cards': sum(1 for card in data.get('cards') or [] if card.get('count')),
            'portfolio_projects': sum(company.get('project_count') or 0 for company in data.get('portfolio') or [])}


def shown(counted):
    """A dashboard shows data: a role centre with at least one figure that is not 0, and a chart point or a gauge."""
    return bool(counted['family'] and counted['kpis'] and (counted['chart_points'] or counted['gauges']))


def dashboards(env):
    """{designation: {account, company, en_US: counts, ar_001: counts}} for every available designation's View-as
    target, read as that account on its own default company (as View as opens it), in both languages."""
    ViewAs = env['jakh.view.as']
    out = {}
    for preset in env['jakh.access.preset'].sudo().search([('available', '=', True)]):
        target = ViewAs._prepared_user(preset)
        if not target:
            out[preset.code] = {'account': False}
            continue
        row = {'account': target.login, 'name': target.name, 'company': target.company_id.name}
        for lang in LANGUAGES:
            env.invalidate_all()  # every account computes its own figures; nothing another account computed is reused
            Dashboard = env['jakh.dashboard'].with_user(target).with_context(
                lang=lang, allowed_company_ids=[target.company_id.id], tz=target.tz or 'Asia/Dubai')
            row[lang] = figures(Dashboard.get_data())
        out[preset.code] = row
    return out


def portals(env):
    """{persona: records it lands on}: the client's and consultant's projects, the subcontractor's
    subcontracts and the supplier's orders (what their portal pages list)."""
    from odoo.addons.jakh_branding.models.view_as import PORTAL_PERSONAS
    from odoo.addons.jakh_portal.models.external_scope import supplier_orders
    from odoo.addons.jakh_portal.models.parties import CONSULTANT_ROLES
    Members = env['jakh.project.party.member']
    out = {}
    for code, (login, _path) in PORTAL_PERSONAS.items():
        user = env['res.users'].sudo().search([('login', '=', login), ('share', '=', True), ('jakh_view_as_demo', '=', True)])
        if not user:
            out[code] = 0
            continue
        live = Members._jakh_live(user=user)
        if code == 'portal.client':
            out[code] = len(live.filtered(lambda member: member._jakh_can('overview')).project_id)
        elif code == 'portal.consultant':
            out[code] = len(live.filtered(lambda member: member.role in CONSULTANT_ROLES))
        elif code == 'portal.subcontractor':
            out[code] = env['jakh.subcontract.finance.agreement'].sudo().search_count(
                [('purchase_order_id', 'in', supplier_orders(env, user=user, tool='subcontract').ids)])
        else:
            out[code] = len(supplier_orders(env, user=user, tool='supplier'))
    return out


def verify(env):
    """Read-only: the colleagues recorded and opened, every View-as dashboard with figures in both languages,
    every portal persona with its records, no "[SHOW-" order line, and a replay that changes nothing. The
    caller rolls back."""
    params, manifest = require_demo(env)
    if not params.get_str(KEY):
        raise UserError('The View-as dashboards phase has not been applied; verification never applies it.')
    company = env['res.company'].browse(manifest['company_id'])
    recorded = json.loads(params.get_str(COLLEAGUES) or '{}')
    ViewAs = env['jakh.view.as']
    presets = env['jakh.access.preset'].sudo().search([('available', '=', True)])
    wrong = [preset.code for preset in presets if preset.code in recorded and ViewAs._prepared_user(preset).id != recorded[preset.code]]
    if wrong:
        raise UserError('View as does not open the named colleague for: %s' % ', '.join(wrong))
    boards = dashboards(env)
    empty = sorted(code for code, row in boards.items() if not row['account'] or not all(shown(row[lang]) for lang in LANGUAGES))
    if empty:
        raise UserError('These View-as dashboards show no figures: %s' % {code: boards[code] for code in empty})
    landing = portals(env)
    if not all(landing.values()):
        raise UserError('A portal persona has nothing to land on: %s' % landing)
    left = {model: env[model].sudo().search_count([('company_id', '=', company.id), ('name', '=like', '[SHOW-%')])
            for model in ORDER_LINES if model in env}
    if any(left.values()):
        raise UserError('Order lines still open with an internal code: %s' % left)
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('The View-as dashboards replay must change nothing.')
    return {'stage': 'demo-view-as-dashboards-verification', 'colleagues': len(recorded), 'dashboards': boards,
            'dashboards_without_figures': 0, 'portals': landing, 'show_order_lines_left': 0,
            'read_only_transaction': True, 'new_rows_created': 0, 'browser_acceptance_completed': False}
