# Read-only, after the upgrade: administrators get the checks-only AI review on the demo, leads keep it, nobody else
# gains it, the AI part stays leads-only, and the Settings help says what runs, in English and Arabic.
FEATURE = r'''import json
from jakh_erp.addons.jakh_ai import access as A
from jakh_erp.addons.jakh_mcp.access import entitlement
VERSIONS = %(versions)s
cr = env.cr
cr.execute("SELECT name, latest_version FROM ir_module_module WHERE name = ANY(%%s) AND state = 'installed'", [list(VERSIONS)])
assert dict(cr.fetchall()) == VERSIONS, 'module versions'
assert env['res.lang']._lang_get('ar_001'), 'Arabic is installed'
assert callable(getattr(A, 'demo_administrator_checks', None)) and callable(getattr(A, 'ai_part_ready', None)), 'new gate'
admin = env.ref('base.user_admin')
assert admin.has_group('base.group_system'), 'the administrator account'
# The rule itself, with stand-in settings (no writes): checks only for administrators, never the AI part, nobody else.
checks = dict(A.params(env), enabled=True, provider='off')
ready = dict(checks, provider='anthropic')
assert A.demo_administrator_checks(env, checks, admin, 'demo_access_required'), 'administrators: checks only'
assert not A.demo_administrator_checks(env, checks, admin, 'subscription_inactive'), 'only the demo rule'
Users = env['res.users'].sudo()
others = Users.search([('share', '=', False), ('active', '=', True), ('jakh_demo_lead', '=', False)]).filtered(
    lambda user: not user.has_group('base.group_system'))
assert others, 'an internal account that is not an administrator'
assert not any(A.demo_administrator_checks(env, checks, user, 'demo_access_required') for user in others), 'nobody else'
live = A.params(env)
if not A.ai_part_ready(env, ready):
    # No key or SDK on this image (as expected): the AI part cannot run, whatever the provider.
    assert A.demo_administrator_checks(env, ready, admin, 'demo_access_required')
state = A.ai_state(env, admin, admin.company_id)
mcp = entitlement(env, admin)
# The Settings help, as the browser gets it in each language.
view = env.ref('jakh_ai.settings_ai_review')
english = view.with_context(lang='en_US').arch_db
arabic = view.with_context(lang='ar_001').arch_db
assert 'Once the AI part is set up (provider, key and notice), Claude also writes a summary' in english, 'English help'
assert 'run at once, then Claude writes a summary' not in english, 'the old help is gone'
assert 'وبعد إعداد جزء الذكاء الاصطناعي (المزوّد والمفتاح والإشعار)' in arabic, 'Arabic help'
env.cr.rollback()
print('JAKH_AI_REVIEW_ADMINS_FEATURE ' + json.dumps({
    'module_versions': VERSIONS, 'other_internal_accounts_unchanged': len(others),
    'live_switch': live['enabled'], 'live_provider': live['provider'], 'ai_part_ready': A.ai_part_ready(env, live),
    'administrator_state': list(state), 'administrator_ai_connections': list(mcp), 'help': 'en, ar'}))
