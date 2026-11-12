exec(open('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/audit_demo_coverage.py').read().split('with Registry')[0])
with Registry(c['database']).cursor() as cr:
 root=api.Environment(cr,1,{})
 env=api.Environment(cr,root.ref('base.user_admin').id,{'allowed_company_ids':[3],'lang':'en_US'})
 menus=env['ir.ui.menu'].load_menus(False)
 for key,row in list(menus.items())[:3]:print(key,row)
 for model in ['jakh.purchase.request','jakh.payment.certificate']:
  v=env[model].get_view(view_type='form');print(model,list(v),v['arch'][:100])
