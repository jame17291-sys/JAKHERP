"""R40: no "Odoo" in what people see, the demo warehouses' names and the portal demo grants, on the exact accepted R39.

Owner decisions of 15 November 2026:
- "I do not want Odoo anywhere" (jakh_branding 20.0.1.20.1, jakh_resources 20.0.1.21.1 and JAKH's own
  texts in jakh_core, jakh_meeting, jakh_portal): every translated web-client text and template text in
  every bundle (back office, portal and sign-in, guest meeting pages, attendance kiosk, API doc), every
  field label/help/option, user-facing error messages, native data people read (empty-list help,
  digest tips and name, group names, mail subjects), guest-page title and icon, sign-in link
  previews, the expense and security emails, remaining upsell settings and buttons, and the vendor
  update job (switched off). Licence names, licence files, copyright headers and authorship stay;
  technical identifiers (module names, the JavaScript namespace, /odoo paths) are not shown text.
- Warehouses named after the old company names take the new Sandstone names, names only (codes,
  locations, sequence prefixes and document numbers unchanged), in the same demo company names step
  R39 introduced (scripts/demo_company_names.py, record schema 2).
- Portal demo grants (scripts/demo_portal_grants.py): Vinod Pillai (Demo) gets a Subcontractor reviewer
  grant on Marina Gate Residences G+4; Rania Saeed (Demo) gets the 12 February 2027 end date; Leila Mansour
  and Maya Karim are confirmed; Crescent Tower gets two fictional RFIs, a submittal and a shared NCR.
  Recorded, verified by a replay that changes nothing, in the nightly golden this release takes.
The R39 recipe (itself the R38..R31 controller) is reused unchanged with all its gates and checks,
including the startup facts that follow the approved company rename. R39 stays the rollback parent.
"""
import json
from pathlib import Path
import re
import signal

import update_public_speed_names as R39

PARENT_APP = 'jakh-demo-r39-live'
PARENT_SOURCE = 'a4aac1d41b13a9d47ffaf6b283c3df2efd6513d0'
PARENT_RELEASE = 'jakh-demo-20261115-r39'
PARENT_DIRECTORY_PATTERN = 'public-r39-live-[0-9a-f]{12}'
VERSION_CHANGES = {'jakh_branding': '20.0.1.20.1', 'jakh_core': '20.0.2.30.4', 'jakh_meeting': '20.0.1.0.3',
                   'jakh_portal': '20.0.3.0.4', 'jakh_resources': '20.0.1.21.1'}
FILES = ('addons/jakh_branding/__manifest__.py',
         'addons/jakh_branding/data/branding_defaults.xml',
         'addons/jakh_branding/i18n/ar.po',
         'addons/jakh_branding/models/__init__.py',
         'addons/jakh_branding/models/vendor_name.py',
         'addons/jakh_branding/static/src/vendor_name.js',
         'addons/jakh_branding/views/vendor_name_templates.xml',
         'addons/jakh_core/__manifest__.py',
         'addons/jakh_core/i18n/ar.po',
         'addons/jakh_core/models/report_catalogue.py',
         'addons/jakh_core/views/report_catalogue_views.xml',
         'addons/jakh_meeting/__manifest__.py',
         'addons/jakh_meeting/i18n/ar.po',
         'addons/jakh_portal/__manifest__.py',
         'addons/jakh_portal/i18n/ar.po',
         'addons/jakh_portal/models/parties.py',
         'addons/jakh_portal/models/portal.py',
         'addons/jakh_resources/__manifest__.py',
         'addons/jakh_resources/data/access_presets.xml',
         'addons/jakh_resources/i18n/ar.po',
         'addons/jakh_resources/static/src/kiosk_identity.xml',
         'addons/jakh_resources/views/vendor_name_views.xml')
NEW_FILES = ('addons/jakh_branding/models/vendor_name.py',
             'addons/jakh_branding/static/src/vendor_name.js',
             'addons/jakh_branding/views/vendor_name_templates.xml',
             'addons/jakh_resources/static/src/kiosk_identity.xml',
             'addons/jakh_resources/views/vendor_name_views.xml')
GRANTS_TOOL = 'scripts/demo_portal_grants.py'
FINAL_MARKER = "print('ERP_REVIEW_JSON:'"
# R39's acceptance pins the versions it installed. R40 installs a newer jakh_core, so R39's table follows
# R40's versions for the same addons (R39's first hosted run stopped on exactly this kind of inherited pin).
R39_PINS = ("r39_expected={'jakh_ai':'20.0.1.4.2','jakh_core':'20.0.2.30.3','jakh_designer':'20.0.1.2.1',"
            "'jakh_operations':'20.0.6.25.1'}")
BRAND_CHECK = r'''
# R40: no vendor name in what people read. Read-only on the copy.
from jakh_erp.addons.jakh_branding.models import vendor_name as r40_vendor
r40_expected=R40_VERSIONS
r40_versions={m.name:m.latest_version for m in env['ir.module.module'].sudo().search([('name','in',list(r40_expected)),('state','=','installed')])}
assert r40_versions==r40_expected, 'R40 addon versions not installed: %r'%(r40_versions,)
r40_left={'%s.%s'%(r40_model,r40_field):len(env['jakh.vendor.name']._jakh_naming(r40_model,r40_field)) for r40_model,r40_field in r40_vendor.FIELDS}
assert not any(r40_left.values()), 'Native data still names the vendor: %r'%(r40_left,)
r40_presets={}
for r40_xmlid in r40_vendor.PRESET_WORDING:
    r40_preset=env.ref(r40_xmlid,raise_if_not_found=False)
    if r40_preset:
        env.cr.execute('SELECT description::text FROM jakh_access_preset WHERE id=%s',(r40_preset.id,))
        r40_presets[r40_xmlid]=env.cr.fetchone()[0]
assert not [r40_text for r40_text in r40_presets.values() if r40_text and ('Odoo' in r40_text)], 'An access preset still names the vendor'
r40_bundles={}
for r40_bundle in ('web.assets_web','web.assets_frontend'):
    r40_js=env['ir.qweb']._get_asset_bundle(r40_bundle,css=False).js().raw.decode()
    r40_bundles[r40_bundle]=('My Odoo.com account' in r40_js and 'JAKH Assistant' in r40_js and 'LazyTranslatedString' in r40_js)
assert all(r40_bundles.values()), 'Translated-text vendor patch missing from a bundle: %r'%(r40_bundles,)
r40_help={r40_lang:env['ir.model.fields']._get('jakh.report.catalogue','native').with_context(lang=r40_lang).help for r40_lang in ('en_US','ar_001')}
assert not any('Odoo' in (r40_text or '') for r40_text in r40_help.values()), 'Reports catalogue help still names the vendor'
env.cr.rollback()
brand={'versions':r40_versions,'native_data_naming_vendor':r40_left,'presets_checked':len(r40_presets),
       'translated_text_patch':r40_bundles,'reports_catalogue_help':True}
print('ERP_REVIEW_JSON:'+json.dumps({'recording_settings':recording_settings,'apps_page':apps_page,'portal_views':portal_views,'portal_styles':portal_styles,'portal_members':portal_members,'ai_review':ai_review,'speed_review':speed_review,'brand':brand,'module_changes_offered':False,'browser_acceptance_completed':False},sort_keys=True))
'''


def U():
    return R39.U()


def require_parent_company_names(home):
    """Before anything stops: R39 can start again with its own facts, and both demo companies carry an
    accepted name (after R39: the new ones)."""
    info = U().R.inspect(PARENT_APP)
    mounts = {m['Destination']: Path(m['Source']) for m in info.get('Mounts', []) if m.get('Type') == 'bind'}
    facts = json.loads(mounts['/run/control/facts.json'].read_text())
    user = R39.db_user()
    actual = R39.company_name(user, facts['company_id'])
    if actual != facts['company_name']:
        raise RuntimeError(
            'Company %d is named %r, but the running R39 can only start while it is named %r. In Settings > Companies '
            'rename it back to exactly %r, then run R40 again. Nothing was changed.'
            % (facts['company_id'], actual, facts['company_name'], facts['company_name']))
    names = R39.demo_company_names(user)
    for role, old, new in R39.RENAMES:
        if names[role] not in (old, new):
            raise RuntimeError('The %s demo company is named %r; R40 accepts only %r or %r. Nothing was changed.'
                               % (role, names[role], old, new))
    return names


def select_parent(home):
    """Adopt R39's image and receipt folder only to compare them exactly.

    R40 was prepared before R39 ran, so R39's image and receipt folder are read from the running
    container; the inherited exact check then requires the private folder, committed state and passed
    receipt to name the same image, source (a4aac1d, the R39 retry) and release. Then the demo company names, read only.
    """
    M = R39.R38.R37.R36.R35.R34.T.S.C.D.B.I.M
    Up = U()
    if not Up.P.exists(PARENT_APP):
        raise RuntimeError('Exact accepted R39 parent required; run R39 first')
    info = Up.R.inspect(PARENT_APP)
    image = info['Image']
    label = info.get('Config', {}).get('Labels', {}).get('jakh.public-release', '')
    if not re.fullmatch('sha256:[a-f0-9]{64}', image) or not re.fullmatch(PARENT_DIRECTORY_PATTERN, label):
        raise RuntimeError('Exact accepted R39 parent required; do not adopt another release')
    M.PARENT_IMAGE, M.PARENT_DIRECTORY = image, label
    parent = M.select_parent(home)
    names = require_parent_company_names(home)
    Up.R.phase('demo company names before R40: %s' % json.dumps(names, sort_keys=True))
    return parent


def grants_code(statement):
    D = R39.R38.R37.R36.R35.R34.T.S.C.D
    return D.tool_verification_code() + '''
from jakh_erp import api
import demo_portal_grants as grants
manifest=json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest') or '{}')
normal=api.Environment(env.cr,env.ref('base.user_admin').id,{'allowed_company_ids':[manifest.get('company_id')],'lang':'en_US'})
''' + statement


def enrich_demo(db, user, config, data, *, socket_dir, **kwargs):
    """R39's demo phase (R31 replay and customer probe, then the company names step, which now also
    renames the warehouses), then the portal demo grants."""
    result = R39.enrich_demo(db, user, config, data, socket_dir=socket_dir, **kwargs)
    verified_names = result['company_names_verification']
    if verified_names.get('left_unchanged', {}).get('warehouses') != 0:
        raise RuntimeError('A demo company warehouse still carries an old company name')
    Up = U()
    Up.R.phase('portal demo grants and the consultant registers (owner decisions, 15 November 2026)')
    applied = Up.C.marker_json(Up.cli(Up.R.IMAGE, config, data, grants_code('''
r=grants.run(normal,commit=True)
print('PORTAL_GRANTS_JSON:'+json.dumps({k:v for k,v in r.items() if k!='records'},sort_keys=True,default=str))
'''), socket_dir=socket_dir), 'PORTAL_GRANTS_JSON:')
    verified = Up.C.marker_json(Up.cli(Up.R.IMAGE, config, data, grants_code('''
print('PORTAL_GRANTS_VERIFIED_JSON:'+json.dumps(grants.verify(normal),sort_keys=True,default=str))
env.cr.rollback()
'''), socket_dir=socket_dir), 'PORTAL_GRANTS_VERIFIED_JSON:')
    court = verified.get('consultant_court') or {}
    personas = verified.get('personas') or {}
    if (applied.get('mail_queued') is not False or applied.get('invitations_sent') is not False
            or not (applied.get('integrity') or {}).get('accounting_and_project_facts_unchanged')
            or verified.get('new_rows_created') != 0 or verified.get('subcontract_orders_listed', 0) < 1
            or court.get('rfi', 0) < 2 or court.get('submittal', 0) < 1 or court.get('ncr', 0) < 1
            or (personas.get('client') or {}).get('until') != '2027-02-12'
            or (personas.get('subcontractor') or {}).get('until') != '2027-02-12'):
        raise RuntimeError('Portal demo grants were not applied and verified exactly')
    return {**result, 'portal_grants': applied, 'portal_grants_verification': verified}


def configure():
    R39.configure()
    M = R39.R38.R37.R36.R35.R34.T.S.C.D.B.I.M
    Up = M.U
    C, D = R39.R38.R37.R36.R35.R34.T.S.C, R39.R38.R37.R36.R35.R34.T.S.C.D
    if Up.TOOL_FILES != C.TOOL_FILES + (R39.NAMES_TOOL,):
        raise RuntimeError('Exact inherited R39 tools required')
    parent_versions = dict(Up.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, None
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, None
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = FILES
    if M.ACCEPTANCE.count(FINAL_MARKER) != 1:
        raise RuntimeError('Exact inherited R39 acceptance required')
    M.ACCEPTANCE = (M.ACCEPTANCE.replace(FINAL_MARKER, "print('R39_ACCEPTANCE_JSON:'")
                    + BRAND_CHECK.replace('R40_VERSIONS', repr(VERSION_CHANGES)))
    if M.ACCEPTANCE.count(R39_PINS) != 1:
        raise RuntimeError('Exact inherited R39 version check required')
    r39_addons = ('jakh_ai', 'jakh_core', 'jakh_designer', 'jakh_operations')
    M.ACCEPTANCE = M.ACCEPTANCE.replace(R39_PINS, 'r39_expected=%r' % {name: M.VERSIONS[name] for name in r39_addons})
    R39.require_current_pins(M.ACCEPTANCE, M.VERSIONS)
    M.configure()
    Up.select_parent = select_parent
    Up.ADDED_FILES = NEW_FILES
    Up.APP, Up.RELEASE = 'jakh-demo-r40-live', 'jakh-demo-20261115-r40'
    Up.RELEASE_DIR_PREFIX, Up.CONTROL_ARCHIVE = 'public-r40-live-', 'r40-control.tar.gz'
    Up.__doc__ = __doc__
    D.TOOL_FILES = Up.TOOL_FILES = Up.TOOL_FILES + (GRANTS_TOOL,)
    Up.ENRICH_DEMO, Up.ENRICHMENT_HOOK = True, enrich_demo
    if Up.P.app_args is not R39.app_args:
        raise RuntimeError('R39 startup facts follower required')


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        U().main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(U().R.failure_report(error), indent=2), flush=True)
        U().R.phase('BRAND AND GRANTS UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
