"""Offline upgrade of the marked retained preview; no practice-data reset."""
from pathlib import Path
import sys,json,subprocess,os,hashlib
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');BASE=ERP.parent/'wt-continuity-base';WORK=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work')
cfg=json.loads((BASE/'work/cup/staging.json').read_text());c=cfg['customers']['a']
import odoo
from odoo import api
from odoo.modules.registry import Registry
odoo.tools.config.parse_config(['-c',c['config'],'--no-http'],setup_logging=True)
def snapshot():
 with Registry(c['database']).cursor() as cr:
  env=api.Environment(cr,1,{})
  assert env['ir.config_parameter'].get_bool('jakh_branding.demonstration_database')
  result={}
  tables=['jakh_project_control_entry','account_move','account_move_line','purchase_order','stock_picking','hr_expense','jakh_training_assignment','jakh_project_contract','jakh_payment_certificate','res_groups_users_rel']
  from psycopg2 import sql
  for table in tables:
   cr.execute(sql.SQL('SELECT to_jsonb(t)::text FROM {} t ORDER BY to_jsonb(t)::text').format(sql.Identifier(table)));rows=cr.fetchall()
   result[table]={'rows':len(rows),'sha256':hashlib.sha256(json.dumps(rows).encode()).hexdigest()}
  cr.execute("SELECT to_jsonb(t)::text FROM ir_attachment t WHERE NOT (public IS TRUE AND COALESCE(url,'') LIKE '/web/assets/%%' AND COALESCE(res_model,'')='ir.ui.view' AND COALESCE(res_id,-1)=0 AND COALESCE(create_uid,-1)=1) ORDER BY id");rows=cr.fetchall()
  result['business_attachments']={'rows':len(rows),'sha256':hashlib.sha256(json.dumps(rows).encode()).hexdigest()}
  return result
if sys.argv[1]=='before':
 data=snapshot();(WORK/'documentation-practice-before.json').write_text(json.dumps(data,indent=2)+'\n');print('Financial, operational, personal, attachment and user-membership baseline captured.')
else:
 expected=json.loads((WORK/'documentation-practice-before.json').read_text())
 with Registry(c['database']).cursor() as cr:
  env=api.Environment(cr,1,{})
  env.ref('jakh_core.action_guides').with_context(lang='ar_001').write({'name':'الوثائق'})
  env.ref('jakh_core.menu_guides').with_context(lang='ar_001').write({'name':'الوثائق'})
  sys.path.insert(0,str(ERP/'scripts'));from regenerate_rtl_assets import regenerate
  assets=regenerate(env);cr.commit()
 actual=snapshot();assert actual==expected, 'Practice data or membership facts changed during documentation upgrade'
 (WORK/'documentation-preview-integrity.json').write_text(json.dumps({'practice_and_permissions_unchanged':True,'tables':actual,'assets':{k:v for k,v in assets.items() if k!='urls'}},indent=2)+'\n')
 print('Documentation updated; all captured practice data, financial rows, attachments and role memberships unchanged.')
