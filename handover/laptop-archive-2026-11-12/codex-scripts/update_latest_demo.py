"""Append the already-tested plant examples to this thread's marked local synthetic target."""
import sys,json,ast,hashlib,subprocess,configparser
from pathlib import Path
BASE=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base')
SOURCE=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp')
sys.path.insert(0,str(BASE/'scripts'))
import native_staging
cfg=native_staging.settings(BASE/'work/cup');customer=cfg['customers']['a']
assert customer['initialized'] and customer['database']=='jakh_staging_a'
parsed=configparser.ConfigParser(interpolation=None);parsed.read(customer['config'])
assert parsed['options']['http_interface']=='127.0.0.1'
assert str(SOURCE/'addons') in parsed['options']['addons_path']
import odoo
from odoo import api
from odoo.modules.registry import Registry
odoo.tools.config.parse_config(['-c',customer['config'],'--no-http'],setup_logging=True)
sys.path.insert(0,str(SOURCE/'scripts'))
from seed_sales_demo import SalesDemo,SCENARIO,ACTORS,JOBS,SUPPLIERS
from seed_sales_demo_plant import seed_plant_examples
from seed_construction_demo import offline_only
KEY='jakh.local_demo.plant_examples.20261103'

def ledger(cr):
 cr.execute('SELECT id,to_jsonb(t) FROM jakh_project_control_entry t ORDER BY id')
 return {i:hashlib.sha256(json.dumps(row,sort_keys=True,default=str).encode()).hexdigest() for i,row in cr.fetchall()}

with Registry(customer['database']).cursor() as cr:
 root=api.Environment(cr,odoo.SUPERUSER_ID,{})
 assert root['ir.config_parameter'].get_bool('jakh_branding.demonstration_database')
 manifest=json.loads(root['ir.config_parameter'].get_str('jakh.sales_demo.manifest'))
 assert manifest['scenario']==SCENARIO
 company=root['res.company'].browse(manifest['company_id']).exists()
 assert len(company)==1 and company.name=='JAKH Demo Contracting LLC'
 cr.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',[KEY+':'+str(company.id)])
 versions={m.name:m.latest_version for m in root['ir.module.module'].search([('state','=','installed'),('name','=like','jakh_%')])}
 expected={p.parent.name:ast.literal_eval(p.read_text())['version'] for p in (SOURCE/'addons').glob('jakh_*/__manifest__.py')}
 assert all(versions.get(name)==version for name,version in expected.items()),'Installed module version mismatch'
 assert 'jakh.report.inbox' in root and 'recovery_start_percent' in root['jakh.project.contract']._fields
 template_checks={}
 for module,codes in [('jakh_operations',['D1','D2','D4','D5','D6']),('jakh_resources',['D3'])]:
  for code in codes:
   record=root.ref(module+'.dashboard_'+code.lower())
   template_checks[code]=json.loads(record.spreadsheet_data)==json.loads((SOURCE/'addons'/module/'data/dashboards'/(code+'.osheet.json')).read_text())
 assert all(template_checks.values()),'Dashboard templates differ; preserve customisations for review'
 before=ledger(cr)
 original=root['ir.config_parameter'].get_str(KEY)
 receipt={'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=SOURCE,text=True).strip(),
  'local_only':True,'all_13_installed_versions_match':True,'dashboard_templates_match':template_checks,
  'existing_ledger_rows_before':len(before),'seed_action':'already_present' if original else 'appended'}
 if original:
  feature=json.loads(original)
  for key,ref in feature['records'].items():
   row=root[ref['model']].browse(ref['id']).exists();assert len(row)==1,(key,'missing; not recreated')
  receipt['example_count']=len(feature['records'])
 else:
  assert not root['maintenance.equipment'].search_count([('company_id','=',company.id),('serial_no','=','JSD-PL-EXAMPLE')]),'Unregistered prior example; stop to avoid duplicates'
  env=api.Environment(cr,root.ref('base.user_admin').id,{'allowed_company_ids':company.ids,'lang':'en_US','no_reset_password':True,'tracking_disable':True,'mail_notify_force_send':False})
  demo=SalesDemo(env);demo.company=env['res.company'].browse(company.id)
  demo.people={code:env['res.users'].search([('login','=',login),('active','=',True),('share','=',False)],limit=1) for code,login in manifest['people'].items()}
  assert all(demo.people.get(code) for code in {*ACTORS.values(),'plant_manager'})
  demo.actors={role:demo.people[code] for role,code in ACTORS.items()}
  specs={item['key']:item for item in JOBS}
  for item in manifest['jobs']:
   project=env['project.project'].browse(item['project_id']).exists()
   contract=env['jakh.project.contract'].browse(item['contract_id']).exists()
   assert project.company_id==demo.company and contract.project_id==project
   if specs[item['key']].get('closed') or project.jakh_workflow_closed:continue
   wbs=project.jakh_wbs_ids.filtered(lambda row:row.state=='released' and row.budget_amount>0 and not row.jakh_is_summary).sorted('budget_amount',reverse=True)
   assert wbs
   demo.jobs.append({'spec':specs[item['key']],'project':project,'contract':contract,'wbs_list':wbs})
  assert demo.jobs
  demo.suppliers=env['res.partner'].search([('name','in',SUPPLIERS),'|',('company_id','=',False),('company_id','=',company.id)])
  assert demo.suppliers
  with offline_only():
   result=seed_plant_examples(demo)
   assert result['plant_workflow_examples']==6 and len(demo.records)==6
   feature={'schema':1,'company_id':company.id,'source_commit':receipt['source_commit'],'records':demo.records}
   root['ir.config_parameter'].set_str(KEY,json.dumps(feature,sort_keys=True))
   root['jakh.project.portfolio.summary']._jakh_refresh()
   after=ledger(cr)
   assert all(after.get(i)==digest for i,digest in before.items()),'An existing ledger row changed'
   cr.commit()
  receipt['example_count']=6
  receipt['new_ledger_rows']=len(after)-len(before)
 after=ledger(cr)
 receipt['existing_ledger_rows_preserved']=all(after.get(i)==digest for i,digest in before.items())
 assert receipt['existing_ledger_rows_preserved']
 destination=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/latest-demo-'+receipt['seed_action']+'.json')
 destination.write_text(json.dumps(receipt,indent=2)+'\n')
 print(json.dumps(receipt,indent=2))
