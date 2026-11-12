import json,subprocess,os
from pathlib import Path
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');BASE=ERP.parent/'wt-continuity-base'
cfg=json.loads((BASE/'work/cup/staging.json').read_text());c=cfg['customers']['a']
env=dict(os.environ,PYTHONPATH=cfg['source'],PATH=str(ERP.parent/'.local-tools/rtlcss/node_modules/.bin')+':'+os.environ['PATH'])
subprocess.run([str(ERP.parent/'.venv/bin/python'),'-B','-m','odoo','-c',c['config'],'-u','jakh_core','--stop-after-init','--no-http','--max-cron-threads=0'],env=env,check=True)
