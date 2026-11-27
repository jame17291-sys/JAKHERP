"""R36: read-only Apps page without vendor promotion, on the exact accepted R35.

The Apps page (/jakh/apps, already hidden from navigation) listed paid vendor
placeholders with an "Upgrade" link to the vendor's pricing page, "Learn More" store
links and vendor marketing descriptions, and offered Activate/Upgrade/Uninstall
buttons that would change modules outside the guarded release process. R36 overlays
jakh_branding 20.0.1.20.0 with one new view file: paid placeholders are not listed,
those links, descriptions and buttons are removed, and every card keeps Module Info.
Module methods are unchanged (Settings and command-line updates still work); author
attribution stays. The deployed R35 recipe (itself the R34..R31 controller) is reused
unchanged with all its gates and checks. R35 stays the rollback parent.

Re-targeted on 15 November 2026 to the re-cut R35 (b3e8bd0): the first R35 run stopped
at the image build because live R34 has 453 image layers. R35.configure() installs
compact_overlay, so this release also builds in two layers (R35 455, R36 457).
"""
import json
import re
import signal

import update_public_recording_settings as R35

PARENT_APP = 'jakh-demo-r35-live'
PARENT_SOURCE = 'b3e8bd03e3bfa35414591414588dafa4b0d7f56b'
PARENT_RELEASE = 'jakh-demo-20261115-r35'
PARENT_DIRECTORY_PATTERN = 'public-r35-live-[0-9a-f]{12}'
VERSION_CHANGES = {'jakh_branding': '20.0.1.20.0'}
CHANGED_FILES = ('addons/jakh_branding/__manifest__.py',)
NEW_FILES = ('addons/jakh_branding/views/apps_cleanup_views.xml',)
FILES = CHANGED_FILES + NEW_FILES
FINAL_MARKER = "print('ERP_REVIEW_JSON:'"
APPS_PAGE_CHECK = r'''
# R36: the Apps page lists no paid vendor placeholders and offers no module changes,
# vendor store/pricing links or vendor marketing copy; attribution stays.
action=env.ref('base.open_module_tree')
assert action.domain=="[('to_buy', '=', False)]", 'Paid vendor placeholders are listed'
modules=env['ir.module.module']
assert not modules.search([('to_buy','=',False)]).filtered('to_buy')
for view_type in ('kanban','list','form'):
    arch=modules.get_views([(False,view_type)])['views'][view_type]['arch']
    for forbidden in ('name="button_immediate_install"','name="button_immediate_upgrade"','name="button_uninstall_wizard"',
                      'odoo.com','record.website.raw_value','name="description_html"'):
        assert forbidden not in arch, 'Apps page still offers %s' % forbidden
assert 'name="author"' in modules.get_views([(False,'form')])['views']['form']['arch'], 'Module attribution missing'
apps_page={'paid_placeholders_hidden':modules.search_count([('to_buy','=',True)]),'listed_applications':modules.search_count([('to_buy','=',False),('application','=',True)])}
env.cr.rollback()
print('ERP_REVIEW_JSON:'+json.dumps({'recording_settings':recording_settings,'apps_page':apps_page,'module_changes_offered':False},sort_keys=True))
'''


def select_parent(home):
    """Adopt R35's image and receipt folder only to compare them exactly.

    R36 was prepared before R35 ran, so R35's image and receipt folder are read from
    the running container; the inherited exact check then requires the private folder,
    committed state and passed receipt to name the same image, this source and release.
    """
    M = R35.R34.T.S.C.D.B.I.M
    U = M.U
    if not U.P.exists(PARENT_APP):
        raise RuntimeError('Exact accepted R35 parent required; run R35 first')
    info = U.R.inspect(PARENT_APP)
    image = info['Image']
    label = info.get('Config', {}).get('Labels', {}).get('jakh.public-release', '')
    if not re.fullmatch('sha256:[a-f0-9]{64}', image) or not re.fullmatch(PARENT_DIRECTORY_PATTERN, label):
        raise RuntimeError('Exact accepted R35 parent required; do not adopt another release')
    M.PARENT_IMAGE, M.PARENT_DIRECTORY = image, label
    return M.select_parent(home)


def configure():
    R35.configure()
    M = R35.R34.T.S.C.D.B.I.M
    U = M.U
    parent_versions = dict(U.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, None
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, None
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = FILES
    if M.ACCEPTANCE.count(FINAL_MARKER) != 1:
        raise RuntimeError('Exact inherited R35 acceptance required')
    M.ACCEPTANCE = M.ACCEPTANCE.replace(FINAL_MARKER, "print('R35_ACCEPTANCE_JSON:'") + APPS_PAGE_CHECK
    M.configure()
    U.select_parent = select_parent
    U.ADDED_FILES = NEW_FILES
    U.APP, U.RELEASE = 'jakh-demo-r36-live', 'jakh-demo-20261115-r36'
    U.RELEASE_DIR_PREFIX, U.CONTROL_ARCHIVE = 'public-r36-live-', 'r36-control.tar.gz'
    U.__doc__ = __doc__
    # M.configure() disables enrichment. Restore R31's idempotent replay and isolated
    # customer probe with its exact reviewed tools; R36 adds no demo work.
    U.ENRICH_DEMO, U.ENRICHMENT_HOOK = True, R35.R34.T.S.C.enrich_demo
    if U.TOOL_FILES != R35.R34.T.S.C.TOOL_FILES:
        raise RuntimeError('Exact inherited R35 tools required')


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        R35.R34.T.S.C.D.B.I.M.U.main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(R35.R34.T.S.C.D.B.I.M.U.R.failure_report(error), indent=2), flush=True)
        R35.R34.T.S.C.D.B.I.M.U.R.phase('APPS PAGE UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
