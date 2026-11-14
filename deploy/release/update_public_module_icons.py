"""R33: JAKH module icons and top-bar fit on the exact accepted R32.

Overlays one new module icon per JAKH addon, replacing Odoo's generic cube in the
activity menu, inbox notifications and Apps list, plus the jakh_core manifest and
five shared stylesheets: beside the sidebar the top bar compacts on narrower
windows instead of making the page scroll sideways, and on phones it clears the
menu button. The deployed R32 recipe (itself the R31 controller) is reused
unchanged: idempotent demo replay, isolated fresh-customer probe, original
data/menu/Studio preservation, PDF, timing, backup/reset restore and rollback gates
all remain, and its compiled menu-search check still runs. R32 stays the rollback
parent.
"""
import json
import signal

import update_public_search_icons as S

PARENT_APP = 'jakh-demo-r32-live'
PARENT_IMAGE = 'sha256:0b2ca326f227397b77c5ba41e4e48858a0c8af5c88619ebebd37190daa5ec6c4'
PARENT_SOURCE = 'e3eb49c41696c723445b196ea2a4fc66345f1498'
PARENT_DIRECTORY = 'public-r32-live-838deb5877cd'
PARENT_RELEASE = 'jakh-demo-20261114-r32'
VERSION_CHANGES = {'jakh_core': '20.0.2.30.2'}
STYLE_FILES = ('addons/jakh_core/__manifest__.py', 'addons/jakh_core/static/src/home.scss',
               'addons/jakh_ai/static/src/ai_panel.scss', 'addons/jakh_branding/static/src/readability.scss',
               'addons/jakh_branding/static/src/sidebar.scss', 'addons/jakh_branding/static/src/view_as.scss')
# New runtime files, rendered by scripts/build_module_icons.py from the native font.
MODULE_ICON_FILES = tuple('addons/%s/static/description/icon.png' % name for name in (
    'jakh_ai', 'jakh_assurance', 'jakh_branding', 'jakh_core', 'jakh_designer', 'jakh_estimate',
    'jakh_mcp', 'jakh_meeting', 'jakh_migration', 'jakh_operations', 'jakh_portal', 'jakh_resources',
    'jakh_workflow'))
FILES = STYLE_FILES + MODULE_ICON_FILES
FINAL_MARKER = "print('ERP_REVIEW_JSON:'"
MODULE_ICON_AND_TOP_BAR_CHECK = r'''
# R33: every installed JAKH addon resolves to its own icon, not the generic base
# cube, and the upgrade refreshed the module list the Apps page reads.
from jakh_erp.modules.module import get_module_icon
installed=env['ir.module.module'].search([('name','=like','jakh\\_%'),('state','=','installed')])
module_icons={m.name:get_module_icon(m.name) for m in installed}
assert len(module_icons)>=10, 'Installed JAKH addons expected'
assert all(icon=='/%s/static/description/icon.png' % name for name,icon in module_icons.items()), 'JAKH module icon missing'
assert all(m.icon==module_icons[m.name] for m in installed), 'Module list icons were not refreshed'
# The compiled bundle keeps the top bar within the page and clear of the phone menu button.
compact=''.join(a.raw.decode() for a in env['ir.qweb']._get_asset_bundle('web.assets_web',js=False).css()).replace(' ','')
assert 'overflow-x:clip' in compact and 'padding-inline:60px8px' in compact, 'Top bar fit styles missing from the compiled bundle'
env.cr.rollback()
print('ERP_REVIEW_JSON:'+json.dumps({'interior':result,'browser_bindings':browser_binding_result,'search_icons':search_icons,'module_icons':len(module_icons),'top_bar_fit':True},sort_keys=True))
'''


def configure():
    S.configure()
    M, U = S.C.D.B.I.M, S.C.D.B.I.M.U
    parent_versions = dict(U.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, PARENT_IMAGE
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, PARENT_DIRECTORY
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **VERSION_CHANGES}
    M.FILES = FILES
    if M.ACCEPTANCE.count(FINAL_MARKER) != 1:
        raise RuntimeError('Exact inherited R32 acceptance required')
    M.ACCEPTANCE = M.ACCEPTANCE.replace(FINAL_MARKER, "print('R32_ACCEPTANCE_JSON:'") + MODULE_ICON_AND_TOP_BAR_CHECK
    # M.configure() restores the inherited exact parent check: R32's full image is recorded.
    M.configure()
    U.ADDED_FILES = MODULE_ICON_FILES
    U.APP, U.RELEASE = 'jakh-demo-r33-live', 'jakh-demo-20261115-r33'
    U.RELEASE_DIR_PREFIX, U.CONTROL_ARCHIVE = 'public-r33-live-', 'r33-control.tar.gz'
    U.__doc__ = __doc__
    # M.configure() disables enrichment. Restore R31's idempotent replay and isolated
    # customer probe with its exact reviewed tools; R33 adds no demo work.
    U.ENRICH_DEMO, U.ENRICHMENT_HOOK = True, S.C.enrich_demo
    if U.TOOL_FILES != S.C.TOOL_FILES or U.select_parent is not M.select_parent:
        raise RuntimeError('Exact inherited R32 tools and parent check required')


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        S.C.D.B.I.M.U.main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(S.C.D.B.I.M.U.R.failure_report(error), indent=2), flush=True)
        S.C.D.B.I.M.U.R.phase('MODULE ICON UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
