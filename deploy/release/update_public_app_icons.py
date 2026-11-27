"""R34: JAKH icons replace vendor app artwork everywhere, on the exact accepted R33.

The Apps list, module pages, activity menu and Discuss notifications showed each
non-JAKH addon's vendor icon. R34 overlays jakh_branding 20.0.1.19.0: one shared JAKH
tile per glyph (rendered by scripts/build_module_icons.py from the native font), the
glyph table, the Apps list/module page/activity menu overrides and the Discuss avatar
patch. The deployed R33 recipe (itself the R32/R31 controller) is reused unchanged:
idempotent demo replay, isolated fresh-customer probe, original data/menu/Studio
preservation, PDF, timing, backup/reset restore and rollback gates all remain, and its
module-icon and top-bar checks still run. R33 stays the rollback parent.
"""
import json
import re
import signal

import update_public_module_icons as T

PARENT_APP = 'jakh-demo-r33-live'
PARENT_SOURCE = 'efc050280f445bc0a6cac204b7aba50c58413d7f'
PARENT_DIRECTORY = 'public-r33-live-5b913aafe806'
PARENT_RELEASE = 'jakh-demo-20261115-r33'
VERSION_CHANGES = {'jakh_branding': '20.0.1.19.0'}
CHANGED_FILES = ('addons/jakh_branding/__manifest__.py', 'addons/jakh_branding/models/__init__.py')
NEW_CODE_FILES = ('addons/jakh_branding/app_icons.py', 'addons/jakh_branding/models/module_icons.py',
                  'addons/jakh_branding/views/module_icon_views.xml',
                  'addons/jakh_branding/static/src/app_icons.js', 'addons/jakh_branding/static/src/module_icons.js')
# One shared tile per glyph in jakh_branding/app_icons.py, rendered from the native font.
TILE_GLYPHS = (
    'account_balance', 'article', 'assignment', 'autorenew', 'badge', 'balance', 'bar_chart', 'barcode',
    'book', 'build', 'calendar_today', 'campaign', 'card_giftcard', 'checklist', 'cloud', 'code',
    'contact_page', 'design_services', 'dns', 'event_available', 'event_busy', 'extension', 'flag', 'forum',
    'group', 'handshake', 'label', 'local_shipping', 'lock', 'mail', 'manufacturing', 'package_2', 'palette',
    'payments', 'pie_chart', 'public', 'receipt_long', 'recycling', 'restaurant', 'rocket_launch', 'schedule',
    'school', 'security', 'sell', 'settings', 'share', 'shopping_bag', 'smartphone', 'star', 'storefront',
    'task', 'timer', 'verified')
TILE_FILES = tuple('addons/jakh_branding/static/img/app_icons/%s.png' % name for name in TILE_GLYPHS)
NEW_FILES = NEW_CODE_FILES + TILE_FILES
FILES = CHANGED_FILES + NEW_FILES
FINAL_MARKER = "print('ERP_REVIEW_JSON:'"
VENDOR_ICON_CHECK = r'''
# R34: no vendor app artwork. Every listed addon resolves to an existing JAKH icon,
# the Apps list and module page use it, activity groups use it, and the compiled
# backend bundle carries the Discuss avatar swap.
from jakh_erp.tools import file_open
from jakh_erp.addons.jakh_branding.app_icons import icon_path, icon_url
listed=env['ir.module.module'].search([])
assert len(listed)>100, 'Listed addons expected'
for module in listed:
    assert module.jakh_icon_url==icon_url(module.name), 'Apps list icon is not the JAKH icon'
    assert module.jakh_icon_url.startswith(('/jakh_branding/static/img/app_icons/','/jakh_')), 'Vendor app icon left in the Apps list'
for path in {icon_path(name) for name in listed.mapped('name')}:
    with file_open(path,'rb',filter_ext=('.png',)) as icon:
        assert icon.read(8)==b'\x89PNG\r\n\x1a\n', 'JAKH icon file missing'
crm=listed.filtered(lambda m:m.name=='crm')
with file_open(icon_path('crm'),'rb') as tile:
    assert bytes(crm.icon_image)==tile.read(), 'Module page shows vendor artwork'
arch=env['ir.module.module'].get_views([(False,'kanban')])['views']['kanban']['arch']
assert 'name="jakh_icon_url"' in arch and 'name="icon"' not in arch, 'Apps list still shows vendor artwork'
groups=env['res.users'].with_user(env.ref('base.user_admin'))._get_activity_groups()
assert all(g['icon'].startswith(('/jakh_branding/static/img/app_icons/','/jakh_')) for g in groups if g.get('model')), 'Activity menu shows vendor artwork'
script=env['ir.qweb']._get_asset_bundle('web.assets_web',css=False).js().raw.decode()
assert 'jakhModuleIcon' in script and 'jakh_branding/static/img/app_icons' in script, 'Discuss avatar swap missing from the compiled bundle'
env.cr.rollback()
print('ERP_REVIEW_JSON:'+json.dumps({'interior':result,'browser_bindings':browser_binding_result,'search_icons':search_icons,'module_icons':len(module_icons),'top_bar_fit':True,'vendor_app_icons_replaced':len(listed)},sort_keys=True))
'''


def select_parent(home):
    """Adopt the running R33 image; the inherited check requires state and receipt to match it.

    The owner-supplied R33 journal tail omitted the full image ID. It is taken from the
    running container only to compare: the inherited exact check then requires the
    container label, committed state and passed receipt to name this same image, source
    and release before anything changes.
    """
    M = T.S.C.D.B.I.M
    image = M.U.R.inspect(PARENT_APP)['Image'] if M.U.P.exists(PARENT_APP) else ''
    if not re.fullmatch('sha256:[a-f0-9]{64}', image):
        raise RuntimeError('Exact accepted R33 parent required; do not adopt another release')
    M.PARENT_IMAGE = image
    return M.select_parent(home)


def configure():
    T.configure()
    M, U = T.S.C.D.B.I.M, T.S.C.D.B.I.M.U
    parent_versions = dict(U.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, None
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, PARENT_DIRECTORY
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = FILES
    if M.ACCEPTANCE.count(FINAL_MARKER) != 1:
        raise RuntimeError('Exact inherited R33 acceptance required')
    M.ACCEPTANCE = M.ACCEPTANCE.replace(FINAL_MARKER, "print('R33_ACCEPTANCE_JSON:'") + VENDOR_ICON_CHECK
    M.configure()
    U.select_parent = select_parent
    U.ADDED_FILES = NEW_FILES
    U.APP, U.RELEASE = 'jakh-demo-r34-live', 'jakh-demo-20261115-r34'
    U.RELEASE_DIR_PREFIX, U.CONTROL_ARCHIVE = 'public-r34-live-', 'r34-control.tar.gz'
    U.__doc__ = __doc__
    # M.configure() disables enrichment. Restore R31's idempotent replay and isolated
    # customer probe with its exact reviewed tools; R34 adds no demo work.
    U.ENRICH_DEMO, U.ENRICHMENT_HOOK = True, T.S.C.enrich_demo
    if U.TOOL_FILES != T.S.C.TOOL_FILES:
        raise RuntimeError('Exact inherited R33 tools required')


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        T.S.C.D.B.I.M.U.main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(T.S.C.D.B.I.M.U.R.failure_report(error), indent=2), flush=True)
        T.S.C.D.B.I.M.U.R.phase('APP ICON UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
