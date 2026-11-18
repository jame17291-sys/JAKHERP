"""R44 acceptance: the activity clock reads every screen (read-only).

Run in the release's ERP shell after the upgrade (superuser ``env``, ``json`` and ``api`` in scope), on the copy
and on the live data, before and after R44's demo phases (it never depends on the clock phase's own data).
For the Administrator and every internal user with a designation (at least three), the clock's totals (my
activities + others' activities, late / today / future) equal the activities that user can read: the activity
access rule's own search count, as that user, in every company the user has, each user computing its own
figures. Every group is named by a screen name (never a technical model name), with Arabic in Arabic. The panel
code is in the backend bundle. Ends with a rollback.
"""

CHECK = r'''
import datetime as r44clk_datetime
import time as r44clk_time
import re as r44clk_re
import zoneinfo as r44clk_zoneinfo
r44clk_version = env['ir.module.module'].sudo().search([('name', '=', 'jakh_branding'), ('state', '=', 'installed')]).latest_version
assert r44clk_version == '20.0.1.22.0', 'Activity clock: jakh_branding %r is installed, not 20.0.1.22.0' % (r44clk_version,)
assert hasattr(type(env['res.users']), '_jakh_activity_clock_totals'), 'Activity clock: the clock is not installed'
r44clk_assets = {r44clk_row[0] for r44clk_row in env['ir.asset']._get_asset_paths('web.assets_backend', {})}
assert {'/jakh_branding/static/src/activity_clock.js', '/jakh_branding/static/src/activity_clock.xml'} <= r44clk_assets, \
    'Activity clock: the panel is not in the backend bundle'
r44clk_admin = env.ref('base.user_admin')
r44clk_designated = env['res.users'].sudo().search([('share', '=', False), ('jakh_access_preset_id', '!=', False)], order='login')
assert len(r44clk_designated) >= 3, 'Activity clock: fewer than three internal users with a designation (%d)' % len(r44clk_designated)
r44clk_arabic = r44clk_re.compile('[؀-ۿ]')
r44clk_users = {}
r44clk_slowest = 0.0
for r44clk_user in (r44clk_admin | r44clk_designated):
    env.invalidate_all()  # every user computes its own figures
    r44clk_tz = r44clk_user.tz or 'Asia/Dubai'
    r44clk_today = r44clk_datetime.datetime.now(r44clk_zoneinfo.ZoneInfo(r44clk_tz)).date()
    r44clk_start = r44clk_time.monotonic()
    r44clk_clock = env['res.users'].with_user(r44clk_user).with_context(tz=r44clk_tz, lang='en_US')._jakh_activity_clock_totals()
    r44clk_slowest = max(r44clk_slowest, r44clk_time.monotonic() - r44clk_start)
    env.invalidate_all()
    r44clk_activity = env['mail.activity'].with_user(r44clk_user).with_context(allowed_company_ids=r44clk_user.company_ids.ids, tz=r44clk_tz)
    for r44clk_timing, r44clk_op in (('overdue', '<'), ('today', '='), ('planned', '>')):
        r44clk_mine = r44clk_activity.search_count([('user_id', '=', r44clk_user.id), ('date_deadline', r44clk_op, r44clk_today)])
        r44clk_all = r44clk_activity.search_count([('date_deadline', r44clk_op, r44clk_today)])
        assert r44clk_clock['mine'][r44clk_timing] == r44clk_mine, 'Activity clock of %s: %s mine %d, readable %d' % (
            r44clk_user.login, r44clk_timing, r44clk_clock['mine'][r44clk_timing], r44clk_mine)
        assert r44clk_clock['mine'][r44clk_timing] + r44clk_clock['others'][r44clk_timing] == r44clk_all, \
            'Activity clock of %s: %s mine+others %d, readable %d' % (
                r44clk_user.login, r44clk_timing, r44clk_clock['mine'][r44clk_timing] + r44clk_clock['others'][r44clk_timing], r44clk_all)
    for r44clk_lang in ('en_US', 'ar_001'):
        env.invalidate_all()
        r44clk_mine_groups, r44clk_others = env['res.users'].with_user(r44clk_user).with_context(tz=r44clk_tz, lang=r44clk_lang)._jakh_activity_clock()
        for r44clk_group in [r44clk_g for r44clk_g in r44clk_mine_groups if r44clk_g.get('type') == 'activity'] + r44clk_others['groups']:
            assert r44clk_group['name'] and r44clk_group['name'] != r44clk_group['model'], \
                'Activity clock of %s: a technical name %r' % (r44clk_user.login, r44clk_group['name'])
            assert r44clk_lang != 'ar_001' or r44clk_arabic.search(r44clk_group['name']), \
                'Activity clock of %s: %r has no Arabic name' % (r44clk_user.login, r44clk_group['name'])
    r44clk_users[r44clk_user.login] = {'designation': r44clk_user.jakh_access_preset_id.code or False, 'mine': r44clk_clock['mine'],
                                       'others': r44clk_clock['others'], 'badge': r44clk_clock['badge']}
r44_clock = {'version': r44clk_version, 'users_checked': len(r44clk_users), 'designated_users_checked': len(r44clk_designated),
             'administrator': r44clk_users[r44clk_admin.login], 'users': r44clk_users,
             'others_late_seen_by_administrator': r44clk_users[r44clk_admin.login]['others']['overdue'],
             'slowest_clock_seconds': round(r44clk_slowest, 3), 'clocks_equal_to_readable': True}
env.cr.rollback()
'''
