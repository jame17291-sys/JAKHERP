"""Cold-copy recovery and R19 rehearsal with the original PostgreSQL ownership.

Owner-operated on the exact demo VM. Briefly pauses the original app/database,
restarts both in a finally block, verifies the matched cold archives offsite,
then upgrades only an isolated copy. Never switches public routing or roles.
"""
import argparse
import configparser
import datetime
import fcntl
import hashlib
import ipaddress
import json
import os
from pathlib import Path, PurePosixPath
import pwd
import shutil
import signal
import socket
import subprocess
import tarfile
import time
import threading
import uuid
import traceback

import release as legacy
import demo_r19_rehearsal as plans

IMAGE = 'sha256:68a508aaa469b616a831fa574e37774cf968016e736a6dd9a039695a1461440a'
PARENT = 'sha256:c27f8cbb186ec99c01ce68e597c7452dd631a5bad5d950daa1c01cdc5e511452'
PG_IMAGE = 'sha256:0ea6700a3b4f0ae6ce746519073558aed4d88a79d8d07622a9a644946c7319c4'
OLD = 'jakh-maintenance-r14-live'
DB = 'jakh-access-presets-r1-a4-working-db'
VOLUMES = {'pg': 'jakh-access-presets-r1-a4-working-pg', 'data': 'jakh-access-presets-r1-a4-working-data'}
SUBNET = '10.82.19.0/28'
DB_IP = '10.82.19.2'
TABLES = ('res_users', 'res_company', 'res_partner', 'account_move', 'account_move_line',
          'project_project', 'sale_order', 'sale_order_line', 'purchase_order', 'purchase_order_line',
          'stock_move', 'stock_move_line', 'stock_picking', 'jakh_project_control_entry',
          'jakh_designer_design', 'jakh_designer_revision', 'jakh_designer_screen',
          'jakh_designer_screen_revision', 'jakh_designer_report', 'jakh_designer_automation',
          'jakh_designer_automation_receipt')
# Only native columns existing before upgrade are compared. The reviewed tour
# backfill is checked separately; it is the only allowed user-field change.
ACL_SQL = """SELECT md5(coalesce(string_agg(v, '' ORDER BY v),'')) FROM (
 SELECT json_build_array(n.nspname,c.relname,c.relkind,r.rolname,c.relacl)::text v
 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace JOIN pg_roles r ON r.oid=c.relowner
 WHERE n.nspname='public'
 UNION ALL SELECT json_build_array(datname,pg_get_userbyid(datdba),datacl)::text FROM pg_database WHERE datname='jakh_prod'
 UNION ALL SELECT json_build_array(rolname,rolsuper,rolinherit,rolcreaterole,rolcreatedb,rolcanlogin,rolpassword)::text FROM pg_authid
) s"""
WORK = None
CURRENT_PHASE = 'not started'
PUBLIC_STOP_STARTED = False
ORIGINAL_RESTART_CONFIRMED = False


def phase(text):
    global CURRENT_PHASE
    if not text.startswith('operation running'):
        CURRENT_PHASE = text
    try:
        print('R19 original-role recovery: ' + text, flush=True)
    except BrokenPipeError:
        # The operation belongs to systemd; disconnecting Cloud Shell must not
        # leave the original ERP stopped because its progress pipe disappeared.
        os.dup2(os.open(os.devnull, os.O_WRONLY), 1)


def run(*args, input=None, timeout=900):
    log = WORK / ('operation-' + uuid.uuid4().hex + '.private.log')
    with log.open('wb') as stream:
        os.chmod(log, 0o600)
        process = subprocess.Popen([str(a) for a in args], stdin=subprocess.PIPE if input is not None else subprocess.DEVNULL,
                                   stdout=stream, stderr=subprocess.STDOUT)
        try:
            if input is not None:
                process.stdin.write(input); process.stdin.close()
            start = time.monotonic(); next_update = 20
            while process.poll() is None:
                elapsed = time.monotonic() - start
                if elapsed >= timeout:
                    raise RuntimeError('Operation timed out; private diagnostic: ' + str(log))
                if elapsed >= next_update:
                    phase('operation running (%ds)' % elapsed); next_update += 20
                time.sleep(.2)
            if process.returncode:
                raise RuntimeError('Operation failed; private diagnostic: ' + str(log))
        finally:
            if process.poll() is None:
                process.terminate()
                try: process.wait(timeout=15)
                except subprocess.TimeoutExpired: process.kill(); process.wait()
    return log.read_bytes()


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''): value.update(block)
    return value.hexdigest()


def inspect(name):
    return json.loads(run('docker', 'inspect', name))[0]


def sql(container, user, text):
    return run('docker', 'exec', '-i', container, 'psql', '-XqAt', '-v', 'ON_ERROR_STOP=1',
               '-U', user, '-d', 'jakh_prod', input=('BEGIN READ ONLY;\n' + text + ';\nROLLBACK;\n').encode()).decode().strip()


def fingerprints(container, user, columns):
    result = {}
    for table, fields in columns.items():
        # Both names come from the fixed table allowlist and PostgreSQL's catalog.
        if table not in TABLES or any(not name.replace('_','').isalnum() for name in fields):
            raise RuntimeError('Unsafe protected column inventory')
        projection = ','.join('"%s"' % name for name in fields)
        result[table] = sql(container, user, 'SELECT md5(coalesce(string_agg(row_to_json(s)::text,\'\' ORDER BY id),\'\')) '
                           'FROM (SELECT %s FROM "%s") s' % (projection, table))
    return result


def safe_archive(path):
    with tarfile.open(path) as archive:
        for item in archive:
            name = PurePosixPath(item.name)
            if name.is_absolute() or '..' in name.parts or not (item.isdir() or item.isfile()):
                raise RuntimeError('Cold archive has links or unsafe members; retained for review')


def verify_cloud(path, destination):
    run('gcloud', 'storage', 'cp', path, destination, timeout=1800)
    remote = subprocess.Popen(['gcloud', 'storage', 'cat', destination], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    h = hashlib.sha256()
    deadline = threading.Timer(1800, remote.kill)
    deadline.start()
    try:
        for block in iter(lambda: remote.stdout.read(1024 * 1024), b''): h.update(block)
        if remote.wait(timeout=120) or h.hexdigest() != digest(path):
            raise RuntimeError('Offsite archive readback checksum differs')
    finally:
        deadline.cancel()
        if remote.poll() is None: remote.kill(); remote.wait()


def docker_subnets(networks):
    """Host/none networks can report null IPAM/Config instead of an array."""
    if not isinstance(networks,list): raise RuntimeError('Expected a Docker network array')
    result=[]
    for network in networks:
        if not isinstance(network,dict): raise RuntimeError('Invalid Docker network metadata')
        ipam=network.get('IPAM')
        if ipam is None: ipam={}
        if not isinstance(ipam,dict): raise RuntimeError('Invalid Docker IPAM metadata')
        configs=ipam.get('Config')
        if configs is None: configs=[]
        if not isinstance(configs,list): raise RuntimeError('Expected a Docker subnet array')
        for config in configs:
            if not isinstance(config,dict): raise RuntimeError('Invalid Docker subnet metadata')
            if config.get('Subnet'): result.append(config['Subnet'])
    return result


def failure_report(error):
    # No exception message, locals, configuration bodies or source lines: those
    # can contain customer values. File/line/function locate a software defect.
    return {'error_type':type(error).__name__,'phase':CURRENT_PHASE,
            'public_stop_started':PUBLIC_STOP_STARTED,'original_restart_confirmed':ORIGINAL_RESTART_CONFIRMED,
            'frames':[{'file':Path(frame.filename).name,'line':frame.lineno,'function':frame.name}
                      for frame in traceback.extract_tb(error.__traceback__)]}


def require_free_subnet(networks, routes):
    candidate = ipaddress.ip_network(SUBNET)
    for text in [*networks, *routes]:
        if text in ('default', '0.0.0.0/0'): continue
        value = ipaddress.ip_network(text, strict=False)
        if value.version == 4 and value.overlaps(candidate):
            raise RuntimeError('Rehearsal subnet overlaps an existing network or route')


def restore_pair(archives, destination):
    for name in VOLUMES:
        target = destination / name
        target.mkdir(mode=0o700)
        path = archives / (name + '.tar')
        safe_archive(path)
        run('docker', 'run', '--rm', '--network', 'none', '--user', '0:0',
            '-v', '%s:/copy:ro' % archives, '-v', '%s:/restore' % target,
            '--entrypoint', 'tar', IMAGE, '-C', '/restore', '-xf', '/copy/' + name + '.tar')


def main():
    global WORK, PUBLIC_STOP_STARTED, ORIGINAL_RESTART_CONFIRMED
    parser = argparse.ArgumentParser(description=__doc__); parser.parse_args()
    if os.getuid() != 0 or socket.gethostname() != 'instance-20261015-185136':
        raise RuntimeError('Run as root on the exact hosted ERP VM')
    if shutil.disk_usage('/').free < 3 * 1024**3:
        raise RuntimeError('At least 3 GiB free required; no services stopped')
    root = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases'
    WORK = root / ('public-r19-recovery-' + uuid.uuid4().hex[:12])
    WORK.mkdir(mode=0o700)
    os.umask(0o077)
    lock = open('/var/lib/jakh-demo-reset/reset.lock', 'a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    # The public DB volume and image are checked before any service stop.
    old, database = inspect(OLD), inspect(DB)
    if old['Image'] != PARENT or not old['State']['Running'] or database['Image'] != PG_IMAGE or not database['State']['Running']:
        raise RuntimeError('Original running public identities differ')
    expected_mounts = {m.get('Name') for m in database['Mounts']}
    if VOLUMES['pg'] not in expected_mounts or VOLUMES['data'] not in {m.get('Name') for m in old['Mounts']}:
        raise RuntimeError('Original public data mounts differ')
    config_paths = [m['Source'] for m in old['Mounts'] if m['Destination'] == '/run/control/clone.conf' and not m['RW']]
    if len(config_paths) != 1: raise RuntimeError('One retained private configuration required')
    config_path = Path(config_paths[0])
    if config_path.is_symlink(): raise RuntimeError('Linked configuration refused')
    config = configparser.ConfigParser(interpolation=None); config.read(config_path)
    if config['options']['db_name'] != 'jakh_prod' or config['options']['data_dir'] != '/var/lib/jakh-odoo':
        raise RuntimeError('Unexpected public configuration')
    env = dict(item.split('=',1) for item in database['Config']['Env'] if '=' in item)
    user = env['POSTGRES_USER']
    if env.get('PGDATA', '/var/lib/postgresql/data') != '/var/lib/postgresql/data':
        raise RuntimeError('Custom PostgreSQL directory needs separate recovery review')
    if sql(DB, user, "SELECT count(*) FROM pg_tablespace WHERE spcname NOT IN ('pg_default','pg_global')") != '0':
        raise RuntimeError('External tablespaces require a separate matched backup')
    legacy.require_restartable(OLD)
    phase('verify accepted candidate runtime before stopping the original demo')
    runtime = json.loads(run(*plans.runtime_probe_args(IMAGE)))
    expected = dict(legacy.MODULE_VERSIONS, jakh_ai='20.0.1.3.0', jakh_meeting='20.0.1.0.0')
    if runtime['jakh_versions'] != expected: raise RuntimeError('Candidate addon versions differ')
    phase('verify canonical runtime file hashes')
    run('docker', 'run', '--rm', '--network', 'none', '--user', '101:101', '--entrypoint', 'python', IMAGE,
        '-B', '-c', "import sys; from pathlib import Path; sys.path.insert(0,'/opt/jakh/scripts'); from build_framework_fork import verify_runtime; verify_runtime(Path('/opt/jakh-runtime'))")
    phase('check Docker subnet inventory and host routes')
    networks = json.loads(run('docker', 'network', 'inspect', *run('docker','network','ls','-q').decode().split()))
    routes = json.loads(run('ip','-j','route','show'))
    require_free_subnet(docker_subnets(networks),
                        [r['dst'] for r in routes if r.get('dst')])
    archives = WORK / 'checkpoint'; archives.mkdir(mode=0o700)
    bucket = json.loads(Path('/etc/jakh-backup/config.json').read_text())['bucket'].rstrip('/')
    if not bucket.startswith('gs://'): raise RuntimeError('Existing private cloud backup destination required')
    phase('take matched cold PostgreSQL/data checkpoint; demo briefly paused')
    stopped = time.monotonic()
    app_stopped = db_stopped = False
    try:
        PUBLIC_STOP_STARTED = True
        run('docker','stop','--time','60',OLD); app_stopped = True
        if sql(DB,user,"SELECT count(*) FROM pg_stat_activity WHERE datname='jakh_prod' AND pid<>pg_backend_pid() AND backend_type='client backend'") != '0':
            raise RuntimeError('Other clients still use the public database; checkpoint refused')
        cold_acl = sql(DB,user,ACL_SQL)
        columns = {}
        for table in TABLES:
            names = json.loads(sql(DB,user,"SELECT coalesce(json_agg(column_name ORDER BY ordinal_position),'[]') FROM information_schema.columns WHERE table_schema='public' AND table_name='%s'" % table))
            if names: columns[table] = [name for name in names if not (table == 'res_users' and name == 'tour_enabled')]
        before = fingerprints(DB,user,columns)
        installed = json.loads(sql(DB,user,"SELECT json_object_agg(name,latest_version) FROM ir_module_module WHERE state='installed'"))
        install = plans.module_plan(installed, runtime['modules'])
        update = plans.scoped_update_plan(installed,runtime['versions'])
        studio_sql = "SELECT md5(coalesce(string_agg(row_to_json(s)::text,'' ORDER BY id),'')) FROM (SELECT * FROM ir_ui_view WHERE name LIKE 'jakh.designer.%' OR name LIKE 'jakh.screen.%') s"
        fields_sql = "SELECT md5(coalesce(string_agg(row_to_json(s)::text,'' ORDER BY id),'')) FROM (SELECT id,name,model,ttype FROM ir_model_fields WHERE state='manual') s"
        studio_before = sql(DB,user,studio_sql)
        fields_before = sql(DB,user,fields_sql)
        tour_before = json.loads(sql(DB,user,"SELECT json_object_agg(id,tour_enabled) FROM res_users")) if 'res_users' in columns else {}
        run('docker','stop','--time','60',DB); db_stopped = True
        for name, volume in VOLUMES.items():
            run('docker','run','--rm','--network','none','--user','0:0','-v',volume+':/from:ro',
                '-v',str(archives)+':/copy','--entrypoint','tar',IMAGE,'-C','/from','-cf','/copy/'+name+'.tar','.')
    finally:
        # Inspect too: an interrupted stop may have completed before its caller returned.
        if db_stopped or not inspect(DB)['State']['Running']: run('docker','start',DB)
        for _ in range(90):
            p = subprocess.run(['docker','exec',DB,'pg_isready','-h','127.0.0.1','-U',user],capture_output=True)
            if p.returncode == 0: break
            time.sleep(1)
        else: raise RuntimeError('Original PostgreSQL restart failed; retained checkpoint requires attention')
        if app_stopped or not inspect(OLD)['State']['Running']: run('docker','start',OLD)
    pause_seconds = round(time.monotonic()-stopped,1)
    phase('original demo restarted; verify cold archives and cloud readback')
    legacy.require_restartable(OLD)
    legacy.HOSTNAME = 'demo.jakh.net'
    if not legacy.wait_http(legacy.gateway_port(), attempts=60):
        raise RuntimeError('Original demo did not answer after checkpoint; no upgrade attempted')
    ORIGINAL_RESTART_CONFIRMED = True
    hashes = {}
    for name in VOLUMES:
        path = archives / (name+'.tar'); safe_archive(path); hashes[path.name] = digest(path)
        verify_cloud(path,bucket+'/release-recovery/'+WORK.name+'/'+path.name)
    checkpoint = {'at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'archives_sha256':hashes,
                  'cloud_readback_verified':True,'original_demo_restarted':True,'pause_seconds':pause_seconds}
    (WORK/'baseline.private.json').write_text(json.dumps({'columns':columns,'fingerprints':before,'acl':cold_acl,'installed':installed,'studio_views':studio_before,'manual_fields':fields_before,'tour':tour_before},indent=2)+'\n')
    (WORK/'checkpoint.private.json').write_text(json.dumps(checkpoint,indent=2)+'\n')
    phase('restore physical copy with original roles, database ownership and ACLs')
    clone = WORK/'sandbox'; clone.mkdir(mode=0o700); restore_pair(archives,clone)
    token = WORK.name.rsplit('-',1)[-1]; net = 'jakh-r19-recovery-'+token
    db = net+'-db'; app = net+'-upgrade'
    run('docker','network','create','--internal','--subnet',SUBNET,net)
    created_db = False
    try:
        run('docker','create','--name',db,'--label','jakh.public-r19-recovery='+token,'--network',net,'--ip',DB_IP,
            '--memory','768m','-v',str(clone/'pg')+':/var/lib/postgresql/data',PG_IMAGE)
        created_db = True; run('docker','start',db)
        for _ in range(120):
            p = subprocess.run(['docker','exec',db,'pg_isready','-h','127.0.0.1','-U',user],capture_output=True)
            if p.returncode == 0: break
            time.sleep(1)
        else: raise RuntimeError('Recovered PostgreSQL did not become ready')
        if sql(db,user,ACL_SQL) != cold_acl or fingerprints(db,user,columns) != before:
            raise RuntimeError('Original-role recovered copy differs from checkpoint baseline')
        sandbox_conf = clone/'clone.conf'; shutil.copyfile(config_path,sandbox_conf)
        os.chown(sandbox_conf,101,101);sandbox_conf.chmod(0o400)
        phase('upgrade only the isolated original-role copy to R19')
        command = ['docker','run','--name',app,'--label','jakh.public-r19-recovery='+token,'--network',net,
                   '--add-host','db:'+DB_IP,*legacy.APP_HARDENING,'--memory','3g',
                   '-v',str(sandbox_conf)+':/run/control/clone.conf:ro','-v',str(clone/'data')+':/var/lib/jakh-odoo',
                   '--entrypoint','python',IMAGE,'-B','-m','jakh_erp','-c','/run/control/clone.conf','-d','jakh_prod',
                   '--no-http','--stop-after-init','--max-cron-threads','0','-u',','.join(update)]
        if install: command += ['-i',','.join(install)]
        run(*command, timeout=1800)
        if fingerprints(db,user,columns) != before:
            raise RuntimeError('Protected original records differ after upgrade; private copy retained for review')
        versions = json.loads(sql(db,user,"SELECT json_object_agg(name,latest_version) FROM ir_module_module WHERE state='installed' AND name LIKE 'jakh_%'"))
        if versions != expected: raise RuntimeError('Installed R19 versions differ')
        if sql(db,user,fields_sql) != fields_before or sql(db,user,studio_sql) != studio_before:
            raise RuntimeError('Studio manual fields or published custom view contents differ')
        tour_after = json.loads(sql(db,user,"SELECT json_object_agg(id,tour_enabled) FROM res_users"))
        if any(tour_after.get(uid) != value and not (value is True and tour_after.get(uid) is False) for uid,value in tour_before.items()):
            raise RuntimeError('Unexpected onboarding tour backfill')
        result = {'stage':'r19-original-role-physical-recovery','passed':True,**checkpoint,
                  'image':IMAGE,'original_roles_and_acls_recovered':True,'protected_tables_unchanged':len(before),
                  'studio_manual_fields_preserved':True,'studio_published_views_preserved':True,'installed_jakh_versions':versions,
                  'public_cutover_performed':False,'public_erp_image_unchanged':inspect(OLD)['Image']==PARENT,
                  'sandbox_removed':False,'checkpoint_directory':str(archives)}
        # Remove only resources created in this invocation after proving their label.
        for name in (app,db):
            if inspect(name)['Config'].get('Labels',{}).get('jakh.public-r19-recovery') != token:
                raise RuntimeError('Sandbox cleanup identity differs')
            run('docker','rm','-f',name)
        run('docker','network','rm',net);shutil.rmtree(clone)
        result['sandbox_removed']=True
        (WORK/'rehearsal.private.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result,indent=2),flush=True)
    except BaseException:
        phase('rehearsal stopped; public demo remains on its original image; private evidence retained at '+str(WORK))
        # Stop any owned sandbox DB, retaining files for review. Never remove
        # an unrelated container or restart the failed upgrade automatically.
        if created_db and inspect(db)['Config'].get('Labels',{}).get('jakh.public-r19-recovery') == token:
            run('docker','stop','--time','30',db)
        raise


if __name__ == '__main__':
    def terminate(_signum,_frame): raise KeyboardInterrupt('Operator interrupted recovery rehearsal')
    signal.signal(signal.SIGTERM,terminate)
    try: main()
    except (Exception,KeyboardInterrupt) as error:
        report=failure_report(error)
        if WORK is not None and WORK.is_dir():
            try: (WORK/'failure.private.json').write_text(json.dumps(report,indent=2)+'\n')
            except OSError: pass
        print(json.dumps(report,indent=2),flush=True)
        phase('STOPPED: '+(str(error) if isinstance(error,RuntimeError) else type(error).__name__))
        raise SystemExit(1)
