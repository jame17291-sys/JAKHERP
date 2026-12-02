"""R44 acceptance: Studio part 2, Automation Builder and Report Builder (jakh_designer 20.0.1.3.0).

Run in the release's ERP shell after the module upgrade, with a superuser ``env``, ``json`` and ``api`` in scope.
Read-only: behaviour is exercised only inside savepoints that are rolled back, and the check ends with a rollback.
It does not depend on the R44 automation demo phase (it passes before and after it).
"""

CHECK = r'''
# R44 automation: review fixes, lifecycle, curated report columns, three-decimal amounts, audited print.
r44auto_admin=env.ref('base.user_admin')
r44auto_module=env['ir.module.module'].sudo().search([('name','=','jakh_designer'),('state','=','installed')])
assert r44auto_module and r44auto_module.latest_version=='20.0.1.3.0', 'R44 automation: jakh_designer is not 20.0.1.3.0'
r44auto_Rule=env['jakh.designer.automation']
r44auto_Receipt=env['jakh.designer.automation.receipt']
r44auto_Report=env['jakh.designer.report']
for r44auto_model,r44auto_names in ((r44auto_Rule,('stage','failure_code','failure_at')),(r44auto_Receipt,('details','event','actor_id','reason')),
                                   (r44auto_Report,('share_preset_ids',))):
    for r44auto_name in r44auto_names:
        assert r44auto_name in r44auto_model._fields, 'R44 automation: field %s.%s is missing'%(r44auto_model._name,r44auto_name)
# Lifecycle and translated failure reasons (bug 7): every reason reads in Arabic.
r44auto_stages=[r44auto_value for r44auto_value,r44auto_label in r44auto_Rule._fields['stage'].selection]
assert r44auto_stages==['draft','testing','live','paused'], 'R44 automation: lifecycle stages %r'%(r44auto_stages,)
r44auto_codes=[r44auto_value for r44auto_value,r44auto_label in r44auto_Rule._fields['failure_code'].selection]
assert set(r44auto_codes)=={'owner_archived','owner_rights','owner_company','checks','population','action'}, 'R44 automation: failure reasons %r'%(r44auto_codes,)
r44auto_ar=r44auto_Rule.with_context(lang='ar_001')
r44auto_en=dict(r44auto_Rule.with_context(lang='en_US')._fields['failure_code']._description_selection(r44auto_Rule.with_context(lang='en_US').env))
r44auto_arabic=dict(r44auto_ar._fields['failure_code']._description_selection(r44auto_ar.env))
assert all(r44auto_arabic[r44auto_code]!=r44auto_en[r44auto_code] for r44auto_code in r44auto_codes), 'R44 automation: a pause reason has no Arabic'
r44auto_ar_status=dict(r44auto_Receipt.with_context(lang='ar_001')._fields['status']._description_selection(r44auto_Receipt.with_context(lang='ar_001').env))
assert r44auto_ar_status['done']!='Done', 'R44 automation: delivery outcomes read as raw English codes'
# Rules saved before R44 keep their rows: their stage is read from "enabled"; no paused rule keeps an active schedule.
env.cr.execute("SELECT count(*) FROM jakh_designer_automation a JOIN ir_cron c ON c.id=a.cron_id WHERE c.active AND NOT (a.enabled OR a.stage='live')")
assert env.cr.fetchone()[0]==0, 'R44 automation: a rule that is not Live keeps an active schedule'
r44auto_legacy=r44auto_Rule._normalized({'trigger':'changed','watch_field':'name','action':'activity','field':'','value':'','summary':'S'})
assert r44auto_legacy['trigger']=={'kind':'save','fields':['name']}, 'R44 automation: pre-R44 rules are not read compatibly'
# Bug 2 and the event triggers, exercised as the platform owner inside a rolled-back savepoint.
r44auto_owner=r44auto_Rule.with_user(r44auto_admin).with_context(allowed_company_ids=[r44auto_admin.company_id.id])
r44auto_project=env['project.project'].with_context(active_test=False).search([('company_id','in',[r44auto_admin.company_id.id,False])],limit=1)
r44auto_behaviour={}
if r44auto_project:
    env.flush_all()
    r44auto_save=env.cr.savepoint()
    try:
        r44auto_saved=r44auto_owner.save_rule('R44 acceptance','jakh.document',r44auto_admin.company_id.id,{'schema':2,
            'trigger':{'kind':'save','fields':['authority']},'match':'all','conditions':[],'catch_up':False,
            'actions':[{'kind':'todo','to':{'type':'owner'},'summary':'R44 acceptance','note':'','days':0}]})
        r44auto_owner.set_stage(r44auto_saved['id'],'live')
        r44auto_cron=r44auto_Rule.sudo().browse(r44auto_saved['id']).cron_id
        r44auto_doc=env['jakh.document'].with_user(r44auto_admin).create({'name':'R44 acceptance','code':'R44-ACCEPT','project_id':r44auto_project.id})
        r44auto_new=r44auto_Receipt.sudo().search_count([('rule_id','=',r44auto_saved['id']),('status','=','done')])
        r44auto_doc.with_user(r44auto_admin).write({'authority':'R44 acceptance'})
        r44auto_changed=r44auto_Receipt.sudo().search_count([('rule_id','=',r44auto_saved['id']),('status','=','done')])
        r44auto_dry=r44auto_owner.dry_run(r44auto_saved['id'],r44auto_doc.id)
        r44auto_owner.set_stage(r44auto_saved['id'],'paused')
        r44auto_behaviour={'new_record_empty_field':r44auto_new,'after_change':r44auto_changed,'dry_run_actions':len(r44auto_dry['actions']),
                           'cron_after_pause':bool(r44auto_cron.active)}
    finally:
        r44auto_save.close()
        env.invalidate_all()
    assert r44auto_behaviour=={'new_record_empty_field':0,'after_change':1,'dry_run_actions':1,'cron_after_pause':False}, 'R44 automation: rule behaviour %r'%(r44auto_behaviour,)
env.invalidate_all()
# Report Builder as the owner: curated columns with linked records; every company of the person; three decimals.
r44auto_reports=r44auto_Report.with_user(r44auto_admin)
r44auto_catalog=r44auto_reports._field_catalog('purchase.order')
r44auto_offered={r44auto_item['string'] for r44auto_item in r44auto_catalog.values() if r44auto_item['offered']}
for r44auto_technical in ('Show Receive Button','Jakh External Scope','Default Sales Price Include'):
    assert r44auto_technical not in r44auto_offered, 'R44 automation: technical column offered: %s'%r44auto_technical
assert not [r44auto_label for r44auto_label in r44auto_offered if r44auto_label.lower().startswith('technical')], 'R44 automation: a technical column is offered'
for r44auto_link in ('partner_id.display_name','project_id.display_name','project_id.user_id.display_name','project_id.partner_id.display_name'):
    assert r44auto_catalog.get(r44auto_link,{}).get('type')=='link', 'R44 automation: linked column %s missing'%r44auto_link
r44auto_companies=sorted(r44auto_item['id'] for r44auto_item in r44auto_reports.with_context(allowed_company_ids=[r44auto_admin.company_id.id]).get_report_catalog()['companies'])
assert r44auto_companies==sorted(r44auto_admin.company_ids.ids), 'R44 automation: report companies %r'%(r44auto_companies,)
r44auto_kwd=env['res.currency'].with_context(active_test=False).search([('name','=','KWD')],limit=1)
assert r44auto_kwd and r44auto_kwd.decimal_places==3 and r44auto_reports._xlsx_money_format(r44auto_kwd)=='#,##0.000', 'R44 automation: three-decimal amounts'
# HTML print is audited like CSV and Excel (rolled back).
env.flush_all()
r44auto_save=env.cr.savepoint()
try:
    r44auto_saved=r44auto_reports.with_context(allowed_company_ids=[r44auto_admin.company_id.id]).save_report('R44 acceptance','jakh.document',
        r44auto_admin.company_id.id,{'columns':['name','project_id.display_name'],'group_by':'','filters':[],'order':'id asc'})
    env['ir.actions.report'].with_user(r44auto_admin)._render_qweb_html('jakh_designer.report_document',[r44auto_saved['id']])
    r44auto_printed=env['jakh.audit.event'].sudo().search_count([('resource_model','=','jakh.designer.report'),('resource_id','=',r44auto_saved['id']),('operation','=','export.html')])
finally:
    r44auto_save.close()
    env.invalidate_all()
assert r44auto_printed==1, 'R44 automation: HTML print is not audited'
# "Automation history" on the supported forms.
r44auto_arch=env['jakh.purchase.request'].with_user(r44auto_admin).get_view(env.ref('jakh_operations.request_form').id,'form')['arch']
assert 'jakh_automation_history' in r44auto_arch, 'R44 automation: no Automation history on the requisition form'
r44auto_rules=r44auto_Rule.sudo().search([])
r44_automation={'module':r44auto_module.latest_version,'stages':r44auto_stages,'pause_reasons':len(r44auto_codes),'behaviour':r44auto_behaviour,
                'curated_columns':len(r44auto_offered),'linked_columns':sum(1 for r44auto_item in r44auto_catalog.values() if r44auto_item['type']=='link'),
                'report_companies':len(r44auto_companies),'kwd_format':'#,##0.000','print_audited':True,
                'rules':len(r44auto_rules),'live_rules':sum(1 for r44auto_row in r44auto_rules if r44auto_row._stage()=='live')}
env.cr.rollback()
'''
