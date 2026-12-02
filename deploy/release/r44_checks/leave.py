"""R44 acceptance for the UAE private-sector leave types (feature "leave", jakh_resources 20.0.1.22.0).

CHECK runs in the release's ERP shell after the module upgrade, with a superuser ``env``, ``json`` and ``api`` in
scope. Read-only: it creates, writes and deletes nothing and ends with a rollback. It holds before and after the R44
leave demo phase (scripts/demo_r44_leave.py), so it never depends on that phase's records; what only holds after the
phase (no other time type offered, history moved, examples) is checked by that phase's verify().
"""

CHECK = r'''
r44lv_types = {
    # xmlid: (code, count days as, requires an allocation, employees request it, pay rate, unpaid, time off approval)
    'uae_leave_annual': ('AE-ANNUAL', 'calendar', True, False, 1.0, False, 'both'),
    'uae_leave_sick_full': ('AE-SICK-FULL', 'calendar', False, False, 1.0, False, 'hr'),
    'uae_leave_sick_half': ('AE-SICK-HALF', 'calendar', False, False, 0.5, False, 'hr'),
    'uae_leave_sick_unpaid': ('AE-SICK-UNPAID', 'calendar', False, False, 0.0, True, 'hr'),
    'uae_leave_maternity_full': ('AE-MAT-FULL', 'calendar', False, False, 1.0, False, 'hr'),
    'uae_leave_maternity_half': ('AE-MAT-HALF', 'calendar', False, False, 0.5, False, 'hr'),
    'uae_leave_maternity_unpaid': ('AE-MAT-UNPAID', 'calendar', False, False, 0.0, True, 'hr'),
    'uae_leave_parental': ('AE-PARENTAL', 'working', True, True, 1.0, False, 'hr'),
    'uae_leave_bereavement': ('AE-BEREAVEMENT', 'calendar', True, True, 1.0, False, 'hr'),
    'uae_leave_study': ('AE-STUDY', 'working', True, True, 1.0, False, 'hr'),
    'uae_leave_hajj_umrah': ('AE-HAJJ-UMRAH', 'calendar', True, True, 0.0, True, 'hr'),
    'uae_leave_national_service': ('AE-NATIONAL-SERVICE', 'calendar', True, True, 1.0, False, 'hr'),
    'uae_leave_unpaid': ('AE-UNPAID', 'working', False, False, 0.0, True, 'both'),
}
r44lv_module = env['ir.module.module'].search([('name', '=', 'jakh_resources'), ('state', '=', 'installed')])
assert r44lv_module.latest_version == '20.0.1.22.0', 'leave: jakh_resources is not 20.0.1.22.0 (%s)' % r44lv_module.latest_version
r44lv_ae = env.ref('base.ae')
assert env['res.lang']._get_data(code='ar_001').active, 'leave: Arabic is not installed'
r44lv_rows = {}
for r44lv_name, r44lv_rule in r44lv_types.items():
    r44lv_kind = env.ref('jakh_resources.' + r44lv_name, raise_if_not_found=False)
    assert r44lv_kind and r44lv_kind.active, 'leave: the UAE time type %s is missing or archived' % r44lv_name
    r44lv_en, r44lv_ar = r44lv_kind.with_context(lang='en_US'), r44lv_kind.with_context(lang='ar_001')
    assert (r44lv_kind.code, r44lv_kind.count_days_as, r44lv_kind.requires_allocation, r44lv_kind.employee_requests,
            r44lv_kind.amount_rate, r44lv_kind.unpaid, r44lv_kind.leave_validation_type) == r44lv_rule, \
        'leave: %s does not carry its UAE rules: %s' % (r44lv_name, (r44lv_kind.code, r44lv_kind.count_days_as,
        r44lv_kind.requires_allocation, r44lv_kind.employee_requests, r44lv_kind.amount_rate, r44lv_kind.unpaid,
        r44lv_kind.leave_validation_type))
    assert r44lv_kind.country_id == r44lv_ae and r44lv_kind.count_as == 'absence', 'leave: %s is not a UAE absence' % r44lv_name
    assert r44lv_kind.include_public_holidays_in_duration == (r44lv_name == 'uae_leave_annual'), \
        'leave: %s counts public holidays wrongly' % r44lv_name
    assert any('؀' <= r44lv_char <= 'ۿ' for r44lv_char in r44lv_ar.name) and r44lv_ar.name != r44lv_en.name, \
        'leave: %s has no Arabic name' % r44lv_name
    assert r44lv_en.description and any('؀' <= r44lv_char <= 'ۿ' for r44lv_char in r44lv_ar.description or ''), \
        'leave: %s has no English and Arabic rule description' % r44lv_name
    assert 'Odoo' not in (r44lv_en.name + r44lv_en.description), 'leave: %s names the engine' % r44lv_name
    r44lv_rows[r44lv_kind.code] = {'en': r44lv_en.name, 'ar': r44lv_ar.name}
# Figures of Federal Decree-Law No. 33 of 2021 in the rule descriptions.
for r44lv_name, r44lv_figures in {'uae_leave_annual': ('Article 29', '30 days', '2 days for each month'),
                                  'uae_leave_sick_full': ('Article 31', '90 days', 'first 15 days', 'next 30'),
                                  'uae_leave_maternity_full': ('Article 30', '60 days', 'first 45', 'next 15', 'up to 45 days'),
                                  'uae_leave_parental': ('Article 32(1)(b)', '5 working days', 'six months'),
                                  'uae_leave_bereavement': ('Article 32(1)(a)', '5 days', '3 days'),
                                  'uae_leave_study': ('Article 32(2)', '10 working days', 'two years'),
                                  'uae_leave_hajj_umrah': ('u.ae', '30 days', 'once'),
                                  'uae_leave_national_service': ('Article 32(3)',),
                                  'uae_leave_unpaid': ('Article 33',)}.items():
    r44lv_text = env.ref('jakh_resources.' + r44lv_name).with_context(lang='en_US').description
    assert all(r44lv_figure in r44lv_text for r44lv_figure in r44lv_figures), 'leave: %s lacks its legal figures' % r44lv_name
# The annual leave accrual plans: a January-December leave year, nothing lost on 1 January.
r44lv_plans = {}
for r44lv_name, r44lv_levels in {'uae_annual_leave_plan': [('creation', 0, 2.5, 'monthly')],
                                 'uae_annual_leave_plan_first_year': [('creation', 0, 2.0, 'monthly'), ('after', 1, 2.5, 'monthly')]}.items():
    r44lv_plan = env.ref('jakh_resources.' + r44lv_name, raise_if_not_found=False)
    assert r44lv_plan and r44lv_plan.active, 'leave: the accrual plan %s is missing' % r44lv_name
    assert r44lv_plan.work_entry_type_id == env.ref('jakh_resources.uae_leave_annual'), 'leave: %s does not accrue annual leave' % r44lv_name
    assert (r44lv_plan.carryover_date, r44lv_plan.can_be_carryover, r44lv_plan.accrued_gain_time) == ('year_start', True, 'end'), \
        'leave: %s does not run on a January-December leave year' % r44lv_name
    assert [(r44lv_level.milestone_date, r44lv_level.start_count, r44lv_level.added_value, r44lv_level.frequency)
            for r44lv_level in r44lv_plan.level_ids.sorted('sequence')] == r44lv_levels, 'leave: %s accrues the wrong figures' % r44lv_name
    assert set(r44lv_plan.level_ids.mapped('action_with_unused_accruals')) == {'all'}, 'leave: %s loses days on 1 January' % r44lv_name
    r44lv_plans[r44lv_name] = {'en': r44lv_plan.with_context(lang='en_US').name, 'ar': r44lv_plan.with_context(lang='ar_001').name}
    assert r44lv_plans[r44lv_name]['ar'] != r44lv_plans[r44lv_name]['en'], 'leave: %s has no Arabic name' % r44lv_name
# The engine's own time types are kept (never deleted or renamed by the product data).
for r44lv_code in ('016.00', '013.00', 'LEAVE105'):
    assert env['hr.work.entry.type'].with_context(active_test=False).search_count([('code', '=', r44lv_code)]), \
        'leave: the engine time type %s is gone' % r44lv_code
# What the sales demo company's people are offered: an employee requests the UAE event allocations in My Allocations
# and the sick, maternity and unpaid leave directly; HR allocates annual leave.
r44lv_manifest = json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest') or '{}')
r44lv_company = env['res.company'].browse(r44lv_manifest.get('company_id')).exists()
assert r44lv_company and r44lv_company.country_id == r44lv_ae, 'leave: the sales demo company is not in the UAE'
r44lv_officer = env.ref('hr_holidays.group_hr_holidays_user')
r44lv_employee = env['hr.employee'].search([('company_id', '=', r44lv_company.id), ('user_id.share', '=', False),
    ('user_id.active', '=', True), ('user_id.all_group_ids', 'not in', r44lv_officer.ids)], order='name', limit=1)
assert r44lv_employee, 'leave: no employee user without time off rights in the sales demo company'
r44lv_requested = {env.ref('jakh_resources.' + r44lv_name).code for r44lv_name in (
    'uae_leave_parental', 'uae_leave_bereavement', 'uae_leave_study', 'uae_leave_hajj_umrah', 'uae_leave_national_service')}
r44lv_free = {env.ref('jakh_resources.' + r44lv_name).code for r44lv_name in (
    'uae_leave_sick_full', 'uae_leave_sick_half', 'uae_leave_sick_unpaid', 'uae_leave_maternity_full',
    'uae_leave_maternity_half', 'uae_leave_maternity_unpaid', 'uae_leave_unpaid')}
r44lv_offers = {}
for r44lv_label, r44lv_user in (('employee', r44lv_employee.user_id),
                                ('hr_manager', env['res.users'].search([('all_group_ids', 'in', env.ref('hr_holidays.group_hr_holidays_manager').ids),
                                    ('share', '=', False), ('company_ids', 'in', r44lv_company.ids), ('active', '=', True)], order='id', limit=1))):
    env.invalidate_all()
    r44lv_scope = {'allowed_company_ids': [r44lv_company.id], 'tz': 'Asia/Dubai'}
    r44lv_leave = env['hr.leave'].with_user(r44lv_user).with_context(**r44lv_scope).new({'employee_id': r44lv_employee.id})
    r44lv_alloc = env['hr.leave.allocation'].with_user(r44lv_user).with_context(**r44lv_scope).new({'employee_id': r44lv_employee.id})
    r44lv_offers[r44lv_label] = {
        'login': r44lv_user.login,
        'time_off': sorted(r44lv_leave.allowed_work_entry_type_ids._origin.filtered('time_off_selectable').mapped('code')),
        'allocation': sorted(r44lv_alloc.allowed_work_entry_type_ids._origin.filtered('time_off_selectable').mapped('code'))}
assert r44lv_requested <= set(r44lv_offers['employee']['allocation']), 'leave: an employee cannot request the UAE leave allocations: %s' % r44lv_offers
assert r44lv_free <= set(r44lv_offers['employee']['time_off']), 'leave: an employee is not offered the UAE sick, maternity and unpaid leave'
assert 'AE-ANNUAL' in r44lv_offers['hr_manager']['allocation'], 'leave: HR cannot allocate UAE annual leave'
# The time off form shows the sick-leave pay stages (Article 31), computed on an unsaved request.
env.invalidate_all()
r44lv_sick = env['hr.leave'].with_context(lang='en_US', tz='Asia/Dubai', allowed_company_ids=[r44lv_company.id]).new({
    'employee_id': r44lv_employee.id, 'work_entry_type_id': env.ref('jakh_resources.uae_leave_sick_half').id,
    'request_date_from': '2099-02-02', 'request_date_to': '2099-02-04'})
assert 'Article 31' in (r44lv_sick.jakh_sick_pay_stages or ''), 'leave: the time off form does not show the sick-leave pay stages'
r44_leave = {'types': r44lv_rows, 'plans': r44lv_plans, 'offers': r44lv_offers, 'sick_stage_note': True,
             'version': r44lv_module.latest_version}
env.cr.rollback()
'''
