exec(open('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/sample_inspect.py').read().split('models=')[0])
c=cfg['customers']['b'];odoo.tools.config.parse_config(['-c',c['config'],'--no-http'],setup_logging=True)
from expand_sales_demo import Coverage, financial_baseline, verify_financial_baseline, KEY
from seed_construction_demo import offline_only
with Registry(c['database']).cursor() as cr, offline_only():
 root=api.Environment(cr,1,{})
 manifest=json.loads(root['ir.config_parameter'].get_str('jakh.sales_demo.manifest'))
 env=api.Environment(cr,root.ref('base.user_admin').id,{'allowed_company_ids':[3],'lang':'en_US','no_reset_password':True})
 before=financial_baseline(env)
 changes=Coverage(env,manifest).labels()
 report=verify_financial_baseline(env,before)
 data=json.loads(root['ir.config_parameter'].get_str(KEY));data['label_changes']+=changes
 root['ir.config_parameter'].set_str(KEY,json.dumps(data))
 if '--commit' in sys.argv:cr.commit()
 else:cr.rollback()
 print(json.dumps({'extra_labels':len(changes),'financial_integrity':report,'committed':'--commit' in sys.argv}))
