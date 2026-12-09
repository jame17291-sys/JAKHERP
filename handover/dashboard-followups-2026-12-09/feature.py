# Read-only, after the upgrade: the role picker, Arabic, and the compiled bundles carry the three changes.
FEATURE = r'''import json
from jakh_erp.tools.translate import code_translations
from jakh_erp.addons.jakh_core.models import dashboard
VERSIONS = %(versions)s
cr = env.cr
cr.execute("SELECT name, latest_version FROM ir_module_module WHERE name = ANY(%%s) AND state = 'installed'", [list(VERSIONS)])
assert dict(cr.fetchall()) == VERSIONS, 'module versions'
assert env['res.lang']._lang_get('ar_001'), 'Arabic is installed'
Dashboard = env['jakh.dashboard']
for name in ('_jakh_role_view', '_jakh_role_choices', '_jakh_role_providers'):
    assert callable(getattr(Dashboard, name, None)), ('role view method', name)
providers = Dashboard._jakh_role_providers()
assert dashboard.ROLE_VIEW_DEFAULT in providers and len(providers) >= 10, ('role centres installed', providers)
admin = env.ref('base.user_admin')
assert admin.has_group('base.group_system'), 'the administrator account'
viewed = Dashboard.with_user(admin).get_role_centre(period='month', role_family='procurement')
assert viewed and viewed['family'] == 'procurement', 'an administrator views another role centre'
python = code_translations.get_python_translations('jakh_core', 'ar_001')
assert python.get('Directors and leadership') == 'المديرون والإدارة العليا', 'python Arabic'
web = {message['id']: message['string'] for message in code_translations.get_web_translations('jakh_core', 'ar_001')['messages']}
assert web.get('Role centre for') == 'مركز الدور لـ', ('web Arabic', web.get('Role centre for'))
# The backend bundles as the browser gets them; generated attachments are discarded by the rollback below.
qweb = env['ir.qweb']
for rtl in (False, True):
    css = ''.join(asset.raw.decode() for asset in qweb._get_asset_bundle('web.assets_web', js=False, rtl=rtl).css())
    assert '.jakh-role-view' in css and 'any-pointer' in css and '.jakh-reorder-handle' in css, ('compiled styles', rtl)
script = qweb._get_asset_bundle('web.assets_web', css=False).js().raw.decode()
for marker in ('jakh.dashboard.roleView.v1', 'sortByPageOrder', 'jakh-page-order', 'usePageOrder', 'set_role_centre_layout'):
    assert marker in script, ('compiled script', marker)
env.cr.rollback()
print('JAKH_DASHBOARD_FOLLOWUPS_FEATURE ' + json.dumps({'module_versions': VERSIONS, 'role_centres': len(providers),
                                                         'arabic': True, 'bundles': 'ltr, rtl, script'}))
