from pathlib import Path
import sys,json
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');sys.path.insert(0,str(ERP/'scripts'))
cfg=json.loads((Path(sys.argv[1])/'staging.json').read_text());c=cfg['customers']['b' if '--customer-b' in sys.argv else 'a']
import odoo
from odoo import api
from odoo.modules.registry import Registry
odoo.tools.config.parse_config(['-c',c['config'],'--no-http'],setup_logging=True)
from expand_sales_demo import Coverage, financial_baseline, verify_financial_baseline, KEY
from seed_construction_demo import offline_only
from seed_connected_demo import require_exclusive_database
with Registry(c['database']).cursor() as cr, offline_only():
 root=api.Environment(cr,1,{});assert root['ir.config_parameter'].get_bool('jakh_branding.demonstration_database')
 manifest=json.loads(root['ir.config_parameter'].get_str('jakh.sales_demo.manifest'))
 env=api.Environment(cr,root.ref('base.user_admin').id,{'allowed_company_ids':[manifest['company_id']],'lang':'en_US','no_reset_password':True,'mail_notify_force_send':False})
 require_exclusive_database(env)
 before=financial_baseline(env);seed=Coverage(env,manifest)
 data=json.loads(root['ir.config_parameter'].get_str(KEY))
 with cr.savepoint():
  seed.learning();extra=seed.labels()
  integrity=verify_financial_baseline(env,before)
  data['records'].update(seed.records);data['label_changes']+=extra
  data['personal_screen_check']={'preview_administrators_included':True,'new_record_groups':len(seed.records),'financial_integrity':integrity}
  root['ir.config_parameter'].set_str(KEY,json.dumps(data))
 if '--commit' in sys.argv:cr.commit()
 else:cr.rollback()
 print(json.dumps({'new_groups':len(seed.records),'extra_cleaned_fields':len(extra),'financial_integrity':integrity,'committed':'--commit' in sys.argv}))
