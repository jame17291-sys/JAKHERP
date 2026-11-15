# Read-only profiling of JAKH hot calls inside `odoo shell` (env provided), synthetic targets only:
#   JAKH_PROFILE_OUT=<json> [JAKH_PROFILE_CPROFILE=0] python -m odoo shell -c <synthetic.conf> --no-http < profile_calls.py
# Every measured call runs in this shell's read-only transaction, which is rolled back.
import cProfile
import io
import json
import os
import pstats
import statistics
import time

from odoo import api

cr = env.cr
cr.execute('SET TRANSACTION READ ONLY')
OUT = os.environ['JAKH_PROFILE_OUT']  # a JSON file outside the checkout
DO_PROFILE = os.environ.get('JAKH_PROFILE_CPROFILE', '1') == '1'

scale = {}
for model in ('project.project', 'account.move', 'account.move.line', 'jakh.project.control.entry', 'jakh.wbs',
              'purchase.order', 'jakh.purchase.request', 'jakh.payment.certificate', 'res.users', 'res.company',
              'ir.ui.menu', 'jakh.approval.request', 'mail.message', 'stock.picking', 'crm.lead'):
    if model in env:
        scale[model] = env[model].sudo().with_context(active_test=False).search_count([])


def user_env(user):
    return api.Environment(cr, user.id, {'allowed_company_ids': user.company_ids.ids, 'lang': 'en_US', 'tz': user.tz or 'Asia/Dubai'})


def measure(fn, n=5):
    fn()  # warm caches for this user
    times, queries = [], []
    for _ in range(n):
        env.invalidate_all()
        start_q = cr.sql_log_count
        start = time.perf_counter()
        fn()
        times.append((time.perf_counter() - start) * 1000)
        queries.append(cr.sql_log_count - start_q)
    return {'median_ms': round(statistics.median(times), 1), 'min_ms': round(min(times), 1), 'queries': max(queries)}


def profile(fn, limit=35):
    env.invalidate_all()
    profiler = cProfile.Profile()
    profiler.enable()
    fn()
    profiler.disable()
    stream = io.StringIO()
    pstats.Stats(profiler, stream=stream).sort_stats('cumulative').print_stats(limit)
    return stream.getvalue()


admin = env.ref('base.user_admin')
targets = [('admin', admin)]
Users = env['res.users'].sudo()
if 'jakh_access_preset_id' in Users._fields:
    from odoo.addons.jakh_core.models.dashboard import ROLE_FAMILIES
    seen = set()
    for user in Users.search([('jakh_access_preset_id', '!=', False), ('share', '=', False)], order='id'):
        family = ROLE_FAMILIES.get(user.jakh_access_preset_id.code)
        if family and family not in seen:
            seen.add(family)
            targets.append((family, user))

results = {'scale': scale, 'users': {}, 'profiles': {}}
for label, user in targets:
    uenv = user_env(user)
    calls = {
        'dashboard_get_data': lambda: uenv['jakh.dashboard'].get_data(),
        'report_catalogue': lambda: uenv['jakh.report.catalogue'].get_catalogue(),
        'approvals_inbox': lambda: uenv['jakh.approval.inbox'].get_inbox(),
        'load_menus': lambda: uenv['ir.ui.menu'].load_menus(False),
        'global_search': lambda: uenv['jakh.global.search'].jakh_search('tower'),
    }
    row = {}
    for name, fn in calls.items():
        try:
            row[name] = measure(fn)
        except Exception as error:  # access refusals for limited roles are expected
            row[name] = {'error': type(error).__name__}
            cr.rollback()
            cr.execute('SET TRANSACTION READ ONLY')
    results['users'][label] = row
    print('PROFILE_ROW', label, json.dumps(row), flush=True)

if DO_PROFILE:
    aenv = user_env(admin)
    results['profiles']['admin_get_data'] = profile(lambda: aenv['jakh.dashboard'].get_data())
    results['profiles']['admin_catalogue'] = profile(lambda: aenv['jakh.report.catalogue'].get_catalogue())
    results['profiles']['admin_inbox'] = profile(lambda: aenv['jakh.approval.inbox'].get_inbox())

cr.rollback()
with open(OUT, 'w') as stream:
    json.dump(results, stream, indent=2)
print('PROFILE_DONE', OUT, flush=True)
