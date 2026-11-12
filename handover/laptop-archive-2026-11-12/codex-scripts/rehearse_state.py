import sys,json,hashlib
from pathlib import Path
repo=Path(sys.argv[1]).resolve();root=Path(sys.argv[2]).resolve();mode=sys.argv[3]
sys.path.insert(0,str(repo/'scripts'))
import native_staging
cfg=native_staging.settings(root)
assert cfg['customers']['a']['initialized']
import odoo
from odoo import api,SUPERUSER_ID
extra = ['--addons-path', cfg['source']+'/odoo/addons,/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-plant/addons'] if mode == 'after' else []
odoo.tools.config.parse_config(['-c',cfg['customers']['a']['config'],'--no-http','--max-cron-threads=0']+extra,setup_logging=True)
from odoo.modules.registry import Registry
registry=Registry(cfg['customers']['a']['database'])
with registry.cursor() as cr:
 env=api.Environment(cr,SUPERUSER_ID,{})
 if mode=='seed':
  from seed_sales_demo import run
  from seed_construction_demo import offline_only
  from unittest.mock import patch
  with offline_only(), patch.object(type(env['res.company']), 'iap_enrich_auto', return_value=True):
   run(env,commit=True)
  print('SYNTHETIC_DEMO_SEEDED')
 else:
  cr.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
  tables=[row[0] for row in cr.fetchall()];counts={}
  from psycopg2 import sql
  for table in tables:
   cr.execute(sql.SQL('SELECT COUNT(*) FROM {}').format(sql.Identifier(table)));counts[table]=cr.fetchone()[0]
  cr.execute('SELECT id,to_jsonb(t) FROM jakh_project_control_entry t ORDER BY id')
  ledger={str(row[0]):row[1] for row in cr.fetchall()}
  dst=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work')
  if mode=='before':
   (dst/'upgrade-before.json').write_text(json.dumps({'counts':counts,'ledger':ledger},default=str,sort_keys=True))
   print('BASELINE_CAPTURED',len(tables),'tables',len(ledger),'ledger facts')
  elif mode=='after':
   old=json.loads((dst/'upgrade-before.json').read_text());changed=[]
   for ident,values in old['ledger'].items():
    if ident not in ledger or any(ledger[ident].get(key)!=value for key,value in values.items()):changed.append(ident)
   receipt={'baseline':'746df31','existing_ledger_rows':len(old['ledger']),'existing_ledger_rows_unchanged':not changed,
    'tables_before':len(old['counts']),'tables_after':len(counts),
    'changed_table_counts':{t:{'before':old['counts'].get(t,0),'after':n} for t,n in counts.items() if n!=old['counts'].get(t,0)},
    'new_tables':[t for t in counts if t not in old['counts']]}
   (dst/'upgrade-receipt.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))
   assert not changed,'EXISTING LEDGER ROWS CHANGED'
