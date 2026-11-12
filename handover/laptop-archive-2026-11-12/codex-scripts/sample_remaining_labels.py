exec(open('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/sample_inspect.py').read().split('models=')[0])
c=cfg['customers']['b'];odoo.tools.config.parse_config(['-c',c['config'],'--no-http'],setup_logging=True)
import re
with Registry(c['database']).cursor() as cr:
 env=api.Environment(cr,1,{'allowed_company_ids':[3],'lang':'en_US'})
 fields=['name','title','subject','reason','note','notes','description','material_plan_reference','email','street']
 rows=[]
 for name in env.registry:
  M=env[name]
  if M._abstract or M._transient or not M._auto or name.startswith(('ir.','mail.','bus.','auth_','base.','iap.','jakh.audit','account.','jakh.project.control.entry')):continue
  if 'company_id' not in M._fields:continue
  for n in fields:
   f=M._fields.get(n)
   if not f or f.type not in ('char','text','html') or not f.store or f.compute or f.related:continue
   for row in M.search([('company_id','in',[False,3]),(n,'ilike','demo')]):
    if re.search(r'\bdemo\b',row[n],re.I):rows.append({'model':name,'id':row.id,'field':n,'text':row[n][:180]})
 Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/sample-remaining-labels.json').write_text(json.dumps(rows,indent=2))
 from collections import Counter
 print(dict(Counter((r['model'],r['field']) for r in rows)));print(rows[:10])
