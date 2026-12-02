"""R45 acceptance, feature "employee_360": Employee 360, the Directory in the active companies, vehicle history,
deductions from salary and employment contracts. Read-only, after the module upgrade, on the rehearsal copy and the
live data, before and after R45's demo phase.

Run in the release's ERP shell with a superuser ``env`` and ``json``/``api`` in scope. It changes nothing and ends
with a rollback:
- jakh_resources at R45's version; the new screens reached without menus of their own; the employment contract a
  governed JAKH PDF for HR managers only; the deduction document listed in My Approvals;
- the Directory lists the companies selected; every internal user who may read employees and contracts opens the
  overview of up to three people of their own company, and every manager the overview of up to two people they lead,
  in English and Arabic, with only records they may read (contract and permits for HR users, pay for HR managers);
  anyone else is refused it;
- for every fleet user with more than one company: a person of a company not selected shows no Cars History and
  its button refuses with the company to select, never an access error;
- every company's vehicles compute their cost of ownership for a fleet user of that company.
"""

CHECK = r'''
from odoo.exceptions import AccessError as r45e360_AccessError, UserError as r45e360_UserError
from odoo.tools.safe_eval import safe_eval as r45e360_safe_eval
r45e360_module = env['ir.module.module'].search([('name', '=', 'jakh_resources')])
assert r45e360_module.state == 'installed' and r45e360_module.latest_version == '20.0.1.23.0', \
    'employee_360: jakh_resources must be installed at 20.0.1.23.0 (found %s)' % r45e360_module.latest_version
r45e360_directory = env.ref('hr.hr_employee_public_action')
assert 'allowed_company_ids' in (r45e360_directory.domain or ''), 'employee_360: the Directory must follow the selected companies'
for r45e360_xmlid in ('jakh_resources.view_employee_public_form_jakh_company', 'jakh_resources.view_employee_form_jakh_360',
                      'jakh_resources.fleet_vehicle_view_form_jakh_history', 'jakh_resources.hr_contract_form_jakh_terms',
                      'jakh_resources.view_employee_form_jakh_contract'):
    r45e360_view = env.ref(r45e360_xmlid, raise_if_not_found=False)
    assert r45e360_view and r45e360_view.active, 'employee_360: the view %s is missing' % r45e360_xmlid
r45e360_menus = env['ir.ui.menu'].sudo().with_context(active_test=False)
for r45e360_xmlid in ('jakh_resources.action_fleet_fines', 'jakh_resources.action_fleet_accidents',
                      'jakh_resources.action_employee_recharges'):
    r45e360_action = env.ref(r45e360_xmlid)
    assert not r45e360_menus.search_count([('action', '=', 'ir.actions.act_window,%d' % r45e360_action.id)]), \
        'employee_360: %s must be reached without a menu of its own' % r45e360_xmlid
r45e360_report = env.ref('jakh_resources.report_employment_contract')
assert r45e360_report.report_name in env['ir.actions.report']._jakh_governed_reports(), \
    'employee_360: the employment contract must print through the governed JAKH renderer'
assert r45e360_report.group_ids == env.ref('hr.group_hr_manager'), 'employee_360: only HR managers print contracts'
assert 'jakh.employee.recharge' in [r45e360_name for r45e360_name, r45e360_model in env.registry.items()
                                     if getattr(r45e360_model, '_jakh_approval', None)], \
    'employee_360: deductions from salary must be listed in My Approvals'
for r45e360_model in ('jakh.fleet.fine', 'jakh.fleet.accident', 'jakh.fleet.fuel', 'jakh.employee.recharge'):
    assert env['ir.access'].sudo().search_count([('model_id.model', '=', r45e360_model), ('group_id', '=', False),
                                                 ('domain', 'ilike', 'company_ids')]), \
        'employee_360: %s has no company rule' % r45e360_model
r45e360_users = env['res.users'].search([('share', '=', False), ('active', '=', True)], order='login')
r45e360_rows, r45e360_problems = {}, []
for r45e360_user in r45e360_users:
    r45e360_context = {'allowed_company_ids': [r45e360_user.company_id.id], 'tz': r45e360_user.tz or 'Asia/Dubai'}
    env.invalidate_all()
    r45e360_reader = (env['hr.employee'].with_user(r45e360_user).has_access('read')
                      and env['hr.version'].with_user(r45e360_user).has_access('read'))
    r45e360_people = env['hr.employee'].sudo().search([('company_id', '=', r45e360_user.company_id.id)], order='id', limit=3)
    r45e360_overview = env['jakh.employee.360'].with_user(r45e360_user).with_context(**r45e360_context)
    r45e360_team = env['jakh.my.team'].with_user(r45e360_user).with_context(**r45e360_context)
    r45e360_me = r45e360_team._jakh_me()
    r45e360_mine = sum(r45e360_team._jakh_team(r45e360_me), env['hr.employee.public']).ids if r45e360_me else []
    # A manager also opens the overview of the people they lead (My team), never of anyone else.
    r45e360_people |= env['hr.employee'].sudo().browse(r45e360_mine[:2])
    r45e360_manager = r45e360_user.has_group('hr.group_hr_manager')
    for r45e360_person in r45e360_people:
        if not (r45e360_reader or r45e360_person.id in r45e360_mine):
            try:
                r45e360_overview.get_data(r45e360_person.id)
                r45e360_problems.append('%s: overview of %s opened without employee access' % (r45e360_user.login, r45e360_person.id))
            except r45e360_AccessError:
                pass
            continue
        r45e360_keys = {}
        for r45e360_lang in ('en_US', 'ar_001'):
            env.invalidate_all()   # each account computes its own overview
            r45e360_data = env['jakh.employee.360'].with_user(r45e360_user).with_context(
                lang=r45e360_lang, **r45e360_context).get_data(r45e360_person.id)
            json.dumps(r45e360_data)
            r45e360_keys[r45e360_lang] = sorted(r45e360_section['key'] for r45e360_section in r45e360_data['sections'])
            for r45e360_section in r45e360_data['sections']:
                for r45e360_set in r45e360_section['records']:
                    r45e360_model = env[r45e360_set['model']].with_user(r45e360_user).with_context(**r45e360_context)
                    if not r45e360_model.has_access('read') or len(
                            r45e360_model.browse(r45e360_set['ids'])._filtered_access('read')) != len(set(r45e360_set['ids'])):
                        r45e360_problems.append('%s: %s of %s' % (r45e360_user.login, r45e360_set['model'], r45e360_person.id))
            if 'pay' in r45e360_keys[r45e360_lang] and not r45e360_manager:
                r45e360_problems.append('%s: pay shown to someone who is not an HR manager' % r45e360_user.login)
            if not r45e360_reader and {'contracts', 'documents'} & set(r45e360_keys[r45e360_lang]):
                r45e360_problems.append('%s: contract or permits shown without HR access' % r45e360_user.login)
        if r45e360_keys['en_US'] != r45e360_keys['ar_001']:
            r45e360_problems.append('%s: English and Arabic overviews differ for %s' % (r45e360_user.login, r45e360_person.id))
        r45e360_rows.setdefault(r45e360_user.login, []).append(len(r45e360_keys['en_US']))
# The owner's case: a person of a company not selected, for every fleet user with more than one company.
r45e360_fleet = env.ref('fleet.fleet_group_user')
r45e360_cars = {}
for r45e360_user in r45e360_users.filtered(lambda r45e360_u: r45e360_fleet in r45e360_u.all_group_ids and len(r45e360_u.company_ids) > 1):
    for r45e360_company in r45e360_user.company_ids:
        r45e360_other = env['hr.employee'].sudo().search([('company_id', 'in', (r45e360_user.company_ids - r45e360_company).ids)], limit=1)
        if not r45e360_other:
            continue
        env.invalidate_all()
        r45e360_public = env['hr.employee.public'].with_user(r45e360_user).with_context(allowed_company_ids=r45e360_company.ids)
        r45e360_listed = r45e360_public.search(r45e360_safe_eval(r45e360_directory.domain, {'allowed_company_ids': r45e360_company.ids}))
        r45e360_profile = r45e360_public.browse(r45e360_other.id)
        if r45e360_other.id in r45e360_listed.ids or r45e360_profile.jakh_company_active or r45e360_profile.employee_cars_count:
            r45e360_problems.append('%s: Directory or Cars History shows a person of a company not selected' % r45e360_user.login)
        try:
            r45e360_profile.action_open_employee_cars()
            r45e360_problems.append('%s: Cars History opened for a company not selected' % r45e360_user.login)
        except r45e360_AccessError:
            r45e360_problems.append('%s: Cars History still fails with an access error' % r45e360_user.login)
        except r45e360_UserError:
            pass
        r45e360_cars[r45e360_user.login] = r45e360_company.name
        break
# Every company's vehicles: the cost of ownership computes for a fleet user of that company.
r45e360_vehicles = 0
for r45e360_company in env['res.company'].search([]):
    r45e360_fleet_user = r45e360_users.filtered(lambda r45e360_u: r45e360_fleet in r45e360_u.all_group_ids
                                                 and r45e360_company in r45e360_u.company_ids)[:1]
    if not r45e360_fleet_user:
        continue
    env.invalidate_all()
    for r45e360_vehicle in env['fleet.vehicle'].with_user(r45e360_fleet_user).with_context(
            allowed_company_ids=r45e360_company.ids).search([('company_id', '=', r45e360_company.id)]):
        assert r45e360_vehicle.jakh_cost_total >= 0 and r45e360_vehicle.jakh_cost_per_km >= 0
        r45e360_vehicles += 1
assert not r45e360_problems, 'employee_360: %s' % r45e360_problems[:20]
r45_employee_360 = {'overview_readers': len(r45e360_rows), 'overviews': sum(len(r45e360_v) for r45e360_v in r45e360_rows.values()),
                    'directory_follows_companies': True, 'cars_history_checked': r45e360_cars, 'vehicles_costed': r45e360_vehicles,
                    'contract_report_governed': True, 'records_not_readable': 0}
env.cr.rollback()
'''
