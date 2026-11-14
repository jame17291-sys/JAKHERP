"""Diagnose the two remaining R30 phases on a disposable copy of the exact failed rehearsal.

Never mounts a live database or changes the retained sandbox. No public cutover,
module installation, enrollment, password, invitation or provider transport.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import socket
import subprocess
import tempfile
import time
import traceback

ATTEMPT = 'public-r30-live-05deb0c32637'
SOURCE = '8b845fa888dc5222f65533358b309f7fbff3dd97'
PARENT = 'jakh-demo-r29-live'
PARENT_IMAGE = 'sha256:72220e724abf8d455a3386cf2f814a6d6cdb650256210c3fa6f55b09bc228362'
LABEL = 'jakh.saved-demo-remaining-review'
OPERATIONS_SHA = 'dc05a8329efe6e0a72aa159ab30df1c6352af0fbb8c83dbbca2e9da2a65f84d8'

CODE = '''
import sys,json,hashlib,traceback
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,'/opt/jakh/scripts')
from jakh_erp import api
from jakh_erp.exceptions import UserError
from extend_demo_readiness import require_demo,FINANCE_KEY
from expand_sales_demo import Coverage,financial_baseline,verify_financial_baseline
from seed_construction_demo import offline_only
from demo_review_examples import create as reviews
runtime=json.loads(Path('/opt/jakh-runtime/runtime-manifest.json').read_text())
assert runtime['sourceOverlays'][-1]['source_commit']==EXPECTED_SOURCE
tools=json.loads(Path('/opt/jakh/scripts/tool-overlay-manifest.json').read_text())
assert tools['source_commit']==EXPECTED_SOURCE
for name,row in tools['files'].items():
    raw=(Path('/opt/jakh')/name).read_bytes()
    assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
# Keep the accepted old image intact. Execute only the separately reviewed,
# checksum-pinned demo helper through the same canonical transform as release.
from build_framework_fork import transform_python,root_module_names
patch_path=Path('/run/review/demo_operational_examples.py')
patch_source=patch_path.read_bytes()
assert hashlib.sha256(patch_source).hexdigest()==EXPECTED_OPERATIONS_SHA
namespace={'__name__':'demo_operational_examples_review','__file__':str(patch_path)}
exec(transform_python(patch_source,'scripts/demo_operational_examples.py',root_module_names(Path('/opt/jakh-runtime/vendor/jakh_erp')))[0],namespace)
operations=namespace['create']
m=json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest'))
normal=api.Environment(env.cr,env.ref('base.user_admin').id,{'allowed_company_ids':[m['company_id']],'lang':'en_US'})
require_demo(normal)
coverage=Coverage(normal,m)
inputs=json.loads(normal['ir.config_parameter'].sudo().get_str(FINANCE_KEY))['records']
before=financial_baseline(normal)
queued=set(normal['mail.mail'].sudo().search([]).ids)
users=normal['res.users'].with_context(active_test=False).search([])
def identities():
    return {u.id:(u.login,u.active,u.company_id.id,tuple(u.company_ids.ids),tuple(u.group_ids.ids),
                  u.jakh_project_scope,tuple(u.jakh_allowed_project_ids.ids)) for u in users}
user_access_before=identities()
result={'operations_completed':False,'reviews_completed':False,'business_values_printed':False,
        'reviewed_operations_sha256':EXPECTED_OPERATIONS_SHA}
try:
    with offline_only(),patch.object(type(normal['mail.thread']),'_notify_thread',return_value={}):
        try:
            operations(coverage,inputs)
            result['operations_completed']=True
            t=coverage.records['timesheet_example_hours'];line=normal[t['model']].browse(t['ids'])
            f=coverage.records['timesheet_example_charge'];feed=coverage.actor('cfo')[f['model']].browse(f['ids'])
            result['verified_timesheet_checks']={
                'finance_visible_sources_match':set(coverage.actor('cfo')['account.analytic.line'].search([('id','in',line.ids)]).ids)==set(line.ids),
                'owner_visible_sources_match':set(feed.with_env(normal).timesheet_ids.ids)==set(line.ids),
                'charge_amount_matches_expected':feed.amount==200,
            }
            reviews(coverage,dict(coverage.records))
            result['reviews_completed']=True
        except Exception as error:
            result['error_type']=type(error).__name__
            result['software_frames']=[{'file':Path(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(error.__traceback__)[-12:]]
            result['timesheet_reconciliation_error']=isinstance(error,UserError) and str(error)=='Measured timesheet source/amount did not reconcile.'
            if result['timesheet_reconciliation_error']:
                t=coverage.records['timesheet_example_hours'];line=normal[t['model']].browse(t['ids'])
                e=coverage.records['timesheet_example_employee'];employee=coverage.actor('hr_manager')[e['model']].browse(e['ids'])
                f=coverage.records['timesheet_example_charge'];feed=coverage.actor('cfo')[f['model']].browse(f['ids'])
                result['timesheet_checks']={
                    'one_generated_feed':len(feed)==1,
                    'finance_visible_sources_match':set(feed.timesheet_ids.ids)==set(line.ids),
                    'owner_visible_sources_match':set(feed.with_env(normal).timesheet_ids.ids)==set(line.ids),
                    'charge_amount_matches_expected':len(feed)==1 and feed.amount==200,
                    'native_timesheet_amount_matches_expected':line.amount==-200,
                    'hours_match_expected':line.unit_amount==2,
                    'employee_hourly_cost_matches_expected':employee.hourly_cost==100,
                    'native_hourly_cost_matches_expected':line.with_env(coverage.actor('hr_manager'))._hourly_cost()==100,
                    'time_unit_is_hour':line.product_uom_id==normal.ref('uom.product_uom_hour'),
                    'line_uses_created_employee':line.employee_id.id==employee.id,
                    'employee_currency_matches_company':employee.currency_id==normal.company.currency_id,
                    'analytic_currency_matches_company':line.account_id.currency_id==normal.company.currency_id,
                    'line_currency_matches_company':line.currency_id==normal.company.currency_id,
                    'feed_currency_matches_company':len(feed)==1 and feed.currency_id==normal.company.currency_id,
                    'feed_quantity_matches_expected':len(feed)==1 and feed.quantity==2,
                    'feed_source_is_timesheet':len(feed)==1 and feed.source_system=='timesheet',
                }
        verify_financial_baseline(normal,before)
        assert set(normal['mail.mail'].sudo().search([]).ids)==queued
        assert identities()==user_access_before
        result.update(original_financial_facts_preserved=True,mail_queued=False,existing_user_access_preserved=True)
finally:
    env.cr.rollback();env.invalidate_all()
result['all_test_writes_rolled_back']=True
print('REMAINING_REVIEW_JSON:'+json.dumps(result,sort_keys=True))
'''.replace('EXPECTED_SOURCE', repr(SOURCE)).replace('EXPECTED_OPERATIONS_SHA', repr(OPERATIONS_SHA))


def run(*args, **kwargs):
    result = subprocess.run(list(args), capture_output=True, timeout=kwargs.pop('timeout', 60), **kwargs)
    if result.returncode:
        raise RuntimeError('Private review command failed; no raw process output printed')
    return result.stdout


def inspect(name):
    return json.loads(run('docker','inspect',name))[0]


def assert_no_container_mounts(path):
    ids=run('docker','ps','-aq').decode().split()
    for ident in ids:
        for mount in inspect(ident).get('Mounts',[]):
            source=Path(mount.get('Source','/')).resolve()
            if source==path or source.is_relative_to(path):
                raise RuntimeError('A container still references this rehearsal path')


def checked_attempt(home):
    root=home/ATTEMPT
    if root.is_symlink() or root.resolve()!=root or root.stat().st_mode & 0o077:
        raise RuntimeError('Exact private failed attempt required')
    state=json.loads((root/'state.private.json').read_text())
    if (state.get('source')!=SOURCE or state.get('parent_app')!=PARENT
            or state.get('parent_image')!=PARENT_IMAGE or state.get('committed')
            or state.get('database_changed') or state.get('original_stopped') or not state.get('rolled_back')):
        raise RuntimeError('Exact inactive pre-cutover failure required')
    parent=inspect(PARENT)
    if not parent['State']['Running'] or parent['Image']!=PARENT_IMAGE:
        raise RuntimeError('Exact accepted R29 must remain running')
    clone=root/'sandbox'
    for name in ('pg','data','clone.conf'):
        if not (clone/name).exists():
            raise RuntimeError('Retained rehearsal component missing')
    if any(p.is_symlink() for p in [clone,*clone.rglob('*')]):
        raise RuntimeError('Retained rehearsal must contain only ordinary paths')
    assert_no_container_mounts(clone)
    image=inspect(state['image'])
    if image['Id']!=state['image']:
        raise RuntimeError('Exact candidate image required')
    return state,clone


def remove_own_container(name, token):
    probe=subprocess.run(['docker','inspect',name],capture_output=True,timeout=30)
    if not probe.returncode:
        info=json.loads(probe.stdout)[0]
        if info['Config'].get('Labels',{}).get(LABEL)!=token:
            raise RuntimeError('Unrecognized private review container; cleanup refused')
        run('docker','rm','-f',name)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',required=True)
    args=parser.parse_args()
    if not re.fullmatch('[a-f0-9]{40}',args.source):raise RuntimeError('Pinned review tool source required')
    if os.getuid()!=0 or socket.gethostname()!='instance-20261015-185136':raise RuntimeError('Exact owner-operated VM required')
    home=Path(pwd.getpwnam('jame17291').pw_dir)/'.jakh-releases'
    state,source=checked_attempt(home)
    operations_source=Path(__file__).resolve().parents[2]/'scripts/demo_operational_examples.py'
    if operations_source.is_symlink() or not operations_source.is_file() or hashlib.sha256(operations_source.read_bytes()).hexdigest()!=OPERATIONS_SHA:
        raise RuntimeError('Exact reviewed operations helper required')
    lock=open(home/ATTEMPT/'remaining-review.lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    allocated=sum(p.stat().st_blocks*512 for p in source.rglob('*') if p.is_file())
    if shutil.disk_usage(home).free<allocated+3*1024**3:raise RuntimeError('Copy plus 3 GiB recovery headroom required')
    target=Path(tempfile.mkdtemp(prefix='r30-remaining-review-',dir=home))
    target.chmod(0o700)
    token=target.name
    pg_name='jakh-'+token+'-db';app_name='jakh-'+token+'-app'
    clone=target/'sandbox';clone.mkdir(mode=0o700)
    reviewed_helper=target/'demo_operational_examples.py'
    reviewed_helper.write_bytes(operations_source.read_bytes());os.chown(reviewed_helper,101,101);reviewed_helper.chmod(0o400)
    result=None
    print('Private remaining-phase review: disposable copy only; live ERP stays running',flush=True)
    try:
        for name in ('pg','data','clone.conf'):
            run('cp','-a','--',str(source/name),str(clone/name),timeout=300)
        sockets=clone/'socket';sockets.mkdir(mode=0o777);sockets.chmod(0o777)
        pg_image=inspect('jakh-access-presets-r1-a4-working-db')['Image']
        run('docker','run','-d','--name',pg_name,'--label',LABEL+'='+token,'--network','none','--memory','768m',
            '-e','POSTGRES_USER='+state['bootstrap_user'],'-v',str(clone/'pg')+':/var/lib/postgresql/data',
            '-v',str(sockets)+':/var/run/postgresql',pg_image)
        for _ in range(60):
            ready=subprocess.run(['docker','exec',pg_name,'pg_isready','-U',state['bootstrap_user'],'-d','jakh_prod'],capture_output=True,timeout=10)
            if not ready.returncode:break
            time.sleep(1)
        else:raise RuntimeError('Private review database did not become ready')
        raw=run('docker','run','--rm','-i','--name',app_name,'--label',LABEL+'='+token,
            '--network','none','--memory','3g','--user','101:101',
            '--read-only','--tmpfs','/tmp:rw,noexec,nosuid,size=128m',
            '--cap-drop','ALL','--security-opt','no-new-privileges','--log-driver','json-file',
            '-v',str(clone/'clone.conf')+':/run/control/clone.conf:ro',
            '-v',str(clone/'data')+':/var/lib/jakh-odoo',
            '-v',str(reviewed_helper)+':/run/review/demo_operational_examples.py:ro',
            '-v',str(sockets)+':/run/postgresql','--entrypoint','python',state['image'],
            '-B','-m','jakh_erp','shell','-c','/run/control/clone.conf','-d','jakh_prod','--no-http','--max-cron-threads','0',
            input=CODE.encode(),timeout=600)
        prefix='REMAINING_REVIEW_JSON:'
        rows=[line[len(prefix):] for line in raw.decode().splitlines() if line.startswith(prefix)]
        if len(rows)!=1:raise RuntimeError('One sanitized remaining-phase result required')
        result=json.loads(rows[0])
        parent=inspect(PARENT)
        result.update(stage='saved-r30-remaining-phase-review',review_tool_source=args.source,
                      target_source=SOURCE,original_parent_running=bool(parent['State']['Running'] and parent['Image']==PARENT_IMAGE),
                      public_services_changed=False,deployment_retried=False,retained_sandbox_changed=False)
        if not result['original_parent_running']:raise RuntimeError('Original parent status changed during private review')
        (target/'result.private.json').write_text(json.dumps(result,indent=2)+'\n');(target/'result.private.json').chmod(0o600)
    finally:
        remove_own_container(app_name,token);remove_own_container(pg_name,token)
        # Only this new disposable copy, after its labeled containers are gone.
        assert_no_container_mounts(clone)
        shutil.rmtree(clone)
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':
    try:main()
    except Exception as error:
        frames=[{'file':Path(f.filename).name,'line':f.lineno,'function':f.name} for f in traceback.extract_tb(error.__traceback__)[-8:]]
        print(json.dumps({'stage':'saved-r30-remaining-phase-review-stopped','error_type':type(error).__name__,
                          'reason':str(error) if isinstance(error,RuntimeError) else 'Private details withheld','software_frames':frames,
                          'deployment_retried':False,'public_services_changed':False}),flush=True)
        raise SystemExit(1)
