from pathlib import Path
import sys,json
BASE=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base');ERP=BASE.parent/'erp'
cfg=json.loads((ERP/'work/sample1/staging.json').read_text());c=cfg['customers']['b']
import odoo
from odoo import api
from odoo.modules.registry import Registry
from odoo.tools.safe_eval import safe_eval
odoo.tools.config.parse_config(['-c',c['config'],'--no-http'],setup_logging=True)
with Registry(c['database']).cursor() as cr:
 root=api.Environment(cr,1,{})
 assert root['ir.config_parameter'].get_bool('jakh_branding.demonstration_database')
 manifest=json.loads(root['ir.config_parameter'].get_str('jakh.sales_demo.manifest'));company=manifest['company_id']
 env=api.Environment(cr,root.ref('base.user_admin').id,{'allowed_company_ids':[company],'lang':'en_US'})
 rows=[]
 for menu in root['ir.ui.menu'].search([('active','=',True),('action','!=',False)]):
  action=menu.action
  if action._name!='ir.actions.act_window' or action.res_model not in env:continue
  model=env[action.res_model]
  if model._transient or action.res_model.startswith(('ir.','res.','base.','mail.','iap.','auth_','web.','gamification.','bus.','onboarding.','utm.')):continue
  domain=[]
  if 'company_id' in model._fields:domain=[('company_id','in',[False,company])]
  if not model.has_access('read'):continue
  try:
   with cr.savepoint():
    total=model.search_count(domain)
    effective=None
    try:
     d=safe_eval(action.domain or '[]',{'uid':env.uid,'user':env.user,'context':env.context,'active_id':False,'active_ids':[]})
     effective=model.search_count(domain+d)
    except Exception:pass
    parents=[];p=menu
    while p:parents.append(p.name);p=p.parent_id
    rows.append({'menu_id':menu.id,'path':' / '.join(reversed(parents)),'action_id':action.id,'model':action.res_model,'records':total,'action_records':effective})
  except Exception as e:rows.append({'menu_id':menu.id,'model':action.res_model,'error':type(e).__name__})
 dest=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/demo-coverage-final-copy.json');dest.write_text(json.dumps(rows,indent=2)+'\n')
 print('Business menu actions:',len(rows))
 for r in rows:
  if r.get('records')==0:print(r['model'],r['path'])
