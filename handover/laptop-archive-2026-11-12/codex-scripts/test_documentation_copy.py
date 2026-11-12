from pathlib import Path
import sys,json,time
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');sys.path.insert(0,str(ERP/'scripts'))
cfg=json.loads((ERP/'work/sample1/staging.json').read_text());c=cfg['customers']['b']
import odoo
from odoo import api
from odoo.modules.registry import Registry
odoo.tools.config.parse_config(['-c',c['config'],'--no-http','--addons-path',str(ERP/'work/clean-runtime-20261103-v2/vendor/jakh_erp/addons')+','+str(ERP/'addons')],setup_logging=True)
from seed_construction_demo import offline_only
with Registry(c['database']).cursor() as cr,offline_only():
 root=api.Environment(cr,1,{})
 env=api.Environment(cr,root.ref('base.user_admin').id,{'allowed_company_ids':[3],'lang':'en_US'})
 D=env['jakh.documentation'];t=time.monotonic();index=D.get_index();print('INDEX',len(index['articles']),len(index['screens']),round(time.monotonic()-t,3))
 rows=[]
 for screen in index['screens']:
  if screen['title'] in ['Material requisitions','Payment certificates','Projects','WBS / Budget Lines'] or screen['id']==root.ref('jakh_operations.menu_purchase_requests').id:
   result=D.get_screen(screen['id']);rows.append({'screen':screen['title'],'tabs':[(r['title'],len(r['fields'])) for r in result['tabs']],'buttons':result['buttons'],'warnings':result['warnings']})
 print(json.dumps(rows,ensure_ascii=False))
 Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/documentation-index.json').write_text(json.dumps(index,ensure_ascii=False,indent=2))
