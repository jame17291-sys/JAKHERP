"""The demonstration's settings, chosen by the owner (release R44, 18 November 2026).

The owner, 18 November 2026, all "enabled in the demo moving forward":

- Accounting: Analytic Accounting; Restrictive Audit Trail in both demo companies.
- Inventory: Lots & Serial Numbers and Display Lots & Serial Numbers on Delivery Slips (internal and portal users, as
  the settings page applies them); Consignment; Display Lots & Serial Numbers on Invoices; Replenish on Order (MTO).
- Purchase: Purchase Order Approval always on, minimum amount 5,000 US dollars: Sandstone Fit-Out LLC keeps its books
  in US dollars (5,000.00); Sandstone Contracting LLC in UAE dirhams, at the dirham's fixed peg of 3.6725 dirhams per
  US dollar (UAE Central Bank): 18,362.50. A company in any other currency is refused.
- CRM ("settings which make the CRM better and stronger during the demo"): Leads and Recurring Revenues (Predictive
  Lead Scoring is already on). Not Multi Teams (one team), not Rule-Based Assignment (its scheduled job would reassign
  the demonstration's named owners), not Membership (a module). So the new screens are not empty, in the sales-demo
  company: eight fictional, unqualified leads for contracting enquiries (website form, phone, referral, tender portal)
  owned by the tendering colleague (staff.tendering_manager, as recorded by R44's View-as phase), some with a to-do;
  two recurring plans ("Annual maintenance contract", "Monthly facility management") and three maintenance and
  facility-management opportunities with recurring revenue.
- AI review on every screen ("always enable AI in demo settings"): the switch on, the company switches kept on,
  "Designations allowed" kept empty (every designation), the provider kept as it is ("Off (checks only)" on the demo:
  the Claude API needs the owner's key and the SDK on the server; no key is ever entered or stored here).

Not in R44, each installs a module (the release counts installed modules exactly): Margin Analysis, Expiration Dates,
Landed Costs, Dropshipping.

Every setting is applied the way the settings page applies it, never by installing or uninstalling a module: the
setting's implied group added to the groups its definition names (res.groups._apply_group, read from the settings
model's own classification), the route's active flag, the companies' fields (written through the ORM, so the audit
trail switch is tracked on the company as when an administrator saves it), the AI switch's parameter with its audit
event; when Leads is switched on, the teams that use opportunities use leads too, as the settings page does. Every
value is read first; only what is not already set changes.

As the platform owner (never superuser), demonstration database and sales-demo company only (the companies' own
fields of both demo companies), offline, no mail. Accounting and project-control facts are compared before and after
and must be unchanged. Default rolls back. Recorded in jakh.sales_demo.r44_settings.v1; a replay finds it and
changes nothing. verify() is read-only: every setting is on (an ordinary internal colleague and a portal user hold
the groups), a draft purchase order above the minimum goes to "To Approve" and one below is confirmed (both inside a
savepoint, rolled back, no number taken), the leads, plans and recurring revenue read as the tendering colleague in
English and Arabic, AI review is on for an internal designation, nothing was created; then a replay.
"""
from datetime import timedelta
from decimal import Decimal
import json
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tools import SQL
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.r44_settings.v1'
STAGE = 'settings'
COLLEAGUES = 'jakh_branding.view_as_colleagues'
STAFF_LOGIN = 'staff.'
LANGUAGES = ('en_US', 'ar_001')
# Named colleagues (staff.<designation>): the leads' owner, an ordinary internal user for the group checks, the buyer
# who confirms a purchase order (not a purchase manager), the manager who approves it, and an internal designation
# for the AI check.
TENDERING, ORDINARY, BUYER, APPROVER, AI_DESIGNATION = 'tendering_manager', 'storekeeper', 'procurement', 'purchase_manager', 'project_manager'

# Settings field: (implied group, the groups the setting adds it to), exactly as the settings model defines them; a
# different definition is refused rather than applied.
GROUP_SETTINGS = {
    'group_analytic_accounting': ('analytic.group_analytic_accounting', ('base.group_user',)),
    'group_stock_production_lot': ('stock.group_production_lot', ('base.group_user', 'base.group_portal')),
    'group_lot_on_delivery_slip': ('stock.group_lot_on_delivery_slip', ('base.group_user', 'base.group_portal')),
    'group_stock_tracking_owner': ('stock.group_tracking_owner', ('base.group_user',)),
    'group_lot_on_invoice': ('stock_account.group_lot_on_invoice', ('base.group_user',)),
    'group_use_lead': ('crm.group_use_lead', ('base.group_user',)),
    'group_use_recurring_revenues': ('crm.group_use_recurring_revenues', ('base.group_user',)),
}
MTO_ROUTE = 'stock.route_warehouse0_mto'
# Purchase Order Approval: 5,000 US dollars, in each company's own currency (the UAE dirham is pegged at 3.6725).
PO_MINIMUM_USD = Decimal('5000.00')
AED_PER_USD = Decimal('3.6725')
PO_MINIMUM = {'USD': PO_MINIMUM_USD, 'AED': (PO_MINIMUM_USD * AED_PER_USD).quantize(Decimal('0.01'))}
AI_ENABLED, AI_PROVIDER, AI_DESIGNATIONS = 'jakh_ai.enabled', 'jakh_ai.provider', 'jakh_ai.designations'
# Modules the owner also asked about, left out: each installs a module and the release counts installed modules.
NOT_IN_R44 = {'Margin Analysis': 'product_margin', 'Expiration Dates': 'product_expiry', 'Landed Costs': 'stock_landed_costs',
              'Dropshipping': 'stock_dropshipping'}

# CRM tags: {key: (English, Arabic)}. How an enquiry reached the company, and the kind of work.
TAGS = {
    'website': ('Website enquiry', 'استفسار عبر الموقع'),
    'phone': ('Phone enquiry', 'استفسار هاتفي'),
    'referral': ('Referral', 'إحالة'),
    'portal': ('Tender portal', 'بوابة المناقصات'),
    'maintenance': ('Maintenance', 'صيانة'),
    'facilities': ('Facility management', 'إدارة المرافق'),
}
# Recurring plans: (key, English, Arabic, months).
PLANS = (('annual', 'Annual maintenance contract', 'عقد صيانة سنوي', 12),
         ('monthly', 'Monthly facility management', 'إدارة المرافق الشهرية', 1))
# Fictional, unqualified contracting enquiries (no real company, person, address or telephone number): (title,
# channel tag, work tag or None, organisation, contact, street, city, emirate, rough budget AED, priority, enquiry).
LEADS = (
    ('Office fit-out, 1,150 m², level 9', 'website', None, 'Sahil Bay Holdings LLC', 'Mariam Al Ketbi',
     'Building 7, Al Sufouh business park', 'Dubai', 'du', 1450000, '1',
     'Website form: the client has leased a full office floor and wants a design-and-build fit-out, open-plan with '
     'eight meeting rooms. Move-in in about six months. Asked for a budget figure and a site visit.'),
    ('Warehouse mezzanine and two-storey office block', 'phone', None, 'Falcon Ridge Logistics FZE', 'Sunil Pillai',
     'Plot 14, south logistics zone', 'Dubai', 'du', 2300000, '2',
     'Phone call from the facilities manager: steel mezzanine of about 900 m² inside an existing warehouse, plus a '
     'small office block with welfare rooms. Drawings by their consultant are due next week.'),
    ('Villa extension and landscaping', 'referral', None, False, 'Ahmed Al Hammadi',
     'Villa 22, community street 5', 'Dubai', 'du', 650000, '0',
     'Referred by a past fit-out client: ground-floor extension with a majlis, a covered parking shade and soft '
     'landscaping. The owner wants to meet on site.'),
    ('Clinic refurbishment, two floors', 'portal', None, 'Al Rahma Family Clinic', 'Salma Yousef',
     'Clinic building, block C', 'Sharjah', 'sh', 1900000, '1',
     'Published on a tender portal: refurbishment of two clinic floors while the ground floor stays open; MEP '
     'upgrade and new finishes. Registration needed before the documents can be downloaded.'),
    ('Restaurant kitchen and dining fit-out', 'website', None, 'Saffron Lane Hospitality LLC', 'Rania Haddad',
     'Unit G-04, waterfront promenade', 'Abu Dhabi', 'az', 980000, '1',
     'Website form: a 320 m² restaurant unit with a commercial kitchen. The landlord\'s fit-out guide is attached to '
     'the enquiry; the operator wants to open within four months.'),
    ('Classroom block MEP upgrade', 'phone', None, 'Oasis Ridge Private School', 'Omar Al Dhaheri',
     'School campus, district 12', 'Al Ain', 'az', 3100000, '0',
     'Phone enquiry from the school\'s operations manager: air-conditioning and electrical upgrade of a classroom '
     'block, to be done over the summer holiday.'),
    ('Retail units, shell and core completion', 'referral', None, 'Crescent Arc Developments', 'Faisal Qureshi',
     'Plot 7, corniche extension', 'Ajman', 'aj', 4200000, '2',
     'Referred by a cost consultant we work with: completion of twelve retail units left at shell and core by the '
     'previous contractor. A site walk is possible this week.'),
    ('Labour accommodation refurbishment', 'portal', 'facilities', 'Desert Pearl Facilities LLC', 'Joseph D\'Souza',
     'Camp 3, industrial area 41', 'Abu Dhabi', 'az', 1250000, '0',
     'Listed on a tender portal: refurbishment of two accommodation blocks (washrooms, kitchens and fire safety), '
     'phased so that the blocks stay occupied.'),
)
# To-dos on some leads: (lead index, activity type, summary, working days from today).
LEAD_TODOS = (
    (0, 'mail.mail_activity_data_call', 'Call back to confirm the floor area and the move-in date', 1),
    (1, 'mail.mail_activity_data_todo', 'Visit the warehouse with the facilities manager', 3),
    (3, 'mail.mail_activity_data_todo', 'Register on the tender portal and download the documents', 2),
    (6, 'mail.mail_activity_data_email', 'Send the company profile and similar retail projects', 1),
)
# Maintenance and facility-management opportunities with recurring revenue, each for the client of a job the company
# won (the maintenance after the handover): (title, plan key, recurring revenue AED per plan period, one-off revenue AED,
# probability, work tag, scope). The won job's name follows the title.
OPPORTUNITIES = (
    ('Annual maintenance contract', 'annual', 264000, 0, 40, 'maintenance',
     'Planned preventive maintenance of the air-conditioning, electrical and plumbing systems we installed, with a '
     'four-hour response for breakdowns. Priced per year.'),
    ('Facility management, monthly service', 'monthly', 38500, 45000, 30, 'facilities',
     'Facility management of the completed buildings: technicians on site six days a week, cleaning supervision and a '
     'help desk. A one-off mobilisation, then a monthly fee.'),
    ('Annual maintenance contract, finishes and planned works', 'annual', 96000, 0, 55, 'maintenance',
     'After the defects liability period: planned maintenance of the joinery, finishes and ceilings, with two '
     'inspections a year. Priced per year.'),
)


def fail(message):
    raise UserError('Demonstration settings: %s' % message)


def colleague(env, code):
    """The designation's named colleague: the one R44's View-as phase recorded, else the account staff.<code>; only an
    active internal account that is not a View-as account."""
    try:
        recorded = json.loads(env['ir.config_parameter'].sudo().get_str(COLLEAGUES) or '{}')
    except ValueError:
        recorded = {}
    Users = env['res.users'].sudo().with_context(active_test=False)
    user_id = recorded.get(code) if isinstance(recorded, dict) else None
    user = Users.browse(user_id).exists() if isinstance(user_id, int) and not isinstance(user_id, bool) else Users
    if not user:
        user = Users.search([('login', '=', STAFF_LOGIN + code)], limit=1)
    if len(user) != 1 or not user.active or user.share or user.jakh_view_as_demo:
        fail('the named colleague of %s is missing; nothing was changed.' % code)
    return user


def demo_companies(env, company):
    """Both demonstration companies: Sandstone Fit-Out LLC (the main company) and the sales demo's."""
    main = env.ref('base.main_company')
    return (main | company).sorted('id')


def setting_groups(env):
    """{setting: (groups, implied group)} from the settings model's own classification, checked against GROUP_SETTINGS."""
    classified = env['res.config.settings']._get_classified_fields(list(GROUP_SETTINGS))['group']
    out = {}
    for name, groups, implied in classified:
        expected, targets = GROUP_SETTINGS[name]
        if implied.get_external_id().get(implied.id) != expected or sorted(groups.get_external_id().values()) != sorted(targets):
            fail('the setting %s is not defined as expected; nothing was changed.' % name)
        out[name] = (groups.sudo(), implied.sudo())
    if set(out) != set(GROUP_SETTINGS):
        fail('settings missing: %s' % sorted(set(GROUP_SETTINGS) - set(out)))
    return out


def group_is_on(groups, implied):
    """As the settings page reads it: on when every group of the setting implies the group."""
    return all(implied in group.all_implied_ids for group in groups)


def holders(env, xmlids):
    """{group xmlid: {'internal': [user ids], 'portal': [user ids]}} of the active users holding each group."""
    Users = env['res.users'].sudo()
    out = {}
    for xmlid in xmlids:
        group = env.ref(xmlid)
        users = Users.search([('all_group_ids', 'in', group.ids)])
        out[xmlid] = {'internal': sorted(users.filtered(lambda user: not user.share).ids),
                      'portal': sorted(users.filtered('share').ids)}
    return out


def visible_menus(env):
    """{user id: menu ids the user can reach} of every active internal user (portal users have no menus): the menus the
    menu loader shows whose every parent it shows too."""
    env.invalidate_all()
    Menu = env['ir.ui.menu']
    paths = {menu.id: [int(part) for part in (menu.parent_path or '').split('/') if part]
             for menu in Menu.sudo().with_context(active_test=False).search([])}
    out = {}
    for user in env['res.users'].sudo().search([('share', '=', False)]):
        shown = set(Menu.with_user(user).with_context(allowed_company_ids=[user.company_id.id])._visible_menu_ids())
        out[user.id] = {menu_id for menu_id in shown if all(part in shown for part in paths.get(menu_id, [menu_id]))}
    return out


def menu_changes(env, before, after):
    """({menu: users newly seeing it}, {menu: users no longer seeing it}) by the menu's full name."""
    shown, hidden = {}, {}
    Menu = env['ir.ui.menu'].sudo().with_context(lang='en_US')
    for user_id, menus in after.items():
        for menu_id in menus - before.get(user_id, set()):
            shown[menu_id] = shown.get(menu_id, 0) + 1
        for menu_id in before.get(user_id, set()) - menus:
            hidden[menu_id] = hidden.get(menu_id, 0) + 1
    name = lambda menu_id: Menu.browse(menu_id).complete_name or str(menu_id)
    return ({name(menu_id): count for menu_id, count in sorted(shown.items())},
            {name(menu_id): count for menu_id, count in sorted(hidden.items())})


def apply_groups(env, settings):
    """Each setting not on yet: its implied group added to its groups (sudo, as the settings page applies it).
    [{setting, group, to, before, after}]."""
    changed = []
    for name, (groups, implied) in settings.items():
        if group_is_on(groups, implied):
            continue
        missing = groups.filtered(lambda group: implied not in group.all_implied_ids)
        groups._apply_group(implied)
        changed.append({'setting': name, 'group': GROUP_SETTINGS[name][0],
                        'linked_to': sorted(missing.get_external_id().values()), 'before': False, 'after': True})
    return changed


def apply_leads_teams(env, companies):
    """Leads switched on: the teams that use opportunities use leads too, and their aliases follow (settings page)."""
    teams = env['crm.team'].with_context(allowed_company_ids=companies.ids).search([])
    moved = teams.filtered(lambda team: team.use_opportunities and not team.use_leads)
    before = {team.id: team.use_leads for team in moved}
    if moved:
        moved.use_leads = True
        for team in moved:
            team.alias_id.write(team._alias_get_creation_values())
    return [{'team': team.name, 'use_leads_before': before[team.id], 'use_leads_after': team.use_leads} for team in moved]


def apply_route(env):
    route = env.ref(MTO_ROUTE).with_context(active_test=False)
    before = route.active
    if not before:
        route.write({'active': True})  # the setting's inverse: the route and its rules unarchived
    return {'route': route.with_context(lang='en_US').name, 'xmlid': MTO_ROUTE, 'before': before, 'after': route.active,
            'rules_active': len(route.rule_ids.filtered('active'))}


def po_minimum(company):
    code = company.currency_id.name
    if code not in PO_MINIMUM:
        fail('%s keeps its books in %s; Purchase Order Approval is set for US dollars and UAE dirhams only. Nothing was '
             'changed.' % (company.name, code))
    return float(PO_MINIMUM[code])


def company_values(company):
    return {'restrictive_audit_trail': company.restrictive_audit_trail, 'po_double_validation': company.po_double_validation,
            'po_double_validation_amount': company.po_double_validation_amount}


def apply_companies(env, companies):
    """Restrictive audit trail and Purchase Order Approval (two steps, 5,000 US dollars) on both demo companies, written
    through the ORM like the settings page (the audit trail switch is tracked on the company)."""
    out = []
    for company in companies.with_context(allowed_company_ids=companies.ids):
        target = {'restrictive_audit_trail': True, 'po_double_validation': 'two_step',
                  'po_double_validation_amount': po_minimum(company)}
        before = company_values(company)
        values = {name: value for name, value in target.items()
                  if (abs(before[name] - value) >= 0.005 if isinstance(value, float) else before[name] != value)}
        if values:
            company.write(values)
        out.append({'company': company.name, 'currency': company.currency_id.name, 'before': before,
                    'after': company_values(company), 'changed': sorted(values)})
    return out


def apply_ai(env, company, companies):
    """AI review on every screen: the switch on (with the settings page's audit event), the company switches on,
    every designation allowed, the provider never changed and no key ever entered."""
    params = env['ir.config_parameter'].sudo()
    if params.get_str(AI_DESIGNATIONS):
        fail('AI review is limited to some designations (%s); inspect rather than override. Nothing was changed.'
             % params.get_str(AI_DESIGNATIONS))
    before = params.get_bool(AI_ENABLED)
    if not before:
        params.set_bool(AI_ENABLED, True)
        env['jakh.audit.event']._append(company, 'ai.switched_on', env['ir.model']._get('jakh.ai.review'), {})
    switches = []
    for row in companies.with_context(allowed_company_ids=companies.ids):
        was = row.jakh_ai_enabled
        if not was:
            row.write({'jakh_ai_enabled': True})  # audited by the company (ai.company_switched)
        switches.append({'company': row.name, 'before': was, 'after': row.jakh_ai_enabled})
    return {'enabled_before': before, 'enabled_after': params.get_bool(AI_ENABLED), 'company_switches': switches,
            'designations_allowed': 'every designation', 'provider': params.get_str(AI_PROVIDER) or 'off', 'key_entered': False}


def translated(record, field, names):
    """Write the Arabic of a translatable name (the English is the record's own)."""
    record.with_context(lang='ar_001').write({field: names['ar_001']})


def tags(env):
    """{key: crm.tag}: existing tags of the same English name are reused (tag names are unique)."""
    Tag = env['crm.tag'].with_context(lang='en_US')
    out, made = {}, []
    for key, (english, arabic) in TAGS.items():
        tag = Tag.search([('name', '=', english)], limit=1)
        if not tag:
            tag = Tag.create({'name': english})
            translated(tag, 'name', {'ar_001': arabic})
            made.append(tag.id)
        out[key] = tag
    return out, made


def working_day(day, step):
    """``step`` working days after ``day`` (UAE weekend: Saturday and Sunday)."""
    while step:
        day += timedelta(days=1)
        if day.weekday() < 5:
            step -= 1
    return day


def crm_data(env, company, owner):
    """The leads (with their to-dos), the recurring plans and the recurring-revenue opportunities, owned by the
    tendering colleague and created as that colleague (the creator of a lead is the person who logged the enquiry)."""
    team = env['crm.team'].with_context(allowed_company_ids=[company.id])._get_default_team_id(
        user_id=owner.id, domain=[('company_id', 'in', [company.id, False])])
    if not team:
        fail('no sales team in %s for the tendering colleague; nothing was changed.' % company.name)
    country = env.ref('base.ae')
    tag, tags_made = tags(env)
    Plan = env['crm.recurring.plan'].with_context(lang='en_US')
    plans = {}
    for key, english, arabic, months in PLANS:
        plan = Plan.create({'name': english, 'number_of_months': months})
        translated(plan, 'name', {'ar_001': arabic})
        plans[key] = plan
    Lead = env['crm.lead'].with_user(owner).with_context(
        allowed_company_ids=[company.id], lang='en_US', mail_create_nosubscribe=True, mail_activity_quick_update=True)
    leads = Lead.browse()
    for title, channel, work, organisation, contact, street, city, emirate, budget, priority, enquiry in LEADS:
        leads |= Lead.create({
            'name': title, 'type': 'lead', 'company_id': company.id, 'user_id': owner.id, 'team_id': team.id,
            'partner_name': organisation or False, 'contact_name': contact, 'street': street, 'city': city,
            'country_id': country.id, 'state_id': env.ref('base.state_ae_' + emirate).id, 'expected_revenue': budget,
            'priority': priority, 'description': enquiry,
            'tag_ids': [Command.set(((tag[channel] | tag[work]) if work else tag[channel]).ids)]})
    today = fields.Date.context_today(Lead)
    todos = env['mail.activity']
    for index, kind, summary, days in LEAD_TODOS:
        todos |= leads[index].activity_schedule(kind, date_deadline=working_day(today, days), summary=summary, user_id=owner.id)
    stages = env['crm.stage'].search(['|', ('team_ids', '=', False), ('team_ids', 'in', team.ids), ('is_won', '=', False)],
                                     order='sequence, id')
    Opportunity = Lead.with_context(default_type='opportunity')
    # The company's won jobs with a client: the maintenance follows the handover.
    won = env['crm.lead'].search([('company_id', '=', company.id), ('type', '=', 'opportunity'), ('won_status', '=', 'won'),
                                  ('partner_id', '!=', False)], order='id')
    opportunities = Lead.browse()
    for index, (title, plan, recurring, one_off, probability, work, scope) in enumerate(OPPORTUNITIES):
        job = won[index % len(won)] if won else won
        opportunities |= Opportunity.create({
            'name': '%s: %s' % (title, job.name) if job else title, 'type': 'opportunity', 'company_id': company.id,
            'user_id': owner.id, 'team_id': team.id, 'partner_id': job.partner_id.id or False, 'expected_revenue': one_off,
            'recurring_revenue': recurring, 'recurring_plan': plans[plan].id, 'probability': probability, 'description': scope,
            'stage_id': stages[min(index + 1, len(stages) - 1)].id if stages else False,
            'tag_ids': [Command.set(tag[work].ids)]})
    return {'team': team.name, 'tags_created': tags_made, 'tags': {key: row.id for key, row in tag.items()},
            'plans': {key: {'id': row.id, 'name': row.name, 'months': row.number_of_months} for key, row in plans.items()},
            'leads': leads.ids, 'lead_todos': todos.ids, 'opportunities': opportunities.ids,
            'opportunity_clients': [row.partner_id.name or '' for row in opportunities],
            'owner': {'login': owner.login, 'name': owner.name}}


def quiet_counts(env):
    """Rows that would show something was mailed or notified."""
    env.flush_all()
    out = {}
    for table in ('mail_mail', 'mail_notification'):
        env.cr.execute(SQL('SELECT count(*) FROM %s', SQL.identifier(table)))
        out[table] = env.cr.fetchone()[0]
    return out


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        missing = recorded_missing(env, result)
        if missing:
            fail('records the phase made are missing (%s); inspect rather than repeat.' % missing)
        return dict(result, already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    companies = demo_companies(env, company)
    for row in companies:
        po_minimum(row)  # refuse a company in another currency before anything changes
    owner = colleague(env, TENDERING)
    env.flush_all()
    before = financial_baseline(env)
    quiet = quiet_counts(env)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        settings = setting_groups(env)
        implied = [GROUP_SETTINGS[name][0] for name in settings]
        held_before = holders(env, implied)
        menus_before = visible_menus(env)
        lead_was_on = group_is_on(*settings['group_use_lead'])
        groups = apply_groups(env, settings)
        env.flush_all()
        env.invalidate_all()
        teams = apply_leads_teams(env, companies) if not lead_was_on else []
        held_after = holders(env, implied)
        newly = {xmlid: {kind: len(set(held_after[xmlid][kind]) - set(held_before[xmlid][kind])) for kind in ('internal', 'portal')}
                 for xmlid in implied}
        route = apply_route(env)
        company_rows = apply_companies(env, companies)
        ai = apply_ai(env, company, companies)
        crm = crm_data(env, company, owner)
        env.flush_all()
        shown, hidden = menu_changes(env, menus_before, visible_menus(env))
        if hidden:
            fail('menus disappeared for some users: %s; the transaction is refused.' % hidden)
        off = [name for name, (groups_, implied_) in setting_groups(env).items() if not group_is_on(groups_, implied_)]
        if off:
            fail('settings still off: %s; the transaction is refused.' % off)
        if financial_baseline(env) != before:
            fail('accounting or project-control facts changed; the transaction is refused.')
        if quiet_counts(env) != quiet:
            fail('a message was mailed or notified; the transaction is refused.')
        result = {'stage': STAGE, 'company': company.name, 'companies': companies.mapped('name'),
                  'groups_linked': groups, 'users_newly_in_group': newly, 'leads_teams': teams, 'mto_route': route,
                  'companies_values': company_rows, 'ai_review': ai, 'menus_newly_visible': shown,
                  'crm': crm, 'not_in_r44': NOT_IN_R44,
                  'accounting_and_project_facts_unchanged': True, 'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def recorded_missing(env, result):
    """Records the phase made that no longer exist ({model: [ids]})."""
    crm = result.get('crm') or {}
    wanted = {'crm.lead': crm.get('leads', []) + crm.get('opportunities', []),
              'crm.recurring.plan': [row['id'] for row in (crm.get('plans') or {}).values()]}
    out = {}
    for model, ids in wanted.items():
        found = env[model].sudo().with_context(active_test=False).browse(ids).exists()
        if len(found) != len(ids):
            out[model] = sorted(set(ids) - set(found.ids))
    return out


# ---------------------------------------------------------------- read-only verification

class _Rollback(Exception):
    pass


ROW_TABLES = ('purchase_order', 'purchase_order_line', 'stock_picking', 'stock_move', 'crm_lead', 'crm_recurring_plan',
              'mail_activity', 'mail_message', 'mail_mail', 'mail_notification', 'jakh_project_control_entry',
              'account_move', 'jakh_audit_event', 'jakh_ai_review')


def row_counts(env):
    env.flush_all()
    out = {}
    for table in ROW_TABLES:
        env.cr.execute(SQL('SELECT to_regclass(%s) IS NOT NULL', table))
        if env.cr.fetchone()[0]:
            env.cr.execute(SQL('SELECT count(*), coalesce(max(id), 0) FROM %s', SQL.identifier(table)))
            out[table] = list(env.cr.fetchone())
    return out


def sequence_numbers(env):
    """{sequence id: next number}: a document number taken (even in a rolled-back transaction) shows here."""
    return {row.id: row.number_next_actual for row in env['ir.sequence'].sudo().with_context(active_test=False).search([])}


def order_template(env, company):
    """A purchase order line of the company to model the check orders on (vendor, product, taxes): a service, so no
    receipt and no numbered transfer; one of a hire is avoided. The check orders themselves are plain orders, never
    bound to a requisition."""
    Line = env['purchase.order.line'].sudo()
    lines = Line.search([('company_id', '=', company.id), ('display_type', '=', False), ('product_id.type', '=', 'service'),
                         ('order_id.state', 'in', ['purchase', 'done']), ('order_id.currency_id', '=', company.currency_id.id)],
                        order='id')
    hires = lines.order_id._jakh_hire_lines() if hasattr(lines.order_id, '_jakh_hire_lines') else Line
    plain = lines - hires
    return (plain or lines)[:1]


def approval_check(env, company):
    """Inside a savepoint that is rolled back: the buyer (a purchase user, not a manager) confirms a draft order above
    the company's minimum (it goes to "To Approve", the purchasing manager approves it) and one below (confirmed at
    once). Orders are named here so no order number is taken; service lines, so no transfer is numbered."""
    buyer, approver = colleague(env, BUYER), colleague(env, APPROVER)
    if buyer.has_group('purchase.group_purchase_manager') or not buyer.has_group('purchase.group_purchase_user'):
        fail('the buyer %s must be a purchase user who is not a purchase manager.' % buyer.name)
    if not approver.has_group('purchase.group_purchase_manager'):
        fail('the approver %s is not a purchase manager.' % approver.name)
    template = order_template(env, company)
    if not template:
        fail('no confirmed service order line in %s to model the approval check on.' % company.name)
    minimum = company.po_double_validation_amount
    taxes = template.tax_ids.compute_all(1.0, company.currency_id)['total_included'] if template.tax_ids else 1.0
    out = {'minimum': minimum, 'currency': company.currency_id.name, 'buyer': buyer.name, 'approver': approver.name,
           'vendor': template.order_id.partner_id.name, 'product': template.product_id.name}
    try:
        with env.cr.savepoint():
            Order = env['purchase.order'].with_user(buyer).with_context(
                allowed_company_ids=[company.id], mail_create_nosubscribe=True, mail_activity_quick_update=True)
            for label, ratio in (('above', 1.3), ('below', 0.6)):
                line = {'product_id': template.product_id.id, 'name': template.name, 'product_qty': 1,
                        'price_unit': company.currency_id.round(minimum * ratio / taxes),
                        'tax_ids': [Command.set(template.tax_ids.ids)], 'date_planned': fields.Datetime.now()}
                if getattr(company, 'jakh_require_wbs_on_purchases', False) and template.jakh_wbs_id:
                    line['jakh_wbs_id'] = template.jakh_wbs_id.id  # only when the company requires a WBS line on purchases
                if template.analytic_distribution:
                    line['analytic_distribution'] = template.analytic_distribution
                order = Order.create({'name': 'R44 approval check (%s)' % label, 'partner_id': template.order_id.partner_id.id,
                                      'company_id': company.id, 'currency_id': company.currency_id.id,
                                      'order_line': [Command.create(line)]})
                order.button_confirm()
                row = {'amount_total': order.amount_total, 'state_after_confirm': order.state}
                if order.state == 'to approve':
                    order.with_user(approver).button_approve()
                    row['state_after_manager_approval'] = order.state
                out[label] = row
            raise _Rollback()
    except _Rollback:
        pass
    env.invalidate_all()
    above, below = out.get('above') or {}, out.get('below') or {}
    if not (above.get('amount_total', 0) > minimum and above.get('state_after_confirm') == 'to approve'
            and above.get('state_after_manager_approval') == 'purchase'):
        fail('an order above the minimum did not wait for approval: %s' % out)
    if not (below.get('amount_total', minimum) < minimum and below.get('state_after_confirm') == 'purchase'):
        fail('an order below the minimum was not confirmed at once: %s' % out)
    return out


def boundary_check(env, companies, product):
    """Each company's minimum, evaluated by the purchase order's own rule on unsaved orders (nothing is written): just
    above needs the second approval for a buyer, just below does not. Evaluated as the buyer under sudo, only so that the
    rule can be read for a company the buyer may not belong to (the buyer's own groups still decide)."""
    buyer = colleague(env, BUYER)
    out = {}
    for company in companies:
        minimum = company.po_double_validation_amount
        Order = env['purchase.order'].with_user(buyer).sudo().with_context(allowed_company_ids=[company.id])
        row = {}
        for label, amount in (('just_above', minimum + 1), ('just_below', minimum - 1)):
            order = Order.new({'company_id': company.id, 'currency_id': company.currency_id.id, 'date_order': fields.Datetime.now(),
                               'order_line': [Command.create({'product_id': product.id, 'name': product.name, 'product_qty': 1,
                                                              'price_unit': amount, 'tax_ids': [Command.clear()]})]})
            if company.currency_id.compare_amounts(order.amount_total, amount):
                fail('%s: an unsaved order of %s computes %s.' % (company.name, amount, order.amount_total))
            row[label] = 'approval needed' if not order._approval_allowed() else 'confirmed at once'
        if row != {'just_above': 'approval needed', 'just_below': 'confirmed at once'}:
            fail('%s: the minimum does not apply as set: %s' % (company.name, row))
        out[company.name] = dict(row, minimum=minimum, currency=company.currency_id.name)
    return out


def crm_check(env, company, result):
    """As the tendering colleague, in English and Arabic: the leads, the plans and the recurring revenue."""
    owner = colleague(env, TENDERING)
    crm = result['crm']
    out = {}
    for lang in LANGUAGES:
        env.invalidate_all()
        Lead = env['crm.lead'].with_user(owner).with_context(lang=lang, allowed_company_ids=[company.id])
        leads = Lead.search([('type', '=', 'lead'), ('id', 'in', crm['leads'])])
        opportunities = Lead.search([('type', '=', 'opportunity'), ('id', 'in', crm['opportunities'])])
        if sorted(leads.ids) != sorted(crm['leads']) or sorted(opportunities.ids) != sorted(crm['opportunities']):
            fail('the tendering colleague does not see every lead and opportunity (%s).' % lang)
        plans = env['crm.recurring.plan'].with_user(owner).with_context(lang=lang).browse(
            [row['id'] for row in crm['plans'].values()])
        names = sorted(plans.mapped('name'))
        expected = sorted(english if lang == 'en_US' else arabic for _key, english, arabic, _months in PLANS)
        if names != expected:
            fail('recurring plans read %s in %s.' % (names, lang))
        views = {}
        for view_type in ('list', 'kanban', 'form'):
            arch = Lead.with_context(default_type='lead').get_views([(False, view_type)])['views'][view_type]['arch']
            views[view_type] = bool(arch)
        grouped = Lead._read_group([('id', 'in', crm['opportunities'])], ['stage_id'], ['recurring_revenue_monthly:sum'])
        monthly = sum(total or 0 for _stage, total in grouped)
        if monthly <= 0 or not all(opportunities.mapped('recurring_plan')):
            fail('the pipeline shows no recurring revenue (%s).' % lang)
        todos = env['mail.activity'].with_user(owner).with_context(lang=lang).search(
            [('id', 'in', crm['lead_todos']), ('user_id', '=', owner.id)])
        out[lang] = {'leads': len(leads), 'opportunities': len(opportunities), 'plans': names, 'views_loaded': views,
                     'monthly_recurring_revenue': monthly, 'lead_todos': len(todos),
                     'lead_tags': sorted(set(leads.mapped('tag_ids.name')))}
    menus = set(env['ir.ui.menu'].with_user(owner)._visible_menu_ids())
    leads_menu = env.ref('crm.crm_menu_leads', raise_if_not_found=False)
    out['leads_menu_visible'] = bool(leads_menu and leads_menu.id in menus)
    if not owner.has_group('crm.group_use_lead') or not owner.has_group('crm.group_use_recurring_revenues'):
        fail('the tendering colleague lacks Leads or Recurring Revenues.')
    return out


def groups_check(env, settings):
    """Every setting on; an ordinary internal colleague and a portal user hold the groups the setting gives them."""
    ordinary = colleague(env, ORDINARY)
    portal = env['res.users'].sudo().search([('share', '=', True), ('all_group_ids', 'in', env.ref('base.group_portal').ids)],
                                             order='id', limit=1)
    out = {}
    for name, (groups, implied) in settings.items():
        xmlid, targets = GROUP_SETTINGS[name]
        row = {'on': group_is_on(groups, implied), 'internal_user': ordinary.has_group(xmlid)}
        if 'base.group_portal' in targets:
            row['portal_user'] = bool(portal) and portal.has_group(xmlid)
        if not all(row.values()):
            fail('the setting %s is not on for every user it should reach: %s' % (name, row))
        out[name] = row
    return out, ordinary.login, portal.login


def ai_check(env, company):
    """AI review for an internal designation's colleague, in English and Arabic: the switch on, the company switch on,
    every designation allowed, and the review it gets on one of its projects (checks only while the provider is off),
    run inside a savepoint that is rolled back. On the demo only leads with valid demo access use AI review, and they
    reach a designation through View as (the review then runs as the colleague for the lead): a lead with valid access
    is used when there is one; otherwise that entitlement is assumed for this check, and the result says so."""
    from odoo.addons.jakh_ai import access as A
    settings = A.params(env)
    if not settings['enabled'] or settings['designations'] or not company.jakh_ai_enabled:
        fail('AI review is not on for every designation of %s: %s' % (company.name, settings))
    person = colleague(env, AI_DESIGNATION)
    lead = env['res.users'].sudo().search([('jakh_demo_lead', '=', True), ('share', '=', False)], order='id').filtered(
        lambda user: user._jakh_demo_valid())[:1]
    entitled, why = A.entitlement(env, lead or person)
    project = env['project.project'].with_user(person).with_context(allowed_company_ids=[company.id]).search(
        [('company_id', '=', company.id), ('user_id', '=', person.id)], order='id', limit=1)
    if not project:
        fail('%s manages no project in %s to review.' % (person.name, company.name))
    screen = {'v': 1, 'kind': 'window', 'view_type': 'form', 'model': 'project.project', 'res_id': project.id, 'domain': [],
              'context': {'allowed_company_ids': [company.id]}, 'title': project.display_name}
    Review = type(env['jakh.ai.review'])
    origin = patch.object(Review, '_jakh_ai_origin', lambda self: lead.with_env(self.env)) if lead else \
        patch.object(A, 'entitlement', lambda env_, user: (True, 'assumed for this check'))
    out = {}
    with origin:
        for lang in LANGUAGES:
            Person = env['jakh.ai.review'].with_user(person).with_context(lang=lang, allowed_company_ids=[company.id])
            state = Person.ui_state()
            try:
                with env.cr.savepoint():
                    review = Person.request_review(screen)
                    raise _Rollback(review)
            except _Rollback as rolled:
                review = rolled.args[0]
            env.invalidate_all()
            out[lang] = {'mode': state['mode'], 'reason': state['reason'], 'message': state['reason_text'],
                         'review': review.get('state'), 'finished': review.get('finished'), 'review_message': review.get('reason_text', '')}
    if any(row['mode'] == 'off' or row['review'] not in ('checks_only', 'queued', 'done') for row in out.values()):
        fail('AI review for %s: %s' % (person.name, out))
    if out['en_US']['message'] and out['en_US']['message'] == out['ar_001']['message']:
        fail('the AI review message is not in Arabic: %s' % out)
    return {'enabled': True, 'designations_allowed': 'every designation', 'provider': settings['provider'],
            'company_switch': company.jakh_ai_enabled, 'designation': AI_DESIGNATION, 'person': person.name,
            'project': project.name, 'opened_by': lead.login if lead else 'no lead with valid demo access: entitlement assumed',
            'entitlement_on_this_database': why if not entitled else 'yes', 'languages': out}


def verify(env):
    """Read-only: every setting on (internal and portal users), Purchase Order Approval working both ways (rolled back),
    the CRM data seen by the tendering colleague in English and Arabic, AI review on for an internal designation, no
    row created and no number taken, and a replay that changes nothing. The caller rolls back."""
    params, manifest = require_demo(env)
    stored = params.get_str(KEY)
    if not stored:
        fail('the phase has not been applied; verification never applies it.')
    result = json.loads(stored)
    company = env['res.company'].browse(manifest['company_id'])
    companies = demo_companies(env, company)
    rows_before, numbers_before = row_counts(env), sequence_numbers(env)
    baseline = financial_baseline(env)
    settings = setting_groups(env)
    groups, ordinary, portal = groups_check(env, settings)
    route = env.ref(MTO_ROUTE).with_context(active_test=False)
    if not route.active:
        fail('Replenish on Order (MTO) is off.')
    values = {}
    for row in companies:
        values[row.name] = company_values(row)
        if values[row.name] != {'restrictive_audit_trail': True, 'po_double_validation': 'two_step',
                                'po_double_validation_amount': po_minimum(row)}:
            fail('%s: %s' % (row.name, values[row.name]))
    template = order_template(env, company)
    if not template:
        fail('no confirmed service order line in %s to model the approval check on.' % company.name)
    boundaries = boundary_check(env, companies, template.product_id)
    approval = approval_check(env, company)
    crm = crm_check(env, company, result)
    ai = ai_check(env, company)
    env.flush_all()
    if row_counts(env) != rows_before or sequence_numbers(env) != numbers_before or financial_baseline(env) != baseline:
        fail('the verification created rows or took a document number.')
    replay = run(env)
    if replay.get('already_present') is not True:
        fail('the replay must change nothing.')
    return {'stage': STAGE + '-verification', 'settings_on': groups, 'internal_user_checked': ordinary,
            'portal_user_checked': portal, 'mto_route_active': True, 'companies': values, 'po_minimum': boundaries,
            'po_approval': approval, 'crm': crm, 'ai_review': ai, 'not_in_r44': sorted(NOT_IN_R44),
            'read_only_transaction': True, 'new_rows_created': 0, 'numbers_taken': 0, 'browser_acceptance_completed': False}
