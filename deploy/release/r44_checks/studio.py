"""R44 acceptance: Studio (jakh_designer) fixes and landing page. Read-only; see CHECK."""

CHECK = r'''
# R44 Studio (jakh_designer): the review's fixes in place, existing designs still valid, the landing page in
# English and Arabic. Read-only: nothing is published or written (publishing changes the registry); ends rolled back.
import importlib as r44s_importlib
import inspect as r44s_inspect
import sys as r44s_sys
r44s_root=type(env).__module__.split('.')[0]
r44s_translate=r44s_sys.modules[r44s_root+'.tools.translate'].code_translations
r44s_Designs=env['jakh.designer.design']
r44s_Screens=env['jakh.designer.screen']
r44s_schema=r44s_importlib.import_module(r44s_root+'.addons.jakh_designer.schema')
r44s_version=env['ir.module.module'].sudo().search([('name','=','jakh_designer'),('state','=','installed')]).latest_version
assert r44s_version=='20.0.1.3.0', 'Studio: jakh_designer %r is installed, not 20.0.1.3.0'%(r44s_version,)
# Bug 1: a rename updates the field itself (lists, filters, exports, pickers), its spec and its translations.
r44s_source=r44s_inspect.getsource(type(r44s_Designs)._ensure_fields)
assert 'self._describe(existing, item, languages)' in r44s_source and "'label', 'label_ar', 'help', 'help_ar'" in r44s_source, 'Studio: a rename does not reach the field'
# Bug 3: restoring a version asks before replacing a saved, unpublished draft.
r44s_revert=r44s_inspect.signature(type(r44s_Designs).revert_design)
assert 'confirm_replace_draft' in r44s_revert.parameters and '_draft_pending(design)' in r44s_inspect.getsource(type(r44s_Designs).revert_design), 'Studio: restore can replace a draft silently'
# Bug 4: "Open records" of a custom screen uses its own action, whose context sets the record's company.
assert callable(getattr(type(r44s_Designs),'records_action',None)) and callable(getattr(type(r44s_Screens),'_records_action',None)), 'Studio: no records action'
r44s_screens=r44s_Screens.sudo().search([('model_id','!=',False)])
for r44s_screen in r44s_screens:
    assert "'default_x_company_id': allowed_company_ids[0]" in (r44s_screen.action_id.context or ''), 'Studio: screen %s opens without its company'%(r44s_screen.id,)
# Bug 5: a text condition is written as it is (right-to-left marks and joiners included), never with escapes.
r44s_text='عاجل‏‍'
r44s_expression=r44s_schema.condition_expression(1,{'field':'note','operator':'=','value':r44s_text})
assert r44s_expression=="x_jakh_d1_note == '%s'"%r44s_text and '\\' not in r44s_expression, 'Studio: Arabic condition literal %r'%(r44s_expression,)
# Bug 6: fields shown only when each other is filled in are refused.
r44s_cycle={'schema':1,'tabs':[{'id':'tab_a','label':'A','sections':[{'id':'section_a','label':'A','fields':[
    {'id':'field_a','label':'A','type':'char','visibility':'internal','show_if':{'field':'field_b','operator':'set'}},
    {'id':'field_b','label':'B','type':'char','visibility':'internal','show_if':{'field':'field_a','operator':'set'}}]}]}]}
try:
    r44s_schema.validate_layout(r44s_cycle)
    r44s_cycle_refused=False
except ValueError:
    r44s_cycle_refused=True
assert r44s_cycle_refused, 'Studio: a show-condition cycle is accepted'
# Every existing design, publication and screen definition is still valid (the upgrade wrote none of them).
r44s_designs=r44s_Designs.sudo().search([])
for r44s_design in r44s_designs:
    r44s_schema.validate_layout(r44s_design.draft_layout)
    for r44s_revision in r44s_design.revision_ids:
        r44s_schema.validate_layout(r44s_revision.layout)
for r44s_screen in r44s_Screens.sudo().search([]):
    r44s_schema.validate_screen(r44s_screen.definition)
# Bug 7 and the new texts: Arabic for the fixed column labels, the history and the landing page.
r44s_python=r44s_translate.get_python_translations('jakh_designer','ar_001')
for r44s_word in ('Company','Active','Status','Number','Version published','Version restored','Original form restored'):
    assert r44s_python.get(r44s_word), 'Studio: %r has no Arabic'%(r44s_word,)
r44s_web={r44s_row['id']:r44s_row['string'] for r44s_row in r44s_translate.get_web_translations('jakh_designer','ar_001')['messages']}
r44s_lines=['JAKH · Studio','Add fields to a business form: in its own tabs, inside an original tab or next to an original field, with conditions, help and defaults; rename or hide original fields a business rule does not need.',
            'Make a new kind of record, such as toolbox talks or site visitors, with its own menu, list, cards, statuses, numbers and access.',
            'Choose columns and filters over the records you may read, then preview, export to Excel or print.',
            'Schedule your own to-dos or fill in a custom field when a record is created, changed or due.',
            'Shape forms, screens, reports and simple automations without code. Record permissions, company rules, approvals and accounting controls always stay in force.']
assert all(r44s_web.get(r44s_line) for r44s_line in r44s_lines), 'Studio: landing page text without Arabic'
# The landing page is the existing Studio menu's own action.
r44s_action=env.ref('jakh_designer.action_area_studio')
assert r44s_action.tag=='jakh_studio_home' and env.ref('jakh_designer.menu_area_studio').action==r44s_action, 'Studio: the landing page is not the Studio menu action'
assert r44s_action.with_context(lang='ar_001').name=='الاستوديو', 'Studio: the Studio action has no Arabic name'
# A Settings administrator reads the catalog and the landing page counts with their own access.
r44s_admin=env.ref('base.user_admin')
env.invalidate_all()
r44s_as_admin=r44s_Designs.with_user(r44s_admin).with_context(allowed_company_ids=r44s_admin.company_ids.ids,lang='ar_001')
r44s_catalog=r44s_as_admin.get_catalog()
r44s_overview=r44s_as_admin.studio_overview()
assert r44s_catalog['models'] and set(r44s_overview)=={'forms_published','fields','screens_published','screen_records','reports','rules','rules_enabled'}, 'Studio: catalog or landing page counts'
r44s_models=r44s_as_admin.studio_models()
assert r44s_models['forms']==sorted({r44s_entry['model'] for r44s_entry in r44s_catalog['models']}), 'Studio: shortcut models differ from the catalog'
env.invalidate_all()
env.cr.rollback()
r44_studio={'version':r44s_version,'rename_reaches_field':True,'restore_asks_before_replacing_draft':True,
            'screens_open_with_company':len(r44s_screens),'arabic_condition_literal':True,'show_cycle_refused':True,
            'designs_valid':len(r44s_designs),'landing_page':r44s_action.tag,'landing_counts':r44s_overview,
            'catalog_models':len(r44s_catalog['models']),'arabic_texts':True}
'''
