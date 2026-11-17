"""Native rehearsal of R42's database steps on a NEW synthetic cluster (never live or retained data).

Manual tool, not part of the portable suite. It needs a fresh cluster from scripts/native_staging.py whose
database was installed with the LIVE R41 addons (a detached worktree of 6407632), plus this tree's R42
addons for the upgrade. Steps, in order:

  seed        on the R41 code: projects as the live demo has them (task label stored in English only, one
              created in Arabic, one typed label, one archived), default and typed stages, a WBS with a
              month-end cost history, a confirmed purchase order and an opportunity.
  upgrade     R42's own preservation wrappers over the inherited strict checks (business values with the
              narrow task-label exception, Studio fields and views, users, native audit stamps, menu scopes
              of every internal user) around the module upgrade the release runs: -u <every release addon>
              --i18n-overwrite with the R42 addons. Also records what the unchanged strict comparison would
              have said (it must refuse: that is the reason for the exception).
  acceptance  the full composed acceptance R31..R42 exactly as the R42 controller composes it, with only
              the image paths and the canonical package name mapped to this laptop.

Example (from the JAKH-ERP folder):
  .venv/bin/python -B wt-r42-fixes/tests/native_r42_rehearsal.py --config wt-r42-base/work/u1/customer-a.conf \
    --engine engine-source/odoo-20.0.post20261012 --before wt-r42-base/addons --after wt-r42-fixes/addons \
    --out <scratch>/r42-rehearsal.json seed upgrade acceptance
"""
import argparse
import configparser
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))

SEED = r'''
import json
from datetime import date, datetime
env['res.lang']._activate_lang('ar_001')
# The live demo is marked as a demonstration database (R35 checks it).
env['ir.config_parameter'].sudo().set_bool('jakh_branding.demonstration_database',True)
admin=env.ref('base.user_admin');admin.lang='en_US'
company=env.company.id
P=env['project.project'].with_context(lang='en_US')
english=P.create({'name':'Crescent Tower — 20-floor glazing walkthrough','company_id':company})
arabic=env['project.project'].with_context(lang='ar_001').create({'name':'برج الهلال — جولة الواجهات','company_id':company})
typed=P.create({'name':'Typed label project','label_tasks':'Activities','company_id':company})
archived=P.create({'name':'Archived default label','company_id':company});archived.active=False
env['project.task.type'].with_context(lang='en_US').create({'name':'Snagging','project_ids':[(4,english.id)]})
env['project.task.type'].with_context(lang='en_US').create({'name':'To plan','project_ids':[(4,typed.id)]})
from odoo.tests.common import new_test_user
manager=new_test_user(env,login='r42.synthetic.manager',groups='jakh_core.group_manager',context={'no_reset_password':True})
wbs=env['jakh.wbs'].with_user(manager).create({'name':'Frame','code':'R42-01','project_id':english.id,'budget_amount':1000})
wbs.with_user(manager).action_release()
snapshot=env['jakh.cost.snapshot'].with_user(manager)._take(english,date(2026,10,31))
partner=env['res.partner'].create({'name':'R42 synthetic supplier'})
product=env['product.product'].create({'name':'R42 glazing unit','purchase_ok':True})
order=env['purchase.order'].create({'partner_id':partner.id,'order_line':[(0,0,{'product_id':product.id,'product_qty':2,'price_unit':100,'date_planned':datetime(2026,11,23,8,0)})]})
order.button_confirm()
env['crm.lead'].create({'name':'R42 synthetic opportunity','type':'opportunity'})
env.cr.commit()
projects=env['project.project'].with_context(active_test=False).search([])
print('SEED_JSON:'+json.dumps({'english_date_format':env['res.lang']._get_data(code='en_US').date_format,
 'labels':{p.name:p._get_stored_translations('label_tasks') for p in projects},
 'stages':{s.id:s._get_stored_translations('name') for s in env['project.task.type'].with_context(active_test=False).search([])},
 'snapshot_period':str(snapshot.period),'order':[order.name,order.state,str(order.date_planned)]},ensure_ascii=False,sort_keys=True))
'''

# For a database seeded before the marker was part of SEED (17 November 2026, first run).
MARKER = r'''
import json
env['ir.config_parameter'].sudo().set_bool('jakh_branding.demonstration_database',True)
env.cr.commit()
print('MARKER_JSON:'+json.dumps({'demonstration_database':env['ir.config_parameter'].sudo().get_bool('jakh_branding.demonstration_database')}))
'''


def options(config):
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(config)
    return parser['options']


def shell(args, addons, code, marker):
    """Run code in the native shell (as the release CLI does), returning the JSON after ``marker``."""
    env = dict(os.environ, PYTHONPATH=str(args.engine), PYTHONDONTWRITEBYTECODE='1')
    result = subprocess.run([sys.executable, '-m', 'odoo', 'shell', '-c', str(args.config), '-d', args.database, '--no-http',
                             '--max-cron-threads', '0', '--log-level', 'warn',
                             '--addons-path', '%s,%s' % (args.engine / 'odoo/addons', addons)],
                            input=code, text=True, capture_output=True, cwd=args.engine, env=env)
    lines = [line for line in result.stdout.splitlines() if line.startswith(marker)]
    if result.returncode or not lines:
        raise RuntimeError('native shell failed (%s): %s' % (marker, (result.stderr or result.stdout)[-4000:]))
    return json.loads(lines[-1][len(marker):])


def native_sql(args):
    """Stand-in for the release's R.sql (psql -XqAt in the database container): same text answers."""
    import psycopg2
    import psycopg2.extras
    o = options(args.config)
    connection = psycopg2.connect(host=o['db_host'], port=int(o['db_port']), user=o['db_user'],
                                  password=o['db_password'], dbname=args.database)
    connection.autocommit = True
    psycopg2.extras.register_default_json(connection, loads=lambda text: text)
    psycopg2.extras.register_default_jsonb(connection, loads=lambda text: text)

    def sql(_db, _user, query):
        with connection.cursor() as cursor:
            cursor.execute(query)
            rows = cursor.fetchall() if cursor.description else []
        return '\n'.join('|'.join('' if value is None else str(value) for value in row) for row in rows)
    return sql


def mapped(code, args):
    runtime, tools = args.out.with_name('r42-runtime-manifest.json'), args.out.with_name('r42-tool-manifest.json')
    return (code.replace('from jakh_erp', 'from odoo').replace('/opt/jakh-runtime/runtime-manifest.json', str(runtime))
            .replace('/opt/jakh/scripts/tool-overlay-manifest.json', str(tools))
            .replace('/opt/jakh-runtime/addons', str(args.after)))


def upgrade(args, report):
    import update_public_ui_fixes as r42
    r42.configure()
    Up = r42.U()
    original = dict(r42._BUSINESS)
    Up.R.sql = native_sql(args)
    db, user = args.database, 'native'
    # Every check upgrade_checked makes before the upgrade, R42's wrappers included.
    columns = Up.P.business_columns(db, user)
    strict_columns = original['columns'](db, user)
    before = Up.P.business_hashes(db, user, columns)
    strict_before = original['hashes'](db, user, strict_columns)
    scalar, audit = Up.P.scalar_state(db, user), Up.P.audit_state(db, user)
    observed = shell(args, args.before, mapped(Up.MENU_SNAPSHOT, args), 'MENU_SCOPE_JSON:')
    canonical_code = mapped(Up.canonical_menu_snapshot_code(), args)
    visible_before = shell(args, args.before, canonical_code, 'MENU_SCOPE_JSON:')
    probe = shell(args, args.before, canonical_code, 'MENU_INDEX_PROBE_JSON:')
    start = Up.R.sql(db, user, "SELECT timezone('UTC',clock_timestamp())::text")
    env = dict(os.environ, PYTHONPATH=str(args.engine), PYTHONDONTWRITEBYTECODE='1')
    log = args.out.with_name('r42-upgrade.log')
    with log.open('w') as stream:
        subprocess.run([sys.executable, '-m', 'odoo', '-c', str(args.config), '-d', db, '--no-http', '--max-cron-threads', '0',
                        '--addons-path', '%s,%s' % (args.engine / 'odoo/addons', args.after),
                        '-u', ','.join(Up.VERSIONS), '--stop-after-init', '--i18n-overwrite'],
                       check=True, cwd=args.engine, env=env, stdout=stream, stderr=subprocess.STDOUT)
    end = Up.R.sql(db, user, "SELECT timezone('UTC',clock_timestamp())::text")
    audit_summary = Up.P.verify_audit(audit, Up.P.audit_state(db, user), start, end)
    after = Up.P.business_hashes(db, user, columns)
    if after != before:
        raise RuntimeError('Original business values or custom fields changed')
    Up.P.check_scalar(scalar, Up.P.scalar_state(db, user))
    strict_after = original['hashes'](db, user, strict_columns)
    visible_after = shell(args, args.after, mapped(Up.MENU_SNAPSHOT, args), 'MENU_SCOPE_JSON:')
    recovered = Up.compare_menu_scopes(observed, visible_before, visible_after, probe)
    forms = shell(args, args.after, mapped(Up.FORM_CHECK, args), 'FORM_NAV_JSON:')
    report['upgrade'] = {
        'addons': sorted(Up.VERSIONS), 'i18n_overwrite': True, 'log_errors': log.read_text().count(' ERROR '),
        'task_label_upgrade': r42.TASK_LABELS[db], 'other_business_values_unchanged': True,
        'strict_comparison_without_exception': {table: strict_before[table] == strict_after[table] for table in strict_before
                                                if strict_before[table] != strict_after[table]} or 'unchanged',
        'studio_and_users_unchanged': True, 'native_audit': audit_summary, 'internal_users_menus_preserved': len(visible_before),
        'recovered_shortcuts': recovered, 'forms': forms}


def acceptance(args, report):
    import update_public_ui_fixes as r42
    r42.configure()
    Up = r42.U()
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    tools = {name: {} for name in Up.TOOL_FILES}
    args.out.with_name('r42-runtime-manifest.json').write_text(json.dumps({'files': [{'path': p} for p in r42.FILES], 'sourceOverlays': [
        {'release': r42.R41.PARENT_RELEASE, 'source_commit': r42.R41.PARENT_SOURCE, 'files': []},
        {'release': r42.RELEASE, 'source_commit': head, 'parent_image_id': r42.PARENT_IMAGE, 'files': [{'path': p} for p in r42.FILES]}]}))
    args.out.with_name('r42-tool-manifest.json').write_text(json.dumps({'schema': 1, 'source_commit': head, 'files': tools}))
    code = mapped(Up.AFTER_UPGRADE_CHECK, args)
    report['acceptance'] = shell(args, args.after, code, 'ERP_REVIEW_JSON:')
    report['acceptance_parts'] = sorted(set(part.split("_ACCEPTANCE_JSON")[0].rsplit("'", 1)[-1]
                                            for part in code.split("print('")[1:] if '_ACCEPTANCE_JSON' in part.split(':')[0]))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--database', default='jakh_staging_a')
    parser.add_argument('--engine', type=Path, required=True)
    parser.add_argument('--before', type=Path, required=True, help='addons of the live R41 source')
    parser.add_argument('--after', type=Path, required=True, help='addons of this R42 tree')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('steps', nargs='+', choices=('seed', 'marker', 'upgrade', 'acceptance'))
    args = parser.parse_args()
    for name in ('config', 'engine', 'before', 'after'):
        setattr(args, name, getattr(args, name).resolve(strict=True))
    if 'jakh-isolated-native-staging-v1' not in (args.config.parent / 'staging.json').read_text():
        raise SystemExit('Use a new synthetic cluster from scripts/native_staging.py only')
    report = json.loads(args.out.read_text()) if args.out.exists() else {}
    report['run_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    for step in args.steps:
        if step == 'marker':
            report['marker'] = shell(args, args.after, MARKER, 'MARKER_JSON:')
        elif step == 'seed':
            report['seed'] = shell(args, args.before, SEED, 'SEED_JSON:')
        elif step == 'upgrade':
            upgrade(args, report)
        else:
            acceptance(args, report)
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + '\n')
        print('%s: done' % step, flush=True)


if __name__ == '__main__':
    main()
