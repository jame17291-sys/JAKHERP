"""R37: consultant and supplier portal corrections, on the exact accepted R36.

The portals review of 15 November 2026 found that a viewer-level Subcontractor contact
could submit payment applications, the subcontract upload advertised file types the
portal refuses and showed the quantity error for a refused file, portal tables broke
words into one letter per line on a phone, a consultant inspection decision recorded in
View as was not marked as such, and an inspection without a location showed a dangling
separator. R37 overlays jakh_portal 20.0.3.0.3 (controllers, templates, stylesheet,
Arabic strings): no model, access rule, migration, grant or data change. The R36 recipe
(itself the R35..R31 controller) is reused unchanged with all its gates and checks.
R36 stays the rollback parent.

Re-targeted on 15 November 2026 to the re-cut R36 (283fb20, on the re-cut R35 b3e8bd0):
the first R35 run stopped at the image build because live R34 has 453 image layers.
R35.configure() installs compact_overlay, so this release also builds in two layers
(R36 457, R37 459).
"""
import json
import re
import signal

import update_public_apps_cleanup as R36

PARENT_APP = 'jakh-demo-r36-live'
PARENT_SOURCE = '283fb20d96e7ca2abe9f812ac0ea535e9bf03b20'
PARENT_RELEASE = 'jakh-demo-20261115-r36'
PARENT_DIRECTORY_PATTERN = 'public-r36-live-[0-9a-f]{12}'
VERSION_CHANGES = {'jakh_portal': '20.0.3.0.3'}
FILES = ('addons/jakh_portal/__manifest__.py',
         'addons/jakh_portal/controllers/portal.py',
         'addons/jakh_portal/controllers/supplier.py',
         'addons/jakh_portal/i18n/ar.po',
         'addons/jakh_portal/static/src/portal.scss',
         'addons/jakh_portal/views/portal_templates.xml',
         'addons/jakh_portal/views/supplier_templates.xml')
NEW_FILES = ()
FINAL_MARKER = "print('ERP_REVIEW_JSON:'"
PORTAL_CHECK = r'''
# R37: the corrected portal templates, Arabic strings and phone-width styles are installed.
import re
portal_views={}
for lang,refused,empty in (('en_US','The files were not accepted','No subcontracts are available under your current project access.'),
                           ('ar_001','لم تُقبل الملفات','لا توجد عقود باطن متاحة ضمن صلاحيات المشروع الحالية.')):
    subcontract=env.ref('jakh_portal.portal_subcontract').with_context(lang=lang).arch_db
    assert 't-if="can_apply"' in subcontract and "error == 'files'" in subcontract, 'Subcontract application gate absent'
    assert '.xlsx' not in subcontract and refused in subcontract, 'Subcontract file message absent or untranslated'
    assert empty in env.ref('jakh_portal.portal_subcontracts').with_context(lang=lang).arch_db, 'Subcontract empty state untranslated'
    portal_views[lang]=True
assert "t-if=\"view['location']\"" in env.ref('jakh_portal.inspection_detail').arch_db, 'Inspection separator fix absent'
portal_styles={}
for rtl in (False,True):
    css=''.join(a.raw.decode() for a in env['ir.qweb']._get_asset_bundle('web.assets_frontend',js=False,rtl=rtl).css())
    cells=re.search(r'\.o_jakh_portal \.table td\s*\{([^}]*)\}',css)
    assert cells and 'break-word' in cells.group(1) and 'anywhere' not in cells.group(1), 'Portal table cells still break inside words'
    assert re.search(r'\.o_jakh_supplier_response \.table \.form-control\s*\{[^}]*min-width',css), 'Supplier entry width absent'
    portal_styles['rtl' if rtl else 'ltr']=True
portal_members=env['jakh.project.party.member'].sudo().search_count([])
env.cr.rollback()
print('ERP_REVIEW_JSON:'+json.dumps({'recording_settings':recording_settings,'apps_page':apps_page,'portal_views':portal_views,'portal_styles':portal_styles,'portal_members':portal_members,'module_changes_offered':False,'browser_acceptance_completed':False},sort_keys=True))
'''


def select_parent(home):
    """Adopt R36's image and receipt folder only to compare them exactly.

    R37 was prepared before R35 and R36 ran, so R36's image and receipt folder are read
    from the running container; the inherited exact check then requires the private
    folder, committed state and passed receipt to name the same image, source and release.
    """
    M = R36.R35.R34.T.S.C.D.B.I.M
    U = M.U
    if not U.P.exists(PARENT_APP):
        raise RuntimeError('Exact accepted R36 parent required; run R35 and R36 first')
    info = U.R.inspect(PARENT_APP)
    image = info['Image']
    label = info.get('Config', {}).get('Labels', {}).get('jakh.public-release', '')
    if not re.fullmatch('sha256:[a-f0-9]{64}', image) or not re.fullmatch(PARENT_DIRECTORY_PATTERN, label):
        raise RuntimeError('Exact accepted R36 parent required; do not adopt another release')
    M.PARENT_IMAGE, M.PARENT_DIRECTORY = image, label
    return M.select_parent(home)


def configure():
    R36.configure()
    M = R36.R35.R34.T.S.C.D.B.I.M
    U = M.U
    parent_versions = dict(U.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, None
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, None
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = FILES
    if M.ACCEPTANCE.count(FINAL_MARKER) != 1:
        raise RuntimeError('Exact inherited R36 acceptance required')
    M.ACCEPTANCE = M.ACCEPTANCE.replace(FINAL_MARKER, "print('R36_ACCEPTANCE_JSON:'") + PORTAL_CHECK
    M.configure()
    U.select_parent = select_parent
    U.ADDED_FILES = NEW_FILES
    U.APP, U.RELEASE = 'jakh-demo-r37-live', 'jakh-demo-20261115-r37'
    U.RELEASE_DIR_PREFIX, U.CONTROL_ARCHIVE = 'public-r37-live-', 'r37-control.tar.gz'
    U.__doc__ = __doc__
    # M.configure() disables enrichment. Restore R31's idempotent replay and isolated
    # customer probe with its exact reviewed tools; R37 adds no demo work.
    U.ENRICH_DEMO, U.ENRICHMENT_HOOK = True, R36.R35.R34.T.S.C.enrich_demo
    if U.TOOL_FILES != R36.R35.R34.T.S.C.TOOL_FILES:
        raise RuntimeError('Exact inherited R36 tools required')


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        R36.R35.R34.T.S.C.D.B.I.M.U.main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(R36.R35.R34.T.S.C.D.B.I.M.U.R.failure_report(error), indent=2), flush=True)
        R36.R35.R34.T.S.C.D.B.I.M.U.R.phase('PORTALS UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
