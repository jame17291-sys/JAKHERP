"""Demo data fixes from the signed-in walkthrough of 17 November 2026 (release R43).

handover/demo-walkthrough-2026-11-17 found, in the public demo's data:

- finding 6: the View-as accounts ("Demo · Project Manager" and the other designations) named as project
  manager, task assignee, estimator, tender owner, buyer or responsible person in business records. The seed
  made the fictional people (Omar Farouk, Yousef Hamdan, ...) the View-as accounts, and View as later renamed
  those accounts after their designation. Each designation used this way gets a named fictional colleague of
  its own (the seed's name for that designation, login staff.<designation>, the same designation through
  Users & Access, no email, no password, no invitation), and only these assignment fields move to them.
  Approval evidence (approved by, decided by, posted by, chatter) is never rewritten, and the View-as accounts
  themselves are not changed.
- finding 10: purchase orders without VAT while customer invoices carry 5%; the glazing supplier named
  "Gulf Readymix Concrete" supplying windows; internal "[SHOW-…]" codes on products and WBS lines. Purchase
  order lines that are not billed yet and have no tax get the company's 5% purchase VAT (billed orders keep
  what their posted bills say); that supplier becomes "Gulf Building Supplies Trading", a general building
  materials trader; the SHOW- codes are cleared from products and renamed on WBS lines.
- finding 4: dates that no longer move. The open items' look-ahead dates were written for 10 November 2026
  (the readability patch that planned the Marina Gate tasks); the demonstration calendar
  (jakh_branding jakh.demo.calendar) takes that day as its anchor and brings them up to today in whole weeks;
  from then on the nightly reset does the same after restoring the golden copy. Expected arrivals and transfer
  times stored as midnight UTC ("4:00 AM" in Dubai) move to 08:00 Dubai on the same day.

As the platform owner (never superuser), demonstration database and sales-demo company only, offline, no
mail. Assignment, code and time corrections are written in SQL so no tracking message, notification or
audit entry claims that someone changed a record; the purchase order amounts are recomputed by the ORM.
Accounting and project-control facts are compared before and after: only the stored partner display name of
that supplier's bills may change, and only to its new name. Default rolls back. Recorded in
jakh.sales_demo.walkthrough_fixes.v1; a replay finds it and changes nothing.
"""
from datetime import date, time
import json
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tools import SQL
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.walkthrough_fixes.v1'
WRITTEN_FOR = date(2026, 11, 10)
STAFF_LOGIN = 'staff.'
# The seed's fictional person for each designation (scripts/seed_sales_demo.py PEOPLE).
PEOPLE = {
    'director': 'Khalid Al Mansoori', 'cfo': 'Sara Haddad',
    'project_manager': 'Omar Farouk', 'planner': 'Lina Kassem', 'commercial_manager': 'David Morgan',
    'quantity_surveyor': 'Priya Nair', 'tendering_manager': 'Yousef Hamdan', 'estimator': 'Anil Varghese',
    'procurement': 'Fatima Zahra', 'purchase_manager': 'Mohammed Saleh', 'subcontractor_manager': 'Tariq Aziz',
    'storekeeper': 'Joseph Mathew', 'inventory_manager': 'Hassan Ali', 'site_engineer': 'Ahmed Raza',
    'technical_engineer': 'Nadia Karim', 'quality_hse': 'Grace Thomas', 'document_controller': 'Maryam Siddiqui',
    'accountant': 'Vikram Shah', 'project_accountant': 'Huda Nasser', 'ap_clerk': 'Ravi Kumar',
    'ar_clerk': 'Aisha Rahman', 'auditor': 'Peter Collins',
    'hr_manager': 'Layla Hassan', 'timekeeper': 'Imran Qureshi', 'plant_manager': 'Samir Khoury',
}
# Designations added after the seed (plant and HR presets): fictional names of their own.
LATER_PEOPLE = {'fleet_coordinator': 'Rashid Al Nuaimi', 'maintenance_technician': 'Suresh Menon',
                'payroll_officer': 'Mariam Al Hashimi', 'workshop_supervisor': 'Karthik Raman'}
NAMES = {**PEOPLE, **LATER_PEOPLE}
# Who is responsible for a record; never who approved, posted or decided it.
ASSIGNMENTS = (
    ('project.project', 'user_id'), ('project.task', 'user_ids'),
    ('jakh.estimate', 'project_manager_id'), ('jakh.estimate', 'estimator_id'),
    ('crm.lead', 'user_id'), ('crm.lead', 'jakh_estimator_id'),
    ('sale.order', 'user_id'), ('purchase.order', 'user_id'),
    ('jakh.rfi', 'manager_id'), ('jakh.submittal', 'manager_id'),
    ('jakh.assurance.case', 'responsible_id'), ('jakh.document.revision', 'reviewer_id'),
)
VENDOR = ('Gulf Readymix Concrete', 'Gulf Building Supplies Trading')
PRODUCT_CODES = ('SHOW-W01', 'SHOW-SURVEY', 'SHOW-FILTER', 'SHOW-HANDLE')
WBS_CODES = {'SHOW-WIN': 'FAC-W01', 'SHOW-TIME': 'HO-COORD', 'SHOW-REUSE': 'PRE-REUSE', 'SHOW-SITE-PRELIMS': 'PRE-SITE'}
# Date-and-time fields that hold a day only: midnight UTC reads "4:00 AM" in Dubai.
# Transfers only while not done: a done move's date is when it happened.
DAY_TIMES = (('purchase.order', 'date_planned', ''), ('purchase.order.line', 'date_planned', ''),
             ('stock.picking', 'scheduled_date', "AND state NOT IN ('done', 'cancel')"),
             ('stock.move', 'date', "AND state NOT IN ('done', 'cancel')"))
ARRIVAL = time(4, 0)  # 08:00 Dubai, as jakh_operations.procurement.planned_arrival


def view_as_users(env):
    return env['res.users'].sudo().with_context(active_test=False).search([('jakh_view_as_demo', '=', True), ('share', '=', False)])


def present(env, model, field):
    return model in env and field in env[model]._fields


def referenced(env, personas):
    """{(model, field): {persona id: [record ids]}} for every assignment that names a View-as account."""
    found = {}
    for model, field in ASSIGNMENTS:
        if not present(env, model, field):
            continue
        Model = env[model].sudo().with_context(active_test=False)
        rows = {}
        for record in Model.search([(field, 'in', personas.ids)]):
            for user in record[field] & personas:
                rows.setdefault(user.id, []).append(record.id)
        if rows:
            found[(model, field)] = rows
    return found


def staff_for(env, persona, company):
    """The named colleague who takes this designation's assignments (created once, through Users & Access)."""
    code = persona.jakh_access_preset_id.code
    if not code or code not in NAMES:
        raise UserError('View-as account %s has no designation with a fictional name; review it.' % persona.login)
    login = STAFF_LOGIN + code
    Users = env['res.users'].sudo().with_context(active_test=False)
    user = Users.search([('login', '=', login)], limit=1)
    if user:
        if user.jakh_view_as_demo or user.share or user.name != NAMES[code]:
            raise UserError('The login %s belongs to another account; nothing was changed.' % login)
        return user, False
    setup = env['jakh.access.setup'].create({
        'name': NAMES[code], 'login': login, 'email': False, 'designation': persona.jakh_access_preset_id.name,
        'preset_id': persona.jakh_access_preset_id.id, 'project_scope': 'company', 'company_ids': [Command.set(persona.company_ids.ids)],
        'company_id': company.id, 'lang': 'en_US', 'reason': 'Named fictional colleague for demo assignments (walkthrough, 17 November 2026)'})
    setup.action_preview()
    setup.action_apply()
    user = setup.target_user_id
    user.sudo().write({'tz': 'Asia/Dubai', 'notification_type': 'inbox'})
    return user, True


def reassign(env, found, staff):
    """Move each assignment from the View-as account to its named colleague, without tracking or audit noise."""
    moved = {}
    cr = env.cr
    env.flush_all()
    for (model, field), rows in found.items():
        Model = env[model]
        definition = Model._fields[field]
        count = 0
        for persona_id, ids in rows.items():
            colleague = staff[persona_id]
            if definition.type == 'many2one':
                cr.execute(SQL('UPDATE %s SET %s = %s WHERE %s = %s AND id = ANY(%s)', SQL.identifier(Model._table),
                               SQL.identifier(field), colleague.id, SQL.identifier(field), persona_id, ids))
            else:
                # Task assignees: through the ORM, which gives the colleague personal stages of their own.
                Model.sudo().browse(ids).with_context(tracking_disable=True, mail_notrack=True, mail_create_nolog=True).write(
                    {field: [Command.unlink(persona_id), Command.link(colleague.id)]})
            count += len(ids)
        moved['%s.%s' % (model, field)] = count
    env.invalidate_all()
    return moved


def purchase_vat(env, company):
    """5% purchase VAT on order lines with no tax that nothing has billed yet; amounts recomputed."""
    tax = env['account.tax'].sudo().search([('company_id', '=', company.id), ('type_tax_use', '=', 'purchase'),
                                            ('amount', '=', 5), ('amount_type', '=', 'percent')], limit=1)
    if not tax:
        raise UserError('The company has no 5% purchase VAT; nothing was changed.')
    Line = env['purchase.order.line'].sudo()
    lines = Line.search([('company_id', '=', company.id), ('display_type', '=', False), ('tax_ids', '=', False)])
    lines = lines.filtered(lambda line: not line.invoice_lines and not line.qty_invoiced)
    if lines:
        relation = Line._fields['tax_ids']
        env.flush_all()
        env.cr.execute(SQL('INSERT INTO %s (%s, %s) SELECT line, %s FROM unnest(%s) AS line ON CONFLICT DO NOTHING',
                           SQL.identifier(relation.relation), SQL.identifier(relation.column1), SQL.identifier(relation.column2),
                           tax.id, lines.ids))
        lines.invalidate_recordset(['tax_ids'])
        lines.modified(['tax_ids'])
        env.flush_all()
    products = env['product.product'].sudo().search([('company_id', '=', company.id), ('default_code', 'in', list(PRODUCT_CODES))])
    for template in products.product_tmpl_id.filtered(lambda row: not row.supplier_taxes_id):
        template.with_context(tracking_disable=True).write({'supplier_taxes_id': [Command.set(tax.ids)]})
    return {'tax': tax.name, 'lines': len(lines), 'orders': len(lines.order_id),
            'billed_lines_left_as_billed': Line.search_count([('company_id', '=', company.id), ('display_type', '=', False),
                                                               ('tax_ids', '=', False)])}


def codes(env, company):
    """No internal SHOW- codes on products and WBS lines."""
    products = env['product.product'].sudo().with_context(active_test=False).search(
        [('company_id', '=', company.id), ('default_code', 'in', list(PRODUCT_CODES))])
    if products:
        env.flush_all()
        env.cr.execute(SQL('UPDATE product_product SET default_code = NULL WHERE id = ANY(%s)', products.ids))
        env.cr.execute(SQL("UPDATE product_template SET default_code = NULL WHERE id = ANY(%s)", products.product_tmpl_id.ids))
    renamed = {}
    Wbs = env['jakh.wbs'].sudo().with_context(active_test=False)
    for old, new in WBS_CODES.items():
        for wbs in Wbs.search([('company_id', '=', company.id), ('code', '=', old)]):
            if Wbs.search_count([('project_id', '=', wbs.project_id.id), ('code', '=', new)]):
                raise UserError('WBS code %s is already used on %s; nothing was changed.' % (new, wbs.project_id.name))
            env.cr.execute(SQL('UPDATE jakh_wbs SET code = %s WHERE id = %s', new, wbs.id))
            renamed[old] = new
    env.invalidate_all()
    return {'products_cleared': len(products), 'wbs_renamed': renamed}


def vendor(env, company):
    old, new = VENDOR
    partner = env['res.partner'].sudo().with_context(active_test=False).search(
        [('company_id', '=', company.id), ('parent_id', '=', False), ('name', '=', old)])
    if len(partner) > 1:
        raise UserError('More than one supplier is named %s; review them.' % old)
    if partner:
        partner.with_context(tracking_disable=True).write({'name': new})
    return {'renamed': bool(partner), 'from': old, 'to': new, 'partner_id': partner.id or False}


def day_times(env, company):
    """Midnight-UTC times on day-only facts to 08:00 Dubai, same day."""
    moved = {}
    env.flush_all()
    for model, field, open_only in DAY_TIMES:
        Model = env[model]
        env.cr.execute(SQL("UPDATE %s SET %s = %s::date + %s::time WHERE company_id = %s AND %s IS NOT NULL AND %s::time = '00:00:00' %s",
                           SQL.identifier(Model._table), SQL.identifier(field), SQL.identifier(field), ARRIVAL.isoformat(),
                           company.id, SQL.identifier(field), SQL.identifier(field), SQL(open_only)))
        moved['%s.%s' % (model, field)] = env.cr.rowcount
    env.invalidate_all()
    return moved


def facts_changed(before, after, vendor_name, partner_id, env):
    """Accounting and project-control rows must be unchanged, except the stored display name of the renamed
    supplier's documents, which must now be its new name."""
    names = set()
    for table, rows in before.items():
        if set(rows) != set(after[table]):
            return 'rows were added or removed in %s' % table
        for ident, old in rows.items():
            new = after[table][ident]
            if new == old:
                continue
            changed = {key for key in old if old[key] != new.get(key)}
            if (table == 'account_move' and partner_id and changed <= {'invoice_partner_display_name', 'write_date', 'write_uid'}
                    and old.get('commercial_partner_id') == partner_id and new['invoice_partner_display_name']
                    and vendor_name in new['invoice_partner_display_name']):
                names.add(ident)
                continue
            return '%s %s changed: %s' % (table, ident, sorted(changed))
    return names


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        missing = env['res.users'].sudo().with_context(active_test=False).browse(result['staff_ids']).exists()
        if len(missing) != len(result['staff_ids']):
            raise UserError('Named demo colleagues are missing; inspect rather than repeat.')
        return dict(result, already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        personas = view_as_users(env)
        found = referenced(env, personas)
        staff, created = {}, []
        for persona in personas.filtered(lambda user: any(user.id in rows for rows in found.values())):
            colleague, new = staff_for(env, persona, company)
            staff[persona.id] = colleague
            if new:
                created.append(colleague.id)
        moved = reassign(env, found, staff)
        vat = purchase_vat(env, company)
        renamed_vendor = vendor(env, company)
        cleared = codes(env, company)
        times = day_times(env, company)
        calendar = env['jakh.demo.calendar'].sudo()._start(WRITTEN_FOR)
        env.flush_all()
        names = facts_changed(before, financial_baseline(env), VENDOR[1], renamed_vendor['partner_id'], env)
        if isinstance(names, str):
            raise UserError('Accounting or project-control facts changed (%s); the transaction is refused.' % names)
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('The walkthrough fixes queued mail; the transaction is refused.')
        result = {'stage': 'demo-walkthrough-fixes', 'staff_ids': sorted(colleague.id for colleague in staff.values()),
                  'staff': {persona.jakh_access_preset_id.code: staff[persona.id].name for persona in personas if persona.id in staff},
                  'staff_created': len(created), 'assignments_moved': moved, 'purchase_vat': vat, 'vendor': renamed_vendor,
                  'codes': cleared, 'day_times': times, 'calendar': calendar,
                  'supplier_bill_display_names': len(names), 'accounting_and_project_facts_unchanged': True,
                  'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: no View-as account in an assignment, no SHOW- code, VAT on every unbilled order line,
    the calendar anchored, and a replay that changes nothing. The caller rolls back."""
    params, manifest = require_demo(env)
    if not params.get_str(KEY):
        raise UserError('The walkthrough fixes have not been applied; verification never applies them.')
    company = env['res.company'].browse(manifest['company_id'])
    personas = view_as_users(env)
    left = {'%s.%s' % key: sum(len(ids) for ids in rows.values()) for key, rows in referenced(env, personas).items()}
    if left:
        raise UserError('View-as accounts are still named in business records: %s' % left)
    showing = env['product.product'].sudo().with_context(active_test=False).search_count(
        [('company_id', '=', company.id), ('default_code', '=like', 'SHOW-%')])
    showing += env['jakh.wbs'].sudo().with_context(active_test=False).search_count(
        [('company_id', '=', company.id), ('code', '=like', 'SHOW-%')])
    if showing:
        raise UserError('%d internal SHOW- codes are still visible.' % showing)
    untaxed = env['purchase.order.line'].sudo().search([('company_id', '=', company.id), ('display_type', '=', False),
                                                        ('tax_ids', '=', False)]).filtered(lambda line: not line.invoice_lines and not line.qty_invoiced)
    if untaxed:
        raise UserError('%d unbilled purchase order lines still have no VAT.' % len(untaxed))
    if env['res.partner'].sudo().search_count([('company_id', '=', company.id), ('name', '=', VENDOR[0])]):
        raise UserError('The glazing supplier still carries its concrete-only name.')
    calendar = env['jakh.demo.calendar'].sudo()._state()
    if not calendar.get('anchor') or fields.Date.to_date(calendar['anchor']) < WRITTEN_FOR:
        raise UserError('The demonstration calendar has no anchor.')
    staff = env['res.users'].sudo().with_context(active_test=False).search([('login', '=like', STAFF_LOGIN + '%')])
    if any(user.jakh_view_as_demo or user.share or user.email for user in staff):
        raise UserError('A named demo colleague is not a plain internal account without email.')
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('The walkthrough fixes replay must change nothing.')
    return {'stage': 'demo-walkthrough-fixes-verification', 'view_as_assignments_left': 0, 'show_codes_left': 0,
            'unbilled_lines_without_vat': 0, 'staff': sorted(staff.mapped('name')), 'calendar_anchor': calendar['anchor'],
            'read_only_transaction': True, 'new_rows_created': 0, 'browser_acceptance_completed': False}
