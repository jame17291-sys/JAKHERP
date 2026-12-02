"""Native rehearsal of R43's database steps on a NEW synthetic cluster (never live or retained data).

Manual tool, not part of the portable suite. It needs a fresh cluster from scripts/native_staging.py whose
database was installed with the LIVE R42 addons (a detached worktree of 41b7ccd), plus this tree's R43 addons
for the upgrade. Steps, in order:

  seed        on the R42 code: R42's own seed (projects, labels, stages, a month-end cost history, a confirmed
              purchase order, an opportunity), then what R43 changes as the live demo has it: a tender
              clarification saved with markup, a payment certificate whose invoice is posted and paid, a
              minimal marked sales demo (manifest, platform owner) with a View-as project manager named on a
              project and its task, an unbilled purchase order without VAT from "Gulf Readymix Concrete" for a
              SHOW-W01 window with a midnight expected arrival, a SHOW-WIN WBS line and an open task deadline
              written for 10 November 2026; finally R42's own upgrade step (default task labels and stages in
              both languages), as the live data has it since R42.
  upgrade     R43's recipe around the module upgrade the release runs (-u <every release addon> --i18n-overwrite
              with the R43 addons): R42's task-label comparison over the inherited strict business values,
              Studio fields and views, users, native audit stamps and every internal user's menu scope.
  acceptance  the full composed acceptance R31..R43 exactly as the R43 controller composes it, with only the
              image paths and the canonical package name mapped to this laptop.
  demo        R43's demo phase exactly as the controller runs it (its tool verification mapped to this tree):
              run with commit, then the read-only verification with its replay.

Example (from the JAKH-ERP folder):
  .venv/bin/python -B wt-r43-fixes/tests/native_r43_rehearsal.py --config wt-r43-base/work/u1/customer-a.conf \
    --engine engine-source/odoo-20.0.post20261012 --before wt-r43-base/addons --after wt-r43-fixes/addons \
    --out <scratch>/r43-rehearsal.json seed upgrade acceptance demo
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

SEED = r'''
import json
from datetime import date, datetime
from odoo import Command, fields
from odoo.tests.common import new_test_user
company=env.company
admin=env.ref('base.user_admin')
admin.write({'group_ids':[Command.link(env.ref('jakh_core.group_platform_owner').id)]})
params=env['ir.config_parameter'].sudo()
params.set_bool('jakh_branding.demonstration_database',True)
params.set_str('jakh.sales_demo.manifest',json.dumps({'scenario':'jakh-sales-demo-v3','company_id':company.id,'company':company.name}))
manager=new_test_user(env,login='r43.synthetic.manager',groups='jakh_core.group_manager',context={'no_reset_password':True})
# 1. A tender clarification saved with markup (as the demo seed wrote it).
lead=env['crm.lead'].create({'name':'R43 podium glazing tender','type':'opportunity','jakh_is_tender':True,'jakh_tender_status':'estimating'})
question=env['jakh.tender.clarification'].create({'lead_id':lead.id,'question':'<p>Confirm the air/water-test standard and phased delivery access before final pricing.</p>'})
# 2. A certificate whose invoice is posted and paid.
def account(code,name,kind,reconcile=False):
    return env['account.account'].create({'code':code,'name':name,'account_type':kind,'reconcile':reconcile,'company_ids':[Command.set(company.ids)]})
receivable=account('R43R01','R43 receivables','asset_receivable',True);income=account('R43R02','R43 revenue','income');bank=account('R43R03','R43 bank','asset_cash')
sales=env['account.journal'].create({'name':'R43 sales','code':'R43S','type':'sale','company_id':company.id,'default_account_id':income.id})
cash=env['account.journal'].create({'name':'R43 bank','code':'R43B','type':'bank','company_id':company.id,'default_account_id':bank.id})
method=cash.inbound_payment_method_line_ids.filtered(lambda row:row.code=='manual')[:1];method.payment_account_id=bank
client=env['res.partner'].create({'name':'R43 synthetic employer','property_account_receivable_id':receivable.id})
project=env['project.project'].with_user(manager).create({'name':'R43 certified project','company_id':company.id,'user_id':manager.id})
wbs=env['jakh.wbs'].with_user(manager).create({'name':'R43 works','code':'R43-01','project_id':project.id,'budget_amount':1000});wbs.action_release()
contract=env['jakh.project.contract'].with_user(manager).create({'name':'R43 contract','project_id':project.id,'partner_id':client.id,'journal_id':sales.id,'income_account_id':income.id,
  'line_ids':[Command.create({'name':'R43 scope','code':'R43-BOQ','wbs_id':wbs.id,'quantity':10,'unit_price':100,'uom_id':env.ref('uom.product_uom_unit').id})]})
contract.action_activate()
cert=env['jakh.payment.certificate'].with_user(manager).create({'name':'R43 January certificate','contract_id':contract.id})
cert.action_prepare_lines();cert.line_ids.write({'cumulative_quantity':4});cert.action_submit();cert.action_approve();cert.action_create_invoice()
cert.invoice_id.action_post()
wizard=env['account.payment.register'].with_context(active_model='account.move',active_ids=cert.invoice_id.ids).create({'journal_id':cash.id,'payment_method_line_id':method.id,'payment_date':fields.Date.today()})
wizard._create_payments()
# 3. A minimal marked sales demo: a View-as project manager named on a project and its task.
preset=env.ref('jakh_core.access_preset_project_manager')
setup=env['jakh.access.setup'].with_user(admin).with_context(allowed_company_ids=company.ids).create({'name':'Omar Farouk','login':'view-as.project_manager','email':False,'designation':preset.name,
  'preset_id':preset.id,'project_scope':'company','company_ids':[Command.set(company.ids)],'company_id':company.id,'lang':'en_US','reason':'R43 synthetic View-as account'})
setup.action_preview();setup.action_apply()
persona=setup.target_user_id.sudo();persona.write({'jakh_view_as_demo':True,'name':'Demo · Project Manager'})
marina=env['project.project'].with_context(mail_create_nolog=True).create({'name':'Marina Gate Residences G+4 (synthetic)','company_id':company.id,'user_id':persona.id})
task=env['project.task'].with_context(mail_create_nolog=True).create({'name':'Facade mock-up review','project_id':marina.id,'user_ids':[Command.set(persona.ids)],'date_deadline':datetime(2026,11,12,10,0)})
# 4. An unbilled purchase order without VAT, a concrete supplier delivering windows, SHOW- codes, a midnight arrival.
if not env['account.tax'].search([('company_id','=',company.id),('type_tax_use','=','purchase'),('amount','=',5),('amount_type','=','percent')]):
    env['account.tax'].create({'name':'VAT 5% (R43 synthetic purchase)','amount':5,'amount_type':'percent','type_tax_use':'purchase','company_id':company.id})
vendor=env['res.partner'].create({'name':'Gulf Readymix Concrete','is_company':True,'company_id':company.id,'supplier_rank':1})
window=env['product.product'].create({'name':'W01 double-glazed window — 1200 × 1500 mm','default_code':'SHOW-W01','company_id':company.id,'type':'consu','supplier_taxes_id':[Command.clear()]})
glazing=env['purchase.order'].create({'partner_id':vendor.id,'company_id':company.id,'order_line':[Command.create({'product_id':window.id,'name':'W01 windows','product_qty':7,'price_unit':1200,'tax_ids':[Command.clear()],'date_planned':datetime(2026,11,14,0,0)})]})
glazing.button_confirm()
show=env['jakh.wbs'].create({'name':'Façade / W01 windows','code':'SHOW-WIN','project_id':marina.id})
# 5. What R42's upgrade step did on the live data (13 of 13 labels): every default task label and stage in both languages.
from odoo.addons.jakh_core.models.project_language import fill_all
fill_all(env)
env.cr.commit()
print('SEED_JSON:'+json.dumps({'question':question.question,'certificate':[cert.state,cert.invoice_id.state,cert.invoice_id.payment_state],
 'persona':[persona.login,persona.name],'project_manager':marina.user_id.name,'task_deadline':str(task.date_deadline),
 'glazing':[glazing.name,glazing.amount_untaxed,glazing.amount_total,str(glazing.order_line.date_planned)],'wbs':show.code},ensure_ascii=False,sort_keys=True))
'''


_RECIPE = []


def recipe():
    """The R43 controller, configured once per process (configure() composes the inherited recipe in place)."""
    import update_public_walkthrough_fixes as r43
    if not _RECIPE:
        r43.configure()
        _RECIPE.append(r43)
    return _RECIPE[0]


def shell(args, addons, code, marker):
    return R42_TOOL.shell(args, addons, code, marker)


def manifests(args):
    """The image's runtime and tool manifests for this tree: R43's overlay on R42's on R40's runtime."""
    import update_public_walkthrough_fixes as r43
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    runtime, tools = args.out.with_name('r43-runtime-manifest.json'), args.out.with_name('r43-tool-manifest.json')
    R42, R41 = r43.R42, r43.R42.R41
    runtime.write_text(json.dumps({'files': [{'path': p} for p in r43.FILES], 'sourceOverlays': [
        {'release': R41.PARENT_RELEASE, 'source_commit': R41.PARENT_SOURCE, 'files': []},
        {'release': R42.RELEASE, 'source_commit': r43.PARENT_SOURCE, 'parent_image_id': R42.PARENT_IMAGE, 'files': [{'path': p} for p in R42.FILES]},
        {'release': r43.RELEASE, 'source_commit': head, 'parent_image_id': r43.PARENT_IMAGE, 'files': [{'path': p} for p in r43.FILES]}]}))
    files = {}
    for name in r43.U().TOOL_FILES:
        raw = (ROOT / name).read_bytes()
        files[name] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    tools.write_text(json.dumps({'schema': 1, 'source_commit': head, 'files': files}))
    return runtime, tools


def mapped(code, args):
    runtime, tools = args.out.with_name('r43-runtime-manifest.json'), args.out.with_name('r43-tool-manifest.json')
    return (code.replace('from jakh_erp', 'from odoo').replace('/opt/jakh-runtime/runtime-manifest.json', str(runtime))
            .replace('/opt/jakh/scripts/tool-overlay-manifest.json', str(tools))
            .replace("'/opt/jakh/scripts'", repr(str(ROOT / 'scripts'))).replace("Path('/opt/jakh')", 'Path(%r)' % str(ROOT))
            .replace('/opt/jakh-runtime/addons', str(args.after)))


def upgrade(args, report):
    r43 = recipe()
    Up = r43.U()
    R42 = r43.R42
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
    clarification = Up.R.sql(db, user, 'SELECT question FROM jakh_tender_clarification ORDER BY id DESC LIMIT 1')
    start = Up.R.sql(db, user, "SELECT timezone('UTC',clock_timestamp())::text")
    env = dict(os.environ, PYTHONPATH=str(args.engine), PYTHONDONTWRITEBYTECODE='1')
    log = args.out.with_name('r43-upgrade.log')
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
    clarification_after = Up.R.sql(db, user, 'SELECT question FROM jakh_tender_clarification ORDER BY id DESC LIMIT 1')
    # Close this tool's own connection: the demo phase requires an exclusive database, as on the VM.
    for cell in Up.R.sql.__closure__ or ():
        if hasattr(cell.cell_contents, 'close') and hasattr(cell.cell_contents, 'autocommit'):
            cell.cell_contents.close()
    report['upgrade'] = {
        'addons': sorted(Up.VERSIONS), 'i18n_overwrite': True, 'log_errors': log.read_text().count(' ERROR '),
        'task_label_check': R42.TASK_LABELS[db], 'business_values_unchanged': True, 'strict_wrappers': [Up.P.business_columns.__module__],
        'studio_and_users_unchanged': True, 'native_audit': audit_summary, 'internal_users_menus_preserved': len(visible_before),
        'recovered_shortcuts': recovered, 'forms': forms,
        'clarification': {'before': clarification, 'after': clarification_after},
        'unchanged_business_tables': len(before), 'original_wrapper_tables': len(original)}


def acceptance(args, report):
    r43 = recipe()
    Up = r43.U()
    manifests(args)
    code = mapped(Up.AFTER_UPGRADE_CHECK, args)
    report['acceptance'] = shell(args, args.after, code, 'ERP_REVIEW_JSON:')
    report['acceptance_parts'] = sorted(set(part.split('_ACCEPTANCE_JSON')[0].rsplit("'", 1)[-1]
                                            for part in code.split("print('")[1:] if '_ACCEPTANCE_JSON' in part.split(':')[0]))
    report['acceptance_checks'] = r43.require_acceptance({'acceptance': report['acceptance']}, Up.VERSIONS)


def demo(args, report):
    r43 = recipe()
    manifests(args)
    applied = shell(args, args.after, mapped(r43.fixes_code('''
r=fixes.run(normal,commit=True)
print('WALKTHROUGH_FIXES_JSON:'+json.dumps(r,sort_keys=True,default=str))
'''), args), 'WALKTHROUGH_FIXES_JSON:')
    verified = shell(args, args.after, mapped(r43.fixes_code('''
print('WALKTHROUGH_FIXES_VERIFIED_JSON:'+json.dumps(fixes.verify(normal),sort_keys=True,default=str))
env.cr.rollback()
'''), args), 'WALKTHROUGH_FIXES_VERIFIED_JSON:')
    after = shell(args, args.after, r'''
import json
from odoo import fields
marina=env['project.project'].search([('name','=','Marina Gate Residences G+4 (synthetic)')])
task=marina.task_ids[:1]
order=env['purchase.order'].search([('partner_id.name','=','Gulf Building Supplies Trading')],limit=1)
local=fields.Datetime.context_timestamp(env['res.users'].with_context(tz='Asia/Dubai'),order.order_line[:1].date_planned)
print('AFTER_JSON:'+json.dumps({'project_manager':marina.user_id.name,'task_assignees':task.user_ids.mapped('name'),'task_deadline':str(task.date_deadline),
 'order':[order.name,order.amount_untaxed,order.amount_tax,order.amount_total],'arrival':local.strftime('%d %b %H:%M'),
 'codes':env['product.product'].search_count([('default_code','=like','SHOW-%')])+env['jakh.wbs'].search_count([('code','=like','SHOW-%')]),
 'calendar':env['jakh.demo.calendar']._state()},ensure_ascii=False,sort_keys=True))
''', 'AFTER_JSON:')
    report['demo'] = {'applied': applied, 'verified': verified, 'after': after}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--database', default='jakh_staging_a')
    parser.add_argument('--engine', type=Path, required=True)
    parser.add_argument('--before', type=Path, required=True, help='addons of the live R42 source')
    parser.add_argument('--after', type=Path, required=True, help='addons of this R43 tree')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('steps', nargs='+', choices=('seed', 'upgrade', 'acceptance', 'demo'))
    args = parser.parse_args()
    for name in ('config', 'engine', 'before', 'after'):
        setattr(args, name, getattr(args, name).resolve(strict=True))
    if 'jakh-isolated-native-staging-v1' not in (args.config.parent / 'staging.json').read_text():
        raise SystemExit('Use a new synthetic cluster from scripts/native_staging.py only')
    report = json.loads(args.out.read_text()) if args.out.exists() else {}
    report['run_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    for step in args.steps:
        if step == 'seed':
            report['seed_r42'] = shell(args, args.before, R42_TOOL.SEED, 'SEED_JSON:')
            report['seed'] = shell(args, args.before, SEED, 'SEED_JSON:')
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
