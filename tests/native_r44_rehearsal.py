"""Native rehearsal of R44's database steps on a NEW synthetic cluster (never live or retained data).

Manual tool, not part of the portable suite. It needs a fresh cluster from scripts/native_staging.py whose
database was installed with the LIVE R43 addons (a detached worktree of 213a396), plus this tree's R44 addons
for the upgrade. Steps, in order:

  seed        on the R43 code, the public demo built the way the live one was: the sales demo seed (company
              "Sandstone Contracting LLC" with a year of history, one View-as account per designation named
              after its fictional person), its expansion, showcase and seven readiness phases (R31's report
              coverage fails on a fresh seed, known since R40), R39/R40's company names (company 1 "Sandstone
              Fit-Out LLC") and R40's portal grants. Then what the live data has that R44 changes: the five
              View-as accounts View as made or refreshed while the administrator worked in company 1 ("Demo ·
              <designation>", companies Sandstone Contracting LLC and Sandstone Fit-Out LLC, default company
              Sandstone Fit-Out LLC), a purchase order line still described "[SHOW-W01] ...", R42's upgrade
              step (task labels in both languages), and R43's demo phase (named colleagues take the
              assignments, purchase VAT, supplier name, codes, calendar).
  survey      read-only, on the R43 code: every designation's View-as account and its dashboard as View as opens
              it today (the "before" of the hand-over table).
  upgrade     R44's recipe around the module upgrade the release runs (-u <every release addon> --i18n-overwrite
              with the R44 addons): R42's task-label comparison over the inherited strict business values,
              Studio fields and views, users, native audit stamps and every internal user's menu scope.
  acceptance  the full composed acceptance R31..R44 exactly as the R44 controller composes it, with only the
              image paths and the canonical package name mapped to this laptop.
  demo        as the controller runs it (tool verification mapped to this tree): R43's demo phase replayed
              (finds itself, changes nothing) and verified, then R44's demo phase with commit and its read-only
              verification (every View-as dashboard in English and Arabic, every portal persona) with its replay,
              then every other R44 feature's demo phase and verification in the controller's order.

Example (from the JAKH-ERP folder):
  .venv/bin/python -B wt-r44-dash/tests/native_r44_rehearsal.py --config wt-r44-base/work/v1/customer-a.conf \
    --engine engine-source/odoo-20.0.post20261012 --before wt-r44-base/addons --after wt-r44-dash/addons \
    --out <scratch>/r44-rehearsal.json seed survey upgrade acceptance demo
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
_spec = importlib.util.spec_from_file_location('native_r42_rehearsal', ROOT / 'tests/native_r42_rehearsal.py')
R42_TOOL = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R42_TOOL)
options, native_sql = R42_TOOL.options, R42_TOOL.native_sql

# The public demo as the live one was built, one phase per process like the release CLI (each phase requires
# an exclusive database). Every phase finds its own record when it ran before and changes nothing.
SEED_HEAD = r'''
import json, sys
from odoo import Command, api
sys.path.insert(0, SCRIPTS)
admin = env.ref('base.user_admin')
manifest = json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest') or '{}')
normal = api.Environment(env.cr, admin.id, {'allowed_company_ids': [manifest.get('company_id')], 'lang': 'en_US', 'tz': 'Asia/Dubai'})
'''
SEED_STEPS = (
    ('seed_sales_demo', r'''
admin.write({'group_ids': [Command.link(env.ref('jakh_core.group_platform_owner').id)], 'tz': 'Asia/Dubai'})
env.cr.commit()
import seed_sales_demo
manifest = seed_sales_demo.run(env, commit=True)
result = {'company_id': manifest['company_id'], 'jobs': len(manifest['jobs']), 'records': manifest['records']}
'''),
    ('expand_sales_demo', "import expand_sales_demo\nresult = bool(expand_sales_demo.run(normal, commit=True))\n"),
    ('complete_demo_showcase', "import complete_demo_showcase\nresult = bool(complete_demo_showcase.run(normal))\nenv.cr.commit()\n"),
) + tuple(('readiness.' + name, "import extend_demo_readiness as readiness\nresult = bool(readiness.%s(normal, commit=True))\n" % name)
          for name in ('run', 'run_portals', 'run_presentations', 'run_supporting', 'run_finance', 'run_operations', 'run_reviews')) + (
    ('report_coverage', r'''
import complete_demo_report_coverage as coverage
try:
    result = bool(coverage.run(normal, commit=True))
except Exception as error:  # known since R40: duplicate equipment serial GN-024 on a fresh seed
    env.cr.rollback()
    result = 'failed as known since R40: %s' % str(error)[:160]
'''),
    ('company_names', "import demo_company_names as names\nresult = bool(names.run(normal, commit=True))\n"),
    ('portal_grants', "import demo_portal_grants as grants\nresult = bool(grants.run(normal, commit=True))\n"),
)


AS_LIVE = r'''
import json
from odoo import Command
from odoo.tools import SQL
manifest = json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest'))
sales = env['res.company'].browse(manifest['company_id'])
main = env.ref('base.main_company')
# The five View-as accounts View as refreshed from company 1 (live, 18 November 2026): named after their designation,
# both companies, default company Sandstone Fit-Out LLC.
refreshed = {}
admin = env.ref('base.user_admin')
for code in ('project_manager', 'plant_manager', 'fleet_coordinator', 'maintenance_technician', 'workshop_supervisor'):
    user = env['res.users'].sudo().with_context(active_test=False).search([('login', '=', 'view-as.' + code)])
    if not user:
        # The later plant designations had no seeded account: View as made them, from Sandstone Fit-Out LLC.
        preset = env['jakh.access.preset'].sudo().search([('code', '=', code)])
        user = env['jakh.view.as'].with_user(admin).with_company(main)._demonstration_user(preset)
        refreshed[code] = [user.login, user.name, user.company_id.name, user.company_ids.mapped('name')]
        continue
    user.write({'name': 'Demo · ' + user.jakh_access_preset_id.name, 'company_ids': [Command.set([sales.id, main.id])]})
    env.flush_all()
    env.cr.execute(SQL('UPDATE res_users SET company_id = %s WHERE id = %s', main.id, user.id))
    refreshed[code] = user.login
env.invalidate_all()
# The glazing order line description as the live P00057 still shows it.
line = env['purchase.order.line'].sudo().search([('company_id', '=', sales.id), ('product_id.default_code', '=like', 'SHOW-%')], limit=1)
if not line:
    line = env['purchase.order.line'].sudo().search([('company_id', '=', sales.id), ('display_type', '=', False)], limit=1)
if not line.name.startswith('[SHOW-'):
    env.cr.execute(SQL('UPDATE purchase_order_line SET name = %s WHERE id = %s', '[SHOW-W01] ' + line.name, line.id))
# What R42's upgrade step did on the live data: every default task label and stage in both languages (a database
# installed directly at R43's code never ran that step).
from odoo.addons.jakh_core.models.project_language import fill_all
fill_all(env)
env.cr.commit()
print('AS_LIVE_JSON:' + json.dumps({'refreshed_personas': refreshed, 'show_line': [line.order_id.name, line.id]}, sort_keys=True, default=str))
'''

# R43's demo phase as it ran on the live data (named colleagues, purchase VAT, supplier, codes, calendar), in a process of
# its own like the release.
R43_PHASE = r'''
import json, sys
from odoo import api
sys.path.insert(0, SCRIPTS)
import demo_walkthrough_fixes as fixes
manifest = json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest'))
normal = api.Environment(env.cr, env.ref('base.user_admin').id, {'allowed_company_ids': [manifest['company_id']], 'lang': 'en_US'})
r43 = fixes.run(normal, commit=True)
print('R43_PHASE_JSON:' + json.dumps({'staff': r43['staff'], 'assignments_moved': r43['assignments_moved'], 'purchase_vat': r43['purchase_vat'],
      'calendar': r43['calendar'], 'already_present': r43.get('already_present', False)}, sort_keys=True, default=str))
'''

# Read-only on either code: every designation's View-as account, as View as opens it, and its dashboard.
SURVEY = r'''
import json, sys
from odoo import api
sys.path.insert(0, SCRIPTS)
import demo_view_as_dashboards as phase
params = env['ir.config_parameter'].sudo()
admin = env.ref('base.user_admin')
out = {}
for preset in env['jakh.access.preset'].sudo().search([('available', '=', True)], order='code'):
    target = env['jakh.view.as'].with_user(admin)._prepared_user(preset)
    if not target:
        out[preset.code] = {'account': False}
        continue
    row = {'account': target.login, 'name': target.name, 'company': target.company_id.name}
    for lang in ('en_US', 'ar_001'):
        env.invalidate_all()
        try:
            with env.cr.savepoint():
                data = env['jakh.dashboard'].with_user(target).with_context(lang=lang, allowed_company_ids=[target.company_id.id], tz='Asia/Dubai').get_data()
        except Exception as error:
            row[lang] = {'error': '%s: %s' % (type(error).__name__, str(error).splitlines()[0][:120])}
            continue
        centre = data['role_centre'] or {}
        row[lang] = dict(phase.figures(data), zero_kpis=[kpi['label'] for kpi in centre.get('kpis') or [] if not kpi.get('value')])
    out[preset.code] = row
env.cr.rollback()
print('SURVEY_JSON:' + json.dumps(out, sort_keys=True, ensure_ascii=False, default=str))
'''

_RECIPE = []


def recipe():
    """The R44 controller, configured once per process (configure() composes the inherited recipe in place)."""
    import update_public_view_as_dashboards as r44
    if not _RECIPE:
        r44.configure()
        _RECIPE.append(r44)
    return _RECIPE[0]


def shell(args, addons, code, marker):
    return R42_TOOL.shell(args, addons, code, marker)


def scripts_of(addons):
    return repr(str(Path(addons).parent / 'scripts'))


def manifests(args):
    """The image's runtime and tool manifests for this tree: R44's overlay on R43's on R42's on R40's runtime."""
    r44 = recipe()
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    runtime, tools = args.out.with_name('r44-runtime-manifest.json'), args.out.with_name('r44-tool-manifest.json')
    R43, R42, R41 = r44.R43, r44.R43.R42, r44.R43.R42.R41
    runtime.write_text(json.dumps({'files': [{'path': p} for p in r44.FILES], 'sourceOverlays': [
        {'release': R41.PARENT_RELEASE, 'source_commit': R41.PARENT_SOURCE, 'files': []},
        {'release': R42.RELEASE, 'source_commit': R43.PARENT_SOURCE, 'parent_image_id': R42.PARENT_IMAGE, 'files': [{'path': p} for p in R42.FILES]},
        {'release': R43.RELEASE, 'source_commit': r44.PARENT_SOURCE, 'parent_image_id': R43.PARENT_IMAGE, 'files': [{'path': p} for p in R43.FILES]},
        {'release': r44.RELEASE, 'source_commit': head, 'parent_image_id': r44.PARENT_IMAGE, 'files': [{'path': p} for p in r44.FILES]}]}))
    files = {}
    for name in r44.U().TOOL_FILES:
        raw = (ROOT / name).read_bytes()
        files[name] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    tools.write_text(json.dumps({'schema': 1, 'source_commit': head, 'files': files}))
    return runtime, tools


def mapped(code, args):
    runtime, tools = args.out.with_name('r44-runtime-manifest.json'), args.out.with_name('r44-tool-manifest.json')
    return (code.replace('from jakh_erp', 'from odoo').replace('/opt/jakh-runtime/runtime-manifest.json', str(runtime))
            .replace('/opt/jakh/scripts/tool-overlay-manifest.json', str(tools))
            .replace("'/opt/jakh/scripts'", repr(str(ROOT / 'scripts'))).replace("Path('/opt/jakh')", 'Path(%r)' % str(ROOT))
            .replace('/opt/jakh-runtime/addons', str(args.after)))


def close_tool_connection(Up):
    """Close this tool's own connection: the demo phase requires an exclusive database, as on the VM."""
    for cell in Up.R.sql.__closure__ or ():
        if hasattr(cell.cell_contents, 'close') and hasattr(cell.cell_contents, 'autocommit'):
            cell.cell_contents.close()


def upgrade(args, report):
    r44 = recipe()
    Up = r44.U()
    R42 = r44.R43.R42
    original = dict(R42._BUSINESS)
    Up.R.sql = native_sql(args)
    db, user = args.database, 'native'
    columns = Up.P.business_columns(db, user)
    before = Up.P.business_hashes(db, user, columns)
    scalar, audit = Up.P.scalar_state(db, user), Up.P.audit_state(db, user)
    observed = shell(args, args.before, mapped(Up.MENU_SNAPSHOT, args), 'MENU_SCOPE_JSON:')
    canonical_code = mapped(Up.canonical_menu_snapshot_code(), args)
    visible_before = shell(args, args.before, canonical_code, 'MENU_SCOPE_JSON:')
    probe = shell(args, args.before, canonical_code, 'MENU_INDEX_PROBE_JSON:')
    start = Up.R.sql(db, user, "SELECT timezone('UTC',clock_timestamp())::text")
    env = dict(os.environ, PYTHONPATH=str(args.engine), PYTHONDONTWRITEBYTECODE='1')
    log = args.out.with_name('r44-upgrade.log')
    with log.open('w') as stream:
        subprocess.run([sys.executable, '-m', 'odoo', '-c', str(args.config), '-d', db, '--no-http', '--max-cron-threads', '0',
                        '--addons-path', '%s,%s' % (args.engine / 'odoo/addons', args.after),
                        '-u', ','.join(Up.VERSIONS), '--stop-after-init', '--i18n-overwrite'],
                       check=True, cwd=args.engine, env=env, stdout=stream, stderr=subprocess.STDOUT)
    end = Up.R.sql(db, user, "SELECT timezone('UTC',clock_timestamp())::text")
    audit_summary = Up.P.verify_audit(audit, Up.P.audit_state(db, user), start, end)
    if Up.P.business_hashes(db, user, columns) != before:
        raise RuntimeError('Original business values or custom fields changed')
    Up.P.check_scalar(scalar, Up.P.scalar_state(db, user))
    visible_after = shell(args, args.after, mapped(Up.MENU_SNAPSHOT, args), 'MENU_SCOPE_JSON:')
    recovered = Up.compare_menu_scopes(observed, visible_before, visible_after, probe)
    forms = shell(args, args.after, mapped(Up.FORM_CHECK, args), 'FORM_NAV_JSON:')
    close_tool_connection(Up)
    report['upgrade'] = {
        'addons': sorted(Up.VERSIONS), 'i18n_overwrite': True, 'log_errors': log.read_text().count(' ERROR '),
        'task_label_check': R42.TASK_LABELS[db], 'business_values_unchanged': True, 'strict_wrappers': [Up.P.business_columns.__module__],
        'studio_and_users_unchanged': True, 'native_audit': audit_summary, 'internal_users_menus_preserved': len(visible_before),
        'recovered_shortcuts': recovered, 'forms': forms, 'unchanged_business_tables': len(before), 'original_wrapper_tables': len(original)}


def acceptance(args, report):
    r44 = recipe()
    Up = r44.U()
    manifests(args)
    code = mapped(Up.AFTER_UPGRADE_CHECK, args)
    report['acceptance'] = shell(args, args.after, code, 'ERP_REVIEW_JSON:')
    report['acceptance_parts'] = sorted(set(part.split('_ACCEPTANCE_JSON')[0].rsplit("'", 1)[-1]
                                            for part in code.split("print('")[1:] if '_ACCEPTANCE_JSON' in part.split(':')[0]))
    report['acceptance_checks'] = r44.require_acceptance({'acceptance': report['acceptance']}, Up.VERSIONS)


def demo(args, report):
    r44 = recipe()
    manifests(args)

    def phase(module, marker, statement):
        return shell(args, args.after, mapped(r44.phase_code(module, statement), args), marker)
    replayed = phase('demo_walkthrough_fixes', 'WALKTHROUGH_FIXES_JSON:', '''
r=fixes.run(normal,commit=True)
print('WALKTHROUGH_FIXES_JSON:'+json.dumps(r,sort_keys=True,default=str))
''')
    replay_verified = phase('demo_walkthrough_fixes', 'WALKTHROUGH_FIXES_VERIFIED_JSON:', '''
print('WALKTHROUGH_FIXES_VERIFIED_JSON:'+json.dumps(fixes.verify(normal),sort_keys=True,default=str))
env.cr.rollback()
''')
    applied = phase('demo_view_as_dashboards', 'VIEW_AS_DASHBOARDS_JSON:', '''
r=fixes.run(normal,commit=True)
print('VIEW_AS_DASHBOARDS_JSON:'+json.dumps(r,sort_keys=True,default=str))
''')
    verified = phase('demo_view_as_dashboards', 'VIEW_AS_DASHBOARDS_VERIFIED_JSON:', '''
print('VIEW_AS_DASHBOARDS_VERIFIED_JSON:'+json.dumps(fixes.verify(normal),sort_keys=True,default=str))
env.cr.rollback()
''')
    report['demo'] = {'r43_replay': replayed, 'r43_replay_verified': replay_verified, 'applied': applied, 'verified': verified}
    # Every other R44 feature's demo phase, in the controller's order: run with commit, then its read-only verification.
    report['features'] = {}
    for feature in r44.FEATURES:
        if feature not in r44.FEATURE_TOOLS:
            continue
        module, marker = Path(r44.FEATURE_TOOLS[feature]).stem, 'R44_' + feature.upper()
        done = phase(module, marker + '_JSON:', '''
r=fixes.run(normal,commit=True)
print('%s_JSON:'+json.dumps(r,sort_keys=True,default=str))
''' % marker)
        checked = phase(module, marker + '_VERIFIED_JSON:', '''
print('%s_VERIFIED_JSON:'+json.dumps(fixes.verify(normal),sort_keys=True,default=str))
env.cr.rollback()
''' % marker)
        report['features'][feature] = {'applied': done, 'verified': checked}
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True, default=str) + '\n')
        r44.require_feature_phase(feature, done, checked)   # the controller's own conditions
        print('demo feature %s: verified' % feature, flush=True)
    # After the last phase, every R44 phase verified again, read-only, as the controller does.
    report['final_verification'] = {}
    for name, module, marker in r44.final_phases():
        checked = phase(module, marker + '_FINAL_JSON:', r44.final_statement(marker))
        report['final_verification'][name] = checked
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True, default=str) + '\n')
        r44.require_final(name, checked)
        print('final verification %s: ok' % name, flush=True)
    report['survey_after'] = shell(args, args.after, SURVEY.replace('SCRIPTS', repr(str(ROOT / 'scripts'))), 'SURVEY_JSON:')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--database', default='jakh_staging_a')
    parser.add_argument('--engine', type=Path, required=True)
    parser.add_argument('--before', type=Path, required=True, help='addons of the live R43 source')
    parser.add_argument('--after', type=Path, required=True, help='addons of this R44 tree')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('steps', nargs='+', choices=('seed', 'survey', 'upgrade', 'acceptance', 'demo'))
    args = parser.parse_args()
    for name in ('config', 'engine', 'before', 'after'):
        setattr(args, name, getattr(args, name).resolve(strict=True))
    if 'jakh-isolated-native-staging-v1' not in (args.config.parent / 'staging.json').read_text():
        raise SystemExit('Use a new synthetic cluster from scripts/native_staging.py only')
    report = json.loads(args.out.read_text()) if args.out.exists() else {}
    report['run_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    before_scripts = scripts_of(args.before)
    for step in args.steps:
        if step == 'seed':
            report.setdefault('seed', {})
            for name, code in SEED_STEPS:
                if name in report['seed'] and name != 'report_coverage':
                    continue
                program = (SEED_HEAD + code).replace('SCRIPTS', before_scripts) + "print('SEED_JSON:'+json.dumps(result,default=str))\n"
                report['seed'][name] = shell(args, args.before, program, 'SEED_JSON:')
                args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True, default=str) + '\n')
                print('seed %s: %s' % (name, report['seed'][name]), flush=True)
            report['as_live'] = shell(args, args.before, AS_LIVE.replace('SCRIPTS', before_scripts), 'AS_LIVE_JSON:')
            report['r43_phase'] = shell(args, args.before, R43_PHASE.replace('SCRIPTS', before_scripts), 'R43_PHASE_JSON:')
        elif step == 'survey':
            # The survey helper is R44's (read-only figures); View as itself is the R43 code here.
            report['survey_before'] = shell(args, args.before, SURVEY.replace('SCRIPTS', repr(str(ROOT / 'scripts'))), 'SURVEY_JSON:')
        elif step == 'upgrade':
            upgrade(args, report)
        elif step == 'acceptance':
            acceptance(args, report)
        else:
            demo(args, report)
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True, default=str) + '\n')
        print('%s: done' % step, flush=True)


if __name__ == '__main__':
    main()
