"""Idempotent fictional local examples; normal role reviews, no financial posting."""
import sys, json, configparser, hashlib
from pathlib import Path
BASE=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base'); ERP=BASE.parent/'erp'
WORK=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work')
sys.path.insert(0,str(BASE/'scripts')); import native_staging as s
cfg=s.settings(BASE/'work/cup'); c=cfg['customers']['a']
import odoo
from odoo import api, Command, fields
from odoo.modules.registry import Registry
odoo.tools.config.parse_config(['-c',c['config'],'--no-http'],setup_logging=True)
sys.path.insert(0,str(ERP/'scripts')); from seed_construction_demo import offline_only
KEY='jakh.local_demo.ecosystem.20261103'
with Registry(c['database']).cursor() as cr, offline_only():
    root=api.Environment(cr,odoo.SUPERUSER_ID,{})
    assert root['ir.config_parameter'].get_bool('jakh_branding.demonstration_database')
    manifest=json.loads(root['ir.config_parameter'].get_str('jakh.sales_demo.manifest'))
    company=root['res.company'].browse(manifest['company_id'])
    assert company.name=='JAKH Demo Contracting LLC'
    def financial_hashes():
        result={}
        for table in ['jakh_project_control_entry','account_move','account_move_line']:
            cr.execute('SELECT to_jsonb(t)::text FROM '+table+' t ORDER BY id')
            result[table]=hashlib.sha256(json.dumps(cr.fetchall()).encode()).hexdigest()
        return result
    before=financial_hashes()
    prior=root['ir.config_parameter'].get_str(KEY)
    env=api.Environment(cr,root.ref('base.user_admin').id,{'allowed_company_ids':company.ids,'lang':'en_US',
        'no_reset_password':True,'tracking_disable':True,'mail_notify_force_send':False})
    people={code:env['res.users'].search([('login','=',login)],limit=1) for code,login in manifest['people'].items()}
    if prior:
        data=json.loads(prior)
    else:
        reviews=[]
        Setup=env['jakh.access.setup']
        for code in ['storekeeper','inventory_manager','quality_hse','hr_manager','project_manager','cfo','accountant']:
            user=people[code]; assert user and user.jakh_access_managed
            values=Setup._target_defaults(user)
            values.update(target_user_id=user.id, reason='Local fictional demonstration: review the integrated stores, expense and training capabilities for this existing designation.')
            review=Setup.create(values); review.action_preview(); review.action_apply(); reviews.append(code)
        project=env['project.project'].browse(next(job['project_id'] for job in manifest['jobs'] if job['key']=='villas'))
        trainer=env(user=people['quality_hse'].id)
        survey=trainer['survey.survey'].create({'title':'Demo | Safe site access — knowledge check',
            'jakh_company_id':company.id,'access_mode':'token','users_login_required':True,
            'scoring_type':'scoring_with_answers','scoring_success_min':100})
        trainer['survey.question'].create({'survey_id':survey.id,'title':'Where should you enter the construction site?',
            'question_type':'simple_choice','constr_mandatory':True,'suggested_answer_ids':[
                Command.create({'value':'Through the controlled entrance after the site briefing','is_correct':True,'answer_score':1}),
                Command.create({'value':'Through any convenient opening'})]})
        course=trainer['jakh.training.course'].create({'name':'Demo | Welcome to Palm Crest — site induction',
            'company_id':company.id,'published':True,'validity_days':365,'assessment_id':survey.id,
            'content':'<h2>A safe start at Palm Crest</h2><p>Fictional demonstration material. Your project team provides the approved site-specific briefing.</p><h3>1. Arrive safely</h3><p>Use the controlled entrance, sign in and attend the site briefing before starting work.</p><h3>2. Know your surroundings</h3><p>Confirm the designated walkways, emergency assembly point and supervisor contact.</p><h3>3. Check your understanding</h3><p>Open the knowledge assessment. Your training manager reviews attendance evidence and completion separately.</p>'})
        employee=env['hr.employee'].search([('user_id','=',people['project_manager'].id),('company_id','=',company.id)],limit=1)
        assert employee, 'The existing fictional project manager must have an employee record'
        assignment=trainer['jakh.training.assignment'].create({'course_id':course.id,'employee_id':employee.id,
            'project_id':project.id,'due_date':fields.Date.today()})
        # Draft only: no approval, journal, payment or project-cost creation.
        learner=env(user=people['project_manager'].id)
        product=env['product.product'].search([('can_be_expensed','=',True),('type','=','service')],limit=1)
        assert product
        wbs=project.jakh_wbs_ids.filtered(lambda row:row.state=='released' and not row.jakh_is_summary)[:1]
        claim=learner['hr.expense'].create({'name':'Demo | Site visit transport — draft for review',
            'employee_id':employee.id,'company_id':company.id,'product_id':product.id,
            'total_amount_currency':75,'tax_ids':[Command.clear()],'payment_mode':'own_account','jakh_wbs_id':wbs.id})
        data={'reviewed_demo_designations':reviews,'company_id':company.id,'course_id':course.id,
              'assignment_id':assignment.id,'draft_expense_id':claim.id}
        root['ir.config_parameter'].set_str(KEY,json.dumps(data))
    assert financial_hashes()==before,'Fictional examples must not alter any financial row'
    data.update(financial_rows_unchanged=True,new_posted_entries=0,local_synthetic_only=True,
        routes={name:'/jakh/action-'+str(env.ref(xmlid).id) for name,xmlid in {
            'training':'jakh_resources.action_training_assignments','courses':'jakh_resources.action_training_courses',
            'my_training':'jakh_resources.action_my_training','personal_dashboard':'board.open_board_my_dash_action',
            'expenses':'hr_expense.hr_expense_actions_my_all'}.items()})
    (WORK/'ecosystem-preview-examples.json').write_text(json.dumps(data,indent=2)+'\n')
    cr.commit()
    print(json.dumps(data,indent=2))
