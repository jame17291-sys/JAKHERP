import sys,json,os,socket,configparser
from pathlib import Path
BASE=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base')
sys.path.insert(0,str(BASE/'scripts'))
import native_staging as s
root=BASE/'work/cup';cfg=s.settings(root);c=cfg['customers']['a']
try:
 with socket.create_connection(('127.0.0.1',10330),timeout=1):raise RuntimeError('Stop preview before cache rebuild')
except ConnectionRefusedError:pass
compiler=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/.local-tools/rtlcss/node_modules/.bin')
assert (compiler/'rtlcss').is_file()
cfg['rtlcssBin']=str(compiler)
tmp=root/'staging-rtl-verified.json';s.write_private(tmp,json.dumps(cfg,indent=2)+'\n');os.replace(tmp,root/'staging.json')
os.environ['PATH']=str(compiler)+os.pathsep+os.environ['PATH']
import odoo
from odoo import api
from odoo.modules.registry import Registry
odoo.tools.config.parse_config(['-c',c['config'],'--no-http'],setup_logging=True)
with Registry(c['database']).cursor() as cr:
 env=api.Environment(cr,odoo.SUPERUSER_ID,{})
 assert env['ir.config_parameter'].get_bool('jakh_branding.demonstration_database')
 cr.execute('SELECT id,to_jsonb(t) FROM jakh_project_control_entry t ORDER BY id');before=cr.fetchall()
 generated=env['ir.attachment'].search([('url','=like','/web/assets/%'),('url','=like','%.rtl.min.css')])
 count=len(generated)
 # Only derived CSS bundles are removed; normal attachments and practice data stay.
 assert all(a.url.startswith('/web/assets/') and a.url.endswith('.rtl.min.css') for a in generated)
 generated.unlink()
 cr.execute('SELECT id,to_jsonb(t) FROM jakh_project_control_entry t ORDER BY id');assert before==cr.fetchall()
 cr.commit()
 print(json.dumps({'verified_rtl_compiler_enabled':True,'derived_arabic_css_bundles_invalidated':count,'ledger_rows_preserved':len(before)}))
