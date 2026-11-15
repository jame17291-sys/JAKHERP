"""R39: speed review, Arabic AI review labels, PDF service code and permanent demo company names, on the exact accepted R38.

Overlays the 15 November 2026 speed, load and dead-code review (jakh_core 20.0.2.30.3:
batched dashboard and Reports hub reads, unused styles removed; jakh_designer 20.0.1.2.1:
batched shortcuts; jakh_operations 20.0.6.25.1: batched role centre reads, unused styles
removed), the AI review panel's Arabic labels (jakh_ai 20.0.1.4.2) and the PDF service
code that stops each browser's process group and reaps orphans (jakh_operations
pdf_service.py, pdf_browser.py). No view, access rule, migration or setting changes.
The PDF container keeps running the R38 image until the owner reruns
run_pdf_service_init.sh after this release (handover step).

Demo phase: after R31's idempotent replay and isolated customer probe, the owner's decision
of 15 November 2026 gives the two demo companies their permanent fictional names,
"JAKH Contracting LLC" -> "Sandstone Contracting LLC" and "My Company" -> "Sandstone Fit-Out LLC"
(reviewed tool scripts/demo_company_names.py: either name accepted, anything else refused,
only those two companies, recorded, verified by a replay that changes nothing). The new
app's private startup facts then name the renamed legal entity, so the startup guard, the
nightly golden this release takes and the nightly reset all agree. The R38 recipe (itself
the R37..R31 controller) is reused unchanged with all its gates and checks. R38 stays the
rollback parent; a rollback puts back the database as it was, old names included.
"""
import json
import os
from pathlib import Path
import re
import signal

import update_public_ai_checks as R38

PARENT_APP = 'jakh-demo-r38-live'
PARENT_IMAGE = 'sha256:e928ad9f2857c8296ddbf58215a64288055632b61823e4f47b726646675b1591'
PARENT_SOURCE = '37d2e7b520b16fbd819258d19304c846a02e683b'
PARENT_DIRECTORY = 'public-r38-live-69bfccb5b8a1'
PARENT_RELEASE = 'jakh-demo-20261115-r38'
VERSION_CHANGES = {'jakh_ai': '20.0.1.4.2', 'jakh_core': '20.0.2.30.3', 'jakh_designer': '20.0.1.2.1',
                   'jakh_operations': '20.0.6.25.1'}
FILES = ('addons/jakh_ai/__manifest__.py',
         'addons/jakh_ai/i18n/ar.po',
         'addons/jakh_ai/lib/checks.py',
         'addons/jakh_ai/lib/provider.py',
         'addons/jakh_ai/models/collect.py',
         'addons/jakh_ai/models/review.py',
         'addons/jakh_core/__manifest__.py',
         'addons/jakh_core/models/dashboard.py',
         'addons/jakh_core/models/report_catalogue.py',
         'addons/jakh_core/static/src/home.scss',
         'addons/jakh_designer/__manifest__.py',
         'addons/jakh_designer/models/designer.py',
         'addons/jakh_operations/__manifest__.py',
         'addons/jakh_operations/models/role_centre.py',
         'addons/jakh_operations/pdf_browser.py',
         'addons/jakh_operations/pdf_service.py',
         'addons/jakh_operations/static/src/project_workspace.scss')
NEW_FILES = ()
NAMES_TOOL = 'scripts/demo_company_names.py'
# Same pairs as scripts/demo_company_names.py RENAMES (a test keeps them equal); this host-side
# copy is needed because that tool imports the ERP and runs only inside the release image.
RENAMES = (('sales_demo', 'JAKH Contracting LLC', 'Sandstone Contracting LLC'),
           ('main_company', 'My Company', 'Sandstone Fit-Out LLC'))
FINAL_MARKER = "print('ERP_REVIEW_JSON:'"
# R38's acceptance pins the jakh_ai version it installed. R39 installs a newer one, so the
# inherited assertion is rewritten to R39's version (the first hosted R39 rehearsal stopped on it).
R38_AI_PIN = "assert ai_version=='20.0.1.4.1', 'jakh_ai 20.0.1.4.1 not installed'"
VERSION_LITERAL = re.compile(r"'(jakh_[a-z_]+)'\s*:\s*'(20\.0(?:\.\d+){3})'|'(20\.0(?:\.\d+){3})'")


def require_current_pins(acceptance, versions):
    """Refuse an inherited acceptance that still expects an older addon version.

    Every addon version written in the composed acceptance must be a version this release
    installs, and a version named with its addon must be that addon's version.
    """
    stale = []
    for match in VERSION_LITERAL.finditer(acceptance):
        name, named, plain = match.groups()
        if (name and versions.get(name) != named) or (plain and plain not in versions.values()):
            stale.append(match.group(0))
    if stale:
        raise RuntimeError('Inherited acceptance expects older addon versions: %s' % ', '.join(sorted(set(stale))))
    return True
SPEED_CHECK = r'''
# R39: speed review, Arabic AI review labels and PDF service code are installed. Read-only on the copy.
from jakh_erp.addons.jakh_ai.lib import checks as ai_checks
r39_expected={'jakh_ai':'20.0.1.4.2','jakh_core':'20.0.2.30.3','jakh_designer':'20.0.1.2.1','jakh_operations':'20.0.6.25.1'}
r39_versions={m.name:m.latest_version for m in env['ir.module.module'].sudo().search([('name','in',list(r39_expected)),('state','=','installed')])}
assert r39_versions==r39_expected, 'R39 addon versions not installed: %r'%(r39_versions,)
r39_owner=env.ref('base.user_admin')
r39_user=api.Environment(env.cr,r39_owner.id,{'allowed_company_ids':r39_owner.company_ids.ids,'lang':'en_US'})
r39_catalogue=r39_user['jakh.report.catalogue']
r39_first=r39_catalogue.get_catalogue()
r39_entries=sum(len(section['entries']) for section in r39_first)
r39_user.invalidate_all()
r39_start=env.cr.sql_log_count
r39_again=r39_catalogue.get_catalogue()
r39_queries=env.cr.sql_log_count-r39_start
assert r39_entries and r39_again==r39_first, 'The Reports hub lists different reports on a second load'
assert r39_queries<r39_entries, 'The Reports hub reads its actions one entry at a time: %d queries for %d reports'%(r39_queries,r39_entries)
assert hasattr(type(r39_user['jakh.dashboard']),'_jakh_refs'), 'Batched dashboard action lookup missing'
r39_messages=list(ai_checks.MEASURED_LABELS.values())+list(ai_checks.MEASURED_VALUES.values())
r39_english=[getattr(m,'_source',m) for m in r39_messages if not any('؀'<=c<='ۿ' for c in get_translation('jakh_ai','ar_001',getattr(m,'_source',m),()))]
assert not r39_english, 'AI review labels still English in Arabic: %r'%(r39_english[:5],)
r39_pdf=Path('/opt/jakh-runtime/addons/jakh_operations')
assert 'def reap_orphans' in (r39_pdf/'pdf_service.py').read_text() and 'os.killpg' in (r39_pdf/'pdf_browser.py').read_text(), 'PDF service process cleanup missing'
env.cr.rollback()
speed_review={'versions':r39_versions,'reports_hub_entries':r39_entries,'reports_hub_queries':r39_queries,
              'dashboard_batched_refs':True,'ai_arabic_labels':len(r39_messages),'pdf_service_reaps_orphans':True,
              'pdf_container_recreated_by_this_release':False}
print('ERP_REVIEW_JSON:'+json.dumps({'recording_settings':recording_settings,'apps_page':apps_page,'portal_views':portal_views,'portal_styles':portal_styles,'portal_members':portal_members,'ai_review':ai_review,'speed_review':speed_review,'module_changes_offered':False,'browser_acceptance_completed':False},sort_keys=True))
'''
# The facts of the app this release starts, as the new app's guard will read them.
COMPANY_FACTS = {}
_PARENT_APP_ARGS = None


def U():
    return R38.R37.R36.R35.R34.T.S.C.D.B.I.M.U


def db_user():
    env = U().R.inspect(U().R.DB)['Config']['Env']
    return dict(value.split('=', 1) for value in env if '=' in value)['POSTGRES_USER']


def company_name(user, company_id):
    return U().R.sql(U().R.DB, user, 'SELECT name FROM res_company WHERE id=%d' % int(company_id))


def demo_company_names(user):
    """Read-only: {role: name} of the two demo companies in the live database."""
    R = U().R
    main = R.sql(R.DB, user, "SELECT c.name FROM res_company c JOIN ir_model_data d ON d.res_id=c.id "
                             "WHERE d.module='base' AND d.name='main_company' AND d.model='res.company'")
    manifest = R.sql(R.DB, user, "SELECT value FROM ir_config_parameter WHERE key='jakh.sales_demo.manifest'")
    sales_id = json.loads(manifest or '{}').get('company_id')
    if not isinstance(sales_id, int):
        raise RuntimeError('The marked sales demo manifest has no company; inspect before renaming demo companies')
    return {'sales_demo': company_name(user, sales_id), 'main_company': main}


def require_parent_company_names(home):
    """Before anything stops: the running R38 must be able to start again with its own facts,
    and each demo company must carry its old or its new name (the rename step accepts no other)."""
    info = U().R.inspect(PARENT_APP)
    mounts = {m['Destination']: Path(m['Source']) for m in info.get('Mounts', []) if m.get('Type') == 'bind'}
    facts = json.loads(mounts['/run/control/facts.json'].read_text())
    user = db_user()
    actual = company_name(user, facts['company_id'])
    if actual != facts['company_name']:
        raise RuntimeError(
            'Company %d is named %r, but the running R38 can only start while it is named %r. In Settings > Companies '
            'rename it back to exactly %r, then run R39 again: R39 renames it for good. Nothing was changed.'
            % (facts['company_id'], actual, facts['company_name'], facts['company_name']))
    names = demo_company_names(user)
    for role, old, new in RENAMES:
        if names[role] not in (old, new):
            raise RuntimeError('The %s demo company is named %r; R39 accepts only %r or %r. Nothing was changed.'
                               % (role, names[role], old, new))
    return names


def select_parent(home):
    """The exact accepted R38 (app, image, receipt folder, source and release, as recorded
    live), then its demo company names; both only read."""
    M = R38.R37.R36.R35.R34.T.S.C.D.B.I.M
    if not U().P.exists(PARENT_APP):
        raise RuntimeError('Exact accepted R38 parent required')
    parent = M.select_parent(home)
    names = require_parent_company_names(home)
    U().R.phase('demo company names before R39: %s' % json.dumps(names, sort_keys=True))
    return parent


def write_new_facts_company(path):
    """The new app's facts must name its legal entity as the database now does. Only the two
    approved demo renames are accepted; any other difference stops the release."""
    facts = json.loads(path.read_text())
    actual = company_name(db_user(), facts['company_id'])
    record = {'company_id': facts['company_id'], 'before': facts['company_name'], 'after': actual}
    if actual == facts['company_name']:
        return dict(record, changed=False)
    if {old: new for _role, old, new in RENAMES}.get(facts['company_name']) != actual:
        raise RuntimeError('Legal entity name changed outside the approved demo company rename')
    facts['company_name'] = actual
    temporary = path.with_name('.facts.json.new')
    temporary.write_text(json.dumps(facts, sort_keys=True) + '\n')
    os.chown(temporary, 101, 101)
    temporary.chmod(0o400)
    os.replace(temporary, path)
    return dict(record, changed=True)


def app_args(root, cfg, facts, *rest):
    """Starting the new release app (never the parent): its facts first follow the rename."""
    if Path(facts) == Path(root) / 'facts.json':
        COMPANY_FACTS.update(write_new_facts_company(Path(facts)))
        U().P.save(Path(root) / 'facts-company.private.json', COMPANY_FACTS)
    return _PARENT_APP_ARGS(root, cfg, facts, *rest)


def names_code(statement):
    D = R38.R37.R36.R35.R34.T.S.C.D
    return D.tool_verification_code() + '''
import demo_company_names as names
normal=names.owner_env(env)
''' + statement


def enrich_demo(db, user, config, data, *, socket_dir, **kwargs):
    """R31's replay and customer probe unchanged, then the permanent demo company names."""
    C = R38.R37.R36.R35.R34.T.S.C
    result = C.enrich_demo(db, user, config, data, socket_dir=socket_dir, **kwargs)
    Up = U()
    Up.R.phase('give the two demo companies their permanent fictional names (owner decision, 15 November 2026)')
    applied = Up.C.marker_json(Up.cli(Up.R.IMAGE, config, data, names_code('''
r=names.run(normal,commit=True)
print('COMPANY_NAMES_JSON:'+json.dumps(r,sort_keys=True))
'''), socket_dir=socket_dir), 'COMPANY_NAMES_JSON:')
    verified = Up.C.marker_json(Up.cli(Up.R.IMAGE, config, data, names_code('''
print('COMPANY_NAMES_VERIFIED_JSON:'+json.dumps(names.verify(normal),sort_keys=True))
env.cr.rollback()
'''), socket_dir=socket_dir), 'COMPANY_NAMES_VERIFIED_JSON:')
    expected = {role: new for role, _old, new in RENAMES}
    if (verified.get('names') != expected or verified.get('manifest_label') != expected['sales_demo']
            or verified.get('new_rows_created') != 0 or applied.get('financial_facts_unchanged') is not True
            or applied.get('mail_queued') is not False):
        raise RuntimeError('Permanent demo company names were not applied and verified exactly')
    return {**result, 'company_names': applied, 'company_names_verification': verified}


def configure():
    global _PARENT_APP_ARGS
    R38.configure()
    M = R38.R37.R36.R35.R34.T.S.C.D.B.I.M
    Up = M.U
    C, D = R38.R37.R36.R35.R34.T.S.C, R38.R37.R36.R35.R34.T.S.C.D
    if Up.TOOL_FILES != C.TOOL_FILES:
        raise RuntimeError('Exact inherited R38 tools required')
    parent_versions = dict(Up.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, PARENT_IMAGE
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, PARENT_DIRECTORY
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = FILES
    if M.ACCEPTANCE.count(FINAL_MARKER) != 1:
        raise RuntimeError('Exact inherited R38 acceptance required')
    M.ACCEPTANCE = M.ACCEPTANCE.replace(FINAL_MARKER, "print('R38_ACCEPTANCE_JSON:'") + SPEED_CHECK
    if M.ACCEPTANCE.count(R38_AI_PIN) != 1:
        raise RuntimeError('Exact inherited R38 AI check required')
    ai = VERSION_CHANGES['jakh_ai']
    M.ACCEPTANCE = M.ACCEPTANCE.replace(R38_AI_PIN, "assert ai_version==%r, 'jakh_ai %s not installed'" % (ai, ai))
    require_current_pins(M.ACCEPTANCE, M.VERSIONS)
    M.configure()
    Up.select_parent = select_parent
    Up.ADDED_FILES = NEW_FILES
    Up.APP, Up.RELEASE = 'jakh-demo-r39-live', 'jakh-demo-20261115-r39'
    Up.RELEASE_DIR_PREFIX, Up.CONTROL_ARCHIVE = 'public-r39-live-', 'r39-control.tar.gz'
    Up.__doc__ = __doc__
    # The reviewed tools are R38's plus the demo company names tool; the tool overlay and its
    # in-image verification both read the extended list.
    D.TOOL_FILES = Up.TOOL_FILES = C.TOOL_FILES + (NAMES_TOOL,)
    Up.ENRICH_DEMO, Up.ENRICHMENT_HOOK = True, enrich_demo
    if _PARENT_APP_ARGS is None:
        _PARENT_APP_ARGS = Up.P.app_args
    Up.P.app_args = app_args


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        U().main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(U().R.failure_report(error), indent=2), flush=True)
        U().R.phase('SPEED AND NAMES UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
