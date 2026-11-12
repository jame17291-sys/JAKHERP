exec(open('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/audit_demo_coverage.py').read().split('with Registry')[0])
with Registry(c['database']).cursor() as cr:
 root=api.Environment(cr,1,{'allowed_company_ids':[3],'lang':'en_US'})
 assert root['ir.config_parameter'].get_bool('jakh_branding.demonstration_database')
 data=json.loads(root['ir.config_parameter'].get_str('jakh.sales_demo.coverage.v1'))
 counts={}
 for model in sorted(set(r['model'] for r in data['records'].values())|{'jakh.report.inbox','jakh.plant.custody','jakh.plant.recovery','jakh.demobilisation.return','jakh.plant.utilisation'}):
  M=root[model];domain=[('company_id','=',data['company_id'])] if 'company_id' in M._fields else []
  counts[model]=M.search_count(domain)
 assert all(len(root[r['model']].with_context(active_test=False).browse(r['ids']).exists())==len(r['ids']) for r in data['records'].values())
 info={'groups':len(data['records']),'cleaned_fields':len(data['label_changes']),'financial_integrity':data['financial_integrity'],
       'personal':data['personal_screen_check'],'portfolio_current':data.get('portfolio_refresh',{}).get('current'),
       'model_counts':counts,'saved_record_ids_valid':True}
 Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/sample-final-inventory.json').write_text(json.dumps(info,indent=2)+'\n')
 print(json.dumps({'groups':info['groups'],'cleaned_fields':info['cleaned_fields'],'training':counts['jakh.training.assignment'],'role_report_inbox':counts['jakh.report.inbox'],'saved_record_ids_valid':True}))
