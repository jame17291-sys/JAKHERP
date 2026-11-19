"""R44: every View-as position shows its data on its dashboard, on the exact live R43 (18 November 2026).

The owner: "make sure each 'view as' position has data to display in their dashboard, I see many designations
with no data to be displayed, showing 0 or nothing". The read-only survey of the live R43
(handover/view-as-dashboards-r44-2026-11-18) found five causes; R44 ships:
- the Commercial Manager's, Quantity Surveyor's and Subcontract Manager's dashboards no longer refuse with "not
  allowed to access Journal Entry": a contract's advance and retention balances are the contract's figures,
  computed from all its documents (jakh_operations 20.0.6.27.0); the contract's Cash and closeout tab too;
- View as opens the designation's named colleague (owner decision, 18 November 2026): Tendering Manager is Yousef
  Hamdan with his tenders, Project Manager Omar Farouk with his projects and tasks; the business records still
  never name a "Demo · ..." account (walkthrough finding 6 stays fixed). The switched session opens on the
  account's own default company (the five accounts refreshed from Sandstone Fit-Out LLC opened there, plant
  figures all 0) and forgets the previous account's portal card counts (the client did not see its own project
  card); jakh_branding 20.0.1.22.0;
- dashboards have a "12 months" period (the last twelve months to today against the twelve before); a
  demonstration database opens on it (owner decision), so its fixed sample history shows instead of a month to
  date that reads 0 (jakh_core 20.0.2.33.0); other databases still open on the month;
- the Arabic CVR's "Calculation basis" tab is translated;
- task stages with a default name ("Done", "Cancelled") read in both languages when they are created, the engine's
  personal stages included; the jakh_core 20.0.2.33.0 upgrade step fills the existing ones (the personal stages R43's
  demo phase made for the named colleagues were English only, and R42's inherited acceptance refuses that). Stages
  only (project_task_type, not a protected table); no project's task label is written.
Demo data (R44's demo phase, scripts/demo_view_as_dashboards.py, after every inherited phase and replay): the
named colleagues recorded for View as, the View-as accounts' default company set back to the sales demo's, and
"[SHOW-...]" removed from order line descriptions (P00057; never accounting lines).

How: R43's recipe (R42's, R41's, R40's, the R39..R31 controller) with every gate, R43 kept stopped as the rollback
parent, two image layers on R43's five. R42's task-label comparison stays in force (no label may change now); no
new exception to the strict business comparison (R44's only upgrade step writes task stage names, not a protected
table). The
inherited acceptance pins naming the bumped addons are rewritten (R39, R40, R42 and R43 version tables), and the
runtime checks of R41, R42 and R43 read one overlay further down. R44 adds its own read-only acceptance and its
demo phase (applied, then verified read-only with a replay that changes nothing; the verification reads every
View-as position's dashboard in English and Arabic and refuses one without figures).

Refused between 21:00 and 22:40 UTC (the 22:00 UTC nightly reset). R42, R41, R40 and R39 must stay stopped.
"""
import datetime
import importlib
import json
from pathlib import Path
import signal

import compact_overlay
import update_public_walkthrough_fixes as R43

PARENT_APP = 'jakh-demo-r43-live'
# Owner-confirmed R43 result (17 November 2026, about 13:40 UTC, passed), as recorded by the release session.
PARENT_IMAGE = 'sha256:28b6ac06c6211f031709060f2b7d04fef41c9873c9923134a591ca417b7bca9c'
PARENT_SOURCE = '213a3960bb338705d7cac0815c340190ee105593'
PARENT_DIRECTORY = 'public-r43-live-5f788cf5b093'
PARENT_RELEASE = 'jakh-demo-20261117-r43'
PARENT_LAYERS = 5
# R43's rollback parent (R42) and the earlier releases stay stopped with their own images.
STOPPED = {R43.PARENT_APP: R43.PARENT_IMAGE, **R43.STOPPED}
DEMO_COMPANY_NAMES = R43.DEMO_COMPANY_NAMES
APP, RELEASE = 'jakh-demo-r44-live', 'jakh-demo-20261118-r44'
RESET_WINDOW = (datetime.time(21, 0), datetime.time(22, 40))
VERSION_CHANGES = {'jakh_assurance': '20.0.2.4.0', 'jakh_branding': '20.0.1.22.0', 'jakh_core': '20.0.2.33.0', 'jakh_designer': '20.0.1.3.0', 'jakh_meeting': '20.0.1.1.0', 'jakh_operations': '20.0.6.27.0', 'jakh_portal': '20.0.3.1.0', 'jakh_resources': '20.0.1.22.0', 'jakh_workflow': '20.0.2.12.0'}
FILES = ('addons/jakh_assurance/__manifest__.py',
         'addons/jakh_assurance/i18n/ar.po',
         'addons/jakh_assurance/models/assurance.py',
         'addons/jakh_assurance/models/documents.py',
         'addons/jakh_assurance/static/src/locked_files.js',
         'addons/jakh_branding/__manifest__.py',
         'addons/jakh_branding/controllers/__init__.py',
         'addons/jakh_branding/controllers/activity_clock.py',
         'addons/jakh_branding/controllers/routes.py',
         'addons/jakh_branding/controllers/view_as.py',
         'addons/jakh_branding/i18n/ar.po',
         'addons/jakh_branding/models/__init__.py',
         'addons/jakh_branding/models/activity_clock.py',
         'addons/jakh_branding/models/branding.py',
         'addons/jakh_branding/models/demo_calendar.py',
         'addons/jakh_branding/models/view_as.py',
         'addons/jakh_branding/static/src/activity_clock.js',
         'addons/jakh_branding/static/src/activity_clock.scss',
         'addons/jakh_branding/static/src/activity_clock.xml',
         'addons/jakh_branding/static/src/frontend_cleanup.js',
         'addons/jakh_branding/static/src/frontend_cleanup.xml',
         'addons/jakh_branding/static/src/icon_names.scss',
         'addons/jakh_branding/static/src/interior.scss',
         'addons/jakh_branding/static/src/list_alignment.js',
         'addons/jakh_branding/static/src/readability.scss',
         'addons/jakh_branding/static/src/settings_page.scss',
         'addons/jakh_branding/static/src/view_as.scss',
         'addons/jakh_branding/static/src/view_as.xml',
         'addons/jakh_branding/views/settings_cleanup.xml',
         'addons/jakh_branding/views/vendor_name_templates.xml',
         'addons/jakh_core/__manifest__.py',
         'addons/jakh_core/chatter_history.py',
         'addons/jakh_core/controllers/__init__.py',
         'addons/jakh_core/controllers/delete_guard.py',
         'addons/jakh_core/data/documentation/handbook.json',
         'addons/jakh_core/i18n/ar.po',
         'addons/jakh_core/migrations/20.0.2.33.0/post-migrate.py',
         'addons/jakh_core/models/__init__.py',
         'addons/jakh_core/models/approvals.py',
         'addons/jakh_core/models/dashboard.py',
         'addons/jakh_core/models/delete_guard.py',
         'addons/jakh_core/models/foundation.py',
         'addons/jakh_core/models/language.py',
         'addons/jakh_core/models/project_language.py',
         'addons/jakh_core/static/src/chart.js',
         'addons/jakh_core/static/src/chart.xml',
         'addons/jakh_core/static/src/dashboard.js',
         'addons/jakh_core/static/src/dashboard.xml',
         'addons/jakh_core/static/src/data_centre.xml',
         'addons/jakh_core/static/src/delegations.js',
         'addons/jakh_core/static/src/delegations.xml',
         'addons/jakh_core/static/src/delete_guard.js',
         'addons/jakh_core/static/src/guides.js',
         'addons/jakh_core/static/src/guides.xml',
         'addons/jakh_core/static/src/home.scss',
         'addons/jakh_core/static/src/problem_number.js',
         'addons/jakh_core/static/src/problem_number.xml',
         'addons/jakh_core/static/src/theme.scss',
         'addons/jakh_core/views/approval_views.xml',
         'addons/jakh_designer/README.md',
         'addons/jakh_designer/__manifest__.py',
         'addons/jakh_designer/i18n/ar.po',
         'addons/jakh_designer/migrations/20.0.1.3.0/post-automation.py',
         'addons/jakh_designer/models/automation.py',
         'addons/jakh_designer/models/designer.py',
         'addons/jakh_designer/models/reporting.py',
         'addons/jakh_designer/models/screens.py',
         'addons/jakh_designer/schema.py',
         'addons/jakh_designer/static/src/automation_history.js',
         'addons/jakh_designer/static/src/automation_history.xml',
         'addons/jakh_designer/static/src/builders.js',
         'addons/jakh_designer/static/src/builders.scss',
         'addons/jakh_designer/static/src/builders.xml',
         'addons/jakh_designer/static/src/designer.js',
         'addons/jakh_designer/static/src/designer.scss',
         'addons/jakh_designer/static/src/designer.xml',
         'addons/jakh_designer/static/src/layout.js',
         'addons/jakh_designer/static/src/screens.js',
         'addons/jakh_designer/static/src/screens.xml',
         'addons/jakh_designer/static/src/studio_entry.js',
         'addons/jakh_designer/static/src/studio_home.js',
         'addons/jakh_designer/static/src/studio_home.xml',
         'addons/jakh_designer/views/automation_views.xml',
         'addons/jakh_designer/views/designer_views.xml',
         'addons/jakh_meeting/__manifest__.py',
         'addons/jakh_operations/__manifest__.py',
         'addons/jakh_operations/i18n/ar.po',
         'addons/jakh_operations/models/__init__.py',
         'addons/jakh_operations/models/boq_location_budget.py',
         'addons/jakh_operations/models/closeout_workflow.py',
         'addons/jakh_operations/models/commercial.py',
         'addons/jakh_operations/models/construction_reporting.py',
         'addons/jakh_operations/models/contract_revision.py',
         'addons/jakh_operations/models/execution_controls.py',
         'addons/jakh_operations/models/integration_mapping.py',
         'addons/jakh_operations/models/integration_workflow.py',
         'addons/jakh_operations/models/material_workflow.py',
         'addons/jakh_operations/models/process_navigation.py',
         'addons/jakh_operations/models/procurement.py',
         'addons/jakh_operations/models/project_control.py',
         'addons/jakh_operations/models/project_health.py',
         'addons/jakh_operations/models/project_overview.py',
         'addons/jakh_operations/models/project_workspace.py',
         'addons/jakh_operations/models/purchase_report.py',
         'addons/jakh_operations/models/reporting_workflow.py',
         'addons/jakh_operations/models/resource_workflow.py',
         'addons/jakh_operations/models/role_centre_delivery.py',
         'addons/jakh_operations/models/role_centre_outlook.py',
         'addons/jakh_operations/models/stores.py',
         'addons/jakh_operations/static/src/construction_overview.scss',
         'addons/jakh_operations/static/src/project_overview.js',
         'addons/jakh_operations/static/src/project_overview.scss',
         'addons/jakh_operations/static/src/project_overview.xml',
         'addons/jakh_operations/static/src/project_workspace.js',
         'addons/jakh_operations/static/src/project_workspace.scss',
         'addons/jakh_operations/static/src/project_workspace.xml',
         'addons/jakh_operations/views/project_control_views.xml',
         'addons/jakh_operations/views/project_overview_views.xml',
         'addons/jakh_operations/views/report_dataset_views.xml',
         'addons/jakh_operations/views/reporting_workflow_views.xml',
         'addons/jakh_portal/__manifest__.py',
         'addons/jakh_portal/models/supplier.py',
         'addons/jakh_portal/static/src/portal.scss',
         'addons/jakh_portal/views/supplier_templates.xml',
         'addons/jakh_resources/__manifest__.py',
         'addons/jakh_resources/data/uae_leave_types.xml',
         'addons/jakh_resources/i18n/ar.po',
         'addons/jakh_resources/models/__init__.py',
         'addons/jakh_resources/models/delete_guard.py',
         'addons/jakh_resources/models/my_team.py',
         'addons/jakh_resources/models/role_centre.py',
         'addons/jakh_resources/models/time_off.py',
         'addons/jakh_resources/models/training.py',
         'addons/jakh_resources/static/src/my_team.js',
         'addons/jakh_resources/static/src/my_team.scss',
         'addons/jakh_resources/static/src/my_team.xml',
         'addons/jakh_resources/views/maintenance_settings_views.xml',
         'addons/jakh_resources/views/my_team_views.xml',
         'addons/jakh_resources/views/time_off_views.xml',
         'addons/jakh_workflow/__manifest__.py',
         'addons/jakh_workflow/i18n/ar.po',
         'addons/jakh_workflow/onboarding.py',
         'addons/jakh_workflow/static/src/onboarding.scss',
         'addons/jakh_workflow/views/onboarding_views.xml')
NEW_FILES = ('addons/jakh_assurance/static/src/locked_files.js', 'addons/jakh_branding/controllers/activity_clock.py', 'addons/jakh_branding/models/activity_clock.py', 'addons/jakh_branding/static/src/activity_clock.js', 'addons/jakh_branding/static/src/activity_clock.scss', 'addons/jakh_branding/static/src/activity_clock.xml', 'addons/jakh_branding/static/src/icon_names.scss', 'addons/jakh_branding/static/src/list_alignment.js', 'addons/jakh_branding/static/src/settings_page.scss', 'addons/jakh_core/chatter_history.py', 'addons/jakh_core/controllers/delete_guard.py', 'addons/jakh_core/migrations/20.0.2.33.0/post-migrate.py', 'addons/jakh_core/models/delete_guard.py', 'addons/jakh_core/static/src/chart.js', 'addons/jakh_core/static/src/chart.xml', 'addons/jakh_core/static/src/delegations.js', 'addons/jakh_core/static/src/delegations.xml', 'addons/jakh_core/static/src/delete_guard.js', 'addons/jakh_core/static/src/problem_number.js', 'addons/jakh_core/static/src/problem_number.xml', 'addons/jakh_designer/migrations/20.0.1.3.0/post-automation.py', 'addons/jakh_designer/static/src/automation_history.js', 'addons/jakh_designer/static/src/automation_history.xml', 'addons/jakh_designer/static/src/builders.scss', 'addons/jakh_designer/static/src/studio_home.js', 'addons/jakh_designer/static/src/studio_home.xml', 'addons/jakh_designer/views/automation_views.xml', 'addons/jakh_operations/models/project_health.py', 'addons/jakh_operations/models/project_overview.py', 'addons/jakh_operations/models/purchase_report.py', 'addons/jakh_operations/models/role_centre_outlook.py', 'addons/jakh_operations/static/src/project_overview.js', 'addons/jakh_operations/static/src/project_overview.scss', 'addons/jakh_operations/static/src/project_overview.xml', 'addons/jakh_operations/views/project_overview_views.xml', 'addons/jakh_resources/data/uae_leave_types.xml', 'addons/jakh_resources/models/delete_guard.py', 'addons/jakh_resources/models/my_team.py', 'addons/jakh_resources/models/time_off.py', 'addons/jakh_resources/static/src/my_team.js', 'addons/jakh_resources/static/src/my_team.scss', 'addons/jakh_resources/static/src/my_team.xml', 'addons/jakh_resources/views/maintenance_settings_views.xml', 'addons/jakh_resources/views/my_team_views.xml', 'addons/jakh_resources/views/time_off_views.xml', 'addons/jakh_workflow/static/src/onboarding.scss',)
DASHBOARDS_TOOL = 'scripts/demo_view_as_dashboards.py'
# The other R44 features (owner decisions of 18 November 2026), in the order their demo phases run after R44's own
# View-as phase. Each has its own read-only acceptance check (deploy/release/r44_checks/<feature>.py, CHECK, ending
# with its result in r44_<feature>) and, when it has demo data, its own demo phase (scripts/demo_r44_<feature>.py,
# run() then the read-only verify()), so a failure names the feature.
FEATURES = ('approvers', 'team', 'leave', 'delegation', 'setup', 'projects', 'studio', 'automation', 'clock', 'history', 'budgets',
            'settings', 'expenses', 'delete')
# Project dashboards (projects) read existing records only and the admin-only delete rule (delete) needs no demo data:
# an acceptance check each, no demo phase.
FEATURE_TOOLS = {feature: 'scripts/demo_r44_%s.py' % feature
                 for feature in ('approvers', 'team', 'leave', 'delegation', 'setup', 'studio', 'automation', 'clock', 'history',
                                 'budgets', 'settings', 'expenses')}
# R44's one reviewed exception to "demo phases leave accounting unchanged" (owner, 18 November 2026: twelve months of
# expense history "posted and paid"): the expense phase creates accounting linked to its own claims only. Existing
# accounting entries and project control must still be unchanged, which the phase proves and reports.
ACCOUNTING_PHASES = ('expenses',)
# Inherited tools R44 changes (reviewed): the seeds keep creation logs and status tracking (history) and build the
# set-up teams from the named colleagues (setup). The live data is never reseeded; they ship because the demo phases
# import their helpers, and every earlier phase was replayed with them unchanged. (scripts/seed_sales_demo.py also
# changed but no release tool carries or imports it.)
CHANGED_TOOLS = ('scripts/seed_connected_demo.py', 'scripts/seed_construction_demo.py', 'scripts/seed_sales_demo_field.py')
FINAL_MARKER = R43.FINAL_MARKER
R39_ADDONS = R43.R39_ADDONS
# R43's own checks read the last overlay, R42's the one under it and R41's the one under that. Under R44 each is
# one further down: R44's overlay on R43's on R42's on R40's runtime (the one-layer R41 copy).
R43_RUNTIME_LAST = "r43_last=r41_runtime['sourceOverlays'][-1]"
R43_RUNTIME_UNDER = "r43_last=r41_runtime['sourceOverlays'][-2]"
R42_RUNTIME_UNDER_R43 = R43.R42_RUNTIME_UNDER
R42_RUNTIME_UNDER_R44 = "r42_last=r41_runtime['sourceOverlays'][-3]"
R41_RUNTIME_UNDER_R43 = R43.R41_RUNTIME_UNDER_R43
R41_RUNTIME_UNDER_R44 = "r41_last=r41_runtime['sourceOverlays'][-4]"
DASHBOARD_CHECK = r'''
# R44: every View-as position's dashboard. Read-only on the copy (and on the live data), rolled back.
import inspect as r44_inspect
from lxml import etree as r44_etree
from jakh_erp.tools.translate import code_translations as r44_code_translations
from jakh_erp.addons.jakh_core.models import dashboard as r44_dashboard
from jakh_erp.addons.jakh_branding.controllers import view_as as r44_switch
r44_expected=R44_VERSIONS
r44_versions={m.name:m.latest_version for m in env['ir.module.module'].sudo().search([('name','in',list(r44_expected)),('state','=','installed')])}
assert r44_versions==r44_expected, 'R44 addon versions not installed: %r'%(r44_versions,)
r44_last=r41_runtime['sourceOverlays'][-1]
r44_runtime={'release':r44_last['release'],'source':r44_last['source_commit'],'parent_image':r44_last['parent_image_id'],
             'files':sorted(r44_row['path'] for r44_row in r44_last['files'])}
assert (r44_runtime['release'],r44_runtime['parent_image'],r44_runtime['files'])==(R44_RELEASE,R43_IMAGE,sorted(R44_FILES)), 'R44 overlay differs: %r'%(r44_runtime,)
# The twelve-month period; a demonstration database opens on it.
r44_demo=env['ir.config_parameter'].sudo().get_bool('jakh_branding.demonstration_database')
r44_period=env['jakh.dashboard']._jakh_default_period()
assert 'twelve_months' in r44_dashboard.PERIODS and r44_period==('twelve_months' if r44_demo else 'month'), 'Default period %r'%(r44_period,)
r44_words=r44_code_translations.get_web_translations('jakh_core','ar_001')['messages']
assert any(r44_message['id']=='12 months' and r44_message['string'] for r44_message in r44_words), '"12 months" has no Arabic'
# View as: the named colleague, the account's own company, no previous portal card counts.
assert callable(getattr(type(env['jakh.view.as']),'_colleague',None)), 'View as cannot open a named colleague'
r44_switch_source=r44_inspect.getsource(r44_switch)
assert r44_switch.COMPANIES_COOKIE=='cids' and "session.pop('portal_counters', None)" in r44_switch_source and "_open_companies(str(demo.company_id.id))" in r44_switch_source, 'The View-as switch lacks the R44 parts'
# The Arabic CVR's "Calculation basis" tab.
r44_cvr=r44_etree.fromstring(env['jakh.project.control.report'].with_context(lang='ar_001').get_view(env.ref('jakh_operations.control_report_form').id,'form')['arch'])
r44_pages=[r44_page.get('string') for r44_page in r44_cvr.iter('page')]
assert 'أساس الاحتساب' in r44_pages and 'Calculation basis' not in r44_pages, 'The CVR tab is not in Arabic: %r'%(r44_pages,)
# Every commercial reader's dashboard loads with the retention figure (it refused before R44).
r44_readers=env['res.users'].sudo().search([('share','=',False),('jakh_access_preset_id.code','in',['commercial_manager','quantity_surveyor','subcontractor_manager'])])
r44_commercial={}
for r44_reader in r44_readers:
    env.invalidate_all()  # each reader computes its own figures: nothing another account computed is reused
    r44_centre=env['jakh.dashboard'].with_user(r44_reader).with_context(lang='en_US',allowed_company_ids=[r44_reader.company_id.id]).get_data()['role_centre']
    assert r44_centre and r44_centre['family']=='commercial', 'Commercial dashboard of %s differs'%(r44_reader.login,)
    r44_commercial[r44_reader.login]=[r44_kpi['value'] for r44_kpi in r44_centre['kpis'] if r44_kpi['key']=='retention']
assert r44_commercial and all(len(r44_values)==1 for r44_values in r44_commercial.values()), 'Commercial readers lack the retention figure: %r'%(r44_commercial,)
# Every designation's current View-as account: its dashboard loads in English and Arabic on its own default company.
r44_loaded={}
for r44_preset in env['jakh.access.preset'].sudo().search([('available','=',True)]):
    r44_target=env['jakh.view.as']._prepared_user(r44_preset)
    if not r44_target:
        continue
    for r44_lang in ('en_US','ar_001'):
        env.invalidate_all()
        r44_data=env['jakh.dashboard'].with_user(r44_target).with_context(lang=r44_lang,allowed_company_ids=[r44_target.company_id.id]).get_data()
        assert r44_data['role_centre'] and r44_data['role_centre']['period']['key']==r44_period, 'Dashboard of %s (%s) differs'%(r44_preset.code,r44_lang)
    r44_loaded[r44_preset.code]=r44_target.login
env.cr.rollback()
view_as_dashboards={'versions':r44_versions,'runtime':r44_runtime,'default_period':r44_period,'twelve_months_arabic':True,
                    'commercial_readers':r44_commercial,'cvr_tab_arabic':True,'dashboards_loaded':r44_loaded,'colleague_switch':True}
'''.replace('R44_VERSIONS', repr(VERSION_CHANGES)).replace('R44_RELEASE', repr(RELEASE)).replace(
    'R43_IMAGE', repr(PARENT_IMAGE)).replace('R44_FILES', repr(FILES))


FINAL_PRINT = ("print('ERP_REVIEW_JSON:'+json.dumps({'recording_settings':recording_settings,'apps_page':apps_page,'portal_views':portal_views,"
               "'portal_styles':portal_styles,'portal_members':portal_members,'ai_review':ai_review,'speed_review':speed_review,'brand':brand,"
               "'flat_base':flat_base,'ui_fixes':ui_fixes,'walkthrough_fixes':walkthrough_fixes,'view_as_dashboards':view_as_dashboards,"
               "'r44_features':r44_features,'module_changes_offered':False,'browser_acceptance_completed':False},sort_keys=True))\n")


def feature_check(feature):
    """The read-only acceptance of one R44 feature, introduced by its name."""
    check = importlib.import_module('r44_checks.' + feature).CHECK
    return '\n# R44 feature: %s (deploy/release/r44_checks/%s.py)\n' % (feature, feature) + check.strip('\n') + '\n'


def r44_check():
    """R44's acceptance: the View-as dashboards check, then every feature's own check, then the final result."""
    return (DASHBOARD_CHECK + ''.join(feature_check(feature) for feature in FEATURES)
            + 'r44_features={%s}\n' % ','.join('%r:r44_%s' % (feature, feature) for feature in FEATURES) + FINAL_PRINT)


def U():
    return R43.U()


def chain():
    return R43.chain()


def require_outside_reset_window(now=None):
    moment = (now or datetime.datetime.now(datetime.timezone.utc)).time()
    if RESET_WINDOW[0] <= moment <= RESET_WINDOW[1]:
        raise RuntimeError('The nightly demo reset runs at 22:00 UTC; start R44 outside 21:00-22:40 UTC. Nothing was changed.')


def require_earlier_stopped():
    """R42 (R43's rollback parent), R41, R40 and R39 may be kept or retired, but never run beside R43."""
    Up = U()
    seen = {}
    for name, image in STOPPED.items():
        if not Up.P.exists(name):
            seen[name] = 'not present'
            continue
        info = Up.R.inspect(name)
        if info['State']['Running'] or info['Image'] != image:
            raise RuntimeError('%s must stay stopped with its own image while R43 is live; inspect it. Nothing was changed.' % name)
        seen[name] = 'stopped'
    return seen


def require_parent_company_names():
    """Before anything stops: R43 can start again with its own facts, and both demo companies carry
    their permanent names (R44 renames neither company)."""
    Up = U()
    info = Up.R.inspect(PARENT_APP)
    mounts = {m['Destination']: Path(m['Source']) for m in info.get('Mounts', []) if m.get('Type') == 'bind'}
    facts = json.loads(mounts['/run/control/facts.json'].read_text())
    Names = R43.R42.R41.R40.R39
    user = Names.db_user()
    actual = Names.company_name(user, facts['company_id'])
    if actual != facts['company_name']:
        raise RuntimeError(
            'Company %d is named %r, but the running R43 can only start while it is named %r. In Settings > Companies '
            'rename it back to exactly %r, then run R44 again. Nothing was changed.'
            % (facts['company_id'], actual, facts['company_name'], facts['company_name']))
    names = Names.demo_company_names(user)
    if names != DEMO_COMPANY_NAMES:
        raise RuntimeError('The demo companies are named %r; R44 expects %r. Nothing was changed.' % (names, DEMO_COMPANY_NAMES))
    return names


def select_parent(home):
    """The exact accepted R43 (app, image, receipt folder, source and release, as recorded live), its five
    image layers, R42, R41, R40 and R39 stopped, the demo company names; all only read. Refused near the reset."""
    require_outside_reset_window()
    Up = U()
    if not Up.P.exists(PARENT_APP):
        raise RuntimeError('Exact accepted R43 parent required')
    stopped = require_earlier_stopped()
    parent = chain().select_parent(home)
    layers = compact_overlay.layer_count(Up.R, PARENT_IMAGE)
    if layers != PARENT_LAYERS:
        raise RuntimeError('R43 has %d image layers, not the recorded %d; inspect it. Nothing was changed.' % (layers, PARENT_LAYERS))
    names = require_parent_company_names()
    Up.R.phase('R44 parent: exact live R43 (%d image layers); %s; demo company names %s'
               % (layers, ', '.join('%s %s' % item for item in sorted(stopped.items())), json.dumps(names, sort_keys=True)))
    return parent


def phase_code(module, statement):
    D = R43.R42.R41.R40.R39.R38.R37.R36.R35.R34.T.S.C.D
    return D.tool_verification_code() + '''
from jakh_erp import api
import %s as fixes
manifest=json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest') or '{}')
normal=api.Environment(env.cr,env.ref('base.user_admin').id,{'allowed_company_ids':[manifest.get('company_id')],'lang':'en_US'})
''' % module + statement


def require_acceptance(result, versions):
    """R41's runtime under the overlays, R42's and R43's fixes (now with R44's versions of their addons) and R44's own."""
    acceptance = result.get('acceptance') or {}
    flat = acceptance.get('flat_base') or {}
    ui = acceptance.get('ui_fixes') or {}
    fixes = acceptance.get('walkthrough_fixes') or {}
    boards = acceptance.get('view_as_dashboards') or {}
    if (flat.get('runtime_release'), flat.get('runtime_source')) != (R43.R42.R41.PARENT_RELEASE, R43.R42.R41.PARENT_SOURCE):
        raise RuntimeError('R44 is not built on the R40 runtime of the one-layer R41 image')
    if (ui.get('versions') != {name: versions[name] for name in R43.R42.VERSION_CHANGES} or (ui.get('runtime') or {}).get('release') != R43.R42.RELEASE
            or not (ui.get('english_dates') or {}).get('governed_pdf') or not (ui.get('english_dates') or {}).get('mail')):
        raise RuntimeError('R42 acceptance did not verify its fixes under R44')
    if (fixes.get('versions') != {name: versions[name] for name in R43.VERSION_CHANGES} or (fixes.get('runtime') or {}).get('release') != R43.RELEASE
            or not (fixes.get('cvr') or {}).get('lines') or fixes.get('native_wording') is not False):
        raise RuntimeError('R43 acceptance did not verify its fixes under R44')
    if (boards.get('versions') != VERSION_CHANGES or (boards.get('runtime') or {}).get('release') != RELEASE
            or boards.get('default_period') != 'twelve_months' or not boards.get('commercial_readers')
            or not boards.get('dashboards_loaded') or boards.get('cvr_tab_arabic') is not True):
        raise RuntimeError('R44 acceptance did not verify the dashboards')
    features = acceptance.get('r44_features') or {}
    missing = [feature for feature in FEATURES if not isinstance(features.get(feature), dict) or not features[feature]]
    if missing:
        raise RuntimeError('R44 acceptance did not verify these features: %s' % ', '.join(missing))
    return boards


def apply_and_verify(config, data, socket_dir, module, marker, statement_run, statement_verify):
    Up = U()
    applied = Up.C.marker_json(Up.cli(Up.R.IMAGE, config, data, phase_code(module, statement_run), socket_dir=socket_dir), marker + '_JSON:')
    verified = Up.C.marker_json(Up.cli(Up.R.IMAGE, config, data, phase_code(module, statement_verify), socket_dir=socket_dir),
                                marker + '_VERIFIED_JSON:')
    return applied, verified


def enrich_demo(db, user, config, data, *, socket_dir, **kwargs):
    """R40's demo phase unchanged (its replays must change nothing; R41 and R42 added none), the acceptance of
    R41, R42, R43 and R44, R42's task-label comparison, R43's demo phase replayed (it must find itself and
    change nothing) and verified, then R44's demo phase: applied, then verified read-only."""
    result = R43.R42.R41.R40.enrich_demo(db, user, config, data, socket_dir=socket_dir, **kwargs)
    require_acceptance(result, chain().U.VERSIONS)
    labels = R43.R42.TASK_LABELS.get(db)
    if not labels or labels.get('labels_filled') != 0:
        raise RuntimeError('The task label comparison did not run, or a task label changed during the R44 upgrade')
    Up = U()
    Up.R.phase('demo walkthrough fixes (R43) replayed: they must find themselves and change nothing')
    replayed, replay_verified = apply_and_verify(config, data, socket_dir, 'demo_walkthrough_fixes', 'WALKTHROUGH_FIXES', '''
r=fixes.run(normal,commit=True)
print('WALKTHROUGH_FIXES_JSON:'+json.dumps(r,sort_keys=True,default=str))
''', '''
print('WALKTHROUGH_FIXES_VERIFIED_JSON:'+json.dumps(fixes.verify(normal),sort_keys=True,default=str))
env.cr.rollback()
''')
    if (replayed.get('already_present') is not True or replay_verified.get('new_rows_created') != 0
            or replay_verified.get('view_as_assignments_left') != 0 or replay_verified.get('show_codes_left') != 0):
        raise RuntimeError('The R43 demo walkthrough fixes did not replay unchanged under R44')
    Up.R.phase('View-as dashboards: named colleagues, their companies, order line codes; every dashboard read in English and Arabic')
    applied, verified = apply_and_verify(config, data, socket_dir, 'demo_view_as_dashboards', 'VIEW_AS_DASHBOARDS', '''
r=fixes.run(normal,commit=True)
print('VIEW_AS_DASHBOARDS_JSON:'+json.dumps(r,sort_keys=True,default=str))
''', '''
print('VIEW_AS_DASHBOARDS_VERIFIED_JSON:'+json.dumps(fixes.verify(normal),sort_keys=True,default=str))
env.cr.rollback()
''')
    if (applied.get('mail_queued') is not False or applied.get('invitations_sent') is not False
            or applied.get('accounting_and_project_facts_unchanged') is not True or not applied.get('colleagues')
            or verified.get('new_rows_created') != 0 or verified.get('dashboards_without_figures') != 0
            or not verified.get('dashboards') or not all((verified.get('portals') or {}).values())
            or verified.get('show_order_lines_left') != 0):
        raise RuntimeError('The View-as dashboards phase was not applied and verified exactly')
    features = {}
    for feature in FEATURES:
        if feature not in FEATURE_TOOLS:
            continue
        Up.R.phase('R44 %s: demo data, then its read-only verification' % feature)
        module = Path(FEATURE_TOOLS[feature]).stem
        marker = 'R44_' + feature.upper()
        done, checked = apply_and_verify(config, data, socket_dir, module, marker, '''
r=fixes.run(normal,commit=True)
print('%s_JSON:'+json.dumps(r,sort_keys=True,default=str))
''' % marker, '''
print('%s_VERIFIED_JSON:'+json.dumps(fixes.verify(normal),sort_keys=True,default=str))
env.cr.rollback()
''' % marker)
        require_feature_phase(feature, done, checked)
        features[feature] = {'applied': done, 'verified': checked}
    final = verify_all_again(config, data, socket_dir)
    return {**result, 'r44_final_verification': final, 'task_label_check': labels, 'walkthrough_demo_replay': replayed,
            'walkthrough_demo_verification': replay_verified, 'view_as_demo': applied, 'view_as_demo_verification': verified,
            'r44_feature_demo': features}


def require_feature_phase(feature, done, checked):
    """A feature's demo phase: applied offline without mail, accounting and project control unchanged (the expense
    phase: existing accounting and project control unchanged, its own accounting reported), then verified read-only
    (no new row; its replay changed nothing)."""
    if feature in ACCOUNTING_PHASES:
        facts = (done.get('accounting_and_project_facts_unchanged') is False and done.get('existing_accounting_unchanged') is True
                 and done.get('project_control_unchanged') is True and bool(done.get('accounting_created')))
    else:
        facts = done.get('accounting_and_project_facts_unchanged') is True
    if (done.get('mail_queued') is not False or done.get('invitations_sent') is not False or not facts
            or checked.get('new_rows_created') != 0 or checked.get('read_only_transaction') is not True):
        raise RuntimeError('The R44 %s demo phase was not applied and verified exactly' % feature)


def final_phases():
    """(name, demo module, marker) of every R44 phase, in their order: R44's View-as phase, then the features'."""
    return [('view_as_dashboards', Path(DASHBOARDS_TOOL).stem, 'VIEW_AS_DASHBOARDS')] + [
        (feature, Path(FEATURE_TOOLS[feature]).stem, 'R44_' + feature.upper()) for feature in FEATURES if feature in FEATURE_TOOLS]


def final_statement(marker):
    return '''
print('%s_FINAL_JSON:'+json.dumps(fixes.verify(normal),sort_keys=True,default=str))
env.cr.rollback()
''' % marker


def require_final(name, checked):
    """A phase verified again after the last phase: still read-only, nothing new, every dashboard with figures."""
    if checked.get('new_rows_created') != 0 or (name != 'view_as_dashboards' and checked.get('read_only_transaction') is not True) \
            or (name == 'view_as_dashboards' and checked.get('dashboards_without_figures') != 0):
        raise RuntimeError('The R44 %s demo phase no longer verifies after the later phases' % name)


def verify_all_again(config, data, socket_dir):
    """After the last phase, every R44 phase verified again, read-only: a later phase must not undo an earlier one
    (each verification ends with its own replay, which must change nothing)."""
    Up = U()
    Up.R.phase('R44: every demo phase verified again after the last one (read-only)')
    final = {}
    for name, module, marker in final_phases():
        checked = Up.C.marker_json(Up.cli(Up.R.IMAGE, config, data, phase_code(module, final_statement(marker)), socket_dir=socket_dir),
                                   marker + '_FINAL_JSON:')
        require_final(name, checked)
        final[name] = checked
    return final


def configure():
    R43.configure()
    M = chain()
    Up = M.U
    D = R43.R42.R41.R40.R39.R38.R37.R36.R35.R34.T.S.C.D
    if Up.build_overlay is not R43.R42.R41.COMPACT_BUILD or Up.ENRICHMENT_HOOK is not R43.enrich_demo or Up.APP != R43.APP:
        raise RuntimeError('Exact inherited R43 recipe required')
    tools = Up.TOOL_FILES
    if D.TOOL_FILES != tools or R43.FIXES_TOOL not in tools or DASHBOARDS_TOOL in tools:
        raise RuntimeError('Exact inherited R43 tools required')
    parent_versions = dict(Up.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, PARENT_IMAGE
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, PARENT_DIRECTORY
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = FILES
    if M.ACCEPTANCE.count(FINAL_MARKER) != 1:
        raise RuntimeError('Exact inherited R43 acceptance required')
    acceptance = M.ACCEPTANCE.replace(FINAL_MARKER, "print('R43_ACCEPTANCE_JSON:'") + r44_check()
    rewrites = (('r39_expected=%r' % {name: parent_versions[name] for name in R39_ADDONS},
                 'r39_expected=%r' % {name: M.VERSIONS[name] for name in R39_ADDONS}),
                ('r40_expected=%r' % {name: parent_versions[name] for name in R43.R42.R41.R40.VERSION_CHANGES},
                 'r40_expected=%r' % {name: M.VERSIONS[name] for name in R43.R42.R41.R40.VERSION_CHANGES}),
                ('r42_expected=%r' % {name: parent_versions[name] for name in R43.R42.VERSION_CHANGES},
                 'r42_expected=%r' % {name: M.VERSIONS[name] for name in R43.R42.VERSION_CHANGES}),
                ('r43_expected=%r' % R43.VERSION_CHANGES,
                 'r43_expected=%r' % {name: M.VERSIONS[name] for name in R43.VERSION_CHANGES}),
                (R43_RUNTIME_LAST, R43_RUNTIME_UNDER), (R42_RUNTIME_UNDER_R43, R42_RUNTIME_UNDER_R44),
                (R41_RUNTIME_UNDER_R43, R41_RUNTIME_UNDER_R44))
    for old, new in rewrites:
        if acceptance.count(old) != 1:
            raise RuntimeError('Exact inherited acceptance statement required: ' + old.split('=', 1)[0])
        acceptance = acceptance.replace(old, new)
    M.ACCEPTANCE = acceptance
    R43.R42.R41.R40.R39.require_current_pins(M.ACCEPTANCE, M.VERSIONS)
    M.configure()
    Up.select_parent = select_parent
    Up.ADDED_FILES = NEW_FILES
    Up.APP, Up.RELEASE = APP, RELEASE
    Up.RELEASE_DIR_PREFIX, Up.CONTROL_ARCHIVE = 'public-r44-live-', 'r44-control.tar.gz'
    Up.__doc__ = __doc__
    # R44's demo phase is a reviewed tool of its own, carried and checked like R39's, R40's and R43's.
    Up.TOOL_FILES = D.TOOL_FILES = tools + (DASHBOARDS_TOOL,) + tuple(FEATURE_TOOLS[feature] for feature in FEATURES if feature in FEATURE_TOOLS)
    Up.ENRICH_DEMO, Up.ENRICHMENT_HOOK = True, enrich_demo
    # Two image layers on R43's five (R44 has 7). R42's task-label comparison stays installed.
    Up.build_overlay = R43.R42.R41.COMPACT_BUILD
    if (Up.P.business_columns, Up.P.business_hashes) != (R43.R42.business_columns, R43.R42.business_hashes):
        raise RuntimeError('R42 task-label comparison required')
    if Up.P.app_args is not R43.R42.R41.R40.R39.app_args:
        raise RuntimeError('R39 startup facts follower required')


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        U().main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(U().R.failure_report(error), indent=2), flush=True)
        U().R.phase('VIEW-AS DASHBOARDS UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
