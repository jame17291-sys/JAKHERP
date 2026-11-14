"""R32: menu search icons, JAKH module icons and top-bar fit on the exact accepted R31.

Overlays the jakh_core manifest, shared backend web assets and one new module icon
per JAKH addon, which replaces Odoo's generic cube in the activity menu, inbox
notifications and Apps list. The top bar compacts beside the sidebar on narrower
windows instead of making the page scroll sideways, and clears the phone menu button. The R31 controller is reused unchanged:
its idempotent demo replay, isolated fresh-customer probe, original-data/menu/Studio
preservation, PDF, timing, backup/reset restore and rollback gates all remain.
Replays must find every example already present; nothing is reseeded, regranted or
re-approved. The compiled backend bundle must carry the new icon script and styles
in both LTR and RTL, and every JAKH module must resolve to its own icon. R31 stays
the rollback parent.
"""
import json
import re
import signal

import update_public_demo_coverage as C

PARENT_APP = 'jakh-demo-r31-live'
# The owner-supplied R31 journal tail omitted the full image ID. The owner-run R31
# cleanup verified this prefix against the running container and the R31 receipt.
# The full ID is adopted on the VM only when it has this prefix; the inherited exact
# check then requires the container, committed state and passed receipt to agree.
PARENT_IMAGE_PREFIX = 'sha256:6f5921dc204c'
PARENT_SOURCE = 'e3c4cbba0c82590fe5ca55d1d5be676aa75cc938'
PARENT_DIRECTORY = 'public-r31-live-ac172f816a9a'
PARENT_RELEASE = 'jakh-demo-20261114-r31'
VERSION_CHANGES = {'jakh_core': '20.0.2.30.1'}
ASSET_FILES = ('addons/jakh_core/__manifest__.py', 'addons/jakh_core/static/src/home.js',
               'addons/jakh_core/static/src/home.scss', 'addons/jakh_core/static/src/navigation.js',
               'addons/jakh_ai/static/src/ai_panel.scss', 'addons/jakh_branding/static/src/readability.scss',
               'addons/jakh_branding/static/src/sidebar.scss', 'addons/jakh_branding/static/src/view_as.scss')
# New runtime files, rendered by scripts/build_module_icons.py from the native font.
MODULE_ICON_FILES = tuple('addons/%s/static/description/icon.png' % name for name in (
    'jakh_ai', 'jakh_assurance', 'jakh_branding', 'jakh_core', 'jakh_designer', 'jakh_estimate',
    'jakh_mcp', 'jakh_meeting', 'jakh_migration', 'jakh_operations', 'jakh_portal', 'jakh_resources',
    'jakh_workflow'))
FILES = ASSET_FILES + MODULE_ICON_FILES
FINAL_MARKER = "print('ERP_REVIEW_JSON:'"
SEARCH_ICON_CHECK = r'''
# R32: the compiled backend bundle carries the menu search icons in both directions.
# Generated bundle attachments are discarded; serving regenerates them on demand.
qweb=env['ir.qweb']
search_icons={}
for rtl in (False,True):
    css=''.join(a.raw.decode() for a in qweb._get_asset_bundle('web.assets_web',js=False,rtl=rtl).css())
    assert '.o_command_palette' in css and '.jakh-command-app' in css, 'Menu search icon styles missing from the compiled bundle'
    assert 'overflow-x:clip' in css.replace(' ','') and 'padding-inline:60px8px' in css.replace(' ',''), 'Top bar fit styles missing from the compiled bundle'
    search_icons['css_rtl' if rtl else 'css_ltr']=True
javascript=qweb._get_asset_bundle('web.assets_web',css=False).js().raw.decode()
assert 'withAppIcons' in javascript and 'jakh-command-app' in javascript, 'Menu search icon script missing from the compiled bundle'
search_icons['javascript']=True
# Every installed JAKH addon resolves to its own icon, not the generic base cube,
# and the upgrade refreshed the module list the Apps page reads.
from jakh_erp.modules.module import get_module_icon
installed=env['ir.module.module'].search([('name','=like','jakh\\_%'),('state','=','installed')])
module_icons={m.name:get_module_icon(m.name) for m in installed}
assert len(module_icons)>=10, 'Installed JAKH addons expected'
assert all(icon=='/%s/static/description/icon.png' % name for name,icon in module_icons.items()), 'JAKH module icon missing'
assert all(m.icon==module_icons[m.name] for m in installed), 'Module list icons were not refreshed'
search_icons['module_icons']=len(module_icons)
env.cr.rollback()
print('ERP_REVIEW_JSON:'+json.dumps({'interior':result,'browser_bindings':browser_binding_result,'search_icons':search_icons},sort_keys=True))
'''


def select_parent(home):
    M = C.D.B.I.M
    U = M.U
    image = U.R.inspect(PARENT_APP)['Image'] if U.P.exists(PARENT_APP) else ''
    if not re.fullmatch('sha256:[a-f0-9]{64}', image) or not image.startswith(PARENT_IMAGE_PREFIX):
        raise RuntimeError('Exact accepted R31 parent required; do not adopt another release')
    M.PARENT_IMAGE = image
    return M.select_parent(home)


def configure():
    C.configure()
    M, U = C.D.B.I.M, C.D.B.I.M.U
    parent_versions = dict(U.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, None
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, PARENT_DIRECTORY
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = FILES
    if M.ACCEPTANCE.count(FINAL_MARKER) != 1:
        raise RuntimeError('Exact inherited R31 acceptance required')
    M.ACCEPTANCE = M.ACCEPTANCE.replace(FINAL_MARKER, "print('R31_ACCEPTANCE_JSON:'") + SEARCH_ICON_CHECK
    M.configure()
    U.select_parent = select_parent
    U.ADDED_FILES = MODULE_ICON_FILES
    U.APP, U.RELEASE = 'jakh-demo-r32-live', 'jakh-demo-20261114-r32'
    U.RELEASE_DIR_PREFIX, U.CONTROL_ARCHIVE = 'public-r32-live-', 'r32-control.tar.gz'
    U.__doc__ = __doc__
    # M.configure() disables enrichment. Restore R31's idempotent replay and isolated
    # customer probe with its exact reviewed tools; R32 adds no demo work.
    U.ENRICH_DEMO, U.ENRICHMENT_HOOK = True, C.enrich_demo
    if U.TOOL_FILES != C.TOOL_FILES:
        raise RuntimeError('Exact R31 reviewed tools required')


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        C.D.B.I.M.U.main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(C.D.B.I.M.U.R.failure_report(error), indent=2), flush=True)
        C.D.B.I.M.U.R.phase('SEARCH ICON UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
