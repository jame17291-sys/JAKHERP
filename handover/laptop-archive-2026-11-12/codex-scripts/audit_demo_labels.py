exec(open('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/audit_demo_coverage.py').read().split('with Registry')[0])
import re
with Registry(c['database']).cursor() as cr:
 root=api.Environment(cr,1,{})
 manifest=json.loads(root['ir.config_parameter'].get_str('jakh.sales_demo.manifest'));company=manifest['company_id']
 env=api.Environment(cr,1,{'allowed_company_ids':[company],'lang':'en_US','active_test':False})
 rows=[]
 for name in env.registry:
  M=env[name]
  if M._abstract or M._transient or not M._auto or name.startswith(('ir.','mail.','bus.','auth_','base.','iap.','jakh.audit','jakh.project.control.entry')):continue
  for field in ['name','title','subject']:
   f=M._fields.get(field)
   if not f or f.type!='char' or not f.store or f.compute or f.related:continue
   domain=[(field,'ilike','demo')]
   if 'company_id' in M._fields:domain+=[('company_id','in',[False,company])]
   elif name not in {'fleet.vehicle.model.brand','fleet.vehicle.model','product.category','crm.tag','project.tags','res.partner.category'}:continue
   try:
    with cr.savepoint():
     records=M.search(domain)
     for record in records:
      text=record[field]
      if re.search(r'\bdemo\b',text,re.I):rows.append({'model':name,'id':record.id,'field':field,'label':text,'state':record.state if 'state' in M._fields else None})
   except Exception:pass
 Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/demo-labels-before.json').write_text(json.dumps(rows,indent=2)+'\n')
 from collections import Counter
 print('Matching labels:',len(rows));print(dict(Counter(r['model'] for r in rows)))
 for r in rows[:30]:print(r['model'],r['state'],r['label'])
