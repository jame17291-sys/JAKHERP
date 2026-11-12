exec(open('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/audit_demo_coverage.py').read().split('with Registry')[0])
sys.path.insert(0,str(ERP/'scripts'))
from expand_sales_demo import financial_baseline,verify_financial_baseline,KEY
from seed_construction_demo import offline_only
with Registry(c['database']).cursor() as cr,offline_only():
 root=api.Environment(cr,1,{});assert root['ir.config_parameter'].get_bool('jakh_branding.demonstration_database')
 manifest=json.loads(root['ir.config_parameter'].get_str('jakh.sales_demo.manifest'))
 data=json.loads(root['ir.config_parameter'].get_str(KEY))
 uid=root['res.users'].search([('login','=',manifest['people']['cfo'])]).id
 env=api.Environment(cr,uid,{'allowed_company_ids':[manifest['company_id']],'lang':'en_US'})
 before=financial_baseline(env)
 env['jakh.project.portfolio.summary'].action_refresh_now()
 row=data['records']['report_portfolio'];previous=env[row['model']].browse(row['ids'])
 if 'report_portfolio_current' not in data['records']:
  schedule=env['jakh.report.schedule'].create({'name':'Portfolio performance — current review','report_type':'portfolio',
   'project_id':previous.project_id.id,'owner_id':env.uid,'frequency':'weekly','next_run_on':previous.next_run_on,
   'recipient_preset_ids':[odoo.Command.set(previous.recipient_preset_ids.ids)]})
  schedule.action_run_now();schedule.action_pause()
  data['records']['report_portfolio_current']={'model':schedule._name,'ids':schedule.ids}
 else:schedule=env['jakh.report.schedule'].browse(data['records']['report_portfolio_current']['ids'])
 assert schedule.delivery_ids[0].state=='generated'
 payload=json.loads(schedule.delivery_ids[0].snapshot)
 assert payload['rows'] and all(row['as_of']==str(odoo.fields.Date.context_today(env.user)) for row in payload['rows'])
 data['portfolio_refresh']={'current':True,'protected_delivery_current':True,'financial_integrity':verify_financial_baseline(env,before)}
 root['ir.config_parameter'].set_str(KEY,json.dumps(data));cr.commit()
 print('Portfolio summary refreshed and current role-scoped delivery generated; all existing financial facts unchanged.')
