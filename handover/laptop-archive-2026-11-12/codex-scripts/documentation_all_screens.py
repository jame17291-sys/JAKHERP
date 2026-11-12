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
 rows=[];tabs=fields=0;started=time.monotonic()
 for screen in index['screens']:
  try:
   result=D.get_screen(screen['id'])
   tabs+=len(result['tabs']);fields+=sum(len(r['fields']) for r in result['tabs'])
   if result['warnings']:rows.append({'id':screen['id'],'path':screen['path'],'warnings':result['warnings']})
  except Exception as exc:rows.append({'id':screen['id'],'path':screen['path'],'error':type(exc).__name__,'message':str(exc)[:160]})
 report={'menu_references':len(index['screens']),'tabs':tabs,'field_references':fields,'limitations':rows,'seconds':round(time.monotonic()-started,3)}
 Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/documentation-coverage-copy.json').write_text(json.dumps(report,indent=2))
 print(json.dumps(report))
