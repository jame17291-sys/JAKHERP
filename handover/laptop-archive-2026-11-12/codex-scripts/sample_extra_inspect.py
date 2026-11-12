exec(open('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/sample_inspect.py').read().split('models=')[0])
with Registry(c['database']).cursor() as cr:
 env=api.Environment(cr,1,{'allowed_company_ids':[3],'lang':'en_US'})
 for model in ['stock.package.type','stock.storage.category','hr.resume.line','hr.employee.skill','project.role','crm.team.member','sale.order.template.line','quotation.document','jakh.returnable.writedown.line']:
  M=env[model]
  print(model,[(n,f.type,getattr(f,'comodel_name',None)) for n,f in M._fields.items() if f.required and not f.related and not f.compute])
 print('Owner preset:',env.ref('base.user_admin').jakh_access_preset_id.name)
 print('Returnable categories:',env['product.category'].search([('jakh_tracking_class','=','returnable')]).mapped('name'))
