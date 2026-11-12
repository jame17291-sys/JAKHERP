from pathlib import Path
import sys,json
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');sys.path.insert(0,str(ERP/'scripts'))
root=Path(sys.argv[1]);cfg=json.loads((root/'staging.json').read_text());c=cfg['customers']['b' if '--customer-b' in sys.argv else 'a']
import odoo
from odoo import api
from odoo.modules.registry import Registry
odoo.tools.config.parse_config(['-c',c['config'],'--no-http','--max-cron-threads=0'],setup_logging=True)
from expand_sales_demo import refresh_personal_examples as run
with Registry(c['database']).cursor() as cr:
 rootenv=api.Environment(cr,1,{})
 manifest=json.loads(rootenv['ir.config_parameter'].get_str('jakh.sales_demo.manifest'))
 env=api.Environment(cr,rootenv.ref('base.user_admin').id,{'allowed_company_ids':[manifest['company_id']], 'lang':'en_US','no_reset_password':True,'mail_notify_force_send':False})
 result=run(env,commit='--commit' in sys.argv)
 output=Path(sys.argv[2]);output.write_text(json.dumps(result,indent=2)+'\n');output.chmod(0o600)
 print(json.dumps({'status':result['status'],'groups':len(result['records']),'labels':len(result['label_changes']),'already_present':result.get('already_present',False),'committed':'--commit' in sys.argv}))
