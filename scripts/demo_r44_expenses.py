"""Twelve months of expense claims, posted and reimbursed (release R44, 18 November 2026).

The owner (18 November 2026): "there are no history for expenses provided at all, i made it clear 100 times, i need
sample data so I can show during the demo", and chose twelve months with the full lifecycle (posted and paid). The
owner also asked for Analytic Accounting and the Restrictive Audit Trail in the demonstration from now on.

This is R44's one demo phase that creates accounting: a reviewed exception to the rule that demo phases leave
accounting unchanged, for this phase only. As the platform owner (never superuser), demonstration database and
sales-demo company only, offline, no mail and no notification:

1. Settings, through the engine's own settings page (a settings record saved with ``execute``, as Save does):
   Analytic Accounting (Internal User implies ``analytic.group_analytic_accounting``) and the Restrictive Audit Trail
   of each demo company. R44's settings phase owns them and may have turned them on already: then nothing changes
   ("already on"), else they are ensured the same way. The Expenses setting "Default Expense Journal", when empty,
   names the purchase journal the engine already falls back to (receipts keep going there); without it an approver
   who is not in accounting cannot approve, because the fallback searches journals as the approver.
2. Department analytic accounts in the demo's existing "Departments" plan, beside its "Plant department" (the plant
   cost centre): one per department of the claimants, in English and Arabic. Never a project's analytic account:
   a project analytic would put the claims in the project's profitability and re-invoicing paths, while JAKH's
   project control takes employee claims only through a released WBS line (``jakh_wbs_id``); no claim here has one,
   so project control stays byte-identical.
3. The expense categories the standard ones do not cover, company-specific, in English and Arabic, each with its
   expense account in the UAE chart: Fuel, Site tools and PPE, Visa and medical fees, Training and certification.
   Taxis, parking, Salik tolls and hotels use "Travel & Accommodation", client meals "Meals", mobile and data
   "Communication", mileage "Mileage"; Finance codes those claims to their UAE chart account when they are submitted
   (the standard categories' own default is the chart's cost of goods sold, which is left unchanged).
4. Claims over the last twelve calendar months, on UAE working days (Monday to Friday, no public holiday from
   uae_calendar.py, nothing after today), by the fictional employees of the company who have an expense approver
   (the approver R44's team phase set, else their manager's account): never a View-as account. Amounts in AED, VAT
   5% where it applies (fuel, tools and PPE, mobile, training, hotels); none on taxis (local passenger transport is
   exempt), parking, Salik and government visa and medical fees (outside VAT) or mileage; client meals are recorded
   gross (input VAT on client entertainment cannot be recovered).
5. The lifecycle through the engine's own methods, each step by its person with that person's own access: the
   employee (or, for people without a sign-in and for the read-only auditor, their approver) creates and submits a
   month's claims; Finance codes them; the approver approves (the engine prepares the expense receipt, or for a
   company-card claim its payment), and an approver who may refuse in the engine (Expenses Team Approver) refuses
   one now and then with a reason; the accountant (staff.accountant; the CFO for the accountant's own claims) posts
   the receipt and the card payment, then reimburses through the existing bank journal. Older claims are paid,
   recent ones posted, approved, submitted or still draft. Accounting dates stay after every lock date.

Accounting rows that existed before are compared byte for byte afterwards (as are the protected business tables and
the existing claims); every move, line, payment, reconciliation and analytic line created belongs to this phase's
claims. Anything else changing refuses the transaction. Default rolls back. Recorded in KEY; a replay finds it and
changes nothing. verify() is read-only and ends with a replay.
"""
import json
import random
from collections import Counter, defaultdict
from datetime import date, timedelta
from unittest.mock import patch

from dateutil.relativedelta import relativedelta
from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tools import SQL
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only
from uae_calendar import is_working_day, require_covered

KEY = 'jakh.sales_demo.r44_expenses.v1'
FEATURE = 'expenses'
MONTHS = 12
SEED = 44
ACCOUNTANT = 'staff.accountant'
# Finance codes, posts and reimburses; the accountant's own claims go to the CFO (nobody handles their own claim).
FINANCE = (ACCOUNTANT, 'staff.cfo')
STAGES = ('draft', 'submitted', 'approved', 'posted', 'paid')
STATUSES = ('draft', 'submitted', 'approved', 'refused', 'posted', 'paid')
LANGUAGES = ('en_US', 'ar_001')
ANALYTIC_GROUP = 'analytic.group_analytic_accounting'
PLAN = {'en_US': 'Departments', 'ar_001': 'الأقسام'}
# HR department -> its analytic account in the "Departments" plan ("Plant department" is the demo's plant cost centre).
DEPARTMENTS = {
    'Plant': {'en_US': 'Plant department', 'ar_001': 'قسم المعدات'},
    'Site': {'en_US': 'Site department', 'ar_001': 'قسم المواقع'},
    'Projects': {'en_US': 'Projects department', 'ar_001': 'قسم المشاريع'},
    'HSE': {'en_US': 'HSE department', 'ar_001': 'قسم الصحة والسلامة والبيئة'},
    'Commercial': {'en_US': 'Commercial department', 'ar_001': 'القسم التجاري'},
    'Procurement': {'en_US': 'Procurement department', 'ar_001': 'قسم المشتريات'},
    'Finance': {'en_US': 'Finance department', 'ar_001': 'القسم المالي'},
    'HR & Admin': {'en_US': 'HR & Admin department', 'ar_001': 'قسم الموارد البشرية والإدارة'},
}
# Expense categories the standard ones do not cover: code -> names, VAT by default.
CATEGORIES = {
    'FUEL': ({'en_US': 'Fuel', 'ar_001': 'الوقود'}, True),
    'PPE': ({'en_US': 'Site tools and PPE', 'ar_001': 'أدوات الموقع ومعدات الوقاية الشخصية'}, True),
    'VISA': ({'en_US': 'Visa and medical fees', 'ar_001': 'رسوم التأشيرات والفحوص الطبية'}, False),
    'TRAIN': ({'en_US': 'Training and certification', 'ar_001': 'التدريب والشهادات'}, True),
}
STANDARD = ('TRANS & ACC', 'FOOD', 'COMM', 'MIL')
MILEAGE_RATE = 0.75   # AED per km: the fictional company's car allowance
SITES = ('Palm Crest Villas', 'Marina Gate Residences', 'Harbour Logistics Warehouse', 'Al Qudra School', 'Crescent Tower')
CITIES = ('Abu Dhabi', 'Al Ain', 'Ras Al Khaimah', 'Fujairah')
# kind: (category code, VAT, (low, high) AED, descriptions). Salik: crossings; mileage: km; hotel: per night.
KINDS = {
    'fuel': ('FUEL', True, (90, 320), ('Fuel for site visits, {site}', 'Fuel top-up for the pick-up, {site}',
                                       'Fuel for the {city} supplier visit')),
    'mileage': ('MIL', False, (40, 190), ('Mileage: office to {site} and back, {km} km at AED 0.75',
                                          'Mileage: {site} to the municipality office, {km} km at AED 0.75')),
    'taxi': ('TRANS & ACC', False, (28, 110), ('Taxi to the {site} coordination meeting',
                                               "Taxi to the consultant's office for the design review",
                                               'Taxi from the metro station to {site}')),
    'parking': ('TRANS & ACC', False, (8, 60), ('Parking at the municipality permit office',
                                                "Parking at the client's head office", 'Parking at the civil defence office')),
    'salik': ('TRANS & ACC', False, (3, 14), ('Salik tolls for {site} visits, {n} crossings',)),
    'client_meal': ('FOOD', False, (160, 720), ("Lunch with the client's project team after the {site} progress meeting",
                                                'Dinner with the consultant after the {site} handover walk',
                                                'Lunch with the supplier during the {site} mock-up review')),
    'ppe': ('PPE', True, (45, 380), ('Safety boots and gloves for a new starter on {site}',
                                          'Hi-vis vests and hard hats for site visitors, {site}', 'First aid kit refill for {site}')),
    'tools': ('PPE', True, (60, 520), ('Drill bits and fixings for {site}', 'Measuring tape and spirit level for {site}',
                                            'Extension cables for the {site} site office')),
    'mobile': ('COMM', True, (75, 260), ('Mobile data top-up for site coordination', 'Monthly mobile plan, site line',
                                         'Data SIM for the site tablet')),
    'visa': ('VISA', False, (250, 1150), ('Medical fitness test for a visa renewal ({name})', 'Emirates ID renewal fee ({name})',
                                              'Visa renewal typing and stamping fees ({name})')),
    'training': ('TRAIN', True, (450, 2400), ('First aid at work course, {n} staff', 'Working at height refresher course',
                                                 'Scaffold inspection course fee', 'Fire warden training, {n} staff')),
    'hotel': ('TRANS & ACC', True, (380, 980), ('Hotel, {nights}: {city} site inspection',
                                                'Hotel, {nights}: {city} precast factory visit')),
}
# The expense account of each kind in the UAE chart of accounts (by code). The categories this phase adds carry theirs;
# a claim of a standard category whose default account differs is coded by the accountant when it is submitted.
ACCOUNTS = {'fuel': '423320', 'mileage': '423400', 'taxi': '422800', 'parking': '423300', 'salik': '423300',
            'client_meal': '422900', 'ppe': '400500', 'tools': '400500', 'mobile': '420800', 'visa': '411300',
            'training': '411600', 'hotel': '422700'}
CATEGORY_ACCOUNTS = {'FUEL': '423320', 'PPE': '400500', 'VISA': '411300', 'TRAIN': '411600'}
# What each department claims (kind: weight).
PROFILES = {
    'Plant': {'fuel': 4, 'salik': 3, 'tools': 3, 'ppe': 2, 'parking': 1, 'mobile': 1, 'hotel': 1, 'mileage': 1},
    'Site': {'mileage': 3, 'fuel': 2, 'salik': 2, 'parking': 1, 'client_meal': 1, 'ppe': 1, 'tools': 1, 'mobile': 1},
    'HSE': {'ppe': 4, 'training': 3, 'mileage': 2, 'salik': 1, 'parking': 1, 'mobile': 1, 'hotel': 1},
    'Projects': {'mileage': 3, 'salik': 3, 'parking': 2, 'taxi': 2, 'client_meal': 2, 'mobile': 1, 'hotel': 1, 'training': 1},
    'Commercial': {'client_meal': 3, 'taxi': 2, 'parking': 2, 'salik': 2, 'mileage': 2, 'hotel': 1, 'training': 1},
    'Procurement': {'mileage': 2, 'salik': 2, 'parking': 2, 'hotel': 2, 'fuel': 1, 'taxi': 1, 'client_meal': 1},
    'Finance': {'taxi': 2, 'parking': 2, 'training': 2, 'mobile': 1, 'client_meal': 1},
    'HR & Admin': {'visa': 6, 'training': 2, 'parking': 2, 'taxi': 1, 'mobile': 1},
}
# Company card: these kinds, for card holders (job titles), about half the time.
CARD_KINDS = ('fuel', 'hotel', 'training', 'visa', 'tools')
CARD_TITLES = ('Manager', 'Director', 'Public Relations', 'Senior Project Engineer')
# Claims per month: a year of growing site work, quieter in Ramadan and Eid (March 2026) and in the summer.
BASE_CLAIMS = 26
SEASON = {1: 0.8, 2: 0.9, 3: 0.7, 4: 0.95, 5: 1.0, 6: 0.85, 7: 0.75, 8: 0.7, 9: 1.05, 10: 1.15, 11: 1.1, 12: 0.75}
REFUSALS = ('Receipt missing: resubmit it with the tax invoice.',
            'Personal expense: not covered by the travel and expenses policy.',
            'Already reimbursed on an earlier claim.',
            'Book it on the project petty cash instead.')
# Only approvers who may refuse in the engine (the refusal form needs the Expenses Team Approver group) refuse claims.
REFUSAL_RATE = 0.2
CARD_RATE = 0.8
# The newest batches stop at these stages, so a demo always shows work waiting at every step.
CAPS = ('draft',) * 3 + ('submitted',) * 3 + ('approved',) * 3 + ('posted',) * 4
# Tables compared byte for byte: R44's protected tables, the existing claims and the accounting around them.
PROTECTED = ('res_users', 'res_company', 'res_partner', 'project_project', 'sale_order', 'sale_order_line', 'purchase_order',
             'purchase_order_line', 'stock_move', 'stock_move_line', 'stock_picking', 'jakh_project_control_entry',
             'jakh_project_party', 'jakh_project_party_member', 'jakh_implementation_import', 'jakh_data_import_job',
             'jakh_client_response', 'jakh_assurance_case', 'jakh_material_plan', 'jakh_material_plan_allocation',
             'jakh_material_batch_release', 'jakh_material_installation', 'jakh_material_installation_decision',
             'jakh_supplier_submission', 'jakh_supplier_submission_line', 'jakh_supplier_remittance')
ACCOUNTING = ('account_move', 'account_move_line', 'account_payment', 'account_partial_reconcile', 'account_full_reconcile',
              'account_analytic_line')
OTHERS = ('hr_expense', 'hr_employee', 'account_account', 'account_journal', 'account_tax', 'account_bank_statement_line',
          'ir_module_module')
# Columns a phase step may change on an existing row: posting ranks the employee's contact as a supplier; the settings
# page turns on the company's audit trail.
ALLOWED_COLUMNS = {'res_partner': ('supplier_rank', 'write_date', 'write_uid'),
                   'res_company': ('restrictive_audit_trail', 'expense_journal_id', 'write_date', 'write_uid')}


# ---------------------------------------------------------------------------------------------------------------------
# Fingerprints


def tables(env):
    """Every compared table that exists, with JAKH's Designer tables."""
    env.cr.execute(SQL("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
                       " AND (table_name = ANY(%s) OR table_name LIKE 'jakh_designer%%')",
                       list(PROTECTED + ACCOUNTING + OTHERS)))
    found = {name for name, in env.cr.fetchall()}
    env.cr.execute(SQL("SELECT table_name FROM information_schema.columns WHERE table_schema = 'public' AND column_name = 'id'"
                       " AND table_name = ANY(%s)", sorted(found)))
    return sorted(name for name, in env.cr.fetchall())


def fingerprint(env):
    """{table: {id: md5 of the whole row}}, and for the tables with allowed columns the md5 without them."""
    env.flush_all()
    rows, reduced = {}, {}
    for table in tables(env):
        env.cr.execute(SQL('SELECT id, md5(to_jsonb(t)::text) FROM %s t', SQL.identifier(table)))
        rows[table] = dict(env.cr.fetchall())
        if table in ALLOWED_COLUMNS:
            env.cr.execute(SQL('SELECT id, md5((to_jsonb(t) - %s::text[])::text) FROM %s t',
                               list(ALLOWED_COLUMNS[table]), SQL.identifier(table)))
            reduced[table] = dict(env.cr.fetchall())
    return {'rows': rows, 'reduced': reduced}


def compare(env, before, allowed_rows):
    """Changes since ``before``: {table: {'changed': ids, 'removed': ids, 'added': ids}} (empty tables omitted).
    A row of ``allowed_rows[table]`` may differ in its allowed columns only."""
    after = fingerprint(env)
    out = {}
    for table, old in before['rows'].items():
        new = after['rows'].get(table, {})
        changed = [ident for ident, digest in old.items() if ident in new and new[ident] != digest]
        if table in ALLOWED_COLUMNS:
            changed = [ident for ident in changed if ident not in allowed_rows.get(table, set())
                       or after['reduced'][table].get(ident) != before['reduced'][table].get(ident)]
        removed = [ident for ident in old if ident not in new]
        added = sorted(set(new) - set(old))
        if changed or removed or added:
            out[table] = {'changed': sorted(changed), 'removed': sorted(removed), 'added': added}
    return out


def mail_counts(env):
    env.flush_all()
    out = {}
    for table in ('mail_mail', 'mail_notification'):
        env.cr.execute(SQL('SELECT count(*), coalesce(max(id), 0) FROM %s', SQL.identifier(table)))
        out[table] = list(env.cr.fetchone())
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Settings, analytic accounts and categories


def demo_companies(env):
    """The demonstration's companies: those the platform owner works in."""
    return env.user.company_ids.sorted('id')


def internal_with_group(env, group):
    users = env['res.users'].with_context(active_test=False).search([('share', '=', False), ('active', '=', True)])
    return sorted(users.filtered(lambda user: group in user.all_group_ids).mapped('login'))


def ensure_settings(env, companies):
    """Analytic Accounting and each demo company's Restrictive Audit Trail, saved through the settings page when off."""
    group = env.ref(ANALYTIC_GROUP)
    internal = env.ref('base.group_user')
    Settings = env['res.config.settings']
    with_before = internal_with_group(env, group)
    analytic = {'group': ANALYTIC_GROUP, 'implied_by': 'base.group_user'}
    if group in internal.all_implied_ids:
        analytic['status'] = 'already on'
    else:
        Settings.create({'group_analytic_accounting': True}).execute()
        env.invalidate_all()
        analytic['status'] = 'ensured'
    with_after = internal_with_group(env, group)
    analytic.update({'internal_users_with_it_before': len(with_before), 'internal_users_with_it_after': len(with_after),
                     'users_gaining_it': len(set(with_after) - set(with_before))})
    menus = env['ir.ui.menu'].with_context(active_test=False, lang='en_US').search([('group_ids', 'in', group.ids)])
    analytic['menus_shown_by_it'] = sorted(menus.mapped('complete_name'))
    audit = {}
    for company in companies:
        if company.restrictive_audit_trail:
            audit[company.name] = 'already on'
            continue
        Settings.with_company(company).create({'restrictive_audit_trail': True}).execute()
        env.invalidate_all()
        if not company.restrictive_audit_trail:
            raise UserError('Expense history: the Restrictive Audit Trail of %s did not turn on; the transaction is refused.' % company.name)
        audit[company.name] = 'ensured'
    if group not in internal.all_implied_ids:
        raise UserError('Expense history: Analytic Accounting did not turn on; the transaction is refused.')
    return {'analytic_accounting': analytic, 'restrictive_audit_trail': audit}


def ensure_expense_journal(env, company):
    """The Expenses setting "Default Expense Journal", when empty, names the purchase journal the engine already falls
    back to: receipts keep going to the same journal, and an approver without accounting rights can approve (the
    fallback searches journals as the approver, which only accounting roles may read)."""
    if company.expense_journal_id:
        return {'journal': company.expense_journal_id.with_context(lang='en_US').name, 'status': 'already set'}
    journal = env['hr.expense'].with_company(company).new({'company_id': company.id})._get_default_journal()
    if not journal or journal.type != 'purchase':
        raise UserError('Expense history: %s has no purchase journal for expense receipts; nothing was changed.' % company.name)
    env['res.config.settings'].with_company(company).create({'expense_journal_id': journal.id}).execute()
    env.invalidate_all()
    if company.expense_journal_id != journal:
        raise UserError('Expense history: the default expense journal was not saved; the transaction is refused.')
    return {'journal': journal.with_context(lang='en_US').name, 'status': 'set to the journal already used'}


def named(record, field, names):
    """Give ``record.field`` its Arabic when it has none (English kept)."""
    if record.with_context(lang='ar_001')[field] == record.with_context(lang='en_US')[field] != names['ar_001']:
        record.update_field_translations(field, {'ar_001': names['ar_001']})
        return 1
    return 0


def department_accounts(env, company, departments):
    """{HR department name: analytic account} in the "Departments" plan (created when missing), Arabic added."""
    Plan, Account = env['account.analytic.plan'], env['account.analytic.account']
    plan = Plan.with_context(lang='en_US').search([('name', '=', PLAN['en_US'])], limit=1)
    created, translated = [], 0
    if not plan:
        plan = Plan.with_context(lang='en_US').create({'name': PLAN['en_US'], 'default_applicability': 'optional'})
        created.append(PLAN['en_US'])
    translated += named(plan, 'name', PLAN)
    found = {}
    for department in sorted(departments):
        names = DEPARTMENTS[department]
        account = Account.with_context(lang='en_US').search([('plan_id', '=', plan.id), ('name', '=', names['en_US']),
                                                             ('company_id', 'in', [company.id, False])], limit=1)
        if not account:
            account = Account.with_context(lang='en_US').create({'name': names['en_US'], 'plan_id': plan.id, 'company_id': company.id})
            created.append(names['en_US'])
        translated += named(account, 'name', names)
        found[department] = account
    projects = env['project.project'].with_context(active_test=False).search([('account_id', 'in', [a.id for a in found.values()])])
    if projects:
        raise UserError('Expense history: a department analytic account belongs to a project; nothing was changed.')
    return plan, found, {'plan': plan.with_context(lang='en_US').name, 'created': created, 'arabic_added': translated,
                         'accounts': {name: account.with_context(lang='en_US').name for name, account in found.items()}}


def vat_tax(env, company):
    tax = env['account.chart.template'].with_company(company).ref('uae_purchase_tax_5', raise_if_not_found=False)
    if not tax:
        tax = env['account.tax'].search([('company_id', '=', company.id), ('type_tax_use', '=', 'purchase'), ('name', '=', '5%'),
                                         ('amount_type', '=', 'percent'), ('amount', '=', 5)], limit=1)
    if not tax or tax.amount != 5 or tax.type_tax_use != 'purchase':
        raise UserError('Expense history: the UAE 5% purchase VAT is missing; nothing was changed.')
    return tax


def chart_accounts(env, company):
    """{code: expense account} of the company's chart for ACCOUNTS (codes the chart lacks are left out)."""
    codes = set(ACCOUNTS.values()) | set(CATEGORY_ACCOUNTS.values())
    accounts = env['account.account'].with_company(company).search([('code', 'in', sorted(codes)), ('company_ids', 'in', company.id),
                                                                     ('active', '=', True)])
    return {account.code: account for account in accounts if account.account_type in ('expense', 'expense_direct_cost')}


def categories(env, company, tax, chart):
    """{code: expense product}: the standard ones and the fictional ones this phase adds (company-specific, each with
    its expense account in the UAE chart)."""
    Product = env['product.product'].with_company(company)
    products = {}
    for code in STANDARD:
        product = Product.search([('default_code', '=', code), ('can_be_expensed', '=', True), ('company_id', 'in', [company.id, False])],
                                 limit=1)
        if not product:
            raise UserError('Expense history: the standard expense category %s is missing; nothing was changed.' % code)
        products[code] = product
    general = Product.search([('default_code', '=', 'EXP_GEN'), ('can_be_expensed', '=', True)], limit=1)
    created = []
    for code, (names, vat) in CATEGORIES.items():
        product = Product.search([('default_code', '=', code), ('can_be_expensed', '=', True), ('company_id', 'in', [company.id, False])],
                                 limit=1)
        if not product:
            product = Product.with_context(lang='en_US').create({
                'name': names['en_US'], 'default_code': code, 'type': 'service', 'can_be_expensed': True, 'purchase_ok': True,
                'sale_ok': False, 'standard_price': 0.0, 'list_price': 0.0, 'company_id': company.id,
                'categ_id': (general.categ_id or products['COMM'].categ_id).id,
                'supplier_taxes_id': [Command.set(tax.ids if vat else [])], 'taxes_id': [Command.clear()],
                'property_account_expense_id': chart[CATEGORY_ACCOUNTS[code]].id if CATEGORY_ACCOUNTS[code] in chart else False})
            product.product_tmpl_id.update_field_translations('name', {'ar_001': names['ar_001']})
            created.append(names['en_US'])
        products[code] = product
    for code, product in products.items():
        if 'reinvoice_policy' in product._fields and product.reinvoice_policy not in ('no', False) and code in CATEGORIES:
            raise UserError('Expense history: %s would re-invoice; nothing was changed.' % code)
    return products, {'created': created, 'used': sorted(products)}


# ---------------------------------------------------------------------------------------------------------------------
# People and the plan of claims


def approver_of(employee):
    """The expense approver R44's team phase set, else the manager's account; never the employee, a View-as account,
    a portal or an inactive account."""
    user = employee.expense_manager_id or employee.parent_id.user_id
    if not user or user == employee.user_id or user.jakh_view_as_demo or user.share or not user.active:
        return None
    return user


def claimants(env, company):
    """[(employee, approver, author)] of the company's fictional people who have an approver and a work contact.
    The author is the employee's own account (a named colleague), else the approver enters the claims for them."""
    Employee = env['hr.employee'].sudo()
    people = Employee.search([('company_id', '=', company.id), ('active', '=', True)], order='name, id')
    out, left_out = [], Counter()
    for employee in people:
        if employee.user_id and (employee.user_id._is_admin() or employee.user_id.jakh_view_as_demo or employee.user_id.share):
            left_out['administrator, View-as or portal account'] += 1
            continue
        approver = approver_of(employee)
        if not approver:
            left_out['no expense approver and no manager with an account'] += 1
            continue
        if not employee.work_contact_id or employee.department_id.name not in PROFILES:
            left_out['no work contact or department'] += 1
            continue
        own = employee.user_id
        # A read-only account (the internal auditor) cannot enter claims: its approver enters them, as for people
        # without a sign-in.
        author = own if own and not (own.jakh_access_managed and own.jakh_access_readonly) else approver
        out.append((employee.sudo(False), approver, author))
    return out, dict(left_out)


def working(day, step):
    """The ``step``-th UAE working day (Monday to Friday) after ``day``."""
    for _index in range(step):
        day += timedelta(days=1)
        while not is_working_day(day):
            day += timedelta(days=1)
    return day


def payment_run(day):
    """Reimbursements run on Tuesdays and Thursdays, two working days after posting at the earliest."""
    day = working(day, 2)
    while day.weekday() not in (1, 3) or not is_working_day(day):
        day += timedelta(days=1)
    return day


def lock_floor(company):
    """The latest lock date of the company (fiscal year, tax, purchase or hard lock): accounting stays after it."""
    dates = [company[name] for name in ('fiscalyear_lock_date', 'tax_lock_date', 'purchase_lock_date', 'hard_lock_date')
             if name in company._fields and company[name]]
    return max(dates) if dates else None


def window(today, floor):
    """(first day, months) of the history: twelve calendar months to today, after any lock date."""
    first = today.replace(day=1) - relativedelta(months=MONTHS - 1)
    if floor and floor >= first:
        first = floor + timedelta(days=1)
    months = []
    month = first.replace(day=1)
    while month <= today:
        months.append(month)
        month += relativedelta(months=1)
    require_covered(first, today)
    return first, months


def describe(rng, kind, employee, colleagues):
    code, vat, (low, high), texts = KINDS[kind]
    nights = rng.randint(1, 2)
    values = {'site': rng.choice(SITES), 'city': rng.choice(CITIES), 'n': rng.randint(2, 6),
              'nights': '1 night' if nights == 1 else '%d nights' % nights,
              'name': rng.choice(colleagues) if colleagues else employee.name.split()[0]}
    if kind == 'mileage':
        values['km'] = rng.randint(low, high)
        amount = round(values['km'] * MILEAGE_RATE, 2)
    elif kind == 'salik':
        crossings = rng.randint(low, high)
        peak = rng.randint(0, crossings)
        values['n'] = crossings
        amount = 6.0 * peak + 4.0 * (crossings - peak)
    elif kind == 'hotel':
        amount = float(rng.randint(low, high) * nights)
    else:
        amount = float(rng.randint(low, high)) + rng.choice((0.0, 0.0, 0.5, 0.25, 0.75))
    return code, vat, amount, rng.choice(texts).format(**values)


def plan(env, company, today, people):
    """The batches to create: [{'employee', 'approver', 'author', 'claims': [...], 'dates': {...}, 'stage'}], oldest first."""
    rng = random.Random(SEED)
    floor = lock_floor(company)
    first, months = window(today, floor)
    weights = []
    for employee, _approver, _author in people:
        title = employee.job_title or ''
        weights.append(1.4 if any(word in title for word in ('Manager', 'Director', 'Senior')) else
                       0.6 if employee.department_id.name == 'Finance' else 1.0)
    colleagues = [employee.name.split()[0] for employee, _a, _b in people]
    Wizard = env['hr.expense.refuse.wizard']
    refusers = {approver.id for _e, approver, _a in people if Wizard.with_user(approver).has_access('create')}
    existing = {(claim.employee_id.id, claim.product_id.default_code, claim.date, round(claim.total_amount_currency, 2))
                for claim in env['hr.expense'].sudo().search([('company_id', '=', company.id)])}
    batches = {}
    for index, month in enumerate(months):
        end = month + relativedelta(months=1) - timedelta(days=1)
        whole = [month + timedelta(days=offset) for offset in range((end - month).days + 1)]
        open_days = [day for day in whole if first <= day <= today and is_working_day(day)]
        if not open_days:
            continue
        share = len(open_days) / len([day for day in whole if is_working_day(day)])
        ramp = 0.9 + 0.25 * index / max(len(months) - 1, 1)
        count = max(4, round(BASE_CLAIMS * SEASON[month.month] * ramp * share))
        for _claim in range(count):
            slot = rng.choices(range(len(people)), weights)[0]
            employee, approver, author = people[slot]
            profile = PROFILES[employee.department_id.name]
            kind = rng.choices(list(profile), list(profile.values()))[0]
            day = rng.choice(open_days)
            for _attempt in range(20):
                code, vat, amount, text = describe(rng, kind, employee, [name for name in colleagues if name != employee.name.split()[0]])
                amount = round(amount * (0.95 + 0.1 * index / max(len(months) - 1, 1)), 2) if kind not in ('salik', 'mileage') else amount
                key = (employee.id, code, day, amount)
                if key not in existing:
                    existing.add(key)
                    break
            else:
                raise UserError('Expense history: could not plan a claim without a duplicate; nothing was changed.')
            card = any(word in (employee.job_title or '') for word in CARD_TITLES) and kind in CARD_KINDS and rng.random() < CARD_RATE
            batch = batches.setdefault((employee.id, month), {'employee': employee, 'approver': approver, 'author': author,
                                                              'month': month, 'claims': []})
            batch['claims'].append({'kind': kind, 'code': code, 'vat': vat, 'amount': amount, 'name': text, 'date': day,
                                    'card': card, 'refuse': rng.choice(REFUSALS) if approver.id in refusers and rng.random() < REFUSAL_RATE
                                    else None})

    def stage_of(batch):
        last = max(claim['date'] for claim in batch['claims'])
        submit = working(last, rng.randint(1, 3))
        approve = working(submit, rng.randint(1, 3))
        post = working(approve, rng.randint(1, 2))
        batch['dates'] = {'submitted': submit, 'approved': approve, 'posted': post, 'paid': payment_run(post)}
        stage = 'draft'
        for name in STAGES[1:]:
            if batch['dates'][name] <= today and (not floor or batch['dates'][name] > floor):
                stage = name
        batch['stage'] = stage

    def newest(rows):
        return sorted(rows, key=lambda batch: (max(claim['date'] for claim in batch['claims']), batch['employee'].id))

    for batch in newest(batches.values()):
        stage_of(batch)
    # Everyone who signs in has something waiting in My Expenses (its default filter hides paid and refused claims):
    # a named colleague without an open claim gets one in the last three working days of the history.
    waiting = {claim.employee_id.id for claim in env['hr.expense'].sudo().search(
        [('company_id', '=', company.id), ('state', 'not in', ('paid', 'refused'))])}
    waiting |= {batch['employee'].id for batch in batches.values() if batch['stage'] != 'paid'}
    recent = []
    day = today
    while len(recent) < 3 and day >= first:
        if is_working_day(day):
            recent.append(day)
        day -= timedelta(days=1)
    for employee, approver, author in people:
        if not recent or employee.id in waiting or author != employee.user_id:
            continue
        profile = PROFILES[employee.department_id.name]
        kind = rng.choices(list(profile), list(profile.values()))[0]
        day = rng.choice(recent)
        for _attempt in range(20):
            code, vat, amount, text = describe(rng, kind, employee, [name for name in colleagues if name != employee.name.split()[0]])
            if (employee.id, code, day, amount) not in existing:
                existing.add((employee.id, code, day, amount))
                break
        else:
            raise UserError('Expense history: could not plan a claim without a duplicate; nothing was changed.')
        month = day.replace(day=1)
        batch = batches.setdefault((employee.id, month), {'employee': employee, 'approver': approver, 'author': author,
                                                          'month': month, 'claims': []})
        batch['claims'].append({'kind': kind, 'code': code, 'vat': vat, 'amount': amount, 'name': text, 'date': day,
                                'card': False, 'refuse': None})
        stage_of(batch)
        if batch['stage'] == 'paid':
            batch['stage'] = 'posted'
    ordered = newest(batches.values())
    for batch, cap in zip(reversed(ordered), CAPS):
        if STAGES.index(batch['stage']) > STAGES.index(cap):
            batch['stage'] = cap
    for batch in ordered:
        reached = STAGES.index(batch['stage'])
        for claim in batch['claims']:
            if reached < STAGES.index('approved'):
                claim['refuse'] = None
            if reached < STAGES.index('posted') or claim['refuse']:
                claim['card'] = False    # the accountant posts a card payment with its approval batch
            if claim['card'] and floor and claim['date'] <= floor:
                claim['card'] = False
        if all(claim['refuse'] for claim in batch['claims']):
            batch['claims'][0]['refuse'] = None
    return ordered, first, months, floor


# ---------------------------------------------------------------------------------------------------------------------
# The lifecycle


def finance_of(env):
    """The named accountant, then the CFO: internal accounts with accounting and expense rights."""
    found = []
    for login in FINANCE:
        user = env['res.users'].sudo().search([('login', '=', login), ('share', '=', False)], limit=1)
        if user and not user.jakh_view_as_demo and user.has_group('account.group_account_user') \
                and user.has_group('hr_expense.group_hr_expense_user'):
            found.append(user.sudo(False))
    if not found or found[0].login != ACCOUNTANT:
        raise UserError('Expense history: the named accountant %s is missing; nothing was changed.' % ACCOUNTANT)
    return found


def finance_for(finance, employee):
    """Who handles this employee's claims in Finance: never the employee themselves."""
    user = next((user for user in finance if user != employee.user_id), None)
    if not user:
        raise UserError('Expense history: nobody in Finance may handle the claims of %s; nothing was changed.' % employee.name)
    return user


def bank_of(env, company):
    journal = env['account.journal'].search([('company_id', '=', company.id), ('type', '=', 'bank'), ('active', '=', True)],
                                            order='sequence, id', limit=1)
    method = journal.outbound_payment_method_line_ids.filtered(lambda line: line.payment_method_id.code == 'manual')[:1]
    if not journal or not method:
        raise UserError('Expense history: the bank journal with a manual outgoing payment is missing; nothing was changed.')
    return journal, method


def create_claims(env, company, batches, products, tax, accounts, method):
    for batch in batches:
        employee, author = batch['employee'], batch['author']
        account = accounts[employee.department_id.name]
        values = [{
            'name': claim['name'], 'employee_id': employee.id, 'product_id': products[claim['code']].id, 'quantity': 1,
            'total_amount_currency': claim['amount'], 'date': claim['date'], 'company_id': company.id,
            'tax_ids': [Command.set(tax.ids if claim['vat'] else [])],
            'payment_mode': 'company_account' if claim['card'] else 'own_account',
            'payment_method_line_id': method.id if claim['card'] else False,
            'analytic_distribution': {str(account.id): 100}} for claim in batch['claims']]
        records = env['hr.expense'].with_user(author).with_context(default_employee_id=employee.id).create(values)
        for claim, record in zip(batch['claims'], records):
            claim['record'] = record.sudo(False).with_env(env)
        batch['records'] = records.with_env(env)


def submit(batch, chart):
    claims = batch['records'].with_user(batch['author'])
    claims.action_submit()
    if set(claims.mapped('state')) != {'submitted'} or claims.manager_id != batch['approver']:
        raise UserError('Expense history: a claim of %s was not submitted to its approver; the transaction is refused.'
                        % batch['employee'].name)
    # Finance codes each submitted claim to its expense account (the accountant may edit submitted claims).
    for claim in batch['claims']:
        account = chart.get(ACCOUNTS[claim['kind']])
        if account and claim['record'].account_id != account:
            claim['record'].with_user(batch['finance']).write({'account_id': account.id})
            claim['coded'] = True


def approve(env, batch):
    manager = batch['approver']
    for claim in batch['claims']:
        if claim['refuse']:
            record = claim['record'].with_user(manager)
            record._check_can_refuse()
            env['hr.expense.refuse.wizard'].with_user(manager).create(
                {'reason': claim['refuse'], 'expense_ids': [Command.set(record.ids)]}).action_refuse()
    rest = batch['records'].filtered(lambda record: record.state == 'submitted').with_user(manager)
    if rest:
        action = rest.action_approve()
        if action:
            raise UserError('Expense history: approving %s asked about duplicates; the transaction is refused.' % batch['employee'].name)
    for claim in batch['claims']:
        wanted = 'refused' if claim['refuse'] else 'paid' if claim['card'] else 'approved'
        if claim['record'].state != wanted or (wanted != 'refused' and claim['record'].manager_id != manager):
            raise UserError('Expense history: a claim ended %s instead of %s; the transaction is refused.' % (claim['record'].state, wanted))


def post(batch):
    accountant = batch['finance']
    day = batch['dates']['posted']
    claims = batch['records'].filtered(lambda record: record.state in ('approved', 'paid'))
    receipts = claims.filtered(lambda record: record.payment_mode == 'own_account').account_move_id
    for receipt in receipts.with_user(accountant):
        # The bill date and the accounting date of the receipt, as the accountant enters them on its form (left alone,
        # the engine would move a past bill's accounting date to today to keep its numbering in order).
        receipt.write({'invoice_date': day, 'date': day})
        receipt.action_post()
        if receipt.state != 'posted' or receipt.date != day:
            raise UserError('Expense history: a receipt was not posted on %s (%s, %s); the transaction is refused.'
                            % (day, receipt.state, receipt.date))
    for record in claims.filtered(lambda record: record.payment_mode == 'company_account'):
        payment = record.account_move_id.origin_payment_id.with_user(accountant)
        payment.action_post()
        if record.account_move_id.state != 'posted' or record.account_move_id.date != record.date:
            raise UserError('Expense history: a company-card payment was not posted; the transaction is refused.')
    batch['receipts'] = receipts


def pay(env, batch, bank, method):
    accountant = batch['finance']
    day = batch['dates']['paid']
    for receipt in batch.get('receipts', env['account.move']):
        wizard = env['account.payment.register'].with_user(accountant).with_context(
            active_model='account.move', active_ids=receipt.ids, dont_redirect_to_payments=True).create(
            {'payment_date': day, 'journal_id': bank.id, 'payment_method_line_id': method.id})
        wizard.action_create_payments()
        if receipt.payment_state != 'paid' or set(receipt.expense_ids.mapped('state')) != {'paid'}:
            raise UserError('Expense history: a receipt was not reimbursed in full; the transaction is refused.')


def created_accounting(env, change, claims):
    """The accounting rows this phase created, each linked to its claims: {journal: counts}, ids; raises otherwise."""
    Move, Payment = env['account.move'].sudo(), env['account.payment'].sudo()
    moves = Move.browse(change.get('account_move', {}).get('added', []))
    payments = Payment.browse(change.get('account_payment', {}).get('added', []))
    receipts = claims.account_move_id
    paid_moves = payments.move_id
    stray = moves - receipts - paid_moves
    if stray:
        raise UserError('Expense history: journal entries not linked to the claims were created: %s' % stray.ids[:20])
    for payment in payments:
        # A company-card payment carries its claim; a reimbursement settles the claims' receipts.
        linked = payment.expense_ids <= claims if payment.expense_ids else (
            bool(payment.reconciled_bill_ids) and payment.reconciled_bill_ids <= receipts)
        if not linked:
            raise UserError('Expense history: a payment is not linked to the claims: %s' % payment.id)
    lines = env['account.move.line'].sudo().browse(change.get('account_move_line', {}).get('added', []))
    if lines.move_id - moves:
        raise UserError('Expense history: journal items were added to entries the phase did not create.')
    partials = env['account.partial.reconcile'].sudo().browse(change.get('account_partial_reconcile', {}).get('added', []))
    if (partials.debit_move_id | partials.credit_move_id) - lines:
        raise UserError('Expense history: a reconciliation touches journal items the phase did not create.')
    fulls = env['account.full.reconcile'].sudo().browse(change.get('account_full_reconcile', {}).get('added', []))
    if fulls.reconciled_line_ids - lines:
        raise UserError('Expense history: a full reconciliation touches journal items the phase did not create.')
    analytic = env['account.analytic.line'].sudo().browse(change.get('account_analytic_line', {}).get('added', []))
    if analytic.move_line_id - lines or len(analytic.move_line_id) != len(analytic):
        raise UserError('Expense history: analytic items not from the phase\'s journal items were created.')
    by_journal = defaultdict(lambda: {'moves': 0, 'posted': 0, 'draft': 0, 'lines': 0, 'payments': 0})
    for move in moves:
        row = by_journal[move.journal_id.with_context(lang='en_US').name]
        row['moves'] += 1
        row['posted' if move.state == 'posted' else 'draft'] += 1
        row['lines'] += len(move.line_ids)
    for payment in payments:
        by_journal[payment.journal_id.with_context(lang='en_US').name]['payments'] += 1
    return {'by_journal': dict(by_journal), 'moves': len(moves), 'lines': len(lines), 'payments': len(payments),
            'reconciliations': len(partials), 'analytic_lines': len(analytic),
            'receipts': len(receipts.filtered(lambda move: move.move_type == 'in_receipt')),
            'company_card_entries': len(receipts.filtered(lambda move: move.origin_payment_id))}, moves, payments


def summary(claims):
    """Counts by status and by month, and the totals."""
    by_status = Counter(claims.mapped('state'))
    by_month = defaultdict(Counter)
    for claim in claims:
        by_month[claim.date.strftime('%Y-%m')][claim.state] += 1
    own = claims.filtered(lambda claim: claim.payment_mode == 'own_account')
    card = claims - own
    return {'by_status': {state: by_status.get(state, 0) for state in STATUSES},
            'by_month': {month: dict(counts) for month, counts in sorted(by_month.items())},
            'claimed': round(sum(claims.mapped('total_amount')), 2),
            'vat': round(sum(claims.mapped('tax_amount')), 2),
            'posted_unpaid': round(sum(own.filtered(lambda claim: claim.state == 'posted').mapped('total_amount')), 2),
            'reimbursed': round(sum(own.filtered(lambda claim: claim.state == 'paid').mapped('total_amount')), 2),
            'company_card': round(sum(card.filtered(lambda claim: claim.state == 'paid').mapped('total_amount')), 2),
            'refused': round(sum(claims.filtered(lambda claim: claim.state == 'refused').mapped('total_amount')), 2),
            'company_card_claims': len(card), 'currency': claims[:1].currency_id.name or ''}


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    company = env['res.company'].browse(manifest['company_id'])
    if prior:
        result = json.loads(prior)
        claims = env['hr.expense'].sudo().browse(result['claim_ids']).exists()
        moves = env['account.move'].sudo().browse(result['move_ids']).exists()
        payments = env['account.payment'].sudo().browse(result['payment_ids']).exists()
        if (len(claims), len(moves), len(payments)) != (len(result['claim_ids']), len(result['move_ids']), len(result['payment_ids'])):
            raise UserError('Expense history: a recorded claim, entry or payment is missing; inspect rather than repeat.')
        return dict(result, already_present=True)
    if company.country_id.code != 'AE' or company.currency_id.name != 'AED':
        raise UserError('Expense history: the sales demo company is not a UAE company in AED; nothing was changed.')
    today = fields.Date.context_today(env.user)
    finance = finance_of(env)
    bank, method = bank_of(env, company)
    tax = vat_tax(env, company)
    companies = demo_companies(env)
    env.flush_all()
    before = fingerprint(env)
    mail_before = mail_counts(env)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}), \
            patch.object(type(env['hr.expense']), '_send_submitted_expenses_mail', lambda self: None):
        settings = ensure_settings(env, companies)
        settings['default_expense_journal'] = ensure_expense_journal(env, company)
        people, left_out = claimants(env, company)
        if not people:
            raise UserError('Expense history: no employee has an expense approver; nothing was changed.')
        batches, first, months, floor = plan(env, company, today, people)
        plan_obj, accounts, analytic = department_accounts(env, company, {employee.department_id.name for employee, _a, _b in people})
        chart = chart_accounts(env, company)
        products, made = categories(env, company, tax, chart)
        for batch in batches:
            batch['finance'] = finance_for(finance, batch['employee'])
        create_claims(env, company, batches, products, tax, accounts, method)
        steps = [(batch['dates'][stage], index, stage, batch) for index, batch in enumerate(batches)
                 for stage in STAGES[1:] if STAGES.index(stage) <= STAGES.index(batch['stage'])]
        for _day, _index, stage, batch in sorted(steps, key=lambda row: (row[0], STAGES.index(row[2]), row[1])):
            if stage == 'submitted':
                submit(batch, chart)
            elif stage == 'approved':
                approve(env, batch)
            elif stage == 'posted':
                post(batch)
            else:
                pay(env, batch, bank, method)
        env.flush_all()
        env.invalidate_all()
        claims = env['hr.expense'].sudo().browse([claim['record'].id for batch in batches for claim in batch['claims']])
        partners = set(claims.employee_id.work_contact_id.ids) | set(claims.employee_id.work_contact_id.commercial_partner_id.ids)
        change = compare(env, before, {'res_partner': partners, 'res_company': set(companies.ids)})
        accounting, moves, payments = created_accounting(env, change, claims)
        existing_unchanged = all(not change.get(table, {}).get('changed') and not change.get(table, {}).get('removed')
                                 for table in ACCOUNTING)
        if not existing_unchanged:
            raise UserError('Expense history: existing accounting rows changed: %s' % {
                table: change[table] for table in ACCOUNTING if table in change})
        expected_added = set(ACCOUNTING) | {'hr_expense'}
        other = {table: rows for table, rows in change.items()
                 if rows['changed'] or rows['removed'] or (rows['added'] and table not in expected_added)}
        if other:
            raise UserError('Expense history: something else changed; the transaction is refused: %s'
                            % {table: {kind: ids[:10] for kind, ids in rows.items() if ids} for table, rows in other.items()})
        if set(change.get('hr_expense', {}).get('added', [])) != set(claims.ids):
            raise UserError('Expense history: claims other than the planned ones were created; the transaction is refused.')
        if mail_counts(env) != mail_before:
            raise UserError('Expense history: the phase queued mail or notifications; the transaction is refused.')
        facts = summary(claims)
        missing = [state for state in STATUSES if not facts['by_status'][state]]
        if missing:
            raise UserError('Expense history: no claim reached these statuses: %s; the transaction is refused.' % missing)
        result = {
            'stage': FEATURE, 'company': company.name, 'today': str(today), 'first_day': str(first),
            'months': [month.strftime('%Y-%m') for month in months], 'lock_date': str(floor) if floor else None,
            'settings': settings, 'analytic': analytic, 'categories': made,
            'expense_accounts': {kind: '%s %s' % (code, chart[code].with_context(lang='en_US').name)
                                 for kind, code in ACCOUNTS.items() if code in chart},
            'coded_by_accountant': sum(1 for batch in batches for claim in batch['claims'] if claim.get('coded')),
            'claimants': len({employee.id for employee, _a, _b in people}), 'left_out': left_out,
            'approvers': sorted({approver.login for _e, approver, _a in people}),
            'finance': sorted({batch['finance'].login for batch in batches}),
            'bank_journal': bank.with_context(lang='en_US').name, 'batches': len(batches), 'claims': len(claims), **facts,
            'accounting_created': accounting,
            'claim_ids': claims.ids, 'move_ids': moves.ids, 'payment_ids': payments.ids,
            'existing_accounting_unchanged': True, 'project_control_unchanged': True,
            'accounting_and_project_facts_unchanged': False, 'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


# ---------------------------------------------------------------------------------------------------------------------
# Verification (read-only)


def check_claims(env, claims, recorded):
    """[problems] of the history: statuses against the journal entries, totals, analytic distribution, dates."""
    problems = []
    today = fields.Date.context_today(env.user)
    plan_accounts = env['account.analytic.account'].sudo().browse(
        [int(key) for claim in claims for key in (claim.analytic_distribution or {})]).exists()
    if plan_accounts.filtered(lambda account: account.with_context(lang='en_US').plan_id.name != PLAN['en_US']):
        problems.append('analytic accounts outside the Departments plan')
    if claims.filtered(lambda claim: not claim.analytic_distribution):
        problems.append('claims without analytic distribution')
    if claims.filtered(lambda claim: claim.date > today) or claims.filtered(lambda claim: not is_working_day(claim.date)):
        problems.append('claims dated after today or on a non-working day')
    if 'jakh_wbs_id' in claims._fields and claims.filtered('jakh_wbs_id'):
        problems.append('claims charged to a WBS line')
    coded = set(chart_accounts(env, claims[:1].company_id)) if claims else set()
    if claims.filtered(lambda claim: claim.state != 'draft' and coded and claim.account_id.code not in coded):
        problems.append('submitted claims not coded to their expense account')
    own = claims.filtered(lambda claim: claim.payment_mode == 'own_account')
    for claim in claims:
        move = claim.account_move_id
        state = claim.state
        if state in ('draft', 'submitted', 'refused') and move:
            problems.append('%s claim %s has a journal entry' % (state, claim.id))
        elif state == 'approved' and (not move or move.state != 'draft'):
            problems.append('approved claim %s without its draft receipt' % claim.id)
        elif state == 'posted' and (move.state != 'posted' or move.payment_state != 'not_paid'):
            problems.append('posted claim %s: receipt %s/%s' % (claim.id, move.state, move.payment_state))
        elif state == 'paid' and (move.state != 'posted' or (claim.payment_mode == 'own_account' and move.payment_state != 'paid')):
            problems.append('paid claim %s: entry %s/%s' % (claim.id, move.state, move.payment_state))
        if move.state == 'posted' and move.line_ids.filtered(lambda line: line.expense_id == claim and line.display_type == 'product'
                                                            and line.analytic_distribution != claim.analytic_distribution):
            problems.append('posted claim %s lost its analytic distribution' % claim.id)
        if claim.state == 'refused' and not claim.message_ids.filtered(lambda message: 'refused' in (message.body or '').lower()
                                                                       or any(reason in (message.body or '') for reason in REFUSALS)):
            problems.append('refused claim %s without its reason' % claim.id)
    receipts = own.account_move_id
    for receipt in receipts:
        if receipt.currency_id.compare_amounts(receipt.amount_total, sum(receipt.expense_ids.mapped('total_amount'))) != 0:
            problems.append('receipt %s does not balance with its claims' % receipt.id)
    paid = receipts.filtered(lambda move: move.payment_state == 'paid')
    payments = paid._get_reconciled_payments() if paid else env['account.payment']
    if paid and paid[0].currency_id.compare_amounts(sum(payments.mapped('amount')), sum(paid.mapped('amount_total'))) != 0:
        problems.append('reimbursements do not equal the paid receipts')
    if paid.filtered(lambda move: not move.company_id.currency_id.is_zero(move.amount_residual)):
        problems.append('paid receipts with an amount still due')
    card = claims - own
    for claim in card.filtered(lambda row: row.state == 'paid'):
        move = claim.account_move_id
        if move.state != 'posted' or move.currency_id.compare_amounts(move.amount_total, claim.total_amount) != 0:
            problems.append('company-card claim %s does not balance' % claim.id)
    posted_lines = (receipts | card.account_move_id).filtered(lambda move: move.state == 'posted').line_ids.filtered('expense_id')
    analytic = env['account.analytic.line'].sudo().search_count([('move_line_id', 'in', posted_lines.filtered('analytic_distribution').ids)])
    if analytic < len(posted_lines.filtered(lambda line: line.analytic_distribution and line.display_type == 'product')):
        problems.append('posted expense lines without analytic items')
    lock = lock_floor(claims[:1].company_id) if claims else None
    entries = (receipts | card.account_move_id | payments.move_id).filtered(lambda move: move.state == 'posted')
    if lock and entries.filtered(lambda move: move.date <= lock):
        problems.append('entries on or before the lock date %s' % lock)
    if entries.filtered(lambda move: move.date > today):
        problems.append('entries dated after today')
    return problems, {'receipts': len(receipts), 'paid_receipts': len(paid), 'reimbursements': len(payments),
                      'company_card_entries': len(card.account_move_id), 'analytic_items': analytic}


def row_counts(env):
    env.flush_all()
    out = {}
    for table in ('hr_expense', 'account_move', 'account_move_line', 'account_payment', 'account_analytic_line', 'mail_message',
                  'jakh_project_control_entry'):
        env.cr.execute(SQL('SELECT count(*) FROM %s', SQL.identifier(table)))
        out[table] = env.cr.fetchone()[0]
    return out


def verify(env):
    """Read-only: twelve months of claims at every status, entries and reimbursements balancing their claims, analytic
    distribution set, settings on, nothing on View-as accounts or in project control, and a replay that changes
    nothing. The caller rolls back."""
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if not prior:
        raise UserError('Expense history: the phase has not been applied; verification never applies it.')
    recorded = json.loads(prior)
    company = env['res.company'].browse(manifest['company_id'])
    claims = env['hr.expense'].sudo().browse(recorded['claim_ids']).exists()
    if len(claims) != len(recorded['claim_ids']) or claims.company_id != company:
        raise UserError('Expense history: recorded claims are missing or outside %s.' % company.name)
    months = sorted({claim.date.strftime('%Y-%m') for claim in claims})
    if months != recorded['months']:
        raise UserError('Expense history: the claims cover %s, not the recorded %s.' % (months, recorded['months']))
    facts = summary(claims)
    missing = [state for state in STATUSES if not facts['by_status'][state]]
    if missing:
        raise UserError('Expense history: no claim at these statuses: %s' % missing)
    problems, entries = check_claims(env, claims, recorded)
    if problems:
        raise UserError('Expense history: %s' % problems[:20])
    group = env.ref(ANALYTIC_GROUP)
    if group not in env.ref('base.group_user').all_implied_ids:
        raise UserError('Expense history: Analytic Accounting is off.')
    audit_off = demo_companies(env).filtered(lambda row: not row.restrictive_audit_trail)
    if audit_off:
        raise UserError('Expense history: the Restrictive Audit Trail is off for %s.' % audit_off.mapped('name'))
    people = claims.employee_id.user_id | claims.manager_id | claims.create_uid | claims.account_move_id.create_uid
    if people.filtered('jakh_view_as_demo') or claims.employee_id.filtered(lambda employee: employee.user_id.jakh_view_as_demo):
        raise UserError('Expense history: a claim, approval or entry sits with a View-as account.')
    lines = claims.account_move_id.line_ids
    control = env['jakh.project.control.entry'].sudo().search_count(
        [('source_model', '=', 'account.move.line'), ('source_id', 'in', lines.ids)]) if 'jakh.project.control.entry' in env else 0
    if control:
        raise UserError('Expense history: project control has %d entries from the claims.' % control)
    moves = env['account.move'].sudo().browse(recorded['move_ids']).exists()
    payments = env['account.payment'].sudo().browse(recorded['payment_ids']).exists()
    if len(moves) != len(recorded['move_ids']) or len(payments) != len(recorded['payment_ids']):
        raise UserError('Expense history: recorded entries or payments are missing.')
    counts = row_counts(env)
    replay = run(env)
    if replay.get('already_present') is not True or row_counts(env) != counts:
        raise UserError('Expense history: the replay must change nothing.')
    return {'stage': FEATURE + '-verification', 'company': company.name, 'months': months, 'claims': len(claims),
            'by_status': facts['by_status'], 'by_month': facts['by_month'], 'claimed': facts['claimed'],
            'reimbursed': facts['reimbursed'], 'posted_unpaid': facts['posted_unpaid'], 'company_card': facts['company_card'],
            'entries': entries, 'analytic_accounting': True, 'restrictive_audit_trail': sorted(demo_companies(env).mapped('name')),
            'view_as_accounts_used': 0, 'project_control_entries_from_claims': 0, 'totals_balance': True,
            'read_only_transaction': True, 'new_rows_created': sum(row_counts(env).values()) - sum(counts.values())}
