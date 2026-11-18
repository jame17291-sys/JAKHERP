"""R44 acceptance, feature "delegation": My Work > Delegations explains itself in English and Arabic, every row shows
its status (ended rows hidden by default, still findable), the documents it lists are the approval engine's own
bindings, and the stand-in is told (an hourly job follows the dates). Read-only, superuser shell after the
upgrade; it holds before and after the delegation demo phase (it reads no demo record)."""

CHECK = r'''
# R44 delegation. Read-only: nothing is created or written (new() makes in-memory rows only); rolled back.
from jakh_erp import fields as r44dl_fields
from jakh_erp.tools.translate import code_translations as r44dl_code_translations
from jakh_erp.addons.jakh_core.models import approvals as r44dl_approvals
import datetime as r44dl_datetime
r44dl_Delegation=env['jakh.approval.delegation'].with_context(tz='Asia/Dubai')
# The screen: the same menu and action, list with the explanation, the status and a visible note, a form, a search
# that opens on "Active now or upcoming" and still finds ended rows.
r44dl_action=env.ref('jakh_core.action_approval_delegations')
r44dl_menu=env.ref('jakh_core.menu_approval_delegations')
assert r44dl_menu.action==r44dl_action and r44dl_action.res_model=='jakh.approval.delegation', 'Delegation: the Delegations menu or action changed'
assert r44dl_action.view_mode=='list,form' and "'search_default_current': 1" in (r44dl_action.context or ''), 'Delegation: the action does not hide ended rows by default: %r'%(r44dl_action.context,)
r44dl_list=r44dl_Delegation.get_view(view_type='list')['arch']
r44dl_form=r44dl_Delegation.get_view(view_type='form')['arch']
r44dl_search=r44dl_Delegation.get_view(view_type='search')['arch']
assert all(r44dl_term in r44dl_list for r44dl_term in ('js_class="jakh_delegation_list"','name="status"','name="note"','name="date_from"','name="date_to"')), 'Delegation: the list lacks the explanation, status or note'
assert all(r44dl_term in r44dl_form for r44dl_term in ('jakh_delegation_guide','name="rights_warning"','name="status"','name="note"')), 'Delegation: the form lacks the explanation or the rights warning'
assert all(r44dl_term in r44dl_search for r44dl_term in ('name="current"','name="ended"')), 'Delegation: the filters are missing'
# Labels and statuses in both languages ("From"/"To", sentence case).
r44dl_labels={}
for r44dl_lang in ('en_US','ar_001'):
    r44dl_described=r44dl_Delegation.with_context(lang=r44dl_lang).fields_get(['date_from','date_to','status','user_id','delegate_id'])
    r44dl_labels[r44dl_lang]={r44dl_name:r44dl_described[r44dl_name]['string'] for r44dl_name in r44dl_described}
    r44dl_labels[r44dl_lang]['statuses']=dict(r44dl_described['status']['selection'])
assert (r44dl_labels['en_US']['date_from'],r44dl_labels['en_US']['date_to'])==('From','To'), 'Delegation: the date columns are not "From"/"To": %r'%(r44dl_labels['en_US'],)
assert (r44dl_labels['ar_001']['date_from'],r44dl_labels['ar_001']['date_to'])==('من','إلى'), 'Delegation: the date columns have no Arabic: %r'%(r44dl_labels['ar_001'],)
assert r44dl_labels['en_US']['statuses']=={'active':'Active now','upcoming':'Upcoming','ended':'Ended'}, 'Delegation: statuses differ'
assert r44dl_labels['ar_001']['statuses']=={'active':'سارٍ الآن','upcoming':'قادم','ended':'منتهٍ'}, 'Delegation: statuses have no Arabic: %r'%(r44dl_labels['ar_001']['statuses'],)
# The explanation is in the web client's Arabic catalogue of jakh_core.
r44dl_words={r44dl_message['id']:r44dl_message['string'] for r44dl_message in r44dl_code_translations.get_web_translations('jakh_core','ar_001')['messages']}
r44dl_terms=('How delegation works','What it does','What it covers','What it does not cover','The rules still apply','Documents routed through approval rules:',
             'One hop only: if your stand-in is away too, their own stand-in does not decide for you.','You can still decide your waiting steps yourself.',
             'Time off','Expenses','Purchase order confirmation','Posting','%s (keeps its own approval route)','Read more:')
r44dl_missing=[r44dl_term for r44dl_term in r44dl_terms if not r44dl_words.get(r44dl_term) or r44dl_words[r44dl_term]==r44dl_term]
assert not r44dl_missing, 'Delegation: the explanation has no Arabic for %r'%(r44dl_missing,)
# The kinds listed are the approval engine's bindings: rule-routed documents covered, own-route documents not.
r44dl_covered=r44dl_approvals._models_with_approval(env,rules_only=True)
r44dl_own=[r44dl_name for r44dl_name in r44dl_approvals._models_with_approval(env) if r44dl_name not in r44dl_covered]
r44dl_guide={}
for r44dl_lang in ('en_US','ar_001'):
    r44dl_guide[r44dl_lang]=r44dl_Delegation.with_context(lang=r44dl_lang).get_guide()
    assert r44dl_guide[r44dl_lang]['covered']==[env[r44dl_name].with_context(lang=r44dl_lang)._jakh_approval_label() for r44dl_name in r44dl_covered], 'Delegation: the kinds listed (%s) are not the bindings'%(r44dl_lang,)
    assert r44dl_guide[r44dl_lang]['own_route']==[env[r44dl_name].with_context(lang=r44dl_lang)._jakh_approval_label() for r44dl_name in r44dl_own], 'Delegation: own-route kinds differ (%s)'%(r44dl_lang,)
    assert r44dl_guide[r44dl_lang]['article']['key']=='approvals', 'Delegation: the explanation does not link its article'
assert len(r44dl_covered)>=10 and 'jakh.project.budget.revision' in r44dl_covered and 'jakh.payment.certificate' in r44dl_own, 'Delegation: unexpected bindings %r / %r'%(r44dl_covered,r44dl_own)
assert r44dl_guide['ar_001']['covered']!=r44dl_guide['en_US']['covered'] and r44dl_guide['ar_001']['article']['title']=='الموافقات والتفويض والسجلات المقفلة', 'Delegation: the explanation is not in Arabic'
from jakh_erp.addons.jakh_core.models.documentation import handbook as r44dl_handbook
r44dl_article=next(r44dl_row for r44dl_row in r44dl_handbook()['articles'] if r44dl_row['key']=='approvals')
assert 'time off, expenses, purchase order confirmation, posting' in ' '.join(r44dl_article['checks']['en']) and 'الإجازات والمصروفات' in ' '.join(r44dl_article['checks']['ar']), 'Delegation: the Documentation article does not say what is not covered'
# Status computed per row (in-memory rows, never saved) and the filters agree with it on the data.
r44dl_today=r44dl_fields.Date.context_today(r44dl_Delegation)
r44dl_day=r44dl_datetime.timedelta(days=1)
r44dl_status={r44dl_key:r44dl_Delegation.new({'date_from':r44dl_first,'date_to':r44dl_last}).status for r44dl_key,(r44dl_first,r44dl_last) in
              {'active':(r44dl_today-r44dl_day,r44dl_today+r44dl_day),'upcoming':(r44dl_today+r44dl_day,r44dl_today+2*r44dl_day),'ended':(r44dl_today-2*r44dl_day,r44dl_today-r44dl_day)}.items()}
assert r44dl_status=={'active':'active','upcoming':'upcoming','ended':'ended'}, 'Delegation: status computed wrongly: %r'%(r44dl_status,)
r44dl_rows=r44dl_Delegation.sudo().search([])
r44dl_shown=r44dl_Delegation.sudo().search([('status','in',['active','upcoming'])])
r44dl_ended=r44dl_Delegation.sudo().search([('status','=','ended')])
assert r44dl_shown|r44dl_ended==r44dl_rows and not (r44dl_shown&r44dl_ended), 'Delegation: the filters disagree with the rows'
assert all(r44dl_row.status in ('active','upcoming') for r44dl_row in r44dl_shown) and all(r44dl_row.status=='ended' for r44dl_row in r44dl_ended), 'Delegation: a row is filtered under the wrong status'
# The stand-in is told: the hourly job follows the dates.
r44dl_cron=env.ref('jakh_core.cron_approval_delegation_todos')
assert r44dl_cron.active and (r44dl_cron.interval_number,r44dl_cron.interval_type)==(1,'hours') and r44dl_cron.code.strip()=='model._cron_keep_todos()', 'Delegation: the to-do job differs'
r44dl_current=[{'id':r44dl_row.id,'status':r44dl_row.status,'rights_warning':bool(r44dl_row.rights_warning)} for r44dl_row in r44dl_shown]
r44dl_job=r44dl_cron.name
env.cr.rollback()
r44_delegation={'labels':r44dl_labels,'explanation_terms_arabic':len(r44dl_terms),'covered_kinds':len(r44dl_covered),'own_route_kinds':r44dl_own,
                'kinds_match_bindings':True,'article':r44dl_guide['ar_001']['article']['title'],'status_computed':True,
                'rows':{'total':len(r44dl_rows),'active_or_upcoming':len(r44dl_shown),'ended':len(r44dl_ended)},'current':r44dl_current,
                'todo_job':r44dl_job,'read_only':True}
'''
