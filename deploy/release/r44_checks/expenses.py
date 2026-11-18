"""R44 acceptance, feature "expenses" (twelve months of expense history; Analytic Accounting and Restrictive Audit Trail).

CHECK runs in the release's ERP shell after the module upgrade, with a superuser ``env``, ``json`` and ``api`` in scope.
Read-only: it creates, writes and deletes nothing and ends with a rollback. It holds before and after the R44 expenses
demo phase (scripts/demo_r44_expenses.py), so it never depends on that phase's records; the history itself (months,
statuses, entries, reimbursements, analytic distribution, settings on) is checked by that phase's verify().

What it checks, in English and Arabic, as each named colleague (and the platform owner) with their own access on their
own default company: My Expenses, Expenses to Process and Expenses Analysis open (action, views, search, counts) and
the employee's Expenses button opens their claims; the settings page offers Analytic Accounting and each demo
company's Restrictive Audit Trail to the platform owner, who may save them.
"""

CHECK = r'''
from jakh_erp.tools.safe_eval import safe_eval as r44exp_eval
r44exp_actions = ('hr_expense.hr_expense_actions_my_all', 'hr_expense.hr_expense_actions_to_process', 'hr_expense.hr_expense_actions_all')
r44exp_module = env['ir.module.module'].search([('name', '=', 'hr_expense'), ('state', '=', 'installed')])
assert r44exp_module, 'expenses: the expense application is not installed'
assert env['res.lang']._get_data(code='ar_001').active, 'expenses: Arabic is not installed'
r44exp_arabic = lambda r44exp_text: any('؀' <= r44exp_char <= 'ۿ' for r44exp_char in (r44exp_text or ''))
for r44exp_xmlid in r44exp_actions:
    r44exp_action = env.ref(r44exp_xmlid, raise_if_not_found=False)
    assert r44exp_action and r44exp_action.res_model == 'hr.expense', 'expenses: the action %s is missing' % r44exp_xmlid
    assert r44exp_arabic(r44exp_action.with_context(lang='ar_001').name), 'expenses: %s has no Arabic name' % r44exp_xmlid
    assert 'Odoo' not in r44exp_action.with_context(lang='en_US').name, 'expenses: %s names the engine' % r44exp_xmlid
r44exp_owners = env['res.users'].search([('share', '=', False), ('active', '=', True)], order='id').filtered(
    lambda r44exp_user: r44exp_user.has_group('jakh_core.group_platform_owner') and r44exp_user.has_group('base.group_system')
    and not r44exp_user._is_superuser())
assert r44exp_owners, 'expenses: no platform owner to check the settings with'
r44exp_users = env['res.users'].search([('share', '=', False), ('active', '=', True), ('login', '=like', 'staff.%')], order='login')
if not r44exp_users:
    r44exp_users = env['res.users'].search([('share', '=', False), ('active', '=', True), ('jakh_access_preset_id', '!=', False)], order='login')
r44exp_users = r44exp_owners[:1] | r44exp_users
r44exp_rows, r44exp_problems = {}, []
for r44exp_user in r44exp_users:
    r44exp_row = {}
    for r44exp_lang in ('en_US', 'ar_001'):
        r44exp_context = {'lang': r44exp_lang, 'allowed_company_ids': [r44exp_user.company_id.id], 'tz': r44exp_user.tz or 'Asia/Dubai'}
        env.invalidate_all()   # each account reads with its own access; nothing another account read is reused
        r44exp_env = api.Environment(env.cr, r44exp_user.id, r44exp_context)
        r44exp_counts = {}
        for r44exp_xmlid in r44exp_actions:
            try:
                r44exp_data = r44exp_env['ir.actions.act_window']._for_xml_id(r44exp_xmlid)
            except Exception as r44exp_error:
                r44exp_problems.append('%s/%s: %s does not open: %s' % (r44exp_user.login, r44exp_lang, r44exp_xmlid, r44exp_error))
                continue
            r44exp_views = [(r44exp_view or False, r44exp_type) for r44exp_view, r44exp_type in r44exp_data['views']]
            r44exp_views.append((r44exp_data.get('search_view_id') and r44exp_data['search_view_id'][0] or False, 'search'))
            r44exp_loaded = r44exp_env['hr.expense'].get_views(r44exp_views, {'load_filters': True, 'toolbar': True})
            r44exp_fields = r44exp_loaded['models']['hr.expense']['fields']
            if not all(r44exp_loaded['views'][r44exp_type]['arch'] for r44exp_unused, r44exp_type in r44exp_views):
                r44exp_problems.append('%s/%s: %s has an empty view' % (r44exp_user.login, r44exp_lang, r44exp_xmlid))
            if r44exp_lang == 'ar_001' and not (r44exp_arabic(r44exp_fields['state']['string']) and r44exp_arabic(r44exp_data['name'])):
                r44exp_problems.append('%s/%s: %s is not in Arabic' % (r44exp_user.login, r44exp_lang, r44exp_xmlid))
            r44exp_domain = r44exp_eval(r44exp_data.get('domain') or '[]', {'context': {}, 'uid': r44exp_user.id, 'active_id': False})
            r44exp_counts[r44exp_xmlid.split('.')[1]] = r44exp_env['hr.expense'].search_count(r44exp_domain)
            r44exp_env['hr.expense']._read_group(r44exp_domain, ['state'], ['__count', 'total_amount:sum'])
        r44exp_employee = r44exp_env.user.employee_id
        if r44exp_employee and r44exp_employee.company_id == r44exp_user.company_id:
            r44exp_button = r44exp_env['hr.employee.public'].browse(r44exp_employee.id).action_jakh_open_expenses()
            r44exp_counts['employee_button'] = r44exp_env['hr.expense'].search_count(r44exp_button['domain'])
            if r44exp_lang == 'ar_001' and not r44exp_arabic(r44exp_button['name']):
                r44exp_problems.append('%s/%s: the Expenses button is not in Arabic' % (r44exp_user.login, r44exp_lang))
        if r44exp_lang == 'en_US':
            r44exp_row = r44exp_counts
        elif r44exp_counts != r44exp_row:
            r44exp_problems.append('%s: English and Arabic counts differ: %s / %s' % (r44exp_user.login, r44exp_row, r44exp_counts))
    r44exp_rows[r44exp_user.login] = r44exp_row
assert not r44exp_problems, 'expenses: the expense screens do not load for everyone: %s' % r44exp_problems[:20]
# The settings page offers Analytic Accounting and the Restrictive Audit Trail, and the platform owner may save them.
r44exp_settings_fields = env['res.config.settings']._fields
r44exp_group_field = r44exp_settings_fields.get('group_analytic_accounting')
assert r44exp_group_field and r44exp_group_field.implied_group == 'analytic.group_analytic_accounting', \
    'expenses: the settings page has no Analytic Accounting'
r44exp_audit_field = r44exp_settings_fields.get('restrictive_audit_trail')
assert r44exp_audit_field and r44exp_audit_field.related == 'company_id.restrictive_audit_trail' and not r44exp_audit_field.readonly, \
    'expenses: the settings page cannot set the Restrictive Audit Trail'
assert 'expense_journal_id' in r44exp_settings_fields, 'expenses: the settings page has no default expense journal'
assert env.ref('analytic.group_analytic_accounting', raise_if_not_found=False), 'expenses: the analytic accounting group is missing'
r44exp_owner = r44exp_owners[0]
r44exp_settings = {}
for r44exp_company in r44exp_owner.company_ids.sorted('id'):
    assert not r44exp_company.force_restrictive_audit_trail, \
        'expenses: the audit trail of %s is forced by its localisation and hidden' % r44exp_company.name
    for r44exp_lang in ('en_US', 'ar_001'):
        env.invalidate_all()
        r44exp_env = api.Environment(env.cr, r44exp_owner.id, {'lang': r44exp_lang, 'allowed_company_ids': [r44exp_company.id]})
        assert r44exp_env.is_admin() and r44exp_env['res.config.settings'].has_access('create') \
            and r44exp_env['res.company'].has_access('write'), 'expenses: the platform owner cannot save settings'
        r44exp_form = r44exp_env['res.config.settings'].get_views([(False, 'form')])
        r44exp_arch = r44exp_form['views']['form']['arch']
        r44exp_form_fields = r44exp_form['models']['res.config.settings']['fields']
        for r44exp_name in ('group_analytic_accounting', 'restrictive_audit_trail'):
            assert 'name="%s"' % r44exp_name in r44exp_arch and not r44exp_form_fields[r44exp_name].get('readonly'), \
                'expenses: the settings page does not offer %s (%s, %s)' % (r44exp_name, r44exp_company.name, r44exp_lang)
            if r44exp_lang == 'ar_001':
                assert r44exp_arabic(r44exp_form_fields[r44exp_name]['string']), \
                    'expenses: the %s setting has no Arabic label' % r44exp_name
    r44exp_settings[r44exp_company.name] = {'restrictive_audit_trail': r44exp_company.restrictive_audit_trail,
                                            'default_expense_journal': r44exp_company.expense_journal_id.name or None}
r44exp_analytic_on = env.ref('analytic.group_analytic_accounting') in env.ref('base.group_user').all_implied_ids
env.cr.rollback()
r44_expenses = {'feature': 'expenses', 'actions': list(r44exp_actions), 'users_checked': len(r44exp_users),
                'languages': ['en_US', 'ar_001'], 'claims_readable': r44exp_rows, 'settings_page': True,
                'analytic_accounting_on': r44exp_analytic_on, 'companies': r44exp_settings, 'read_only': True}
'''
