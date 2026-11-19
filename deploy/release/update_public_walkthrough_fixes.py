"""R43: the fixes of the signed-in demo walkthrough of 17 November 2026, on the exact live R42.

What ships (handover/demo-walkthrough-2026-11-17, findings by number):
- 1 tender clarifications keep plain text: markup pasted with a question or answer is kept as its text, and
  the jakh_estimate 20.0.2.9.0 upgrade step cleans the rows saved before (the "<p>Confirm …</p>" question);
- 2 a payment certificate's status follows its invoice: draft invoice, invoice posted, partly paid, paid,
  credited ("Draft invoice created" no longer shown for paid certificates; the stored state reads "Invoiced");
- 3 the CVR report opens on the project with the latest cost facts and previews its figures; an index without
  data reads "Not enough data" (no "Undefined", no title ending "·");
- 5 six-decimal quantities and rates show at least two decimals without trailing zeros; summary and
  share-of-parent BOQ lines show no direct unit cost of 0;
- 7 hiding the browser tab while a form opens no longer crashes it (invoices); the error box body is JAKH's
  text with Arabic;
- 8 message history times day first in English ("14 Nov, 4:07 PM");
- 9 "1 Task" / "مهمة واحدة" (dual "مهمتان") on project cards;
- 11 no developer word "native" in buttons, help or report texts ("Acknowledge credit note");
- 12 area pages list a page once; two pages with one name show their sub-heading;
- 14 a tender's form shows its tender status at the top (the pipeline stage moves to the Tender tab);
- 4 (product) expected arrivals at 08:00 where the person works, not midnight UTC ("4:00 AM"); the nightly
  reset brings the golden copy's open dates up to the day in whole weeks (jakh_branding jakh.demo.calendar,
  called from the reset's account step; never stops the reset).
Demo data (R43's demo phase, scripts/demo_walkthrough_fixes.py, after every inherited phase and replay):
- 6 View-as accounts leave assignment fields for named fictional colleagues (staff.<designation>);
- 10 5% purchase VAT on unbilled order lines, the glazing supplier renamed to a general building-materials
  trader, no SHOW- codes; 4 the demonstration calendar anchored on 10 November 2026 and brought up to date,
  midnight expected arrivals moved to 08:00 Dubai.
Versions: jakh_branding 20.0.1.21.0, jakh_core 20.0.2.32.0, jakh_designer 20.0.1.2.2, jakh_estimate 20.0.2.9.0,
jakh_operations 20.0.6.26.0, jakh_portal 20.0.3.0.6, jakh_resources 20.0.1.21.2.

How: R42's recipe (R41's, R40's, the R39..R31 controller) with every gate, R42 kept stopped as the rollback
parent, two image layers on R42's three. R42's task-label comparison stays in force (no label may change now).
The inherited acceptance pins naming the bumped addons are rewritten (R39, R40 and R42 version tables), and the
runtime checks of R41 and R42 now read one overlay further down. R43 adds its own read-only acceptance and its
demo phase (applied, then verified read-only with a replay that changes nothing).

Refused between 21:00 and 22:40 UTC (the 22:00 UTC nightly reset). R41, R40 and R39 must stay stopped.
"""
import datetime
import json
from pathlib import Path
import signal

import compact_overlay
import update_public_ui_fixes as R42

PARENT_APP = 'jakh-demo-r42-live'
# Owner-confirmed R42 result (handover/ui-fixes-r42-2026-11-17/live-result-summary.json).
PARENT_IMAGE = 'sha256:4c56fc8bfeb0757c258b6caf6b486aaacb8c7313d72666fcc73cf81f8c56bcc9'
PARENT_SOURCE = '41b7ccd300143a0777cb1c79aceb266a9f39bcfd'
PARENT_DIRECTORY = 'public-r42-live-f378214334b9'
PARENT_RELEASE = 'jakh-demo-20261117-r42'
PARENT_LAYERS = 3
# R42's rollback parent (R41) and the earlier releases stay stopped with their own images.
STOPPED = {R42.PARENT_APP: R42.PARENT_IMAGE, **R42.STOPPED}
DEMO_COMPANY_NAMES = R42.DEMO_COMPANY_NAMES
APP, RELEASE = 'jakh-demo-r43-live', 'jakh-demo-20261117-r43'
RESET_WINDOW = (datetime.time(21, 0), datetime.time(22, 40))
VERSION_CHANGES = {'jakh_branding': '20.0.1.21.0', 'jakh_core': '20.0.2.32.0', 'jakh_designer': '20.0.1.2.2',
                   'jakh_estimate': '20.0.2.9.0', 'jakh_operations': '20.0.6.26.0', 'jakh_portal': '20.0.3.0.6',
                   'jakh_resources': '20.0.1.21.2'}
FILES = ('addons/jakh_branding/__manifest__.py',
         'addons/jakh_branding/i18n/ar.po',
         'addons/jakh_branding/models/__init__.py',
         'addons/jakh_branding/models/demo_calendar.py',
         'addons/jakh_branding/models/demo_reset.py',
         'addons/jakh_branding/static/src/backend_branding.xml',
         'addons/jakh_branding/static/src/date_locale.js',
         'addons/jakh_branding/static/src/form_visibility_guard.js',
         'addons/jakh_branding/views/branding_templates.xml',
         'addons/jakh_core/__manifest__.py',
         'addons/jakh_core/i18n/ar.po',
         'addons/jakh_core/models/access_setup.py',
         'addons/jakh_core/models/budget_lines.py',
         'addons/jakh_core/models/project_language.py',
         'addons/jakh_core/static/src/dashboard.js',
         'addons/jakh_core/static/src/home.js',
         'addons/jakh_core/static/src/home.xml',
         'addons/jakh_core/static/src/navigation.js',
         'addons/jakh_core/views/access_setup_views.xml',
         'addons/jakh_core/views/project_language_views.xml',
         'addons/jakh_designer/__manifest__.py',
         'addons/jakh_designer/i18n/ar.po',
         'addons/jakh_designer/static/src/designer.xml',
         'addons/jakh_estimate/__manifest__.py',
         'addons/jakh_estimate/i18n/ar.po',
         'addons/jakh_estimate/migrations/20.0.2.9.0/post-migrate.py',
         'addons/jakh_estimate/models/estimate.py',
         'addons/jakh_estimate/models/tender.py',
         'addons/jakh_estimate/views/estimate_views.xml',
         'addons/jakh_estimate/views/tender_views.xml',
         'addons/jakh_operations/__manifest__.py',
         'addons/jakh_operations/i18n/ar.po',
         'addons/jakh_operations/models/boq_location_budget.py',
         'addons/jakh_operations/models/certificate_completion.py',
         'addons/jakh_operations/models/closeout_workflow.py',
         'addons/jakh_operations/models/commercial.py',
         'addons/jakh_operations/models/construction_reporting.py',
         'addons/jakh_operations/models/contract_measurement.py',
         'addons/jakh_operations/models/contract_revision.py',
         'addons/jakh_operations/models/execution_controls.py',
         'addons/jakh_operations/models/landed_costs.py',
         'addons/jakh_operations/models/material_lifecycle.py',
         'addons/jakh_operations/models/material_workflow.py',
         'addons/jakh_operations/models/month_end.py',
         'addons/jakh_operations/models/procurement.py',
         'addons/jakh_operations/models/project_control.py',
         'addons/jakh_operations/models/reporting_workflow.py',
         'addons/jakh_operations/models/subcontract_cash_workflow.py',
         'addons/jakh_operations/models/subcontract_workflow.py',
         'addons/jakh_operations/views/closeout_workflow_views.xml',
         'addons/jakh_operations/views/execution_control_views.xml',
         'addons/jakh_operations/views/interior_views.xml',
         'addons/jakh_operations/views/material_return_views.xml',
         'addons/jakh_operations/views/material_workflow_views.xml',
         'addons/jakh_operations/views/operations_views.xml',
         'addons/jakh_operations/views/wip_close_views.xml',
         'addons/jakh_operations/wizard/financial_report.py',
         'addons/jakh_portal/__manifest__.py',
         'addons/jakh_portal/i18n/ar.po',
         'addons/jakh_portal/models/external_scope.py',
         'addons/jakh_portal/models/parties.py',
         'addons/jakh_portal/models/portal.py',
         'addons/jakh_portal/models/supplier.py',
         'addons/jakh_portal/views/party_views.xml',
         'addons/jakh_portal/wizard/external_access.py',
         'addons/jakh_resources/__manifest__.py',
         'addons/jakh_resources/data/report_catalogue.xml',
         'addons/jakh_resources/i18n/ar.po')
NEW_FILES = ('addons/jakh_branding/models/demo_calendar.py',
             'addons/jakh_branding/static/src/form_visibility_guard.js',
             'addons/jakh_estimate/migrations/20.0.2.9.0/post-migrate.py')
FIXES_TOOL = 'scripts/demo_walkthrough_fixes.py'
FINAL_MARKER = R42.FINAL_MARKER
R39_ADDONS = R42.R39_ADDONS
# R42's own checks read the last overlay, R41's the one under it. Under R43 each is one further down:
# R43's overlay on R42's on R40's runtime (the one-layer R41 copy).
R42_RUNTIME_LAST = "r42_last=r41_runtime['sourceOverlays'][-1]"
R42_RUNTIME_UNDER = "r42_last=r41_runtime['sourceOverlays'][-2]"
R41_RUNTIME_UNDER_R42 = R42.R41_RUNTIME_UNDER
R41_RUNTIME_UNDER_R43 = "r41_last=r41_runtime['sourceOverlays'][-3]"
WALKTHROUGH_CHECK = r'''
# R43: the demo walkthrough fixes of 17 November 2026. Read-only on the copy (and on the live data), rolled back.
import datetime as r43_datetime
from lxml import etree as r43_etree
from jakh_erp.tools.translate import code_translations as r43_code_translations
from jakh_erp.addons.jakh_branding.models import demo_calendar as r43_calendar
from jakh_erp.addons.jakh_core.models import project_language as r43_words
from jakh_erp.addons.jakh_estimate.models import tender as r43_tender
from jakh_erp.addons.jakh_operations.models import commercial as r43_commercial, procurement as r43_procurement
r43_expected=R43_VERSIONS
r43_versions={m.name:m.latest_version for m in env['ir.module.module'].sudo().search([('name','in',list(r43_expected)),('state','=','installed')])}
assert r43_versions==r43_expected, 'R43 addon versions not installed: %r'%(r43_versions,)
r43_last=r41_runtime['sourceOverlays'][-1]
r43_runtime={'release':r43_last['release'],'source':r43_last['source_commit'],'parent_image':r43_last['parent_image_id'],
             'files':sorted(r43_row['path'] for r43_row in r43_last['files'])}
assert (r43_runtime['release'],r43_runtime['parent_image'],r43_runtime['files'])==(R43_RELEASE,R42_IMAGE,sorted(R43_FILES)), 'R43 overlay differs: %r'%(r43_runtime,)
r43_owner=env.ref('base.user_admin')
r43_user=api.Environment(env.cr,r43_owner.id,{'allowed_company_ids':r43_owner.company_ids.ids,'lang':'en_US'})
r43_ar=r43_user(context=dict(r43_user.context,lang='ar_001'))
# 1. Tender clarifications hold plain text.
r43_rows=env['jakh.tender.clarification'].sudo().with_context(active_test=False).search([])
r43_markup=[r43_row.id for r43_row in r43_rows if any(r43_tender._MARKUP.search(r43_row[r43_name] or '') for r43_name in r43_tender.CLARIFICATION_TEXT)]
assert not r43_markup, 'Clarifications still show markup: %r'%(r43_markup,)
# 2. A certificate's status follows its invoice; "Invoiced" in both languages, never "Draft invoice created".
r43_states={}
for r43_cert in env['jakh.payment.certificate'].sudo().search([('state','=','invoiced')]):
    r43_invoice=r43_cert.invoice_id
    r43_want=r43_commercial.invoice_status(r43_invoice.state,r43_invoice.payment_state) if r43_invoice else 'invoiced'
    assert r43_cert.progress==r43_want, 'Certificate %d status %r, its invoice says %r'%(r43_cert.id,r43_cert.progress,r43_want)
    r43_states[r43_cert.progress]=r43_states.get(r43_cert.progress,0)+1
r43_label={r43_lang:dict(env['jakh.payment.certificate'].with_context(lang=r43_lang).fields_get(['state'])['state']['selection'])['invoiced'] for r43_lang in ('en_US','ar_001')}
assert r43_label=={'en_US':'Invoiced','ar_001':'مفوترة'}, 'Invoiced label differs: %r'%(r43_label,)
# 3. The CVR opens on a project with figures; no "Undefined".
r43_cvr=r43_user['jakh.project.control.report']
r43_default=r43_cvr.default_get(['project_id','as_of_date'])
assert r43_default.get('project_id') and r43_user['jakh.project.control.entry'].search_count([('project_id','=',r43_default['project_id'])]), 'The CVR does not open on a project with figures'
r43_preview=r43_cvr.new({'project_id':r43_default['project_id'],'as_of_date':r43_default['as_of_date']})
r43_preview._onchange_jakh_preview()
r43_indices=(r43_preview.total_cpi_display,r43_preview.total_spi_display)
assert r43_preview.line_ids and 'Undefined' not in r43_indices and not r43_preview.name.endswith('·'), 'CVR preview differs: %r'%((len(r43_preview.line_ids),r43_indices,r43_preview.name),)
r43_cvr_result={'lines':len(r43_preview.line_ids),'cpi':r43_indices[0],'spi':r43_indices[1],'title_has_project':r43_preview.name!=r43_user._('Project cost & forecast')}
# 5. Six-decimal quantities and rates show at least two decimals.
r43_digits={}
for r43_model,r43_field in (('jakh.payment.certificate.line','cumulative_quantity'),('jakh.estimate.line','quantity'),('jakh.estimate.line','unit_cost')):
    r43_digits['%s.%s'%(r43_model,r43_field)]=env[r43_model].fields_get([r43_field])[r43_field].get('min_display_digits')
assert set(r43_digits.values())=={2}, 'Display digits differ: %r'%(r43_digits,)
# 7, 8 and 12. The invoice form guard, the error box template, chatter times and area links are in the staff bundle;
# the error box body has its Arabic.
r43_js=env['ir.qweb']._get_asset_bundle('web.assets_web',css=False).js().raw.decode()
r43_bundle={term:term in r43_js for term in ('hasLoadedRecord','jakh_branding.ErrorDialogBody','withDateLocale','getAreaLinks')}
assert all(r43_bundle.values()), 'Staff bundle lacks R43 parts: %r'%(r43_bundle,)
r43_body='Something went wrong. Try again; if it happens again, send this report to your JAKH ERP support contact.'
r43_messages=r43_code_translations.get_web_translations('jakh_branding','ar_001')['messages']
assert any(r43_message['id']==r43_body and r43_message['string'] for r43_message in r43_messages), 'The error box body has no Arabic'
# 9. Singular, dual and plural task counts on project cards.
r43_known=r43_words.default_wording(r43_words.TASK_LABEL,r43_words.installed_languages(env))[1]
r43_counts={('en_US',1):'1 Task',('en_US',3):'3 Tasks',('ar_001',1):'مهمة واحدة',('ar_001',2):'مهمتان',('ar_001',3):'3 مهام',('ar_001',11):'11 مهمة'}
r43_wrong={'%s %d'%r43_key:r43_words.task_count_text(r43_key[0],r43_key[1],'Tasks',r43_known) for r43_key in r43_counts}
r43_wrong={r43_key:r43_value for r43_key,r43_value in r43_wrong.items() if r43_value!=r43_counts[(r43_key.split()[0],int(r43_key.split()[1]))]}
assert not r43_wrong, 'Task count phrases differ: %r'%(r43_wrong,)
r43_card=r43_etree.fromstring(env['project.project'].get_view(env.ref('project.view_project_card').id,'kanban')['arch'])
assert r43_card.xpath("//field[@name='jakh_open_task_text']"), 'Project cards do not use the task count phrase'
# 11. No developer word "native" on the certificate's buttons and alerts or in report texts.
r43_form=r43_etree.fromstring(r43_user['jakh.payment.certificate'].get_view(env.ref('jakh_operations.certificate_form').id,'form')['arch'])
r43_buttons=[r43_node.get('string') or '' for r43_node in r43_form.iter('button')]
r43_alerts=[''.join(r43_node.itertext()) for r43_node in r43_form.xpath("//div[contains(@class,'alert')]")]
assert 'Acknowledge credit note' in r43_buttons and not [r43_text for r43_text in r43_buttons+r43_alerts if 'native' in r43_text.lower()], 'Developer wording on the certificate form'
r43_reports=env['jakh.report.catalogue'].sudo().with_context(lang='en_US').search([])
r43_native=[r43_report.code for r43_report in r43_reports if 'native' in ' '.join(str(r43_report[r43_name] or '') for r43_name in ('name','purpose') if r43_name in r43_report._fields).lower()]
assert not r43_native, 'Report texts still say native: %r'%(r43_native,)
# 14. A tender shows its tender status at the top.
r43_lead=r43_etree.fromstring(env['crm.lead'].get_view(env.ref('crm.crm_lead_view_form').id,'form')['arch'])
assert r43_lead.xpath("//header/field[@name='jakh_tender_status'][@widget='statusbar']"), 'The tender status is not at the top of the tender form'
# 4. Expected arrivals at 08:00 Dubai; the demonstration calendar finds every kind of open date.
r43_arrival=r43_procurement.planned_arrival(r43_user,r43_datetime.date(2026,11,14))
r43_local=r43_procurement.pytz.UTC.localize(r43_arrival).astimezone(r43_procurement.pytz.timezone(r43_owner.tz or r43_procurement.DEFAULT_TIMEZONE))
assert r43_local.strftime('%H:%M')=='08:00', 'Expected arrival is not the start of the working day: %s'%(r43_local,)
r43_open={'%s.%s'%r43_key:len(r43_records) for r43_key,r43_records in env['jakh.demo.calendar']._open_items().items()}
assert len(r43_open)==len(r43_calendar.OPEN_DATES), 'The demonstration calendar misses open dates: %r'%(sorted(r43_open),)
env.cr.rollback()
walkthrough_fixes={'versions':r43_versions,'runtime':r43_runtime,'clarifications':len(r43_rows),'certificate_status':r43_states,
                   'invoiced_label':r43_label,'cvr':r43_cvr_result,'display_digits':r43_digits,'staff_bundle':r43_bundle,
                   'error_box_arabic':True,'task_counts':len(r43_counts),'native_wording':False,'tender_status_header':True,
                   'expected_arrival':r43_local.strftime('%H:%M'),'calendar_open_items':r43_open,'calendar':env['jakh.demo.calendar']._state()}
print('ERP_REVIEW_JSON:'+json.dumps({'recording_settings':recording_settings,'apps_page':apps_page,'portal_views':portal_views,'portal_styles':portal_styles,'portal_members':portal_members,'ai_review':ai_review,'speed_review':speed_review,'brand':brand,'flat_base':flat_base,'ui_fixes':ui_fixes,'walkthrough_fixes':walkthrough_fixes,'module_changes_offered':False,'browser_acceptance_completed':False},sort_keys=True))
'''.replace('R43_VERSIONS', repr(VERSION_CHANGES)).replace('R43_RELEASE', repr(RELEASE)).replace(
    'R42_IMAGE', repr(PARENT_IMAGE)).replace('R43_FILES', repr(FILES))


def U():
    return R42.U()


def chain():
    return R42.chain()


def require_outside_reset_window(now=None):
    moment = (now or datetime.datetime.now(datetime.timezone.utc)).time()
    if RESET_WINDOW[0] <= moment <= RESET_WINDOW[1]:
        raise RuntimeError('The nightly demo reset runs at 22:00 UTC; start R43 outside 21:00-22:40 UTC. Nothing was changed.')


def require_earlier_stopped():
    """R41 (R42's rollback parent), R40 and R39 may be kept or retired, but never run beside R42."""
    Up = U()
    seen = {}
    for name, image in STOPPED.items():
        if not Up.P.exists(name):
            seen[name] = 'not present'
            continue
        info = Up.R.inspect(name)
        if info['State']['Running'] or info['Image'] != image:
            raise RuntimeError('%s must stay stopped with its own image while R42 is live; inspect it. Nothing was changed.' % name)
        seen[name] = 'stopped'
    return seen


def require_parent_company_names():
    """Before anything stops: R42 can start again with its own facts, and both demo companies carry
    their permanent names (R43 renames neither company)."""
    Up = U()
    info = Up.R.inspect(PARENT_APP)
    mounts = {m['Destination']: Path(m['Source']) for m in info.get('Mounts', []) if m.get('Type') == 'bind'}
    facts = json.loads(mounts['/run/control/facts.json'].read_text())
    Names = R42.R41.R40.R39
    user = Names.db_user()
    actual = Names.company_name(user, facts['company_id'])
    if actual != facts['company_name']:
        raise RuntimeError(
            'Company %d is named %r, but the running R42 can only start while it is named %r. In Settings > Companies '
            'rename it back to exactly %r, then run R43 again. Nothing was changed.'
            % (facts['company_id'], actual, facts['company_name'], facts['company_name']))
    names = Names.demo_company_names(user)
    if names != DEMO_COMPANY_NAMES:
        raise RuntimeError('The demo companies are named %r; R43 expects %r. Nothing was changed.' % (names, DEMO_COMPANY_NAMES))
    return names


def select_parent(home):
    """The exact accepted R42 (app, image, receipt folder, source and release, as recorded live), its three
    image layers, R41, R40 and R39 stopped, the demo company names; all only read. Refused near the reset."""
    require_outside_reset_window()
    Up = U()
    if not Up.P.exists(PARENT_APP):
        raise RuntimeError('Exact accepted R42 parent required')
    stopped = require_earlier_stopped()
    parent = chain().select_parent(home)
    layers = compact_overlay.layer_count(Up.R, PARENT_IMAGE)
    if layers != PARENT_LAYERS:
        raise RuntimeError('R42 has %d image layers, not the recorded %d; inspect it. Nothing was changed.' % (layers, PARENT_LAYERS))
    names = require_parent_company_names()
    Up.R.phase('R43 parent: exact live R42 (%d image layers); %s; demo company names %s'
               % (layers, ', '.join('%s %s' % item for item in sorted(stopped.items())), json.dumps(names, sort_keys=True)))
    return parent


def fixes_code(statement):
    D = R42.R41.R40.R39.R38.R37.R36.R35.R34.T.S.C.D
    return D.tool_verification_code() + '''
from jakh_erp import api
import demo_walkthrough_fixes as fixes
manifest=json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest') or '{}')
normal=api.Environment(env.cr,env.ref('base.user_admin').id,{'allowed_company_ids':[manifest.get('company_id')],'lang':'en_US'})
''' + statement


def require_acceptance(result, versions):
    """R41's runtime under the overlays, R42's fixes (now with R43's versions of its addons) and R43's own."""
    acceptance = result.get('acceptance') or {}
    flat = acceptance.get('flat_base') or {}
    ui = acceptance.get('ui_fixes') or {}
    fixes = acceptance.get('walkthrough_fixes') or {}
    if (flat.get('runtime_release'), flat.get('runtime_source')) != (R42.R41.PARENT_RELEASE, R42.R41.PARENT_SOURCE):
        raise RuntimeError('R43 is not built on the R40 runtime of the one-layer R41 image')
    if (ui.get('versions') != {name: versions[name] for name in R42.VERSION_CHANGES} or (ui.get('runtime') or {}).get('release') != R42.RELEASE
            or not (ui.get('english_dates') or {}).get('governed_pdf') or not (ui.get('english_dates') or {}).get('mail')):
        raise RuntimeError('R42 acceptance did not verify its fixes under R43')
    if (fixes.get('versions') != VERSION_CHANGES or (fixes.get('runtime') or {}).get('release') != RELEASE
            or not (fixes.get('cvr') or {}).get('lines') or fixes.get('native_wording') is not False):
        raise RuntimeError('R43 acceptance did not verify the fixes')
    return fixes


def enrich_demo(db, user, config, data, *, socket_dir, **kwargs):
    """R40's demo phase unchanged (its replays must change nothing; R41 and R42 added none), the acceptance of
    R41, R42 and R43, R42's task-label comparison, then R43's demo phase: applied, then verified read-only."""
    result = R42.R41.R40.enrich_demo(db, user, config, data, socket_dir=socket_dir, **kwargs)
    require_acceptance(result, chain().U.VERSIONS)
    labels = R42.TASK_LABELS.get(db)
    if not labels or labels.get('labels_filled') != 0:
        raise RuntimeError('The task label comparison did not run, or a task label changed during the R43 upgrade')
    Up = U()
    Up.R.phase('demo walkthrough fixes: named colleagues, purchase VAT, supplier name, codes, times and the demonstration calendar')
    applied = Up.C.marker_json(Up.cli(Up.R.IMAGE, config, data, fixes_code('''
r=fixes.run(normal,commit=True)
print('WALKTHROUGH_FIXES_JSON:'+json.dumps(r,sort_keys=True,default=str))
'''), socket_dir=socket_dir), 'WALKTHROUGH_FIXES_JSON:')
    verified = Up.C.marker_json(Up.cli(Up.R.IMAGE, config, data, fixes_code('''
print('WALKTHROUGH_FIXES_VERIFIED_JSON:'+json.dumps(fixes.verify(normal),sort_keys=True,default=str))
env.cr.rollback()
'''), socket_dir=socket_dir), 'WALKTHROUGH_FIXES_VERIFIED_JSON:')
    if (applied.get('mail_queued') is not False or applied.get('invitations_sent') is not False
            or applied.get('accounting_and_project_facts_unchanged') is not True
            or not (applied.get('calendar') or {}).get('anchor')
            or verified.get('new_rows_created') != 0 or verified.get('view_as_assignments_left') != 0
            or verified.get('show_codes_left') != 0 or verified.get('unbilled_lines_without_vat') != 0
            or not verified.get('calendar_anchor')):
        raise RuntimeError('The demo walkthrough fixes were not applied and verified exactly')
    return {**result, 'task_label_check': labels, 'walkthrough_demo': applied, 'walkthrough_demo_verification': verified}


def configure():
    R42.configure()
    M = chain()
    Up = M.U
    D = R42.R41.R40.R39.R38.R37.R36.R35.R34.T.S.C.D
    if Up.build_overlay is not R42.R41.COMPACT_BUILD or Up.ENRICHMENT_HOOK is not R42.enrich_demo or Up.APP != R42.APP:
        raise RuntimeError('Exact inherited R42 recipe required')
    tools = Up.TOOL_FILES
    if D.TOOL_FILES != tools or FIXES_TOOL in tools:
        raise RuntimeError('Exact inherited R42 tools required')
    parent_versions = dict(Up.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, PARENT_IMAGE
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, PARENT_DIRECTORY
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = FILES
    if M.ACCEPTANCE.count(FINAL_MARKER) != 1:
        raise RuntimeError('Exact inherited R42 acceptance required')
    acceptance = M.ACCEPTANCE.replace(FINAL_MARKER, "print('R42_ACCEPTANCE_JSON:'") + WALKTHROUGH_CHECK
    rewrites = (('r39_expected=%r' % {name: parent_versions[name] for name in R39_ADDONS},
                 'r39_expected=%r' % {name: M.VERSIONS[name] for name in R39_ADDONS}),
                ('r40_expected=%r' % {name: parent_versions[name] for name in R42.R41.R40.VERSION_CHANGES},
                 'r40_expected=%r' % {name: M.VERSIONS[name] for name in R42.R41.R40.VERSION_CHANGES}),
                ('r42_expected=%r' % R42.VERSION_CHANGES,
                 'r42_expected=%r' % {name: M.VERSIONS[name] for name in R42.VERSION_CHANGES}),
                (R42_RUNTIME_LAST, R42_RUNTIME_UNDER), (R41_RUNTIME_UNDER_R42, R41_RUNTIME_UNDER_R43))
    for old, new in rewrites:
        if acceptance.count(old) != 1:
            raise RuntimeError('Exact inherited acceptance statement required: ' + old.split('=', 1)[0])
        acceptance = acceptance.replace(old, new)
    M.ACCEPTANCE = acceptance
    R42.R41.R40.R39.require_current_pins(M.ACCEPTANCE, M.VERSIONS)
    M.configure()
    Up.select_parent = select_parent
    Up.ADDED_FILES = NEW_FILES
    Up.APP, Up.RELEASE = APP, RELEASE
    Up.RELEASE_DIR_PREFIX, Up.CONTROL_ARCHIVE = 'public-r43-live-', 'r43-control.tar.gz'
    Up.__doc__ = __doc__
    # R43's demo phase is a reviewed tool of its own, carried and checked like R39's and R40's.
    Up.TOOL_FILES = D.TOOL_FILES = tools + (FIXES_TOOL,)
    Up.ENRICH_DEMO, Up.ENRICHMENT_HOOK = True, enrich_demo
    # Two image layers on R42's three (R43 has 5). R42's task-label comparison stays installed.
    Up.build_overlay = R42.R41.COMPACT_BUILD
    if (Up.P.business_columns, Up.P.business_hashes) != (R42.business_columns, R42.business_hashes):
        raise RuntimeError('R42 task-label comparison required')
    if Up.P.app_args is not R42.R41.R40.R39.app_args:
        raise RuntimeError('R39 startup facts follower required')


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        U().main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(U().R.failure_report(error), indent=2), flush=True)
        U().R.phase('WALKTHROUGH FIXES UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
