"""R42: the R40 browser-check fixes and English day-first dates, on the exact live R41 (the one-layer base image).

What ships (handover/r40-ui-findings-2026-11-16, owner decisions of 16 and 17 November 2026):
- portal counts with the right singular, dual and plural in English and Arabic ("1 submittal",
  "طلب اعتماد واحد", "طلبا استيضاح", "3 days late", "1 overdue"; jakh_core plural.py, jakh_portal views);
- Arabic for the project task label ("3 مهام") and the default task stages (جديد, قيد التنفيذ, منجز,
  تم الإلغاء); the jakh_core 20.0.2.31.0 upgrade step fills them on existing projects and stages, only
  where the text is still one of those default words (nothing anyone typed is renamed);
- a Latin project name keeps its start on Arabic project cards (dir="auto");
- <html lang> names the page language (en-US / ar-001);
- English dates day first everywhere: 17/11/2026 in screens, date pickers, portal pages, PDFs and mail
  (English date format %d/%m/%Y, set by jakh_core on every update while English still has the engine's
  US default), and "13 Nov" for the short readable dates (UAE English in jakh_branding date_locale.js).
Versions: jakh_branding 20.0.1.20.2, jakh_core 20.0.2.31.0, jakh_portal 20.0.3.0.5.

How: the R41 recipe (itself R40's, the R39..R31 controller) with every gate, R41 kept stopped as the
rollback parent, and the two-layer overlay build restored on the one-layer R41 image (R42 has 3 layers).
The inherited acceptance pins that name the bumped addons are rewritten for R42's versions (R39's and
R40's version tables, and R41's runtime check, which now finds R42's overlay on top of R40's runtime).

One narrow, verified exception to the strict "original business values unchanged" comparison: the
upgrade step writes the task label of existing projects (project_project.label_tasks, with that row's
write_uid/write_date). Every other project column stays in the strict comparison. Around the upgrade,
every project's label is compared: a label may change only from default wording ("Tasks", "مهام",
"المهام") to exactly that wording plus {"en_US": "Tasks", "ar_001": "مهام"}, by the upgrade superuser at a
later time; every other project keeps its label, write_uid and write_date. Anything else stops the
release (the inherited rollback puts R41 back).

Refused between 21:00 and 22:40 UTC (the 22:00 UTC nightly reset). R40 and R39 must stay stopped.
"""
import datetime
import json
from pathlib import Path
import signal

import compact_overlay
import update_public_flat_base as R41

PARENT_APP = 'jakh-demo-r41-live'
# Owner-confirmed R41 result (handover/flat-base-r41-2026-11-16/live-result-summary.json).
PARENT_IMAGE = 'sha256:60e93816ced8453fb2cdc99553b73a8fc40e5a4f314d7efef287bfdd8b00b823'
PARENT_SOURCE = '907f5b8721954d150a52fd616da1e6acc309a8be'
PARENT_DIRECTORY = 'public-r41-live-e072c5b93d87'
PARENT_RELEASE = 'jakh-demo-20261116-r41'
PARENT_LAYERS = 1
# R41's rollback parent and R40's stay stopped with their own images.
STOPPED = {R41.PARENT_APP: R41.PARENT_IMAGE, R41.R39_APP: R41.R39_IMAGE}
DEMO_COMPANY_NAMES = R41.DEMO_COMPANY_NAMES
APP, RELEASE = 'jakh-demo-r42-live', 'jakh-demo-20261117-r42'
RESET_WINDOW = (datetime.time(21, 0), datetime.time(22, 40))
VERSION_CHANGES = {'jakh_branding': '20.0.1.20.2', 'jakh_core': '20.0.2.31.0', 'jakh_portal': '20.0.3.0.5'}
FILES = ('addons/jakh_branding/__manifest__.py',
         'addons/jakh_branding/static/src/date_locale.js',
         'addons/jakh_branding/views/branding_templates.xml',
         'addons/jakh_core/__manifest__.py',
         'addons/jakh_core/data/date_format.xml',
         'addons/jakh_core/i18n/ar.po',
         'addons/jakh_core/migrations/20.0.2.31.0/post-migrate.py',
         'addons/jakh_core/models/__init__.py',
         'addons/jakh_core/models/language.py',
         'addons/jakh_core/models/project_language.py',
         'addons/jakh_core/plural.py',
         'addons/jakh_core/views/project_language_views.xml',
         'addons/jakh_portal/__manifest__.py',
         'addons/jakh_portal/controllers/consultant.py',
         'addons/jakh_portal/controllers/views.py',
         'addons/jakh_portal/i18n/ar.po',
         'addons/jakh_portal/views/portal_consultant_templates.xml',
         'addons/jakh_portal/views/portal_templates.xml')
NEW_FILES = ('addons/jakh_branding/static/src/date_locale.js',
             'addons/jakh_core/data/date_format.xml',
             'addons/jakh_core/migrations/20.0.2.31.0/post-migrate.py',
             'addons/jakh_core/models/project_language.py',
             'addons/jakh_core/plural.py',
             'addons/jakh_core/views/project_language_views.xml')
FINAL_MARKER = "print('ERP_REVIEW_JSON:'"
R39_ADDONS = ('jakh_ai', 'jakh_core', 'jakh_designer', 'jakh_operations')
# R41's runtime check expects R40's overlay last and R40's tool manifest. Under R42 the runtime is still
# R40's (the one-layer copy) with R42's overlay on top, and the tools come from R42's release commit.
R41_RUNTIME_LAST = "r41_last=r41_runtime['sourceOverlays'][-1]"
R41_RUNTIME_UNDER = "r41_last=r41_runtime['sourceOverlays'][-2]"
R41_TOOLS = "assert r41_tools['source_commit']==%r, 'R41 must carry the R40 tools unchanged'" % R41.PARENT_SOURCE
R42_TOOLS = ("assert r41_tools['source_commit']==r41_runtime['sourceOverlays'][-1]['source_commit'], "
             "'R42 must carry the tools of its own release commit'")
# The task label exception (see the module docstring).
TASK_LABEL_COLUMNS = ('label_tasks', 'write_uid', 'write_date')
TASK_LABEL_WORDS = frozenset({'Tasks', 'مهام', 'المهام'})
TASK_LABEL_FILLED = {'en_US': 'Tasks', 'ar_001': 'مهام'}
UPGRADE_SUPERUSER = 1
TASK_LABEL_SQL = ("SELECT coalesce(json_object_agg(id, json_build_array(label_tasks, write_uid, write_date)), '{}'::json) "
                  "FROM project_project")
_TASK_LABEL_BEFORE = {}
TASK_LABELS = {}
_BUSINESS = {}
UI_CHECK = r'''
# R42: the R40 browser-check fixes and English day-first dates. Read-only on the copy.
import datetime as r42_datetime
from lxml import etree as r42_etree
from jakh_erp.addons.jakh_core.models import project_language as r42_words
from jakh_erp.addons.jakh_portal.controllers import views as r42_views
r42_expected=R42_VERSIONS
r42_versions={m.name:m.latest_version for m in env['ir.module.module'].sudo().search([('name','in',list(r42_expected)),('state','=','installed')])}
assert r42_versions==r42_expected, 'R42 addon versions not installed: %r'%(r42_versions,)
r42_last=r41_runtime['sourceOverlays'][-1]
r42_runtime={'release':r42_last['release'],'source':r42_last['source_commit'],'parent_image':r42_last['parent_image_id'],
             'files':sorted(r42_row['path'] for r42_row in r42_last['files'])}
assert (r42_runtime['release'],r42_runtime['parent_image'],r42_runtime['files'])==(R42_RELEASE,R41_IMAGE,sorted(R42_FILES)), 'R42 overlay differs: %r'%(r42_runtime,)
r42_owner=env.ref('base.user_admin')
r42_user=api.Environment(env.cr,r42_owner.id,{'allowed_company_ids':r42_owner.company_ids.ids,'lang':'en_US'})
r42_en,r42_ar=r42_user(context=dict(r42_user.context,lang='en_US')),r42_user(context=dict(r42_user.context,lang='ar_001'))
# 1. Portal counts: singular, dual and plural in both languages, and the portal pages use them.
r42_phrases={('en_US','rfi',1):'1 RFI',('en_US','rfi',2):'2 RFIs',('en_US','submittal',1):'1 submittal',
             ('en_US','ncr',1):'1 NCR to verify',('en_US','inspection',0):'0 inspections',('en_US','overdue',1):'1 overdue',
             ('en_US','days_late',1):'1 day late',('en_US','days_late',3):'3 days late',
             ('ar_001','rfi',2):'طلبا استيضاح',('ar_001','submittal',1):'طلب اعتماد واحد',('ar_001','submittal',3):'3 طلبات اعتماد',
             ('ar_001','ncr',1):'تقرير عدم مطابقة واحد للتحقق',('ar_001','inspection',0):'0 فحص',('ar_001','inspection',12):'12 فحصًا',
             ('ar_001','overdue',1):'بند واحد متأخر',('ar_001','days_late',2):'متأخر يومين'}
r42_wrong={key:r42_views.count_text(r42_en if key[0]=='en_US' else r42_ar,key[1],key[2]) for key in r42_phrases}
r42_wrong={'%s %s %d'%key:value for key,value in r42_wrong.items() if value!=r42_phrases[key]}
assert not r42_wrong, 'Portal count phrases differ: %r'%(r42_wrong,)
r42_templates={'jakh_portal.portal_court':'t-foreach="summary"','jakh_portal.portal_project':"t-foreach=\"view['summary']\"",
               'jakh_portal.portal_item_heading':"view['days_late_text']",'jakh_portal.portal_progress':"row['late_text']"}
for r42_lang in ('en_US','ar_001'):
    for r42_xmlid,r42_marker in r42_templates.items():
        r42_arch=env.ref(r42_xmlid).with_context(lang=r42_lang).arch_db
        assert r42_marker in r42_arch, 'Portal template %s (%s) does not use the count phrases'%(r42_xmlid,r42_lang)
        assert ' submittals · ' not in r42_arch and ' days late</span>' not in r42_arch, 'Fixed plural left in %s (%s)'%(r42_xmlid,r42_lang)
# 2. Task label and default stages read in both languages wherever they are still default wording.
r42_langs=r42_words.installed_languages(env)
assert set(r42_langs)=={'en_US','ar_001'}, 'English and Arabic must both be installed: %r'%(r42_langs,)
assert r42_words.TASK_LABEL._translate('ar_001')=='مهام', 'Arabic task label missing from the catalogue'
r42_stage_words={'New':'جديد','In Progress':'قيد التنفيذ','Done':'منجز','Cancelled':'تم الإلغاء'}
r42_stage_ar={r42_term._source:r42_term._translate('ar_001') for r42_term in r42_words.TASK_STAGES if r42_term._source in r42_stage_words}
assert r42_stage_ar==r42_stage_words, 'Arabic task stage names differ: %r'%(r42_stage_ar,)
r42_wording={}
for r42_model,r42_field,r42_terms in (('project.project','label_tasks',(r42_words.TASK_LABEL,)),('project.task.type','name',r42_words.TASK_STAGES)):
    r42_defaults=[r42_words.default_wording(r42_term,r42_langs) for r42_term in r42_terms]
    r42_count={'records':0,'default_wording':0,'both_languages':0,'typed':0}
    for r42_record in env[r42_model].sudo().with_context(active_test=False).search([]):
        r42_count['records']+=1
        r42_stored=r42_record._get_stored_translations(r42_field) or {}
        r42_values={r42_value for r42_value in r42_stored.values() if r42_value}
        r42_match=next((r42_text for r42_text,r42_known in r42_defaults if r42_values and r42_values<=r42_known),None)
        if r42_match is None:
            r42_count['typed']+=1
            continue
        r42_count['default_wording']+=1
        assert all(r42_stored.get(r42_lang)==r42_text for r42_lang,r42_text in r42_match.items()), '%s %d still lacks its wording: %r'%(r42_model,r42_record.id,r42_stored)
        r42_count['both_languages']+=1
    r42_wording[r42_model]=r42_count
assert r42_wording['project.project']['records'] and r42_wording['project.task.type']['records'], 'No projects or stages to check'
# 3. Project card names take their own direction.
r42_card=r42_etree.fromstring(env['project.project'].get_view(env.ref('project.view_project_card').id,'kanban')['arch'])
assert r42_card.xpath("//span[field[@name='display_name']][@dir='auto']"), 'Project card name direction missing'
# 4. <html lang> names the page language.
r42_layout=env.ref('web.layout')._get_combined_arch()
assert r42_layout.xpath("//html[@t-att-lang=\"lang and lang.replace('_', '-')\"]"), 'Page language attribute missing'
# 5. English dates day first: the language setting, the date converter, a governed PDF and a mail date.
r42_day=r42_datetime.date(2026,11,17)
r42_lang_en=env['res.lang']._get_data(code='en_US')
assert (r42_lang_en.date_format,env['res.lang']._get_data(code='ar_001').date_format)==('%d/%m/%Y','%d/%m/%Y'), 'English dates are not day/month/year'
assert r42_views.format_date(r42_en,r42_day)=='17/11/2026' and r42_views.format_date(r42_ar,r42_day)=='17/11/2026', 'Formatted dates differ'
assert env['ir.qweb.field.date'].with_context(lang='en_US').value_to_html(r42_day,{})=='17/11/2026', 'Report and portal date converter differs'
r42_bundles={}
for r42_bundle in ('web.assets_web','web.assets_frontend','mail.assets_public'):
    r42_js=env['ir.qweb']._get_asset_bundle(r42_bundle,css=False).js().raw.decode()
    r42_bundles[r42_bundle]=('jakhDateLocale' in r42_js and '"en-AE"' in r42_js)
assert all(r42_bundles.values()), 'Day-first readable English dates missing from a bundle: %r'%(r42_bundles,)
r42_snapshot=next(iter(r42_s for r42_s in r42_en['jakh.cost.snapshot'].search([],order='id') if r42_s.period and r42_s.period.day!=r42_s.period.month),None)
assert r42_snapshot, 'A month-end cost history to print is required'
r42_html=r42_en['ir.actions.report']._render_qweb_html('jakh_operations.cost_snapshot_document',r42_snapshot.ids)[0].decode()
r42_pdf={'report':'jakh_operations.cost_snapshot_document','period_end':r42_snapshot.period.strftime('%d/%m/%Y')}
assert r42_pdf['period_end'] in r42_html and r42_snapshot.period.strftime('%m/%d/%Y') not in r42_html, 'Governed PDF date is not day first'
r42_order=r42_en['purchase.order'].search([('date_planned','!=',False),('state','in',('purchase','done'))],order='id',limit=1)
assert r42_order, 'A confirmed purchase order is required for the mail date'
r42_template=r42_en.ref('purchase.email_template_edi_purchase_done')
r42_body=str(r42_template._render_field('body_html',r42_order.ids)[r42_order.id])
r42_local=r42_views.fields.Datetime.context_timestamp(r42_template.env['res.lang'],r42_order.date_planned).date()
r42_mail={'template':'purchase.email_template_edi_purchase_done','date':r42_views.format_date(r42_template.env,r42_order.date_planned)}
assert r42_mail['date']==r42_local.strftime('%d/%m/%Y') and r42_mail['date'] in r42_body, 'Mail date is not day first: %r'%(r42_mail,)
env.cr.rollback()
ui_fixes={'versions':r42_versions,'runtime':r42_runtime,'count_phrases':len(r42_phrases),'portal_templates':len(r42_templates),
          'wording':r42_wording,'card_name_direction':True,'html_lang':True,
          'english_dates':{'date_format':'%d/%m/%Y','example':'17/11/2026','readable_locale_bundles':r42_bundles,
                           'governed_pdf':r42_pdf,'mail':r42_mail}}
print('ERP_REVIEW_JSON:'+json.dumps({'recording_settings':recording_settings,'apps_page':apps_page,'portal_views':portal_views,'portal_styles':portal_styles,'portal_members':portal_members,'ai_review':ai_review,'speed_review':speed_review,'brand':brand,'flat_base':flat_base,'ui_fixes':ui_fixes,'module_changes_offered':False,'browser_acceptance_completed':False},sort_keys=True))
'''.replace('R42_VERSIONS', repr(VERSION_CHANGES)).replace('R42_RELEASE', repr(RELEASE)).replace(
    'R41_IMAGE', repr(PARENT_IMAGE)).replace('R42_FILES', repr(FILES))


def U():
    return R41.U()


def chain():
    return R41.chain()


def require_outside_reset_window(now=None):
    moment = (now or datetime.datetime.now(datetime.timezone.utc)).time()
    if RESET_WINDOW[0] <= moment <= RESET_WINDOW[1]:
        raise RuntimeError('The nightly demo reset runs at 22:00 UTC; start R42 outside 21:00-22:40 UTC. Nothing was changed.')


def require_earlier_stopped():
    """R40 (R41's rollback parent) and R39 may be kept or retired, but never run beside R41."""
    Up = U()
    seen = {}
    for name, image in STOPPED.items():
        if not Up.P.exists(name):
            seen[name] = 'not present'
            continue
        info = Up.R.inspect(name)
        if info['State']['Running'] or info['Image'] != image:
            raise RuntimeError('%s must stay stopped with its own image while R41 is live; inspect it. Nothing was changed.' % name)
        seen[name] = 'stopped'
    return seen


def require_parent_company_names():
    """Before anything stops: R41 can start again with its own facts, and both demo companies carry
    their permanent names (R42 renames nothing)."""
    Up = U()
    info = Up.R.inspect(PARENT_APP)
    mounts = {m['Destination']: Path(m['Source']) for m in info.get('Mounts', []) if m.get('Type') == 'bind'}
    facts = json.loads(mounts['/run/control/facts.json'].read_text())
    Names = R41.R40.R39
    user = Names.db_user()
    actual = Names.company_name(user, facts['company_id'])
    if actual != facts['company_name']:
        raise RuntimeError(
            'Company %d is named %r, but the running R41 can only start while it is named %r. In Settings > Companies '
            'rename it back to exactly %r, then run R42 again. Nothing was changed.'
            % (facts['company_id'], actual, facts['company_name'], facts['company_name']))
    names = Names.demo_company_names(user)
    if names != DEMO_COMPANY_NAMES:
        raise RuntimeError('The demo companies are named %r; R42 expects %r. Nothing was changed.' % (names, DEMO_COMPANY_NAMES))
    return names


def select_parent(home):
    """The exact accepted R41 (app, image, receipt folder, source and release, as recorded live), its one
    image layer, R40 and R39 stopped, the demo company names; all only read. Refused near the nightly reset."""
    require_outside_reset_window()
    Up = U()
    if not Up.P.exists(PARENT_APP):
        raise RuntimeError('Exact accepted R41 parent required')
    stopped = require_earlier_stopped()
    parent = chain().select_parent(home)
    layers = compact_overlay.layer_count(Up.R, PARENT_IMAGE)
    if layers != PARENT_LAYERS:
        raise RuntimeError('R41 has %d image layers, not the recorded %d; inspect it. Nothing was changed.' % (layers, PARENT_LAYERS))
    names = require_parent_company_names()
    Up.R.phase('R42 parent: exact live R41 (%d image layer); %s; demo company names %s'
               % (layers, ', '.join('%s %s' % item for item in sorted(stopped.items())), json.dumps(names, sort_keys=True)))
    return parent


def task_label_rows(db, user):
    return json.loads(U().R.sql(db, user, TASK_LABEL_SQL))


def compare_task_labels(before, after):
    """Only default task labels may change, and only to the filled wording, by the upgrade superuser."""
    if set(before) != set(after):
        raise RuntimeError('Projects were added or removed during the module upgrade')
    filled = []
    for key in sorted(before, key=int):
        (label, uid, stamp), (new_label, new_uid, new_stamp) = before[key], after[key]
        if new_label == label:
            if (new_uid, new_stamp) != (uid, stamp):
                raise RuntimeError('Project %s changed during the module upgrade although its task label did not' % key)
            continue
        old = label if isinstance(label, dict) else {}
        values = {value for value in old.values() if value}
        if not values or not values <= TASK_LABEL_WORDS or new_label != {**old, **TASK_LABEL_FILLED}:
            raise RuntimeError('Project %s task label changed outside the default wording: %r -> %r' % (key, label, new_label))
        if new_uid != UPGRADE_SUPERUSER or not new_stamp or (stamp and new_stamp <= stamp):
            raise RuntimeError('Project %s task label was not written by the module upgrade' % key)
        filled.append(int(key))
    return {'projects': len(before), 'labels_filled': len(filled), 'unchanged': len(before) - len(filled),
            'filled_wording': TASK_LABEL_FILLED, 'other_project_columns_compared_strictly': True}


def business_columns(db, user):
    """The inherited strict comparison, without the three task label columns of project_project."""
    columns = _BUSINESS['columns'](db, user)
    project = columns.get('project_project') or []
    if not set(TASK_LABEL_COLUMNS) <= set(project):
        raise RuntimeError('The project table lacks the task label columns R42 checks separately')
    columns['project_project'] = [name for name in project if name not in TASK_LABEL_COLUMNS]
    return columns


def business_hashes(db, user, columns):
    """The inherited hashes; the first call per database (before the upgrade) records every project's
    task label, the second (after it) allows only the default-wording fill."""
    hashes = _BUSINESS['hashes'](db, user, columns)
    rows = task_label_rows(db, user)
    if db in _TASK_LABEL_BEFORE:
        TASK_LABELS[db] = compare_task_labels(_TASK_LABEL_BEFORE.pop(db), rows)
    else:
        _TASK_LABEL_BEFORE[db] = rows
    return hashes


def enrich_demo(db, user, config, data, *, socket_dir, **kwargs):
    """R40's demo phase unchanged (its replays must change nothing; R41 added none), then R42's checks."""
    result = R41.R40.enrich_demo(db, user, config, data, socket_dir=socket_dir, **kwargs)
    acceptance = result.get('acceptance') or {}
    flat = acceptance.get('flat_base') or {}
    fixes = acceptance.get('ui_fixes') or {}
    if (flat.get('runtime_release'), flat.get('runtime_source')) != (R41.PARENT_RELEASE, R41.PARENT_SOURCE):
        raise RuntimeError('R42 is not built on the R40 runtime of the one-layer R41 image')
    if (fixes.get('versions') != VERSION_CHANGES or (fixes.get('runtime') or {}).get('release') != RELEASE
            or not (fixes.get('english_dates') or {}).get('governed_pdf') or not (fixes.get('english_dates') or {}).get('mail')):
        raise RuntimeError('R42 acceptance did not verify the fixes')
    labels = TASK_LABELS.get(db)
    if not labels:
        raise RuntimeError('The task label upgrade check did not run')
    return {**result, 'task_label_upgrade': labels}


def configure():
    R41.configure()
    M = chain()
    Up = M.U
    if Up.build_overlay is not R41.build_flat or not getattr(R41.COMPACT_BUILD, 'compact_overlay', False):
        raise RuntimeError('Exact inherited R41 recipe required')
    tools = Up.TOOL_FILES
    parent_versions = dict(Up.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, PARENT_IMAGE
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, PARENT_DIRECTORY
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = FILES
    if M.ACCEPTANCE.count(FINAL_MARKER) != 1:
        raise RuntimeError('Exact inherited R41 acceptance required')
    acceptance = M.ACCEPTANCE.replace(FINAL_MARKER, "print('R41_ACCEPTANCE_JSON:'") + UI_CHECK
    rewrites = (('r39_expected=%r' % {name: parent_versions[name] for name in R39_ADDONS},
                 'r39_expected=%r' % {name: M.VERSIONS[name] for name in R39_ADDONS}),
                ('r40_expected=%r' % R41.R40.VERSION_CHANGES,
                 'r40_expected=%r' % {name: M.VERSIONS[name] for name in R41.R40.VERSION_CHANGES}),
                (R41_RUNTIME_LAST, R41_RUNTIME_UNDER), (R41_TOOLS, R42_TOOLS))
    for old, new in rewrites:
        if acceptance.count(old) != 1:
            raise RuntimeError('Exact inherited acceptance statement required: ' + old.split('=', 1)[0])
        acceptance = acceptance.replace(old, new)
    M.ACCEPTANCE = acceptance
    R41.R40.R39.require_current_pins(M.ACCEPTANCE, M.VERSIONS)
    M.configure()
    Up.select_parent = select_parent
    Up.ADDED_FILES = NEW_FILES
    Up.APP, Up.RELEASE = APP, RELEASE
    Up.RELEASE_DIR_PREFIX, Up.CONTROL_ARCHIVE = 'public-r42-live-', 'r42-control.tar.gz'
    Up.__doc__ = __doc__
    Up.TOOL_FILES = tools
    Up.ENRICH_DEMO, Up.ENRICHMENT_HOOK = True, enrich_demo
    # Two image layers again, on the one-layer R41 (R42 has 3).
    Up.build_overlay = R41.COMPACT_BUILD
    if not _BUSINESS:
        _BUSINESS.update(columns=Up.P.business_columns, hashes=Up.P.business_hashes)
    Up.P.business_columns, Up.P.business_hashes = business_columns, business_hashes
    if Up.P.app_args is not R41.R40.R39.app_args:
        raise RuntimeError('R39 startup facts follower required')


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        U().main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(U().R.failure_report(error), indent=2), flush=True)
        U().R.phase('UI FIXES UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
