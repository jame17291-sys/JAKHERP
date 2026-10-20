"""Prepare the reviewed R4 login against the retained production DB/data.

LOCAL SOURCE ONLY until root reviews and invokes prepare after rehearsal passes.
No route exposure, automatic rollback, deletion or database replacement exists
here. Failure holds the exact stage, retaining the stopped app and all evidence.
"""
import argparse
import hashlib
import http.client
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import time
import traceback

RELEASE='jakh-login-option1-20261020-r4'
A3=Path('/home/jame17291/.jakh-releases/login-option1-20261020-r4-operator-a3')
A3_SHA='e0d5d5214e27f6c70c2f3657ae0c748e36e300ef4420bc3c12b174f6b8d5e29b'
A3_MANIFEST_SHA='3d28d1201013ef16919701a5bb7558355110ee44147061a36e7bcd1c7aefaac4'
RECOVERY_SHA='8b04dd1c6341329ffec7ed9aaf56870dc5b75013d19539bfbc783d2f658a9e76'
WORKER_SHA='112bbcaead773ac72f019d8c605a14543504a46cc5ca8868d1cf709e77e158a0'
GUARD_SHA='b787d0463543dfed726276b3a5387a6b41b0fb5f94968165b537488fbc3cd056'
HERE=Path(__file__).resolve().parent
ROOT=Path('/home/jame17291/.jakh-releases/login-option1-20261020-r4-final-runtime')
NET='jakh-access-presets-r1-a4-working-net'
DATA_VOLUME='jakh-access-presets-r1-a4-working-data'
MIGRATION='jakh-login-r4-final-view-migration'
CANDIDATE='jakh-login-r4-final-candidate'
CURRENT_STAGE='before-preflight'
OWNS_ROOT=False


def require(condition,message):
    if not condition:raise RuntimeError(message)


def sha(data):return hashlib.sha256(data).hexdigest()


def file_sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
    return digest.hexdigest()


def private_json(path,value,uid=0,mode=0o600):
    data=(json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    with os.fdopen(fd,'wb') as out:
        os.fchown(out.fileno(),uid,uid);os.fchmod(out.fileno(),mode)
        out.write(data);out.flush();os.fsync(out.fileno())
    directory_fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(directory_fd)
    finally:os.close(directory_fd)
    return sha(data)


def stage(name):
    global CURRENT_STAGE
    CURRENT_STAGE=name
    private_json(ROOT/(name+'.private.json'),{'stage':name,'release':RELEASE,'time_unix':time.time()})
    print('LOGIN_FINAL_STAGE '+name,flush=True)


def source_module():
    require(file_sha(A3/'controller.py')==A3_SHA,'Reviewed A3 controller source changed')
    require(file_sha(HERE/'login_recovery.py')==RECOVERY_SHA,'Tested recovery source changed')
    require(file_sha(A3/'migrate_login.py')==WORKER_SHA,'Reviewed worker source changed')
    require(file_sha(A3/'promoted_launcher.py')==GUARD_SHA,'Reviewed launcher source changed')
    spec=importlib.util.spec_from_file_location('reviewed_a3_controller',A3/'controller.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.verify_operator(A3_MANIFEST_SHA)
    return module


def inventory(data):
    info=data.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid==101 and info.st_gid==101,
            'Ordinary UID/GID101 retained data root required')
    result={'.':{'mode':stat.S_IMODE(info.st_mode),'uid':info.st_uid,'gid':info.st_gid,
                 'size':None,'sha256':None}}
    for folder,dirs,files in os.walk(data,followlinks=False):
        for name in dirs+files:
            path=Path(folder)/name;info=path.lstat()
            require(stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode),'Linked or special app data refused')
            require(info.st_uid==101 and info.st_gid==101,'Retained UID/GID101 app data required')
            result[str(path.relative_to(data))]={'mode':stat.S_IMODE(info.st_mode),'uid':info.st_uid,
                'gid':info.st_gid,'size':info.st_size if path.is_file() else None,
                'sha256':file_sha(path) if path.is_file() else None}
    return result


def no_other_clients(reviewed,bootstrap,database,log):
    query="SELECT to_json(count(*)) FROM pg_stat_activity WHERE datname=current_database() "
    query+="AND pid<>pg_backend_pid() AND (backend_type='client backend' OR backend_type IS NULL)"
    count=reviewed.private_select(reviewed.OLDDB,bootstrap,database,query,log)
    require(count==0,'Another database client remains; leave application stopped for review')


def run_backup(command,output,log):
    with output.open('xb') as stream,log.open('ab') as errors:
        result=subprocess.run(command,stdout=stream,stderr=errors)
        stream.flush();os.fsync(stream.fileno())
    output.chmod(0o600)
    require(result.returncode==0,'Private backup failed; retained diagnostics require review')
    require(output.stat().st_size>0,'Empty private backup refused')


def health(reviewed):
    candidate=reviewed.inspect(CANDIDATE)
    require(candidate['Image']==reviewed.IMAGE,'Private health candidate image differs')
    networks=candidate['NetworkSettings']['Networks']
    require(set(networks)=={NET},'Private health candidate joined an unexpected network')
    host=networks[NET]['IPAddress']
    require(bool(host),'Private candidate internal network address is missing')
    deadline=time.monotonic()+60
    while time.monotonic()<deadline:
        connection=http.client.HTTPConnection(host,8069,timeout=3)
        try:
            connection.request('GET','/web/login',headers={'Host':'jakh.net','X-Forwarded-Proto':'https'})
            response=connection.getresponse();body=response.read(1024*1024)
            if response.status==200 and b'csrf_token' in body and b'PROJECT COMMAND CENTRE' in body:
                return {'host':host,'port':8069,'scheme':'http'}
        except (OSError,http.client.HTTPException):pass
        finally:connection.close()
        time.sleep(1)
    raise RuntimeError('Private candidate login did not become ready; no route changed')


def prepare(args):
    global OWNS_ROOT
    require(os.getuid()==0,'Existing Docker and private backup access requires root')
    require(file_sha(Path(__file__))==args.self_sha256,'Pinned final controller source differs')
    reviewed=source_module()
    app,db,data,old,config,password,bootstrap=reviewed.source_facts()
    del password
    require(not ROOT.exists(),'A previous final attempt exists; never retry/adopt it automatically')
    require(old['db_ip']=='10.64.0.66' and app['NetworkSettings']['Networks'][NET]['IPAddress']=='10.64.0.67',
            'Exact original database/application network identities required')
    require(db['NetworkSettings']['Networks'][NET]['IPAddress']==old['db_ip'],'Original DB network differs')
    mounts={m['Destination']:m for m in app['Mounts']}
    require(mounts['/var/lib/jakh-odoo'].get('Name')==DATA_VOLUME,'Exact retained app data volume required')
    names=subprocess.check_output(['docker','container','ls','-a','--format','{{.Names}}']).decode().splitlines()
    require(MIGRATION not in names and CANDIDATE not in names,'Final container name already exists; refuse adoption')
    running_ids=subprocess.check_output(['docker','ps','-q','--no-trunc']).decode().split()
    running=json.loads(subprocess.check_output(['docker','inspect',*running_ids]))
    require(all(c['Id']==reviewed.OLDAPP_ID or not any(m.get('RW') and m.get('Source')==str(data)
                for m in c['Mounts']) for c in running),'Another running app mounts retained data writable')
    ROOT.mkdir(mode=0o700);OWNS_ROOT=True
    backup=ROOT/'stopped-source-backup';backup.mkdir(mode=0o700)
    recovery=ROOT/'recovery';recovery.mkdir(mode=0o700);os.chown(recovery,101,101)
    log=ROOT/'controller-private.log'
    stage('preflight')
    before=inventory(data)
    measured=sum(v['size'] or 0 for v in before.values())
    dbbytes=reviewed.private_select(reviewed.OLDDB,bootstrap,old['database'],
        'SELECT to_json(pg_database_size(current_database()))',log)
    require(isinstance(dbbytes,int) and dbbytes>0,'Measured retained database size required')
    require(shutil.disk_usage(ROOT).free>max(2_000_000_000,measured*2+dbbytes*2+500_000_000),
            'Insufficient safe space for fresh stopped-source backups')
    config_path=ROOT/'serving.conf';reviewed.write_private(config_path,config)
    facts=dict(old);facts.update(release=RELEASE,candidate_image_id=reviewed.IMAGE,
        source_manifest_sha256=reviewed.MANIFEST,runtime_manifest_sha256=reviewed.RUNTIME,
        launcher_sha256=GUARD_SHA,config_sha256=sha(config))
    facts['module_versions']={**old['module_versions'],'jakh_branding':'20.0.1.9.0'}
    facts_path=ROOT/'launcher-facts.private.json';facts_sha=private_json(facts_path,facts,uid=101,mode=0o400)
    mount_args=['--mount','type=volume,src='+DATA_VOLUME+',dst=/var/lib/jakh-odoo']
    for source,destination in [(config_path,'clone.conf'),(facts_path,'facts.json'),
        (A3/'promoted_launcher.py','promoted_launcher.py'),(A3/'migrate_login.py','migrate_login.py'),
        (A3/'parent-template.xml','parent-template.xml'),(HERE/'login_recovery.py','login_recovery.py')]:
        mount_args+=['--mount','type=bind,src='+str(source)+',dst=/run/control/'+destination+',readonly']
    migration_mounts=mount_args+['--mount','type=bind,src='+str(recovery)+',dst=/run/control/recovery']
    common=['--network',NET,'--add-host','db:'+facts['db_ip'],'--user','101:101','--read-only',
        '--cap-drop','ALL','--security-opt','no-new-privileges','--tmpfs','/tmp:rw,noexec,nosuid,size=128m']
    intent={'release':RELEASE,'source_app_id':app['Id'],'source_db_id':db['Id'],
        'source_image_id':app['Image'],'candidate_image_id':reviewed.IMAGE,'data_volume':DATA_VOLUME,
        'network':NET,'facts_sha256':facts_sha,'config_sha256':sha(config),'recovery_source_sha256':RECOVERY_SHA,
        'worker_sha256':WORKER_SHA,'gateway_route_changes_permitted':False,
        'same_business_database':True,'automatic_rollback_permitted':False}
    private_json(ROOT/'prepare-intent.private.json',intent)
    # All inputs, names, configuration, backup paths and free space are ready.
    stage('stopping-original-app')
    reviewed.docker('stop','--time','45',reviewed.OLDAPP,stdout=subprocess.DEVNULL)
    require(not reviewed.inspect(reviewed.OLDAPP)['State']['Running'],'Original app is still running')
    no_other_clients(reviewed,bootstrap,old['database'],log)
    stage('fresh-stopped-source-backup')
    before=inventory(data)
    dump=backup/'database.dump'
    run_backup(['docker','exec','--user','999:999',reviewed.OLDDB,'pg_dump','-U',bootstrap,
        '-Fc','-d',old['database']],dump,log)
    archive=backup/'application-data.tar'
    reviewed.run_logged(['tar','--numeric-owner','--acls','--xattrs','--one-file-system','-cpf',str(archive),
        '-C',str(data),'.'],log)
    archive.chmod(0o600)
    with archive.open('rb') as stream:os.fsync(stream.fileno())
    require(archive.stat().st_size>0,'Empty app data backup refused')
    reviewed.run_logged(['tar','--numeric-owner','--acls','--xattrs','--compare','--file',str(archive),
        '-C',str(data)],log)
    require(inventory(data)==before,'Application data changed during stopped-source backup')
    no_other_clients(reviewed,bootstrap,old['database'],log)
    backups={'database_dump_sha256':file_sha(dump),'application_data_tar_sha256':file_sha(archive),
        'application_inventory_sha256':sha((json.dumps(before,sort_keys=True,separators=(',',':'))+'\n').encode()),
        'application_files_modes_uid_gid_preserved':True,'source_app_stopped':True}
    private_json(backup/'backup-receipt.private.json',backups)
    stage('targeted-login-migration')
    reviewed.run_logged(['docker','run','--name',MIGRATION,*common,*migration_mounts,
        '--entrypoint','/usr/local/bin/python',reviewed.IMAGE,'-B','/run/control/login_recovery.py','migrate',
        '--facts-sha256',facts_sha,'--worker-sha256',WORKER_SHA],ROOT/'migration-private.log')
    require(inventory(data)==before,'Application data changed during targeted login migration')
    before_path=recovery/'before-migration.private.json';after_path=recovery/'after-migration.private.json'
    before_sha=file_sha(before_path);after_sha=file_sha(after_path)
    after=json.loads(after_path.read_bytes())
    require(after['worker_completed'] is True and after['bounded_recovery_permitted'] is True
        and after['before_sha256']==before_sha,'Verified paired recovery receipts required')
    stage('starting-private-candidate')
    reviewed.docker('run','-d','--name',CANDIDATE,*common,'-p','127.0.0.1:28069:8069',*mount_args,
        '--entrypoint','/usr/local/bin/python',reviewed.IMAGE,'-B','/run/control/promoted_launcher.py','serve',
        '--facts','/run/control/facts.json','--facts-sha256',facts_sha,'--config','/run/control/clone.conf',
        '--cron-threads','0',stdout=subprocess.DEVNULL)
    private_test_target=health(reviewed)
    candidate=reviewed.inspect(CANDIDATE)
    require(not reviewed.inspect(reviewed.OLDAPP)['State']['Running'],'Original app unexpectedly restarted')
    require(set(candidate['NetworkSettings']['Networks'])=={NET},'Private candidate joined an unexpected network')
    require(reviewed.inspect(reviewed.OLDDB)['Id']==db['Id'],'Retained DB identity changed')
    receipt={**intent,**backups,'status':'private-candidate-ready-awaiting-root-tests','candidate_id':candidate['Id'],
        'requested_loopback_port':28069,'private_test_target':private_test_target,
        'candidate_private_ip':candidate['NetworkSettings']['Networks'][NET]['IPAddress'],
        'before_receipt_sha256':before_sha,'after_receipt_sha256':after_sha,
        'recovery_directory':str(recovery),'facts_path':str(facts_path),'config_path':str(config_path),
        'original_app_stopped':True,'cron_threads':0,'public_route_changed':False}
    receipt_sha=private_json(ROOT/'prepared-receipt.private.json',receipt)
    stage('private-candidate-ready')
    print('LOGIN_FINAL_PREPARED '+json.dumps({'requested_loopback_port':28069,
        'private_test_target':private_test_target,'same_business_database':True,
        'original_app_stopped':True,'public_route_changed':False,'receipt_sha256':receipt_sha}),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare',));parser.add_argument('--self-sha256',required=True)
    args=parser.parse_args()
    try:prepare(args)
    except BaseException as error:
        if OWNS_ROOT:
            path=ROOT/'HELD.private.json'
            if not path.exists():private_json(path,{'stage':CURRENT_STAGE,'exception_type':type(error).__name__,
                'private_traceback':traceback.format_exc(),'automatic_retry_permitted':False,
                'automatic_rollback_permitted':False})
        print('LOGIN_FINAL_HELD '+json.dumps({'stage':CURRENT_STAGE,'exception_type':type(error).__name__,
            'automatic_retry_permitted':False,'automatic_rollback_permitted':False}),flush=True)
        raise SystemExit(2)


if __name__=='__main__':main()
