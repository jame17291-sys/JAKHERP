"""R44 acceptance for the demonstration's owner-chosen settings (feature `settings`).

Run in the release's ERP shell after the module upgrade, with a superuser ``env`` and ``json``/``api`` in scope.
Read-only (rolled back at the end); passes on a demonstration database before and after the `settings` demo phase:
every setting the phase switches on exists as the settings page defines it (the implied group and the groups it is
added to, the MTO route, the companies' audit trail and purchase approval fields, the AI review switch), none of them
needs a module, the four settings left out of R44 are modules that stay uninstalled, and the settings page, the
purchase order form, the leads screens and the recurring plans load in English and Arabic for the administrator.
Whether each setting is on is reported, not asserted (the demo phase switches them on; its verify() requires them).
"""

CHECK = r'''
# R44 settings: the demonstration's owner-chosen settings, as the settings page defines them. Read-only, rolled back.
from lxml import etree as r44set_etree
r44set_Settings=env['res.config.settings']
r44set_expected={'group_analytic_accounting':('analytic.group_analytic_accounting',['base.group_user']),
                 'group_stock_production_lot':('stock.group_production_lot',['base.group_portal','base.group_user']),
                 'group_lot_on_delivery_slip':('stock.group_lot_on_delivery_slip',['base.group_portal','base.group_user']),
                 'group_stock_tracking_owner':('stock.group_tracking_owner',['base.group_user']),
                 'group_lot_on_invoice':('stock_account.group_lot_on_invoice',['base.group_user']),
                 'group_use_lead':('crm.group_use_lead',['base.group_user']),
                 'group_use_recurring_revenues':('crm.group_use_recurring_revenues',['base.group_user'])}
r44set_classified={r44set_row[0]:r44set_row for r44set_row in r44set_Settings._get_classified_fields(list(r44set_expected))['group']}
assert sorted(r44set_classified)==sorted(r44set_expected), 'R44 settings: group settings missing %r'%(sorted(set(r44set_expected)-set(r44set_classified)),)
r44set_on={}
for r44set_name,(r44set_xmlid,r44set_targets) in r44set_expected.items():
    r44set_groups,r44set_implied=r44set_classified[r44set_name][1],r44set_classified[r44set_name][2]
    assert r44set_implied==env.ref(r44set_xmlid) and sorted(r44set_groups.get_external_id().values())==r44set_targets, 'R44 settings: %s is defined differently: %r'%(r44set_name,(r44set_implied.get_external_id(),r44set_groups.get_external_id()))
    assert r44set_implied._is_light_groups(), 'R44 settings: %s would make every user a regular user'%(r44set_xmlid,)
    r44set_on[r44set_name]=all(r44set_implied in r44set_group.all_implied_ids for r44set_group in r44set_groups)
r44set_fields=('restrictive_audit_trail','po_order_approval','po_double_validation','po_double_validation_amount','replenish_on_order',
               'jakh_ai_enabled','jakh_ai_provider','jakh_ai_preset_ids','jakh_ai_company_enabled')+tuple(r44set_expected)
assert all(r44set_field in r44set_Settings._fields for r44set_field in r44set_fields), 'R44 settings: settings fields missing %r'%([r44set_field for r44set_field in r44set_fields if r44set_field not in r44set_Settings._fields],)
assert r44set_Settings._fields['jakh_ai_enabled'].config_parameter=='jakh_ai.enabled', 'R44 settings: the AI review switch is not jakh_ai.enabled'
assert all(r44set_field in env['res.company']._fields for r44set_field in ('restrictive_audit_trail','po_double_validation','po_double_validation_amount','jakh_ai_enabled')), 'R44 settings: company fields missing'
assert dict(env['res.company']._fields['po_double_validation'].selection)['two_step'], 'R44 settings: two-step purchase approval missing'
r44set_route=env.ref('stock.route_warehouse0_mto',raise_if_not_found=False)
assert r44set_route and r44set_route._name=='stock.route', 'R44 settings: the Replenish on Order (MTO) route is missing'
assert 'recurring_revenue' in env['crm.lead']._fields and 'recurring_plan' in env['crm.lead']._fields and 'crm.recurring.plan' in env, 'R44 settings: recurring revenues missing'
# Left out of R44: each is a module (the release counts installed modules); none is installed.
r44set_left_out={'Margin Analysis':'product_margin','Expiration Dates':'product_expiry','Landed Costs':'stock_landed_costs','Dropshipping':'stock_dropshipping'}
r44set_modules={r44set_row.name:r44set_row.state for r44set_row in env['ir.module.module'].sudo().search([('name','in',list(r44set_left_out.values()))])}
assert all(r44set_modules.get(r44set_module,'uninstalled')=='uninstalled' for r44set_module in r44set_left_out.values()), 'R44 settings: a module left out of R44 is installed: %r'%(r44set_modules,)
assert all(r44set_Settings._fields['module_'+r44set_module].type=='boolean' for r44set_module in r44set_left_out.values()), 'R44 settings: the settings left out are not module settings'
# The screens, for the administrator, in English and Arabic.
r44set_admin=env.ref('base.user_admin')
r44set_company=r44set_admin.company_id
r44set_shown={}
for r44set_lang in ('en_US','ar_001'):
    r44set_env=env(user=r44set_admin.id,context=dict(env.context,lang=r44set_lang,allowed_company_ids=[r44set_company.id]))
    r44set_arch=r44set_etree.fromstring(r44set_env['res.config.settings'].get_views([(False,'form')])['views']['form']['arch'])
    r44set_names={r44set_node.get('name') for r44set_node in r44set_arch.iter('field')}
    r44set_needed={'group_analytic_accounting','restrictive_audit_trail','group_stock_production_lot','group_lot_on_delivery_slip','group_stock_tracking_owner',
                   'group_lot_on_invoice','replenish_on_order','po_order_approval','po_double_validation_amount','group_use_lead','group_use_recurring_revenues','jakh_ai_enabled'}
    assert r44set_needed<=r44set_names, 'R44 settings: the settings page lacks %r (%s)'%(sorted(r44set_needed-r44set_names),r44set_lang)
    r44set_labels=r44set_env['res.config.settings'].fields_get(sorted(r44set_needed),['string'])
    r44set_shown[r44set_lang]={r44set_key:r44set_value['string'] for r44set_key,r44set_value in r44set_labels.items()}
    r44set_po=r44set_etree.fromstring(r44set_env['purchase.order'].get_views([(False,'form')])['views']['form']['arch'])
    assert any(r44set_node.get('name')=='button_approve' for r44set_node in r44set_po.iter('button')), 'R44 settings: the purchase order form has no Approve button (%s)'%r44set_lang
    for r44set_type in ('list','kanban','form'):
        assert r44set_env['crm.lead'].with_context(default_type='lead').get_views([(False,r44set_type)])['views'][r44set_type]['arch'], 'R44 settings: the leads %s view does not load (%s)'%(r44set_type,r44set_lang)
    assert r44set_env['crm.recurring.plan'].get_views([(False,'list')])['views']['list']['arch'], 'R44 settings: the recurring plans do not load (%s)'%r44set_lang
r44set_untranslated=sorted(r44set_key for r44set_key in r44set_shown['en_US'] if r44set_shown['ar_001'][r44set_key]==r44set_shown['en_US'][r44set_key])
assert not r44set_untranslated, 'R44 settings: labels without Arabic: %r'%(r44set_untranslated,)
r44set_icp=env['ir.config_parameter'].sudo()
r44set_state={'groups_on':r44set_on,'mto_route_active':r44set_route.active,
              'companies':{r44set_row.name:[r44set_row.currency_id.name,r44set_row.restrictive_audit_trail,r44set_row.po_double_validation,r44set_row.po_double_validation_amount,r44set_row.jakh_ai_enabled] for r44set_row in env['res.company'].sudo().search([],order='id')},
              'ai_review_on':r44set_icp.get_bool('jakh_ai.enabled'),'ai_designations':r44set_icp.get_str('jakh_ai.designations') or '','ai_provider':r44set_icp.get_str('jakh_ai.provider') or 'off'}
env.cr.rollback()
r44_settings={'settings':sorted(r44set_expected),'light_groups':True,'left_out_modules':r44set_modules,'screens':['settings','purchase order','leads','recurring plans'],
              'languages':['en_US','ar_001'],'labels_arabic':len(r44set_shown['ar_001']),'state':r44set_state}
'''
