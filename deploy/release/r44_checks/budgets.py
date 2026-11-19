"""R44 acceptance of the budget examples feature (owner, 18 November 2026: "there are no budget examples in anything,
which is alerting, follow best practices and always display demo data").

Run in the release's ERP shell after the module upgrade, with a superuser ``env``, ``json`` and ``api`` in scope.
Read-only (rolled back); it does not depend on the demonstration data, so it passes before and after the demo phase
(scripts/demo_r44_budgets.py checks the examples themselves in its own verify()). It checks that every budget screen
keeps its menu, window action and Arabic name; that the workflows still stop where the demo phase stops (an approval
of a budget revision, cost forecast or cash forecast and the posting of an overhead allocation are the steps that
write project-control facts or accounting, and they stay behind the engine's own approval); that each screen and the
CVR open in English and Arabic for the people who use them, read with their own access, in their own company; and
that a reader without Financial Data sees no budget amount.
"""
CHECK = r'''
# R44 budgets: the budget screens, their workflow boundaries and who reads them.
import inspect as r44bud_inspect
from jakh_erp import fields as r44bud_fields
from jakh_erp.addons.jakh_core.models import approvals as r44bud_approvals
r44bud_screens=(('jakh_core.menu_wbs','jakh_core.action_wbs','jakh.wbs'),
    ('jakh_operations.menu_budget_revisions','jakh_operations.action_budget_revisions','jakh.project.budget.revision'),
    ('jakh_operations.menu_budget_lines','jakh_operations.action_budget_lines','jakh.wbs.budget.line'),
    ('jakh_operations.menu_forecasts','jakh_operations.action_forecasts','jakh.project.forecast'),
    ('jakh_operations.menu_cash_forecasts','jakh_operations.action_cash_forecasts','jakh.project.cash.forecast'),
    ('jakh_operations.menu_location_budgets','jakh_operations.action_location_budgets_all','jakh.boq.location.budget'),
    ('jakh_operations.menu_cost_allocations','jakh_operations.action_cost_allocations','jakh.cost.allocation'))
r44bud_menus={}
for r44bud_menu_id,r44bud_action_id,r44bud_model in r44bud_screens:
    r44bud_menu=env.ref(r44bud_menu_id)
    assert r44bud_menu.action==env.ref(r44bud_action_id) and r44bud_menu.action.res_model==r44bud_model, 'budgets: %s must keep its window action'%r44bud_menu_id
    r44bud_names={r44bud_lang:r44bud_menu.with_context(lang=r44bud_lang).name for r44bud_lang in ('en_US','ar_001')}
    assert r44bud_names['ar_001'] and r44bud_names['ar_001']!=r44bud_names['en_US'], 'budgets: %s has no Arabic name'%r44bud_menu_id
    r44bud_menus[r44bud_model]=r44bud_names
r44bud_cvr_menu=env.ref('jakh_operations.menu_project_control_report')
assert r44bud_cvr_menu.action==env.ref('jakh_operations.action_project_control_report'), 'budgets: the CVR menu must keep its action'
# The workflows: their states, and the steps that write project-control facts or accounting.
r44bud_states={r44bud_model:sorted(dict(env[r44bud_model]._fields['state']._description_selection(env)))
               for r44bud_model in ('jakh.project.budget.revision','jakh.project.forecast','jakh.project.cash.forecast','jakh.boq.location.budget','jakh.cost.allocation')}
assert r44bud_states['jakh.project.budget.revision']==['approved','draft','rejected','submitted'], 'budgets: budget revision states %r'%(r44bud_states,)
assert r44bud_states['jakh.project.forecast']==['approved','draft','rejected','submitted'], 'budgets: cost forecast states %r'%(r44bud_states,)
assert {'draft','submitted','approved','rejected'}<=set(r44bud_states['jakh.project.cash.forecast']), 'budgets: cash forecast states %r'%(r44bud_states,)
assert r44bud_states['jakh.boq.location.budget']==['approved','draft','rejected','submitted'], 'budgets: building budget states %r'%(r44bud_states,)
assert r44bud_states['jakh.cost.allocation']==['draft','posted','reversed'], 'budgets: overhead allocation states %r'%(r44bud_states,)
r44bud_writers={}
for r44bud_model,r44bud_method in (('jakh.project.budget.revision','action_approve'),('jakh.project.forecast','action_approve'),
                                   ('jakh.project.cash.forecast','action_approve'),('jakh.cost.allocation','action_post')):
    r44bud_source=''.join(r44bud_inspect.getsource(r44bud_class.__dict__[r44bud_method]) for r44bud_class in type(env[r44bud_model]).__mro__
                          if r44bud_method in r44bud_class.__dict__)
    r44bud_writers['%s.%s'%(r44bud_model,r44bud_method)]='_record(' in r44bud_source
assert all(r44bud_writers.values()), 'budgets: the approval or posting no longer writes the project-control fact: %r'%(r44bud_writers,)
for r44bud_model in ('jakh.project.budget.revision','jakh.project.forecast','jakh.project.cash.forecast','jakh.boq.location.budget'):
    for r44bud_method in ('action_submit','action_reject'):
        r44bud_source=''.join(r44bud_inspect.getsource(r44bud_class.__dict__[r44bud_method]) for r44bud_class in type(env[r44bud_model]).__mro__
                              if r44bud_method in r44bud_class.__dict__ and r44bud_class.__module__.startswith(('odoo.addons.jakh_','jakh_erp.addons.jakh_')))
        assert '_record(' not in r44bud_source and 'account.move' not in r44bud_source, 'budgets: %s.%s writes facts'%(r44bud_model,r44bud_method)
# The approval engine routes the four documents: rejection allowed, no return for revision, the final step runs the
# document's own approval (Construction Director or Finance).
r44bud_bound=r44bud_approvals._models_with_approval(env)
for r44bud_model in ('jakh.project.budget.revision','jakh.project.forecast','jakh.project.cash.forecast','jakh.boq.location.budget'):
    r44bud_spec=env[r44bud_model]._jakh_approval
    assert r44bud_model in r44bud_bound and r44bud_spec['reject'] and not r44bud_spec['return'], 'budgets: %s approval binding'%r44bud_model
    assert set(r44bud_spec['groups'])=={'jakh_core.group_manager','jakh_core.group_finance'}, 'budgets: %s approvers'%r44bud_model
# Who reads them: the demonstration company (every company elsewhere); its named project manager and CFO when present,
# else any internal user with those roles, each with their own access and company, in English and Arabic.
r44bud_manifest=json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest') or '{}')
r44bud_companies=(env['res.company'].browse(r44bud_manifest['company_id']).exists() if r44bud_manifest.get('company_id')
                  else env['res.company'].search([]))
r44bud_readers={}
for r44bud_company in r44bud_companies:
    for r44bud_code,r44bud_group in (('project_manager','jakh_core.group_project_manager'),('cfo','jakh_core.group_finance')):
        r44bud_user=env['res.users'].search([('login','=','staff.'+r44bud_code),('share','=',False),('company_ids','in',r44bud_company.ids)],limit=1)
        if not r44bud_user:
            r44bud_user=env.ref(r44bud_group).all_user_ids.filtered(lambda r44bud_u: r44bud_u.active and not r44bud_u.share
                and r44bud_company in r44bud_u.company_ids and not r44bud_u._is_admin()).sorted('id')[:1]
        if not r44bud_user:
            continue
        r44bud_row={}
        for r44bud_lang in ('en_US','ar_001'):
            env.invalidate_all()   # each reader computes its own figures: nothing another account read is reused
            r44bud_ctx={'lang':r44bud_lang,'allowed_company_ids':r44bud_company.ids,'tz':'Asia/Dubai'}
            r44bud_counts={}
            for r44bud_menu_id,r44bud_action_id,r44bud_model in r44bud_screens:
                r44bud_Model=env[r44bud_model].with_user(r44bud_user).with_context(**r44bud_ctx)
                if not r44bud_Model.has_access('read'):
                    continue
                r44bud_views=r44bud_Model.get_views([(False,'list'),(False,'form')])
                assert r44bud_views['views']['list']['arch'] and r44bud_views['views']['form']['arch'], 'budgets: %s views for %s'%(r44bud_model,r44bud_user.login)
                r44bud_counts[r44bud_model]=r44bud_Model.search_count([('company_id','=',r44bud_company.id)])
            r44bud_project=env['project.project'].with_user(r44bud_user).with_context(**r44bud_ctx).search(
                [('company_id','=',r44bud_company.id),('jakh_wbs_ids','!=',False)],limit=1)
            if r44bud_project:
                r44bud_rows=env['jakh.project.control.report'].with_user(r44bud_user).with_context(**r44bud_ctx)._calculation_rows(
                    r44bud_project,r44bud_fields.Date.context_today(r44bud_project))
                r44bud_counts['cvr_rows']=len(r44bud_rows)
            r44bud_row[r44bud_lang]=r44bud_counts
        assert r44bud_row['en_US']==r44bud_row['ar_001'], 'budgets: %s reads different counts in Arabic'%r44bud_user.login
        r44bud_readers['%s/%s'%(r44bud_company.id,r44bud_code)]=dict(r44bud_row['en_US'],account=r44bud_user.login)
assert r44bud_readers, 'budgets: nobody with the project manager or Finance role to read the budget screens'
# Least privilege: an internal user without Financial Data sees no budget amount on these screens.
r44bud_plain=env['res.users'].search([('share','=',False),('active','=',True)],order='id').filtered(
    lambda r44bud_u: not r44bud_u.has_group('jakh_core.group_financial') and not r44bud_u._is_admin())[:1]
r44bud_hidden={}
if r44bud_plain:
    env.invalidate_all()
    for r44bud_model,r44bud_field in (('jakh.wbs','budget_amount'),('jakh.project.budget.revision','proposed_budget'),
                                      ('jakh.project.forecast','forecast_final_cost'),('jakh.project.cash.forecast','amount'),
                                      ('jakh.cost.allocation','amount')):
        r44bud_visible=env[r44bud_model].with_user(r44bud_plain).fields_get()
        assert r44bud_field not in r44bud_visible, 'budgets: %s.%s is shown without Financial Data'%(r44bud_model,r44bud_field)
        r44bud_hidden[r44bud_model]=r44bud_field
env.cr.rollback()
r44_budgets={'screens':r44bud_menus,'states':r44bud_states,'fact_writing_steps':sorted(r44bud_writers),'readers':r44bud_readers,
             'amounts_hidden_without_financial_data':r44bud_hidden,'read_only':True}
'''
