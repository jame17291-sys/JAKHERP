import sys
from pathlib import Path
from datetime import date
from types import SimpleNamespace
base=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base')
branch=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-plant')
sys.path.insert(0,str(base/'scripts'));import native_staging as s
cfg=s.settings(base/'work/cup')
import odoo
from odoo import api
from odoo.modules.registry import Registry
odoo.tools.config.parse_config(['-c',cfg['customers']['a']['config'],'--no-http'],setup_logging=True)
sys.path.insert(0,str(branch/'scripts'))
from seed_construction_demo import offline_only
from seed_sales_demo_plant import seed_plant_examples
with Registry(cfg['customers']['a']['database']).cursor() as cr:
 root=api.Environment(cr,odoo.SUPERUSER_ID,{})
 company=root['res.company'].search([('name','=','JAKH Demo Contracting LLC')]);assert len(company)==1
 env=api.Environment(cr,root.ref('base.user_admin').id,{'allowed_company_ids':company.ids,'no_reset_password':True,'tracking_disable':True})
 people={code:env['res.users'].search([('login','=','view-as.'+code)],limit=1) for code in ['director','cfo','project_manager','procurement','plant_manager']}
 assert all(people.values())
 project=env['project.project'].search([('company_id','=',company.id),('jakh_workflow_closed','=',False),('name','ilike','Palm Crest')],limit=1)
 contract=env['jakh.project.contract'].search([('project_id','=',project.id)],limit=1)
 aliases={'director':'director','finance':'cfo','project_manager':'project_manager','procurement':'procurement'}
 demo=SimpleNamespace(env=env,company=company,real_today=date.today(),people=people,
  actor_env=lambda role:env(user=people[aliases[role]]),save=lambda *args:None,
  jobs=[{'spec':{'closed':False},'project':project,'contract':contract,'wbs_list':project.jakh_wbs_ids.filtered(lambda w:w.state=='released' and w.budget_amount>0)}],
  suppliers=env['res.partner'].search([('name','ilike','(Demo)'),('supplier_rank','>',0)],limit=1))
 with offline_only():
  result=seed_plant_examples(demo)
  print('PLANT_EXAMPLES_VALIDATED',result)
 cr.rollback()
