"""R44 acceptance, feature "team" (My team): read-only, after the module upgrade, on the rehearsal copy and the live data.

Run in the release's ERP shell with a superuser ``env`` and ``json``/``api`` in scope. It changes nothing and ends
with a rollback. It does not depend on R44's demo phase for My team (it passes before and after it): every internal
user with a designation, and every internal user who leads people, opens the page's data in English and Arabic on
the account's own default company, and everything it returns (people and each part's records) is something that
user may read; contracts only for users who may read employee contracts.
"""

CHECK = r'''
r44team_module = env['ir.module.module'].search([('name', '=', 'jakh_resources')])
assert r44team_module.state == 'installed' and r44team_module.latest_version == '20.0.1.22.0', \
    'team: jakh_resources must be installed at 20.0.1.22.0 (found %s)' % r44team_module.latest_version
r44team_action = env.ref('jakh_resources.action_my_team', raise_if_not_found=False)
assert r44team_action and r44team_action._name == 'ir.actions.client' and r44team_action.tag == 'jakh_my_team', \
    'team: the My team page action is missing'
assert not env['ir.ui.menu'].sudo().with_context(active_test=False).search_count(
    [('action', '=', 'ir.actions.client,%d' % r44team_action.id)]), 'team: My team must be reached without a menu of its own'
for r44team_xmlid in ('jakh_resources.view_employee_form_jakh_expenses', 'jakh_resources.view_employee_public_form_jakh_expenses'):
    r44team_view = env.ref(r44team_xmlid, raise_if_not_found=False)
    assert r44team_view and r44team_view.active and 'action_jakh_open_expenses' in (r44team_view.arch_db or ''), \
        'team: the Expenses smart button view %s is missing' % r44team_xmlid
assert 'jakh_device' in env['maintenance.equipment.category']._fields, 'team: personal device categories are missing'
r44team_leaders = env['hr.employee'].sudo().with_context(active_test=False).search([('child_ids', '!=', False)]).mapped('user_id')
r44team_users = env['res.users'].search([('share', '=', False), ('active', '=', True), '|',
                                         ('jakh_access_preset_id', '!=', False), ('id', 'in', r44team_leaders.ids)], order='login')
assert r44team_users, 'team: no internal user with a designation to check'
r44team_rows = {}
r44team_problems = []
for r44team_user in r44team_users:
    r44team_contracts = env['hr.version'].with_user(r44team_user).has_access('read')
    for r44team_lang in ('en_US', 'ar_001'):
        r44team_context = {'lang': r44team_lang, 'allowed_company_ids': [r44team_user.company_id.id],
                           'tz': r44team_user.tz or 'Asia/Dubai'}
        env.invalidate_all()   # each account computes its own page; nothing another account read is reused
        r44team_data = env['jakh.my.team'].with_user(r44team_user).with_context(**r44team_context).get_data()
        json.dumps(r44team_data)
        r44team_ids = [r44team_person['id'] for r44team_person in r44team_data['people']]
        r44team_public = env['hr.employee.public'].with_user(r44team_user).with_context(**r44team_context)
        if len(r44team_public.browse(r44team_ids)._filtered_access('read')) != len(set(r44team_ids)):
            r44team_problems.append('%s/%s: people' % (r44team_user.login, r44team_lang))
        r44team_records = 0
        for r44team_person in r44team_data['people']:
            for r44team_section in r44team_person['sections']:
                if r44team_section['key'] == 'contracts' and not r44team_contracts:
                    r44team_problems.append('%s/%s: contracts shown without contract access' % (r44team_user.login, r44team_lang))
                for r44team_set in r44team_section['records']:
                    r44team_model = env[r44team_set['model']].with_user(r44team_user).with_context(**r44team_context)
                    if not r44team_model.has_access('read') or len(
                            r44team_model.browse(r44team_set['ids'])._filtered_access('read')) != len(set(r44team_set['ids'])):
                        r44team_problems.append('%s/%s: %s of %s' % (r44team_user.login, r44team_lang, r44team_set['model'],
                                                                     r44team_person['name']))
                    r44team_records += len(r44team_set['ids'])
        if r44team_lang == 'en_US':
            r44team_rows[r44team_user.login] = {'people': r44team_data['totals']['people'], 'second': r44team_data['totals']['second'],
                                                'parts': sorted(r44team_part['key'] for r44team_part in r44team_data['parts']),
                                                'records': r44team_records, 'contracts_readable': r44team_contracts}
        elif r44team_data['totals']['people'] != r44team_rows[r44team_user.login]['people']:
            r44team_problems.append('%s: English and Arabic pages differ' % r44team_user.login)
assert not r44team_problems, 'team: My team returned records its reader may not read: %s' % r44team_problems[:20]
env.cr.rollback()
r44_team = {'feature': 'team', 'version': r44team_module.latest_version, 'action': 'jakh_resources.action_my_team',
            'users_checked': len(r44team_users), 'languages': ['en_US', 'ar_001'],
            'users_with_a_team': sorted(r44team_login for r44team_login, r44team_row in r44team_rows.items() if r44team_row['people']),
            'teams': {r44team_login: r44team_row for r44team_login, r44team_row in r44team_rows.items() if r44team_row['people']},
            'records_not_readable': 0, 'read_only': True}
'''
