"""R44 acceptance for the project set-up checklist (feature `setup`).

Run in the release's ERP shell after the module upgrade, with a superuser ``env`` and ``json``/``api`` in scope.
Read-only (rolled back at the end); passes on a demonstration database before and after the `setup` demo
phase: the checklist form with its six step cards and every field and button the steps need, compiled in
English and Arabic; a View-as demonstration account refused as a project team member (the check raises
before anything is written) and never offered by the team picker. The number of set-up team lines that still
name a View-as account is reported, not asserted (the demo phase aligns them; its verify() requires 0).
"""

CHECK = r'''
# R44 setup: project set-up checklist and its team. Read-only, rolled back.
from lxml import etree as r44setup_etree
r44setup_version=env['ir.module.module'].sudo().search([('name','=','jakh_workflow'),('state','=','installed')]).latest_version
assert r44setup_version=='20.0.2.12.0', 'R44 set-up checklist: jakh_workflow %r installed'%(r44setup_version,)
r44setup_Team=env['jakh.project.onboarding.team']
assert callable(getattr(type(r44setup_Team),'_jakh_refuse_view_as',None)), 'R44 set-up checklist: the View-as team refusal is missing'
r44setup_domain=[tuple(r44setup_term) if isinstance(r44setup_term,list) else r44setup_term for r44setup_term in r44setup_Team.fields_get(['user_id'])['user_id']['domain']]
assert ('jakh_view_as_demo','=',False) in r44setup_domain, 'R44 set-up checklist: the team picker offers View-as accounts: %r'%(r44setup_domain,)
r44setup_personas=env['res.users'].sudo().with_context(active_test=False).search([('jakh_view_as_demo','=',True),('share','=',False)])
r44setup_refused=[]
for r44setup_persona in r44setup_personas:
    try:
        with env.cr.savepoint():
            r44setup_Team._jakh_refuse_view_as(r44setup_persona)
    except Exception as r44setup_error:
        if type(r44setup_error).__name__!='ValidationError':
            raise
        r44setup_refused.append(r44setup_persona.login)
assert sorted(r44setup_refused)==sorted(r44setup_personas.mapped('login')), 'R44 set-up checklist: View-as accounts accepted on a project team: %r'%(sorted(set(r44setup_personas.mapped('login'))-set(r44setup_refused)),)
r44setup_people=env['res.users'].sudo().search([('share','=',False),('jakh_view_as_demo','=',False)],limit=5)
r44setup_Team._jakh_refuse_view_as(r44setup_people)  # people who do the work are accepted
# The form: six step cards, every field and button the steps need; compiled in English and Arabic.
r44setup_view=env.ref('jakh_workflow.onboarding_form')
r44setup_arch=r44setup_view._get_combined_arch()
r44setup_buttons=sorted(r44setup_node.get('name') for r44setup_node in r44setup_arch.iter('button'))
assert r44setup_buttons==sorted(['action_step_project','action_step_project','action_step_boq','action_step_budget','action_apply_team','action_apply_team',
                                  'action_step_activate','action_step_mobilise','action_mobilisation_not_needed']), 'R44 set-up checklist: buttons %r'%(r44setup_buttons,)
r44setup_fields={r44setup_node.get('name') for r44setup_node in r44setup_arch.iter('field')}
r44setup_needed={'name','progress','progress_summary','start_summary','path','estimate_id','new_project_name','client_id','project_id','company_id','team_line_ids'}|{'step_%s%s'%(r44setup_step,r44setup_suffix) for r44setup_step in ('project','boq','budget','team','activate','mobilise') for r44setup_suffix in ('','_note')}
assert r44setup_needed<=r44setup_fields, 'R44 set-up checklist: fields missing %r'%(sorted(r44setup_needed-r44setup_fields),)
r44setup_reapply=[r44setup_node for r44setup_node in r44setup_arch.iter('button') if r44setup_node.get('name')=='action_apply_team' and r44setup_node.get('confirm')]
assert len(r44setup_reapply)==1 and 'btn-secondary' in r44setup_reapply[0].get('class',''), 'R44 set-up checklist: Re-apply team must be secondary and confirmed'
r44setup_titles={}
for r44setup_lang in ('en_US','ar_001'):
    r44setup_compiled=r44setup_etree.fromstring(env['jakh.project.onboarding'].with_context(lang=r44setup_lang).get_views([(r44setup_view.id,'form')])['views']['form']['arch'])
    assert len(r44setup_compiled.xpath("//li[contains(@class,'jakh-setup-step')]"))==6, 'R44 set-up checklist: six step cards expected (%s)'%r44setup_lang
    r44setup_titles[r44setup_lang]=[r44setup_node.text for r44setup_node in r44setup_compiled.xpath("//h2[contains(@class,'jakh-setup-step-title')]")]
assert r44setup_titles['en_US']==['Project','BOQ','Budget','Team','Review & activate','Mobilise'], 'R44 set-up checklist: titles %r'%(r44setup_titles,)
assert r44setup_titles['ar_001']==['المشروع','جدول الكميات','الموازنة','الفريق','المراجعة والتفعيل','التعبئة والحشد'], 'R44 set-up checklist: Arabic titles %r'%(r44setup_titles['ar_001'],)
r44setup_lines=env['jakh.project.onboarding.team'].sudo().search_count([('user_id.jakh_view_as_demo','=',True)])
env.cr.rollback()
r44_setup={'version':r44setup_version,'view_as_refused':len(r44setup_refused),'picker_excludes_view_as':True,'step_cards':6,
           'form_languages':sorted(r44setup_titles),'reapply_confirmed':True,'team_lines_naming_view_as':r44setup_lines}
'''
