"""My team: managers see their people (release R44, 18 November 2026).

The owner asked where a manager in Sandstone sees the people under them: their contracts, time off, expenses,
history, devices and assets. jakh_resources adds the "My team" page (the "My team" tile in a manager's role
centre) and an Expenses smart button on the employee form. In the demonstration data:

- View as opens each designation's named colleague (staff.<designation>, recorded by R44's View-as phase in
  jakh_branding.view_as_colleagues), but the fictional employees were still linked to the old View-as accounts
  (view-as.<designation>): the colleague had no employee record, no team and no time off of their own. Each
  employee of the sales demo company linked to a View-as account is linked to that designation's named colleague
  (same designation), and the employee-level approvers naming a View-as account (time off, expense and attendance
  approver) name the colleague instead. The engine then gives the colleague the Time Off Responsible group (and the
  attendance officer group for attendance approvers) and takes it from the View-as account when it approves nobody
  any more, exactly as when HR changes an approver: the approval moves, nobody gains access the View-as account did
  not have.
- The site, plant and HSE heads (Bilal Chaudhry, Samir Khoury, Grace Thomas) report to the Operations Director, so
  the director's team has a second level; the director approves their time off and expenses when they had no
  approver. Team members whose manager has an account and who had no expense approver get their manager.
- Personal devices, fictional: laptops, phones, site tablets and two-way radios issued to the people of the company,
  in a category of their own marked "Personal devices", which the plant role centre does not count as plant.
- Expense claims in every manager's team at different stages: draft, submitted (waiting for the manager), approved by
  the manager and refused by the manager with a reason. Never posted or paid: an approved claim here has no journal
  entry (the engine's draft entry is not created), so accounting is untouched.
- Site safety certificates (some expiring soon, one expired), language skills and resume lines (the current role
  and an earlier one at a fictional firm).

As the platform owner (never superuser), demonstration database and sales-demo company only, offline, no mail.
Accounting and project-control facts are compared before and after and must be unchanged. Default rolls back.
Recorded in jakh.sales_demo.r44_team.v1; a replay finds it and changes nothing. verify() is read-only: each manager
position's named colleague opens My team in English and Arabic, with people and data, read with that user's own
access, and every record it returns is one that user may read.
"""
from datetime import timedelta
import json
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.r44_team.v1'
FEATURE = 'team'
COLLEAGUES = 'jakh_branding.view_as_colleagues'
VIEW_AS_LOGIN = 'view-as.'
STAFF_LOGIN = 'staff.'
LANGUAGES = ('en_US', 'ar_001')
# R44's expense history phase (scripts/demo_r44_expenses.py) runs after this one and posts and pays its own claims;
# they are checked by its verification, not here.
EXPENSE_HISTORY = 'jakh.sales_demo.r44_expenses.v1'
# Employee-level approvers (res.users) that move from a View-as account to its colleague.
APPROVERS = ('leave_manager_id', 'expense_manager_id', 'attendance_manager_id')
# Manager positions whose colleague must see a team with data (the brief's list).
MANAGER_POSITIONS = ('director', 'cfo', 'commercial_manager', 'hr_manager', 'purchase_manager', 'quality_hse', 'plant_manager')
DIRECTOR = 'director'
# Heads who report to the Operations Director: the second level of the director's team.
HEADS = ('Bilal Chaudhry', 'Samir Khoury', 'Grace Thomas')
DEVICE_CATEGORY = {'en_US': 'IT and communication devices', 'ar_001': 'أجهزة تقنية المعلومات والاتصالات'}
# kind: (English name, Arabic name, tag prefix, model description)
DEVICES = {
    'laptop': ('Laptop', 'حاسوب محمول', 'LT', '14-inch business laptop'),
    'phone': ('Mobile phone', 'هاتف متحرك', 'PH', 'Company smartphone'),
    'tablet': ('Site tablet', 'جهاز لوحي للموقع', 'TB', 'Rugged 10-inch site tablet'),
    'radio': ('Two-way radio', 'جهاز لاسلكي', 'RD', 'UHF handheld radio'),
}
OFFICE_DEPARTMENTS = ('Projects', 'Commercial', 'Finance', 'Procurement', 'HR & Admin')
LEADS = ('Manager', 'Director')
# Expense claims: (description, product code, amount AED, days ago).
CLAIMS = (
    ('Taxi to the Marina Gate site coordination meeting', 'TRANS & ACC', 85.0, 4),
    ('Team lunch after the Palm Crest villa slab pour', 'FOOD', 240.0, 12),
    ('Mobile data top-up for site coordination', 'COMM', 120.0, 2),
    ('Printing of Harbour Logistics shop drawings', 'EXP_GEN', 310.0, 18),
    ('Parking at the municipality permit office', 'TRANS & ACC', 40.0, 6),
    ('Hotel night for the Abu Dhabi supplier visit', 'TRANS & ACC', 450.0, 25),
    ('Safety boots replacement for a site visit', 'EXP_GEN', 180.0, 9),
    ('Coffee and water for the Palm Crest handover walk', 'FOOD', 65.0, 15),
)
# The stage each manager's claims reach, in order: one each, so every manager has one waiting.
STAGES = ('submitted', 'approved', 'draft', 'refused')
REFUSAL = 'Not reimbursable: book it on the project petty cash instead.'
CERTIFICATE_TYPE = {'en_US': 'Site safety certificates', 'ar_001': 'شهادات السلامة في الموقع'}
CERTIFIED = {'en_US': 'Certified', 'ar_001': 'معتمد'}
CERTIFICATES = (
    ({'en_US': 'First aid at work', 'ar_001': 'الإسعافات الأولية في العمل'}, 3),
    ({'en_US': 'Working at height', 'ar_001': 'العمل على المرتفعات'}, 2),
    ({'en_US': 'Fire warden', 'ar_001': 'مراقب الحريق'}, 2),
    ({'en_US': 'Confined space entry', 'ar_001': 'دخول الأماكن المحصورة'}, 2),
    ({'en_US': 'Lifting supervisor', 'ar_001': 'مشرف عمليات الرفع'}, 3),
)
SITE_DEPARTMENTS = ('Site', 'Plant', 'HSE')
# Fictional earlier employers, named like every other contact of the demonstration (R45: no "(Demo)" suffix).
EARLIER_FIRMS = ('Dunebridge Construction', 'Saltmarsh Engineering', 'Coralline Building Works', 'Sandpiper Facilities')


def view_as_accounts(env):
    """{designation code: View-as account} (internal View-as accounts only)."""
    users = env['res.users'].sudo().with_context(active_test=False).search(
        [('jakh_view_as_demo', '=', True), ('share', '=', False), ('login', '=like', VIEW_AS_LOGIN + '%')])
    return {user.login[len(VIEW_AS_LOGIN):]: user for user in users}


def colleagues_of(env):
    """{designation code: named colleague}: the colleagues R44's View-as phase recorded, else the plain staff.<code>
    account R43 made (checked as View as checks it). Raises when a recorded colleague is not that plain account."""
    from demo_view_as_dashboards import colleague_for
    params = env['ir.config_parameter'].sudo()
    recorded = json.loads(params.get_str(COLLEAGUES) or '{}')
    Users = env['res.users'].sudo().with_context(active_test=False)
    found = {}
    for preset in env['jakh.access.preset'].sudo().search([]):
        user = Users.browse(recorded[preset.code]).exists() if preset.code in recorded else colleague_for(env, preset)
        if not user:
            continue
        if user.login != STAFF_LOGIN + preset.code or user.jakh_view_as_demo or user.share or user.jakh_access_preset_id != preset:
            raise UserError('My team: the colleague for %s is not the plain named account; nothing was changed.' % preset.code)
        found[preset.code] = user
    return found


def company_employees(env, company):
    return env['hr.employee'].sudo().with_context(active_test=False).search([('company_id', '=', company.id)], order='name, id')


def people_of(env, company):
    """The company's active fictional people: never an administrator's own employee record."""
    return company_employees(env, company).filtered(lambda row: row.active and not (row.user_id and row.user_id._is_admin()))


def quiet(records):
    return records.with_context(tracking_disable=True, mail_notrack=True, mail_create_nolog=True, mail_auto_subscribe_no_notify=True)


def relink(env, company, personas, colleagues):
    """Employees linked to a View-as account are linked to that designation's colleague: {employee name: login}."""
    by_persona = {user.id: code for code, user in personas.items()}
    moved = {}
    for employee in company_employees(env, company).filtered(lambda row: row.user_id.id in by_persona).sorted(key=lambda row: row.user_id.login != VIEW_AS_LOGIN + row.user_id.jakh_access_preset_id.code):
        code = by_persona[employee.user_id.id]
        colleague = colleagues.get(code) or colleagues.get(employee.user_id.jakh_access_preset_id.code)
        if not colleague:
            continue
        if company_employees(env, company).filtered(lambda row: row.user_id == colleague):
            # A retired alias can refer to a second fictional employee. Preserve
            # both employees; detach only that old shared View-as login. Never
            # merge people or replace the canonical employee's named account.
            persona = employee.user_id
            if (code != persona.jakh_access_preset_id.code and persona.jakh_view_as_demo
                    and persona.login == VIEW_AS_LOGIN + code):
                quiet(employee).write({'user_id': False})
                moved[employee.name] = False
                continue
            raise UserError('My team: %s already has an employee in %s; nothing was changed.' % (colleague.login, company.name))
        quiet(employee).write({'user_id': colleague.id})
        moved[employee.name] = colleague.login
    return moved


def approvers(env, company, personas, colleagues):
    """Approver fields naming a View-as account name its colleague: {field: count}."""
    to_colleague = {user.id: colleagues.get(code) or colleagues[user.jakh_access_preset_id.code]
                    for code, user in personas.items() if code in colleagues or user.jakh_access_preset_id.code in colleagues}
    Employee = env['hr.employee']
    moved = {}
    for field in APPROVERS:
        if field not in Employee._fields:
            continue
        rows = company_employees(env, company).filtered(lambda row: row[field].id in to_colleague)
        for persona_id in set(rows.mapped(field + '.id')):
            quiet(rows.filtered(lambda row: row[field].id == persona_id)).write({field: to_colleague[persona_id].id})
        moved[field] = len(rows)
    return moved


def structure(env, company, colleagues):
    """The site, plant and HSE heads report to the Operations Director, who approves their time off and expenses when
    nobody did; team members whose manager has an account and who had no expense approver get their manager."""
    director = colleagues.get(DIRECTOR)
    employees = company_employees(env, company)
    head_of = director and employees.filtered(lambda row: row.user_id == director)[:1]
    heads = employees.filtered(lambda row: row.name in HEADS and not row.parent_id and row != head_of) if head_of else employees.browse()
    if heads:
        quiet(heads).write({'parent_id': head_of.id})
        for field in ('leave_manager_id', 'expense_manager_id'):
            empty = heads.filtered(lambda row: not row[field])
            if empty:
                quiet(empty).write({field: director.id})
    approver = employees.filtered(lambda row: not row.expense_manager_id and row.parent_id.user_id and row.parent_id.user_id != row.user_id)
    for manager in approver.mapped('parent_id.user_id'):
        quiet(approver.filtered(lambda row: row.parent_id.user_id == manager)).write({'expense_manager_id': manager.id})
    return {'heads_reporting_to_director': sorted(heads.mapped('name')), 'expense_approvers_set': len(approver)}


def translate(record, field, names):
    record.with_context(lang='en_US').write({field: names['en_US']})
    record.update_field_translations(field, {'ar_001': names['ar_001']})


def devices(env, company):
    """Personal devices issued to the company's people, in a "Personal devices" category: {kind: count}."""
    Category = env['maintenance.equipment.category'].sudo()
    category = Category.search([('company_id', '=', company.id), ('jakh_device', '=', True)], limit=1)
    if not category:
        category = Category.create({'name': DEVICE_CATEGORY['en_US'], 'company_id': company.id, 'jakh_device': True,
                                    'technician_user_id': False})
        translate(category, 'name', DEVICE_CATEGORY)
    today = fields.Date.context_today(env['res.users'])
    Equipment = env['maintenance.equipment'].sudo()
    numbers = {kind: 2000 for kind in DEVICES}
    issued = {kind: 0 for kind in DEVICES}
    people = people_of(env, company)
    for index, employee in enumerate(people):
        department = employee.department_id.name or ''
        title = employee.job_title or ''
        leads = any(word in title for word in LEADS) or bool(people.filtered(lambda row: row.parent_id == employee))
        if department in OFFICE_DEPARTMENTS or leads:
            kinds = ('laptop', 'phone') if leads else ('laptop',)    # office staff; managers also carry a phone
        elif 'Supervisor' in title:
            kinds = ('tablet', 'radio')                              # site supervisors
        elif any(word in title for word in ('Engineer', 'Surveyor')):
            kinds = ('tablet',)
        else:
            kinds = ('radio',)                                       # foremen, operators, drivers, HSE officers
        for kind in kinds:
            numbers[kind] += 1
            english, arabic, tag, model = DEVICES[kind]
            item = Equipment.create({
                'name': '%s %s-%d' % (english, tag, numbers[kind]), 'category_id': category.id, 'company_id': company.id,
                'equipment_assign_to': 'employee', 'employee_id': employee.id, 'model': model,
                'serial_no': 'SCL-%s-%d' % (tag, numbers[kind]), 'technician_user_id': False, 'owner_user_id': False,
                'assign_date': today - timedelta(days=30 + (index * 37) % 640)})
            item.update_field_translations('name', {'ar_001': '%s %s-%d' % (arabic, tag, numbers[kind])})
            issued[kind] += 1
    return {'category': category.name, **issued}


def expense_claims(env, company, colleagues):
    """Claims in every manager's team at different stages, never posted: {stage: count}."""
    Employee = env['hr.employee'].sudo()
    products = {product.default_code: product for product in env['product.product'].sudo().search([('can_be_expensed', '=', True)])}
    if not all(code in products for _name, code, _amount, _days in CLAIMS):
        raise UserError('My team: the standard expense categories are missing; nothing was changed.')
    hr = colleagues.get('hr_manager')
    today = fields.Date.context_today(env['res.users'])
    stages = {stage: 0 for stage in STAGES}
    claim_index = 0
    for code in sorted(colleagues):
        manager = colleagues[code]
        head = Employee.search([('company_id', '=', company.id), ('user_id', '=', manager.id)], limit=1)
        team = Employee.search([('company_id', '=', company.id), ('parent_id', '=', head.id), ('expense_manager_id', '=', manager.id)],
                               order='name, id', limit=len(STAGES)) if head else Employee.browse()
        for stage, employee in zip(STAGES, team):
            name, product, amount, days = CLAIMS[claim_index % len(CLAIMS)]
            claim_index += 1
            author = employee.user_id or hr or manager
            claim = quiet(env['hr.expense'].with_user(author).sudo()).create({
                'name': name, 'employee_id': employee.id, 'product_id': products[product].id, 'quantity': 1,
                'total_amount_currency': amount, 'date': today - timedelta(days=days), 'payment_mode': 'own_account',
                'company_id': company.id})
            if stage != 'draft':
                claim.with_user(author).sudo().action_submit()
                if claim.state != 'submitted' or claim.manager_id != manager:
                    raise UserError('My team: a claim was not submitted to its manager; the transaction is refused.')
            if stage == 'approved':
                claim.with_user(manager).sudo()._do_approve()
            elif stage == 'refused':
                claim.with_user(manager).sudo()._do_refuse(REFUSAL)
            if claim.state != stage or claim.account_move_id:
                raise UserError('My team: a claim ended %s instead of %s; the transaction is refused.' % (claim.state, stage))
            stages[stage] += 1
    return stages


def skills(env, company):
    """Site safety certificates for site, plant and HSE people, languages and resume lines for everyone."""
    Type = env['hr.skill.type'].sudo()
    kind = Type.search([('name', '=', CERTIFICATE_TYPE['en_US']), ('is_certification', '=', True)], limit=1)
    if not kind:
        kind = Type.create({'name': CERTIFICATE_TYPE['en_US'], 'is_certification': True,
                            'skill_level_ids': [(0, 0, {'name': CERTIFIED['en_US'], 'level_progress': 100, 'default_level': True})],
                            'skill_ids': [(0, 0, {'name': names['en_US']}) for names, _years in CERTIFICATES]})
        translate(kind, 'name', CERTIFICATE_TYPE)
        for skill, (names, _years) in zip(kind.skill_ids.sorted('id'), CERTIFICATES):
            skill.update_field_translations('name', {'ar_001': names['ar_001']})
    level = kind.skill_level_ids[:1]
    years = dict((names['en_US'], valid) for names, valid in CERTIFICATES)
    languages = Type.search([('skill_ids.name', '=', 'English'), ('skill_level_ids.name', '=', 'C1')], limit=1)
    language = {skill.name: skill for skill in languages.skill_ids}
    grade = {level_row.name: level_row for level_row in languages.skill_level_ids}
    LineType = env['hr.resume.line.type'].sudo()
    experience = LineType.search([('name', 'in', ['Experience', 'Other Experience'])], limit=1)
    today = fields.Date.context_today(env['res.users'])
    Skill, Line = env['hr.employee.skill'].sudo(), env['hr.resume.line'].sudo()
    counts = {'certificates': 0, 'expiring': 0, 'expired': 0, 'languages': 0, 'resume_lines': 0}
    people = people_of(env, company)
    for index, employee in enumerate(people):
        department = employee.department_id.name or ''
        if department in SITE_DEPARTMENTS:
            for offset, skill in enumerate(kind.skill_ids.sorted('id')[index % 3:index % 3 + 2]):
                start = today - timedelta(days=120 + (index * 53 + offset * 97) % 480)
                end = start + timedelta(days=365 * years[skill.with_context(lang='en_US').name])
                if index % 9 == 0 and offset == 0:
                    end = today + timedelta(days=12 + index % 10)   # renewal due soon
                elif index % 11 == 5 and offset == 1:
                    end = today - timedelta(days=20)                 # lapsed
                Skill.create({'employee_id': employee.id, 'skill_type_id': kind.id, 'skill_id': skill.id, 'skill_level_id': level.id,
                              'valid_from': start, 'valid_to': end})
                counts['certificates'] += 1
                counts['expiring'] += int(today <= end <= today + timedelta(days=30))
                counts['expired'] += int(end < today)
        elif languages and 'English' in language:
            for skill_name, level_name in (('English', ('C1', 'C2', 'B2')[index % 3]), ('Arabic', ('B1', 'C2', 'A2', 'B2')[index % 4])):
                if skill_name in language and level_name in grade:
                    Skill.create({'employee_id': employee.id, 'skill_type_id': languages.id, 'skill_id': language[skill_name].id,
                                  'skill_level_id': grade[level_name].id})
                    counts['languages'] += 1
        hired = employee.sudo().version_id.contract_date_start or employee.sudo().first_contract_date or today - timedelta(days=700)
        title = employee.job_title or employee.job_id.name or 'Staff'
        Line.create({'employee_id': employee.id, 'name': '%s, %s' % (title, company.name), 'date_start': hired,
                     'line_type_id': experience.id or False})
        Line.create({'employee_id': employee.id, 'name': '%s, %s' % (title, EARLIER_FIRMS[index % len(EARLIER_FIRMS)]),
                     'date_start': hired - timedelta(days=365 * (2 + index % 4)), 'date_end': hired - timedelta(days=15),
                     'line_type_id': experience.id or False})
        counts['resume_lines'] += 2
    return counts


def plant_kpi(env, company, colleagues):
    """The plant role centre's "Plant and equipment" figure, as the plant manager's colleague reads it."""
    user = colleagues.get('plant_manager')
    if not user:
        return None
    env.invalidate_all()
    centre = env['jakh.dashboard'].with_user(user).with_context(allowed_company_ids=[company.id])._jakh_role_centre_plant('month')
    return next((kpi['value'] for kpi in centre['kpis'] if kpi and kpi['key'] == 'equipment'), None)


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    company = env['res.company'].browse(manifest['company_id'])
    if prior:
        result = json.loads(prior)
        linked = {employee.name: employee.user_id.login for employee in company_employees(env, company)
                  if employee.name in result['relinked']}
        if linked != result['relinked']:
            raise UserError('My team: the employees linked to the named colleagues changed; inspect rather than repeat.')
        return dict(result, already_present=True)
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}), \
            patch.object(type(env['hr.expense']), '_create_move', lambda self: None), \
            patch.object(type(env['hr.expense']), '_send_submitted_expenses_mail', lambda self: None):
        personas = view_as_accounts(env)
        colleagues = colleagues_of(env)
        plant_before = plant_kpi(env, company, colleagues)
        groups_before = {user.login: set(user.all_group_ids.ids) for user in list(personas.values()) + list(colleagues.values())}
        moved = relink(env, company, personas, colleagues)
        approvals = approvers(env, company, personas, colleagues)
        org = structure(env, company, colleagues)
        issued = devices(env, company)
        stages = expense_claims(env, company, colleagues)
        profile = skills(env, company)
        env.flush_all()
        # The approval moved, nobody gained access: a colleague gains only groups its View-as account had before.
        for code, colleague in colleagues.items():
            gained = set(colleague.all_group_ids.ids) - groups_before[colleague.login]
            persona = personas.get(code)
            if gained - (groups_before[persona.login] if persona else set()):
                raise UserError('My team: %s would gain access its View-as account did not have; the transaction is refused.' % colleague.login)
        plant_after = plant_kpi(env, company, colleagues)
        if plant_after != plant_before:
            raise UserError('My team: personal devices changed the plant and equipment figure; the transaction is refused.')
        ViewAs = env['jakh.view.as']
        for preset in env['jakh.access.preset'].sudo().search([('available', '=', True)]):
            if preset.code in colleagues and ViewAs._prepared_user(preset) != colleagues[preset.code]:
                raise UserError('My team: View as no longer opens the named colleague for %s; the transaction is refused.' % preset.code)
        if financial_baseline(env) != before:
            raise UserError('My team: accounting or project-control facts changed; the transaction is refused.')
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('My team: the phase queued mail; the transaction is refused.')
        result = {'stage': FEATURE, 'company': company.name, 'relinked': moved, 'approvers_moved': approvals, **org,
                  'devices': issued, 'expense_claims': stages, 'skills': profile,
                  'plant_and_equipment': {'before': plant_before, 'after': plant_after},
                  'accounting_and_project_facts_unchanged': True, 'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def unreadable(env, user, data, context):
    """Everything the page returned that ``user`` may not read (must be empty): its people and each part's records."""
    problems = []
    Public = env['hr.employee.public'].with_user(user).with_context(**context)
    ids = [person['id'] for person in data['people']]
    if ids and len(Public.browse(ids)._filtered_access('read')) != len(set(ids)):
        problems.append('people')
    for person in data['people']:
        for section in person['sections']:
            for rows in section['records']:
                Model = env[rows['model']].with_user(user).with_context(**context)
                if not Model.has_access('read') or len(Model.browse(rows['ids'])._filtered_access('read')) != len(set(rows['ids'])):
                    problems.append('%s/%s' % (person['name'], rows['model']))
    return problems


def team_page(env, user, lang):
    """My team as ``user`` sees it, on the account's own default company, in ``lang``."""
    context = {'lang': lang, 'allowed_company_ids': [user.company_id.id], 'tz': user.tz or 'Asia/Dubai'}
    env.invalidate_all()   # each account computes its own page; nothing another account read is reused
    data = env['jakh.my.team'].with_user(user).with_context(**context).get_data()
    return data, unreadable(env, user, data, context)


def verify(env):
    """Read-only: employees linked to the colleagues, approvers moved, View as still opening the colleagues, and every
    manager position's My team with people and data in English and Arabic, under that account's own access. The
    caller rolls back."""
    params, manifest = require_demo(env)
    if not params.get_str(KEY):
        raise UserError('My team: the demo phase has not been applied; verification never applies it.')
    recorded = json.loads(params.get_str(KEY))
    company = env['res.company'].browse(manifest['company_id'])
    personas = view_as_accounts(env)
    colleagues = colleagues_of(env)
    employees = company_employees(env, company)
    still_view_as = employees.filtered(lambda row: row.user_id.jakh_view_as_demo).mapped('name')
    if still_view_as:
        raise UserError('My team: employees still linked to View-as accounts: %s' % still_view_as)
    persona_ids = {user.id for user in personas.values()}
    named = {field: employees.filtered(lambda row: row[field].id in persona_ids).mapped('name')
             for field in APPROVERS if field in env['hr.employee']._fields}
    if any(named.values()):
        raise UserError('My team: approvers still naming View-as accounts: %s' % named)
    ViewAs = env['jakh.view.as']
    for preset in env['jakh.access.preset'].sudo().search([('available', '=', True)]):
        if preset.code in colleagues and ViewAs._prepared_user(preset) != colleagues[preset.code]:
            raise UserError('My team: View as does not open the named colleague for %s.' % preset.code)
    pages, empty, leaks = {}, [], {}
    for code in sorted(colleagues):
        user = colleagues[code]
        row = {}
        for lang in LANGUAGES:
            data, problems = team_page(env, user, lang)
            if problems:
                leaks['%s/%s' % (code, lang)] = problems
            row[lang] = {'people': data['totals']['people'], 'second': data['totals']['second'],
                         'parts': sorted(part['key'] for part in data['parts']),
                         'records': sum(section['count'] for person in data['people'] for section in person['sections']),
                         'time_off_waiting': data['totals']['time_off_waiting'], 'expenses_waiting': data['totals']['expenses_waiting'],
                         'equipment': data['totals']['equipment']}
        if row['en_US']['people'] or code in MANAGER_POSITIONS:
            pages[code] = dict(row, account=user.login, name=user.name)
        if code in MANAGER_POSITIONS and not all(row[lang]['people'] and row[lang]['records'] and len(row[lang]['parts']) >= 2
                                                for lang in LANGUAGES):
            empty.append(code)
    if leaks:
        raise UserError('My team: the page returned records its reader may not read: %s' % leaks)
    if empty or set(MANAGER_POSITIONS) - set(pages):
        raise UserError('My team: these manager positions see no team or no data: %s' % {code: pages.get(code) for code in MANAGER_POSITIONS
                                                                                          if code in empty or code not in pages})
    if not pages[DIRECTOR]['en_US']['second']:
        raise UserError('My team: the Operations Director sees no second level.')
    if any(pages[code]['en_US']['expenses_waiting'] < 1 for code in MANAGER_POSITIONS):
        raise UserError('My team: a manager position has no expense claim waiting: %s' % {code: pages[code]['en_US'] for code in MANAGER_POSITIONS})
    hr_parts, director_parts = set(pages['hr_manager']['en_US']['parts']), set(pages[DIRECTOR]['en_US']['parts'])
    if 'contracts' not in hr_parts or 'contracts' in director_parts:
        raise UserError('My team: contracts must show to HR only (HR %s, director %s).' % (sorted(hr_parts), sorted(director_parts)))
    claims = env['hr.expense'].sudo().search([('company_id', '=', company.id), ('employee_id', 'in', employees.ids)])
    history = set(json.loads(params.get_str(EXPENSE_HISTORY) or '{}').get('claim_ids', []))
    claims = claims.filtered(lambda claim: claim.id not in history)
    stages = {stage: len(claims.filtered(lambda claim: claim.state == stage)) for stage in STAGES}
    if not all(stages.values()) or claims.filtered(lambda claim: claim.state in ('posted', 'in_payment', 'paid')) \
            or claims.filtered('account_move_id'):
        raise UserError('My team: expense claims must be at every stage and never posted: %s' % stages)
    # The Expenses smart button counts what its reader may read: the director sees team claims, a site engineer none.
    director = colleagues[DIRECTOR]
    claimant = claims.filtered(lambda claim: claim.employee_id.parent_id.user_id == director)[:1].employee_id
    counts = {}
    for code in (DIRECTOR, 'site_engineer'):
        if code in colleagues and claimant:
            env.invalidate_all()
            reader = colleagues[code]
            counts[code] = env['hr.employee.public'].with_user(reader).with_context(allowed_company_ids=[reader.company_id.id]).browse(
                claimant.id).jakh_expense_count
    if claimant and (not counts.get(DIRECTOR) or counts.get('site_engineer')):
        raise UserError('My team: the Expenses smart button must count only readable claims: %s' % counts)
    devices_issued = env['maintenance.equipment'].sudo().search_count([('company_id', '=', company.id), ('category_id.jakh_device', '=', True)])
    plant = plant_kpi(env, company, colleagues)
    if plant != recorded['plant_and_equipment']['before']:
        raise UserError('My team: the plant and equipment figure counts personal devices (%s, was %s).'
                        % (plant, recorded['plant_and_equipment']['before']))
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('My team: the replay must change nothing.')
    return {'stage': FEATURE + '-verification', 'pages': pages, 'manager_positions': list(MANAGER_POSITIONS),
            'expense_claims': stages, 'expense_button': counts, 'devices': devices_issued, 'plant_and_equipment': plant,
            'employees_linked_to_view_as': 0, 'records_not_readable': 0,
            'read_only_transaction': True, 'new_rows_created': 0, 'browser_acceptance_completed': False}
