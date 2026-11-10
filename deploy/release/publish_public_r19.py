"""Authorized public-demo R19 cutover, with physical rollback and reset alignment.

Runs only on the recorded VM. Reuses the accepted immutable image and original
public PostgreSQL/data volumes, role, owner, URLs and gateway. Website and OPS
are observed, never stopped or replaced. Never downgrade an upgraded database
without restoring its matched PostgreSQL/files checkpoint.
"""
import argparse
import configparser
import datetime
import fcntl
import gzip
import shutil
import tarfile
import threading
import importlib.util
import json
import os
from pathlib import Path
import pwd
import re
import signal
import subprocess
import sys
import time
import uuid

import demo_reset as reset
import cleanup_public_history as history
import inspect_public_r19_records as review
import public_r19_launcher as guard
import rehearse_public_r19_recovery as R
import verify_public_r19_candidate as C

APP='jakh-demo-r19-live'
PDF='jakh-pdf-r19'
OLD_PDF='jakh-pdf-r14'
UPGRADE_APP='jakh-demo-r19-upgrade'
REFINE_APP='jakh-demo-r19-sample-refine'
PUBLIC_NET='deploy_private'
PDF_NET='jakh-pdf-net'
DB_NET='jakh-access-presets-r1-a4-working-net'
DB_IP='10.64.0.66'
GATEWAY_SHA='826012a2244cbf09179bd7a21ed976a3e7fc95a98220655fe4c2ff7577b59cba'
GUARD_SHA='78398c5f30bfdd8374e4060ac3e775dd33e8217519fe93a82c0b280c5e7ccc32'
AUDIT_TABLES=frozenset(C.AUDIT_REVIEW)


def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()


def save(path,value):
    temporary=path.with_name(path.name+'.tmp')
    with temporary.open('w') as stream:
        json.dump(value,stream,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
    os.chmod(temporary,0o600);os.replace(temporary,path)


def exists(name):return subprocess.run(['docker','inspect',name],capture_output=True).returncode==0


def require_receipt(value):
    if (value.get('passed') is not True or value.get('stage')!='r19-original-role-candidate-readiness'
            or value.get('image')!=R.IMAGE or value.get('token')!=C.TOKEN
            or not all(value.get(k) is True for k in ('other_original_business_fields_unchanged','studio_manual_fields_and_published_views_unchanged',
                'new_public_guard_verified','pdf_refuses_without_token'))
            or value.get('native_owner_forms')!=5 or value.get('native_performance_guard',{}).get('passed') is not True
            or any(value.get('governed_pdfs',{}).get(lang,{}).get('pdf') is not True for lang in ('en_US','ar_001'))
            or value.get('http',{}).get('login_status')!=200 or value.get('http',{}).get('evented_ready') is not True):
        raise RuntimeError('The exact hosted original-role R19 candidate acceptance receipt is required')


def require_reset_target(cfg):
    expected={'db_container':R.DB,'database':'jakh_prod','data_volume':R.VOLUMES['data'],
              'app_network':PUBLIC_NET,'app_alias':'app','hostname':'demo.jakh.net','gateway':'jakh-public-gateway-1'}
    if any(cfg.get(k)!=v for k,v in expected.items()):raise RuntimeError('Backup/reset targets differ from the adopted public demo')


def valid_name(value):
    if not isinstance(value,str) or not re.fullmatch('[a-z_][a-z0-9_]*',value):raise RuntimeError('Unsafe catalog identifier')
    return value


def business_columns(db,user):
    custom=json.loads(R.sql(db,user,"SELECT coalesce(json_agg(tablename),'[]') FROM pg_tables WHERE schemaname='public' AND left(tablename,2)='x_'"))
    result={}
    for table in sorted(set(R.TABLES)|set(custom)):
        valid_name(table)
        names=json.loads(R.sql(db,user,"SELECT coalesce(json_agg(column_name ORDER BY ordinal_position),'[]') FROM information_schema.columns WHERE table_schema='public' AND table_name='%s'" % table))
        if names:result[table]=[valid_name(n) for n in names if not (table in AUDIT_TABLES and n in ('write_date','write_uid')) and not (table=='res_users' and n=='tour_enabled')]
    # Designer supports stored scalar fields (including many2one). Preserve
    # their values even on models outside the core financial table checklist.
    manual=json.loads(R.sql(db,user,"SELECT coalesce(json_agg(json_build_object('table',c.table_name,'column',c.column_name)),'[]') FROM ir_model_fields f JOIN information_schema.columns c ON c.table_schema='public' AND c.table_name=replace(f.model,'.','_') AND c.column_name=f.name WHERE f.state='manual'"))
    for field in manual:
        table=valid_name(field['table']);column=valid_name(field['column'])
        if table not in result:result[table]=['id']
        if column not in result[table]:result[table].append(column)
    return result


def business_hashes(db,user,columns):
    result={}
    for table,names in columns.items():
        valid_name(table)
        projection=','.join('"'+valid_name(n)+'"' for n in names)
        result[table]=R.sql(db,user,"SELECT count(*)::text||':'||md5(coalesce(string_agg(row_text,'' ORDER BY row_text),'')) FROM (SELECT to_jsonb(v)::text row_text FROM (SELECT "+projection+' FROM "'+table+'") v) s')
    return result


def scalar_state(db,user):
    return {'tour':json.loads(R.sql(db,user,'SELECT json_object_agg(id,tour_enabled) FROM res_users')),
            'manual_fields':R.sql(db,user,"SELECT md5(coalesce(string_agg(row_to_json(s)::text,'' ORDER BY id),'')) FROM (SELECT id,name,model,ttype FROM ir_model_fields WHERE state='manual') s"),
            'custom_views':R.sql(db,user,"SELECT md5(coalesce(string_agg(row_to_json(s)::text,'' ORDER BY id),'')) FROM (SELECT * FROM ir_ui_view WHERE name LIKE 'jakh.designer.%' OR name LIKE 'jakh.screen.%') s")}


def check_scalar(before,after):
    if before['manual_fields']!=after['manual_fields'] or before['custom_views']!=after['custom_views']:
        raise RuntimeError('Studio manual fields or published view contents changed')
    if set(before['tour'])!=set(after['tour']) or any(after['tour'][uid]!=v and not (v is True and after['tour'][uid] is False) for uid,v in before['tour'].items()):
        raise RuntimeError('Original users or onboarding preferences changed unexpectedly')


def audit_state(db,user):
    return {table:json.loads(R.sql(db,user,"SELECT coalesce(json_object_agg(id,json_build_object('write_uid',write_uid,'write_date',write_date)),'{}'::json) FROM "+table)) for table in sorted(AUDIT_TABLES)}


def verify_audit(before,after,start,end):
    def stamp(value):
        return datetime.datetime.fromisoformat(value).replace(tzinfo=datetime.timezone.utc)
    low=stamp(start)-datetime.timedelta(seconds=5);high=stamp(end)+datetime.timedelta(seconds=5)
    summary={}
    for table in before:
        if set(before[table])!=set(after[table]):raise RuntimeError('Original native audit record identities changed')
        changed=0
        for key,old in before[table].items():
            new=after[table][key]
            if old==new:continue
            if new['write_uid']!=1 or not new.get('write_date') or not low<=stamp(new['write_date'])<=high:
                raise RuntimeError('Upgrade audit change has an unexpected actor or timestamp')
            changed+=1
        summary[table]={'changed_rows':changed,'actor_is_native_upgrade_superuser':True,'timestamps_in_upgrade_window':True}
    return summary


def export_image(root,image,destination):
    path=root/('runtime-'+image.split(':')[1][:12]+'.tar.gz')
    process=None;deadline=None
    progress_done=threading.Event()
    started=time.monotonic()
    def heartbeat():
        while not progress_done.wait(20):R.phase('operation running (runtime archive %ds)' % (time.monotonic()-started))
    progress=threading.Thread(target=heartbeat,daemon=True);progress.start()
    try:
        with path.open('xb') as stream,gzip.GzipFile(fileobj=stream,mode='wb',compresslevel=1,mtime=0) as compressed:
            process=subprocess.Popen(['docker','image','save',image],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            deadline=threading.Timer(1800,process.kill);deadline.start()
            shutil.copyfileobj(process.stdout,compressed)
            if process.wait()!=0:raise RuntimeError('Immutable runtime image export failed')
        sha=R.digest(path);R.verify_cloud(path,destination+path.name)
        return {'image':image,'archive':path.name,'sha256':sha,'bytes':path.stat().st_size,'cloud_readback_verified':True}
    finally:
        progress_done.set()
        if deadline is not None:deadline.cancel()
        if process is not None and process.poll() is None:process.kill();process.wait()
        if path.exists():path.unlink()  # Original immutable Docker image remains locally.


def control_archive(root,files,destination,name):
    path=root/name
    with tarfile.open(path,'w:gz',compresslevel=1) as archive:
        for label,source in files.items():
            if source.is_symlink() or not source.is_file():raise RuntimeError('Ordinary private launch files required')
            archive.add(source,arcname=label,recursive=False)
    sha=R.digest(path);R.verify_cloud(path,destination+name)
    return {'archive':name,'sha256':sha,'cloud_readback_verified':True}


def shell(app,code,marker):
    return C.marker_json(R.run('docker','exec','-i','--user','101:101',app,'python','-B','-m','jakh_erp','shell',
                               '-c','/run/control/clone.conf','--no-http',input=code.encode(),timeout=900),marker)


def wait_app(app):
    deadline=time.monotonic()+180
    while time.monotonic()<deadline:
        try:
            data=json.loads(R.run('docker','exec',app,'python','-B','-c',C.HTTP_PROBE,timeout=20))
            if data.get('login_status')==200 and data.get('login_bytes',0)>1000 and data.get('evented_ready') is True:return data
        except RuntimeError:pass
        time.sleep(2)
    raise RuntimeError('New guarded HTTP/evented service failed readiness')


def app_args(root,cfg,facts,data_volume,network,db_ip,name,cron):
    return ['docker','run','-d','--name',name,'--label','jakh.public-release='+root.name,*R.legacy.APP_HARDENING,
            '--memory','3g','--pids-limit','256','--log-opt','max-size=10m','--log-opt','max-file=3',
            '--network',network,'--add-host','db:'+db_ip,'-v',str(cfg)+':/run/control/clone.conf:ro',
            '-v',str(facts)+':/run/control/facts.json:ro','-v',str(root/'public_r19_launcher.py')+':/run/control/promoted_launcher.py:ro',
            '-v',data_volume+':/var/lib/jakh-odoo','-v',str(root/'pdf-token')+':/run/control/pdf-token:ro',
            '-e','JAKH_PDF_SERVICE_URL=http://pdf:8070/render','-e','JAKH_PDF_SERVICE_TOKEN_FILE=/run/control/pdf-token',
            '--entrypoint','python',R.IMAGE,'-B','/run/control/promoted_launcher.py','serve',
            '--facts','/run/control/facts.json','--facts-sha256',R.digest(facts),'--config','/run/control/clone.conf',
            '--workers','2','--cron-threads',str(cron)]


def restore_golden_copy(container,user,owner,data,golden):
    # The physical-copy container intentionally has no POSTGRES_USER Env entry.
    # Use the already-verified original bootstrap role explicitly rather than
    # guessing a new role from the official image's startup defaults.
    if container!='jakh-r19-recovery-'+C.TOKEN+'-db' or container==R.DB:
        raise RuntimeError('Nightly restore rehearsal may target only the owned disposable copy')
    valid_name(user);valid_name(owner)
    R.safe_archive(golden/'filestore.tar')
    R.run('docker','exec',container,'dropdb','-U',user,'--if-exists','--force','jakh_prod')
    R.run('docker','exec',container,'createdb','-U',user,'-O',owner,'jakh_prod')
    R.run('docker','cp',golden/'database.dump',container+':/tmp/r19-golden.dump')
    try:
        R.run('docker','exec',container,'pg_restore','-U',user,'--no-owner','--role',owner,'-d','jakh_prod','--exit-on-error','/tmp/r19-golden.dump')
    finally:R.run('docker','exec',container,'rm','-f','/tmp/r19-golden.dump')
    R.run('docker','run','--rm','--network','none','--user','0:0','-v',str(data)+':/data','-v',str(golden)+':/copy:ro',
          '--entrypoint','sh',R.IMAGE,'-eu','-c','rm -rf /data/filestore/jakh_prod; tar -C /data/filestore -xf /copy/filestore.tar; chown -R 101:101 /data/filestore/jakh_prod')


def tar_volume(volume,path):
    R.run('docker','run','--rm','--network','none','--user','0:0','-v',volume+':/from:ro','-v',str(path.parent)+':/copy',
          '--entrypoint','tar',R.IMAGE,'-C','/from','-cf','/copy/'+path.name,'.')
    R.safe_archive(path)


def restore_checkpoint(root,state):
    manifest=state.get('checkpoint')
    if not manifest:raise RuntimeError('No completed matched checkpoint exists; refusal to restore')
    archives=root/'before'
    for name in R.VOLUMES:
        path=archives/(name+'.tar')
        if R.digest(path)!=manifest[name+'.tar']:raise RuntimeError('Recovery archive checksum differs; nothing restored')
        R.safe_archive(path)
    R.phase('restore the matched original PostgreSQL/data checkpoint')
    if R.inspect(R.DB)['State']['Running']:R.run('docker','stop','--time','60',R.DB)
    for name,volume in R.VOLUMES.items():
        R.run('docker','run','--rm','--network','none','--user','0:0','-v',volume+':/restore','-v',str(archives)+':/copy:ro',
              '--entrypoint','sh',R.IMAGE,'-eu','-c','find /restore -mindepth 1 -delete; tar -C /restore -xf /copy/'+name+'.tar')
    R.run('docker','start',R.DB);review.ready(R.DB,state['bootstrap_user'])


def rollback(root,state):
    if state.get('committed'):raise RuntimeError('Completed public release requires a separate current-data rollback review')
    if state.get('rolled_back'):
        if exists(APP):raise RuntimeError('A different R19 release exists; old rollback cannot proceed')
        old=R.inspect(R.OLD)
        if old['Image']!=R.PARENT or not old['State']['Running']:raise RuntimeError('Previously rolled-back parent identity differs')
        R.legacy.require_restartable(R.OLD);return
    for name in (APP,PDF,UPGRADE_APP,REFINE_APP):
        if exists(name):
            info=R.inspect(name)
            if info['Image']!=R.IMAGE:raise RuntimeError('Rollback container identity differs')
            if name==PDF:
                tokens=[m.get('Source') for m in info.get('Mounts',[]) if m.get('Destination')=='/run/control/pdf-token']
                if tokens!=[str(root/'pdf-token')]:raise RuntimeError('Rollback PDF ownership differs')
            if name!=PDF and info['Config'].get('Labels',{}).get('jakh.public-release')!=root.name:
                raise RuntimeError('Rollback release label differs')
            R.run('docker','rm','-f',name)
    if state.get('database_changed'):
        # Retain any candidate-era state too, before replacing it. This can
        # contain owner practice writes if routing had just been exposed.
        failed=root/'failed-r19';failed.mkdir(mode=0o700,exist_ok=True)
        if R.inspect(R.DB)['State']['Running']:R.run('docker','stop','--time','60',R.DB)
        for name,volume in R.VOLUMES.items():
            if not (failed/(name+'.tar')).exists():tar_volume(volume,failed/(name+'.tar'))
        try:
            for name in R.VOLUMES:R.verify_cloud(failed/(name+'.tar'),state['bucket']+'/release-recovery/'+root.name+'/failed-r19/'+name+'.tar')
            state['failed_candidate_cloud_verified']=True
        except Exception:state['failed_candidate_cloud_verified']=False
        save(root/'state.private.json',state)
        restore_checkpoint(root,state)
    elif not R.inspect(R.DB)['State']['Running']:
        R.run('docker','start',R.DB);review.ready(R.DB,state['bootstrap_user'])
    if state.get('backup_tool_updated'):
        R.run('install','-m','0644',root/'backup-tool-before.py','/opt/jakh-backup/jakh_backup.py')
    pointer=root/'golden-before.private.json'
    if pointer.exists():reset.private_write(reset.STATE/'golden.json',pointer.read_text())
    R.run('docker','update','--restart','unless-stopped',OLD_PDF,R.OLD)
    R.run('docker','start',OLD_PDF,R.OLD)
    if not R.legacy.reload_gateway():raise RuntimeError('Restored gateway DNS refresh failed')
    R.legacy.HOSTNAME='demo.jakh.net'
    if not R.legacy.wait_http(R.legacy.gateway_port(),attempts=60):raise RuntimeError('Restored R14 did not answer through gateway')
    R.legacy.require_restartable(R.OLD)
    state['rolled_back']=True;save(root/'state.private.json',state)


REFINE = r'''
import json,sys
from jakh_erp import api
sys.path.insert(0,'/opt/jakh/scripts')
from refine_sales_demo import run
manifest=json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest') or '{}')
owner=env.ref('base.user_admin')
user=api.Environment(env.cr,owner.id,{'allowed_company_ids':[manifest.get('company_id')],'lang':'en_US',
    'tracking_disable':True,'mail_create_nolog':True,'mail_create_nosubscribe':True,'no_reset_password':True})
result=run(user,commit=True)
print('R19_SAMPLE_JSON:'+json.dumps({'sample_company_id':manifest.get('company_id'),'tasks_available':len(result['task_ids']),'labels_cleaned':len(result['label_changes']),
 'financial_integrity':result['financial_integrity'],'existing_users_and_groups_unchanged':result['existing_users_and_groups_unchanged'],
 'existing_tasks_changed':result['existing_tasks_changed'],'accounting_posted':result['accounting_posted']}))
'''


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=('publish','rollback','cleanup'));parser.add_argument('--work')
    args=parser.parse_args()
    if os.getuid()!=0 or __import__('socket').gethostname()!='instance-20261015-185136':raise RuntimeError('Exact hosted VM/root required')
    os.umask(0o077)
    home=Path(pwd.getpwnam('jame17291').pw_dir)/'.jakh-releases'
    lock=open('/var/lib/jakh-demo-reset/reset.lock','a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise RuntimeError('Another release/reset job holds the maintenance lock; no new changes performed') from None
    if args.stage in ('rollback','cleanup'):
        if not args.work or not re.fullmatch('public-r19-live-[a-f0-9]{12}',args.work):raise RuntimeError('Exact interrupted release folder required')
        root=home/args.work;R.WORK=root
        if root.resolve()!=root:raise RuntimeError('Linked recovery folder refused')
        state=json.loads((root/'state.private.json').read_text())
        if args.stage=='cleanup':
            cleaned=history.cleanup(root,state);save(root/'cleanup-result.private.json',cleaned)
            print(json.dumps({'stage':'public-r19-cleanup','passed':True,**cleaned},indent=2));return
        rollback(root,state)
        print(json.dumps({'stage':'rollback','passed':True,'public_release':'R14'}));return
    if exists(APP):
        info=R.inspect(APP);name=info.get('Config',{}).get('Labels',{}).get('jakh.public-release','')
        if info['Image']==R.IMAGE and info['State']['Running'] and re.fullmatch('public-r19-live-[a-f0-9]{12}',name):
            current=home/name;R.WORK=current
            state=json.loads((current/'state.private.json').read_text())
            pointer=reset.golden_pointer()
            if state.get('committed') and pointer.get('erp',{}).get('image')==R.IMAGE and pointer['erp'].get('release')==guard.RELEASE:
                R.legacy.require_restartable(APP)
                print(json.dumps({'stage':'public-r19-cutover','passed':True,'already_committed':True,'new_app':APP,'receipt_directory':str(current),'no_new_cutover_performed':True},indent=2));return
        raise RuntimeError('R19 app exists without a verified completed state; inspect rather than repeat publication')
    accepted=sorted((home/('public-r19-recovery-'+C.TOKEN)).glob('record-review-*/readiness/candidate-readiness.private.json'),key=lambda p:p.stat().st_mtime_ns)
    if not accepted:raise RuntimeError('No hosted accepted candidate receipt')
    acceptance=json.loads(accepted[-1].read_text());require_receipt(acceptance)
    source=Path(__file__).resolve().parents[2]
    if R.digest(source/'deploy/release/public_r19_launcher.py')!=GUARD_SHA:raise RuntimeError('Public guard differs from the hosted accepted guard')
    if any(exists(name) for name in (APP,PDF,UPGRADE_APP,REFINE_APP)):raise RuntimeError('R19 public containers already exist; inspect state rather than repeat publication')
    root=home/('public-r19-live-'+uuid.uuid4().hex[:12]);root.mkdir(mode=0o700);R.WORK=root
    R.phase('release journal '+str(root))
    shutil.copyfile(accepted[-1],root/'candidate-acceptance.private.json')
    old=R.inspect(R.OLD);db=R.inspect(R.DB)
    if old['Image']!=R.PARENT or not old['State']['Running'] or db['Image']!=R.PG_IMAGE or not db['State']['Running']:
        raise RuntimeError('Original running R14/PG identities differ')
    if db['NetworkSettings']['Networks'][DB_NET]['IPAddress']!=DB_IP:raise RuntimeError('Original public PostgreSQL address differs')
    if R.VOLUMES['pg'] not in {m.get('Name') for m in db['Mounts']} or R.VOLUMES['data'] not in {m.get('Name') for m in old['Mounts']}:
        raise RuntimeError('Original named PostgreSQL/data mounts differ')
    cfg=reset.config();require_reset_target(cfg)
    if reset.demo_app(cfg)!=R.OLD:raise RuntimeError('Public ERP alias has an unexpected running target')
    bcfg=json.loads(Path('/etc/jakh-backup/config.json').read_text())
    if cfg.get('bucket','').rstrip('/')!=bcfg.get('bucket','').rstrip('/'):
        raise RuntimeError('Reset and daily backup cloud destinations differ')
    if any(bcfg.get(k)!=cfg[k] for k in ('db_container','database','data_volume')):raise RuntimeError('Daily backup targets differ')
    verify_name='jakh-backup-verify'+('-'+bcfg['tenant'] if bcfg.get('tenant') else '')
    if exists(verify_name):raise RuntimeError('An existing backup verification container must be inspected first')
    protected={name:R.inspect(name)['Image'] for name in ('jakh-public-gateway-1','jakh-public-website-1','jakh-crm-live')}
    gateway=R.legacy.gateway_conf_path()
    if R.digest(gateway)!=GATEWAY_SHA:raise RuntimeError('Observed public routing configuration changed')
    parent_path=next(Path(m['Source']) for m in old['Mounts'] if m['Destination']=='/run/control/facts.json')
    parent=json.loads(parent_path.read_text());old_cmd=old['Config']['Cmd']
    if R.digest(parent_path)!=old_cmd[old_cmd.index('--facts-sha256')+1]:raise RuntimeError('Original public facts pin differs')
    config=next(Path(m['Source']) for m in old['Mounts'] if m['Destination']=='/run/control/clone.conf')
    if R.digest(config)!=parent['config_sha256']:raise RuntimeError('Original durable configuration differs')
    R.legacy.require_restartable(R.OLD)
    user=dict(v.split('=',1) for v in db['Config']['Env'] if '=' in v)['POSTGRES_USER']
    env=dict(v.split('=',1) for v in db['Config']['Env'] if '=' in v)
    if env.get('PGDATA','/var/lib/postgresql/data')!='/var/lib/postgresql/data' or R.sql(R.DB,user,"SELECT count(*) FROM pg_tablespace WHERE spcname NOT IN ('pg_default','pg_global')")!='0':
        raise RuntimeError('Custom PGDATA/external tablespaces need a separately reviewed recovery path')
    runtime=json.loads(R.run(*R.plans.runtime_probe_args(R.IMAGE)))
    installed=json.loads(R.sql(R.DB,user,"SELECT json_object_agg(name,latest_version) FROM ir_module_module WHERE state='installed'"))
    install=R.plans.module_plan(installed,runtime['modules']);update=R.plans.scoped_update_plan(installed,runtime['versions'])
    # Account for a new cold pair, golden/daily copies and failed-candidate
    # retention, using the measured prior matched pair rather than a build budget.
    prior=home/('public-r19-recovery-'+C.TOKEN)/'checkpoint'
    pair=sum((prior/(name+'.tar')).stat().st_size for name in R.VOLUMES)
    if shutil.disk_usage(root).free<3*pair+1024**3:raise RuntimeError('Insufficient measured checkpoint/rollback headroom')
    C.private_launcher_copy(source/'deploy/release/public_r19_launcher.py',root/'public_r19_launcher.py')
    R.legacy.RELEASE_ROOT=root;R.legacy.SOURCE=source;R.legacy.HOSTNAME='demo.jakh.net'
    R.legacy.PDF_HARDENING=list(R.legacy.PDF_HARDENING)+['--log-opt','max-size=10m','--log-opt','max-file=3']
    state={'release':guard.RELEASE,'root':root.name,'image':R.IMAGE,'bootstrap_user':user,'at_utc':now(),
           'source_tool_directory':str(source),'original_stopped':False,'database_changed':False,'committed':False,'protected_services':protected,'bucket':bcfg['bucket'].rstrip('/')}
    destination_root=state['bucket']+'/release-recovery/'+root.name+'/'
    save(root/'state.private.json',state)
    pointer=reset.STATE/'golden.json';reset.private_write(root/'golden-before.private.json',pointer.read_text())
    original_launcher=next(Path(m['Source']) for m in old['Mounts'] if m['Destination']=='/run/control/promoted_launcher.py')
    original_token=next(Path(m['Source']) for m in old['Mounts'] if m['Destination']=='/run/control/pdf-token')
    installed_backup=Path('/opt/jakh-backup/jakh_backup.py')
    if installed_backup.is_symlink() or not installed_backup.is_file():raise RuntimeError('Ordinary installed backup helper required')
    shutil.copyfile(installed_backup,root/'backup-tool-before.py')
    for service in ('jakh-backup.service','jakh-backup-verify.service'):
        command=R.run('systemctl','show',service,'-p','ExecStart','--value').decode()
        if str(installed_backup) not in command:raise RuntimeError('Backup service does not use the reviewed installation path')
    private_metadata=root/'original-containers.private.json';save(private_metadata,{'app':old,'database':db,'pdf':R.inspect(OLD_PDF)})
    database_secrets={'database-secrets/'+Path(m['Destination']).name:Path(m['Source']) for m in db['Mounts']
                      if m.get('Type')=='bind' and m.get('Destination','').startswith('/run/secrets/')}
    original_controls={'serving.conf':config,'facts.json':parent_path,'promoted_launcher.py':original_launcher,
        'pdf-token':original_token,'containers.private.json':private_metadata,'backup-tool-before.py':root/'backup-tool-before.py',**database_secrets}
    state['original_control_backup']=control_archive(root,original_controls,destination_root,'original-control.tar.gz')
    R.phase('back up immutable R14, R19 and PostgreSQL runtime images offsite; public services remain running')
    state['runtime_images']=[]
    for image in (R.PARENT,R.IMAGE,R.PG_IMAGE):
        R.phase('offsite immutable runtime archive '+image[:25])
        state['runtime_images'].append(export_image(root,image,destination_root))
        save(root/'state.private.json',state)
    save(root/'state.private.json',state)
    timers={name:R.run('systemctl','show',name,'-p','ActiveState','--value').decode().strip()=='active' for name in ('jakh-demo-reset.timer','jakh-backup.timer','jakh-backup-verify.timer')}
    if not timers['jakh-demo-reset.timer'] or not timers['jakh-backup.timer']:
        raise RuntimeError('Daily backup and nightly reset timers must already be active')
    # Do not interrupt an existing backup/reset service.
    for service in ('jakh-backup.service','jakh-demo-reset.service','jakh-backup-verify.service'):
        if R.run('systemctl','show',service,'-p','ActiveState','--value').decode().strip() not in ('inactive','failed'):
            raise RuntimeError('An existing backup/reset job is active; nothing stopped')
    try:
        for timer,active in timers.items():
            if active:R.run('systemctl','stop',timer)
        state['backup_tool_updated']=True;save(root/'state.private.json',state)
        R.run('install','-m','0644',source/'deploy/offsite/jakh_backup.py',installed_backup)
        R.phase('public cutover: pause only ERP/PDF; take fresh matched physical checkpoint')
        state['original_stopped']=True;save(root/'state.private.json',state)
        R.run('docker','update','--restart','no',R.OLD,OLD_PDF)
        R.run('docker','stop','--time','60',R.OLD,OLD_PDF)
        if R.sql(R.DB,user,"SELECT count(*) FROM pg_stat_activity WHERE datname='jakh_prod' AND pid<>pg_backend_pid() AND backend_type='client backend'")!='0':
            raise RuntimeError('Other clients still use the public database')
        columns=business_columns(R.DB,user);before=business_hashes(R.DB,user,columns);scalar=scalar_state(R.DB,user)
        audit_before=audit_state(R.DB,user)
        save(root/'original-protected.private.json',{'columns':columns,'hashes':before,'scalar':scalar,'audit':audit_before})
        R.run('docker','stop','--time','60',R.DB)
        archives=root/'before';archives.mkdir(mode=0o700)
        for name,volume in R.VOLUMES.items():tar_volume(volume,archives/(name+'.tar'))
        state['checkpoint']={name+'.tar':R.digest(archives/(name+'.tar')) for name in R.VOLUMES};save(root/'state.private.json',state)
        for name in R.VOLUMES:R.verify_cloud(archives/(name+'.tar'),bcfg['bucket'].rstrip('/')+'/release-recovery/'+root.name+'/'+name+'.tar')
        state['checkpoint_cloud_verified']=True;save(root/'state.private.json',state)
        R.run('docker','start',R.DB);review.ready(R.DB,user)
        R.phase('upgrade original public data in place; original role and owner retained')
        state['database_changed']=True;save(root/'state.private.json',state)
        upgrade_start=R.sql(R.DB,user,"SELECT timezone('UTC',clock_timestamp())::text")
        command=['docker','run','--name',UPGRADE_APP,'--label','jakh.public-release='+root.name,'--network',DB_NET,*R.legacy.APP_HARDENING,'--memory','3g','--add-host','db:'+DB_IP,
                 '-v',str(config)+':/run/control/clone.conf:ro','-v',R.VOLUMES['data']+':/var/lib/jakh-odoo','--entrypoint','python',R.IMAGE,
                 '-B','-m','jakh_erp','-c','/run/control/clone.conf','-d','jakh_prod','--no-http','--stop-after-init','--max-cron-threads','0','-u',','.join(update)]
        if install:command+=['-i',','.join(install)]
        R.run(*command,timeout=1800)
        R.run('docker','rm',UPGRADE_APP)
        upgrade_end=R.sql(R.DB,user,"SELECT timezone('UTC',clock_timestamp())::text")
        audit_review=verify_audit(audit_before,audit_state(R.DB,user),upgrade_start,upgrade_end)
        save(root/'native-audit-review.private.json',audit_review)
        if business_hashes(R.DB,user,columns)!=before:raise RuntimeError('Original business values or custom-page data changed during native upgrade')
        check_scalar(scalar,scalar_state(R.DB,user))
        R.phase('refine only marked sample labels/tasks; preserve accounting, practice tasks and all users')
        sample_code=REFINE
        sample_raw=R.run('docker','run','--name',REFINE_APP,'--label','jakh.public-release='+root.name,'-i','--network',DB_NET,*R.legacy.APP_HARDENING,'--memory','3g','--add-host','db:'+DB_IP,
                        '-v',str(config)+':/run/control/clone.conf:ro','-v',R.VOLUMES['data']+':/var/lib/jakh-odoo','--entrypoint','python',R.IMAGE,
                        '-B','-m','jakh_erp','shell','-c','/run/control/clone.conf','--no-http',input=sample_code.encode(),timeout=600)
        R.run('docker','rm',REFINE_APP)
        samples=C.marker_json(sample_raw,'R19_SAMPLE_JSON:');save(root/'sample-refinement.private.json',samples)
        if samples.get('accounting_posted') is not False or samples.get('existing_users_and_groups_unchanged') is not True or samples.get('existing_tasks_changed') is not False:
            raise RuntimeError('Sample refinement preservation check failed')
        probe="import json,hashlib;from pathlib import Path;p=Path('/opt/jakh-runtime/runtime-manifest.json');m=json.loads(p.read_bytes());print(json.dumps({'modules':m['includedModules'],'runtime_sha':hashlib.sha256(p.read_bytes()).hexdigest(),'marker_sha':hashlib.sha256(Path('/var/lib/jakh-odoo/.owner-enrolled').read_bytes()).hexdigest()}))"
        payload=json.loads(R.run('docker','run','--rm','--network','none','--user','101:101','-v',R.VOLUMES['data']+':/var/lib/jakh-odoo:ro','--entrypoint','python',R.IMAGE,'-B','-c',probe))
        if payload['marker_sha']!=parent['marker_sha256']:raise RuntimeError('Original enrollment marker changed')
        facts={k:parent[k] for k in ('database','db_role','owner_uid','owner_login','company_id','company_name','currency')}
        facts.update(schema=1,release=guard.RELEASE,candidate_image_id=R.IMAGE,runtime_manifest_sha256=payload['runtime_sha'],
                     config_sha256=R.digest(config),launcher_sha256=R.digest(root/'public_r19_launcher.py'),marker_sha256=payload['marker_sha'],
                     db_ip=DB_IP,module_versions=guard.VERSIONS,required_modules=payload['modules'])
        actual_company=R.sql(R.DB,user,'SELECT name FROM res_company WHERE id='+str(int(parent['company_id'])))
        if actual_company!=parent['company_name']:
            expected_name=re.sub(r'\s*\(demo\)','',parent['company_name'],flags=re.I)
            expected_name=re.sub(r'^demo\s*[|:–—-]\s*','',expected_name,flags=re.I)
            expected_name=re.sub(r'\bdemo\s+','',expected_name,flags=re.I).strip()
            if samples.get('sample_company_id')!=parent['company_id'] or actual_company!=expected_name:
                raise RuntimeError('Legal entity name changed outside the approved sample-label cleanup')
            facts['company_name']=actual_company
        guard.validate_facts(facts)
        facts_path=root/'facts.json';facts_path.write_text(json.dumps(facts,sort_keys=True)+'\n');os.chown(facts_path,101,101);facts_path.chmod(0o400)
        R.legacy.start_pdf(PDF,R.IMAGE,PDF_NET)
        R.run(*app_args(root,config,facts_path,R.VOLUMES['data'],DB_NET,DB_IP,APP,0))
        R.run('docker','network','connect',PDF_NET,APP)
        http=wait_app(APP)
        native=shell(APP,C.NATIVE_CHECK,'R19_NATIVE_JSON:');pdfs=shell(APP,C.PDF_CHECK,'R19_PDF_JSON:')
        speed=C.performance_guard(acceptance['native_dashboard_timing']['public_r14']['dashboard_ms'],native['dashboard_ms'])
        if not R.legacy.pdf_refuses_without_token(APP):raise RuntimeError('Governed PDF authentication check failed')
        R.legacy.require_restartable(APP)
        R.run('docker','stop','--time','60',APP)
        R.phase('save R19 nightly golden and daily cloud backup while application is stopped')
        stamp=reset.stamp();golden=reset.STATE/'golden'/stamp
        manifest=reset.take_copy(cfg,golden)
        destination=bcfg['bucket'].rstrip('/')+'/demo-golden/'+stamp+'/'
        for name in ('database.dump','filestore.tar','manifest.json'):R.verify_cloud(golden/name,destination+name)
        # Exercise the nightly restore on the already-disposable original-role
        # sandbox, never against public data. Its accepted source is backed up.
        clone_work=home/('public-r19-recovery-'+C.TOKEN)
        clone_db='jakh-r19-recovery-'+C.TOKEN+'-db'
        review.require_sandbox(R.inspect(clone_db),C.TOKEN,clone_work/'sandbox/pg')
        R.run('docker','start',clone_db);review.ready(clone_db,user)
        try:
            if manifest['owner']!=facts['db_role']:raise RuntimeError('Golden database owner differs from the original application role')
            restore_golden_copy(clone_db,user,manifest['owner'],clone_work/'sandbox/data',golden)
            clone_facts={**facts,'db_ip':R.DB_IP}
            path=root/'golden-restore-facts.json';path.write_text(json.dumps(clone_facts,sort_keys=True)+'\n');os.chown(path,101,101);path.chmod(0o400)
            checked=R.run('docker','run','--rm','--network','jakh-r19-recovery-'+C.TOKEN,*R.legacy.APP_HARDENING,'--memory','3g','--add-host','db:'+R.DB_IP,
                          '-v',str(config)+':/run/control/clone.conf:ro','-v',str(path)+':/run/control/facts.json:ro',
                          '-v',str(root/'public_r19_launcher.py')+':/run/control/promoted_launcher.py:ro',
                          '-v',str(clone_work/'sandbox/data')+':/var/lib/jakh-odoo:ro','--entrypoint','python',R.IMAGE,
                          '-B','/run/control/promoted_launcher.py','check','--facts','/run/control/facts.json','--facts-sha256',R.digest(path),
                          '--config','/run/control/clone.conf','--workers','2','--cron-threads','0')
            if b'JAKH_PROMOTION_START_GUARD' not in checked:raise RuntimeError('Nightly golden restore failed original-role guard')
        finally:R.run('docker','stop','--time','30',clone_db)
        spec=importlib.util.spec_from_file_location('jakh_release_backup',installed_backup)
        backup=importlib.util.module_from_spec(spec);spec.loader.exec_module(backup)
        daily=backup.backup(backup.load_config());restored=backup.verify(backup.load_config())
        pointer_value={'stamp':stamp,'bucket':destination,'erp':{'app':APP,'image':R.IMAGE,'release':guard.RELEASE}}
        reset.private_write(pointer,json.dumps(pointer_value)+'\n')
        reset.receipt('golden',{'stamp':stamp,'bucket':destination,'app':APP,'erp':pointer_value['erp'],
                              'source':'authorized R19 cutover','cloud_readback_verified':True,'original_role_restore_guard_verified':True})
        state['new_control_backup']=control_archive(root,{'serving.conf':config,'facts.json':facts_path,'public_r19_launcher.py':root/'public_r19_launcher.py',
            'pdf-token':root/'pdf-token','state.private.json':root/'state.private.json',
            'candidate-acceptance.private.json':root/'candidate-acceptance.private.json',**database_secrets},destination_root,'r19-control.tar.gz')
        save(root/'state.private.json',state)
        # Start the same checked runtime with its normal cron setting, then
        # attach the public alias last. The gateway configuration is untouched.
        R.run('docker','rm',APP)
        R.run(*app_args(root,config,facts_path,R.VOLUMES['data'],DB_NET,DB_IP,APP,1))
        R.run('docker','network','connect',PDF_NET,APP);wait_app(APP)
        R.run('docker','network','connect','--alias','app',PUBLIC_NET,APP)
        if reset.demo_app(cfg)!=APP:raise RuntimeError('Public ERP alias does not exclusively select R19')
        state['public_connected']=True;save(root/'state.private.json',state)
        # Nginx static upstreams cache Docker DNS until reload. Test then reload
        # existing configuration without stopping website/OPS or changing routes.
        if not R.legacy.reload_gateway():raise RuntimeError('Gateway refused existing configuration during DNS refresh')
        if not R.legacy.wait_http(R.legacy.gateway_port(),attempts=60):raise RuntimeError('Public demo route did not answer with R19')
        if not R.legacy.websocket_accepted(lambda:R.legacy.websocket_status(R.legacy.gateway_port()),attempts=15,delay=2):
            raise RuntimeError('Public notification websocket upgrade did not succeed')
        if R.digest(gateway)!=GATEWAY_SHA:raise RuntimeError('Public gateway configuration changed unexpectedly')
        for name,image in protected.items():
            info=R.inspect(name)
            if info['Image']!=image or info['State']['Running'] is not True:raise RuntimeError('Website/OPS/gateway identity or running state changed')
        R.run('docker','update','--restart','unless-stopped',APP)
        state.update(committed=True,completed_at_utc=now(),new_app=APP,new_pdf=PDF,nightly_golden=stamp,
                     startup_guard_verified=True,nightly_restore_guard_verified=True,daily_backup_restore_verified=True,
                     native_performance_guard=speed,original_business_preservation=True,studio_preservation=True,
                     public_login_http=200,public_websocket_upgrade_verified=True,browser_acceptance_completed=False)
        save(root/'state.private.json',state)
        save(root/'result.private.json',{'stage':'public-r19-cutover','passed':True,**state,'native_forms':native,'governed_pdfs':pdfs,
                                       'sample_refinement':samples,'backup':daily,'backup_restore':restored})
        output={'stage':'public-r19-cutover','passed':True,'release':guard.RELEASE,'image':R.IMAGE,'new_app':APP,
                          'public_login_http':200,'public_websocket_upgrade_verified':True,'studio_preserved':True,'original_business_values_preserved_before_sample_label_refinement':True,
                          'native_performance_guard':speed,'governed_pdfs':pdfs,'nightly_golden':stamp,'nightly_restore_guard_verified':True,
                          'daily_backup_restore_verified':True,'website_ops_unchanged':True,'rollback_checkpoint_retained':True,
                          'receipt_directory':str(root),'browser_acceptance_completed':False}
    except BaseException:
        if not state.get('committed'):
            R.phase('cutover stopped; restore original R14 from matched checkpoint when required')
            rollback(root,state)
        raise
    finally:
        for timer,active in timers.items():
            if active and (state.get('committed') or state.get('rolled_back') or not state.get('original_stopped')):R.run('systemctl','start',timer)
    output['timers_active']={name:R.run('systemctl','show',name,'-p','ActiveState','--value').decode().strip()=='active' for name in timers}
    if not all(output['timers_active'][name] for name,was_active in timers.items() if was_active):
        raise RuntimeError('R19 is committed but backup/reset timer activation needs attention')
    save(root/'state.private.json',{**state,'timers_active':output['timers_active']})
    R.verify_cloud(root/'state.private.json',destination_root+'completed-state-'+uuid.uuid4().hex[:8]+'.private.json')
    R.phase('R19 is live; archive verified obsolete demo releases and preview copies')
    try:
        cleaned=history.cleanup(root,state);save(root/'cleanup-result.private.json',cleaned)
        output['cleanup']={'passed':True,'archived_folders':len(cleaned['archived_folders']),
            'retired_containers':len(cleaned['retired_containers']),'retired_private_preview':cleaned['retired_private_preview'],
            'disk_free_bytes':cleaned['disk_free_after']}
    except Exception as error:
        # A historical-file cleanup failure must never downgrade a live database.
        output['cleanup']={'passed':False,'error_type':type(error).__name__,'retained_for_review':True}
        save(root/'cleanup-failure.private.json',R.failure_report(error))
    save(root/'public-result.private.json',output)
    R.verify_cloud(root/'public-result.private.json',destination_root+'public-result-'+uuid.uuid4().hex[:8]+'.private.json')
    print(json.dumps(output,indent=2),flush=True)


if __name__=='__main__':
    def terminate(_signum,_frame):raise KeyboardInterrupt('Maintenance interrupted')
    signal.signal(signal.SIGTERM,terminate)
    try:main()
    except (Exception,KeyboardInterrupt) as error:
        print(json.dumps(R.failure_report(error),indent=2),flush=True)
        R.phase('PUBLIC RELEASE STOPPED: '+(str(error) if isinstance(error,RuntimeError) else type(error).__name__))
        raise SystemExit(1)
