"""Fresh synthetic container enrollment and matched restore; no customer/VM deployment.

Requires Docker on an isolated Linux runner. Creates only a new random Compose
project and private work directory. Retains volumes/backups; stops its own services.
No production secrets, gateway routing, cloud credentials or demo reset are used.
"""
import argparse
import ast
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import time
from urllib.request import Request, build_opener, HTTPCookieProcessor, ProxyHandler
from http.cookiejar import CookieJar

ROOT = Path(__file__).resolve().parents[1]


def checked(args, **kwargs):
    kwargs.setdefault('check', True)
    return subprocess.run(args, **kwargs)


def jsonrpc(client, url, params):
    request = Request(url, data=json.dumps({'jsonrpc':'2.0','method':'call','id':1,'params':params}).encode(), headers={'Content-Type':'application/json'})
    with client.open(request, timeout=30) as response:
        return json.load(response)


def authenticate(base, database, login, password):
    client = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
    answer = jsonrpc(client, base+'/web/session/authenticate', {'db':database,'login':login,'password':password})
    return client, bool(answer.get('result', {}).get('uid'))


def bridge_http_base(networks, network):
    """Use the selected isolated Linux bridge, never a guessed/public endpoint.

    Docker internal networks permit host access to container IPs. A published
    localhost port is not the acceptance path for this internal-only fixture.
    """
    address=ipaddress.IPv4Address(networks[network]['IPAddress'])
    if not address.is_private or address.is_loopback or address.is_unspecified or address.is_multicast:
        raise ValueError('Expected the private address of the isolated customer bridge')
    return f'http://{address}:8069'


def selected_container_id(compose, service):
    # Backup intentionally stops the app. Compose ps without --all omits it.
    identity=compose('ps','--all','-q',service,capture_output=True,text=True).stdout.strip()
    if not re.fullmatch(r'[a-f0-9]{64}',identity):
        raise RuntimeError('Expected exactly one container in the selected synthetic project')
    return identity


def digest(path):
    value=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):value.update(block)
    return value.hexdigest()


def source_addon_versions():
    """Compare CI's newly built image with its exact checkout, not an old release."""
    versions={}
    for manifest in sorted((ROOT/'addons').glob('*/__manifest__.py')):
        value=ast.literal_eval(manifest.read_text())['version']
        if not isinstance(value,str) or not value:
            raise ValueError('Expected an explicit source addon version')
        versions[manifest.parent.name]=value
    if not versions:
        raise ValueError('No maintained source addon manifests found')
    return versions


def verify_candidate(image):
    sys.path.insert(0,str(ROOT/'deploy/release'))
    from build_demo_candidate import CHECK
    versions=source_addon_versions()
    profile=json.loads((ROOT/'deploy/runtime-modules.json').read_text())
    modules=profile['installedModules']
    if not modules:
        raise ValueError('No reviewed runtime modules found')
    base=['docker','run','--rm','--pull','never','--network','none','--user','101:101','--entrypoint','python',image]
    checked(base+['-m','pip','--disable-pip-version-check','--no-cache-dir','check'],stdout=sys.stderr)
    checked(base+['-c',CHECK,json.dumps(versions),json.dumps(modules)],stdout=sys.stderr)


def run(image):
    if not re.fullmatch(r'sha256:[a-f0-9]{64}',image):
        raise ValueError('Use the immutable locally inspected candidate image ID')
    verify_candidate(image)
    os.umask(0o077)
    token=secrets.token_hex(6);project='jakh-fresh-'+token
    directory=ROOT/'work'/project;directory.mkdir(mode=0o700,parents=True,exist_ok=False)
    secret_dir=directory/'secrets'
    checked([sys.executable,'-B',str(ROOT/'scripts/generate_secrets.py'),'--destination',str(secret_dir)],stdout=subprocess.DEVNULL)
    database='jakh_fresh_'+token;role='jakh_app_'+token;owner='owner-'+token+'@jakh.example'
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env=dict(os.environ,JAKH_DATABASE=database,JAKH_DB_USER=role,JAKH_OWNER_LOGIN=owner,
             JAKH_SECRETS_DIR=str(secret_dir),JAKH_HTTP_PORT=str(port),COMPOSE_PROJECT_NAME=project)
    override=directory/'compose-override.json'
    override.write_text(json.dumps({'services':{'app':{'image':image,'pull_policy':'never','restart':'no'},'db':{'restart':'no'}},'networks':{'private':{'internal':True}}}))
    command=['docker','compose','--project-name',project,'-f',str(ROOT/'deploy/compose.yaml'),'-f',str(override)]
    def compose(*args,**kwargs):return checked(command+list(args),env=env,**kwargs)
    def cid(service):return selected_container_id(compose,service)
    database_container=None
    def sql(query,db=None):
        nonlocal database_container
        if database_container is None:database_container=cid('db')
        return checked(['docker','exec',database_container,'psql','-X','-v','ON_ERROR_STOP=1','-U','jakh_cluster_admin','-d',db or database,'-At','-c',query],capture_output=True,text=True).stdout.strip()
    def endpoint(container,own_project):
        networks=json.loads(checked(['docker','inspect','--format','{{json .NetworkSettings.Networks}}',container],capture_output=True,text=True).stdout)
        return bridge_http_base(networks,own_project+'_private')
    def fingerprint(db,query=None):
        query=query or sql
        # All public rows and sequences, including credentials/configuration, are hashed privately.
        tables=query("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename",db).splitlines()
        result={}
        for table in tables:
            assert re.fullmatch(r'[a-zA-Z_][a-zA-Z_0-9]*',table)
            result[table]=query(f'''SELECT count(*)||':'||md5(coalesce(string_agg(to_jsonb(t)::text, E'\\n' ORDER BY to_jsonb(t)::text COLLATE "C"),'')) FROM "{table}" t''',db)
        for name in query("SELECT sequencename FROM pg_sequences WHERE schemaname='public' ORDER BY sequencename",db).splitlines():
            assert re.fullmatch(r'[a-zA-Z_][a-zA-Z_0-9]*',name)
            result['sequence:'+name]=query(f"SELECT last_value::text||':'||is_called::text FROM \"{name}\"",db)
        result['permissions:relations']=query("SELECT md5(coalesce(string_agg(c.relname||':'||pg_get_userbyid(c.relowner)||':'||coalesce(c.relacl::text,''), ',' ORDER BY c.relname),'')) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'",db)
        result['permissions:functions']=query("SELECT md5(coalesce(string_agg(p.proname||':'||pg_get_function_identity_arguments(p.oid)||':'||pg_get_userbyid(p.proowner)||':'||coalesce(p.proacl::text,''), ',' ORDER BY p.proname,pg_get_function_identity_arguments(p.oid)),'')) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public'",db)
        result['permissions:extensions']=query("SELECT md5(coalesce(string_agg(extname||':'||pg_get_userbyid(extowner), ',' ORDER BY extname),'')) FROM pg_extension",db)
        result['permissions:database']=query("SELECT pg_get_userbyid(datdba)||':'||coalesce(datacl::text,'') FROM pg_database WHERE datname=current_database()",db)
        return result
    proof={'stage':'started','scope':'isolated synthetic Docker customer only','image':image,'project':project,'deployed':False}
    def phase(name):
        proof['stage']=name
        print('Fresh customer acceptance: '+name,file=sys.stderr,flush=True)
    recovery_command=None
    try:
        compose('up','-d','db',stdout=subprocess.DEVNULL)
        for _ in range(120):
            if checked(['docker','exec',cid('db'),'pg_isready','-h','127.0.0.1','-U','jakh_cluster_admin'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False).returncode==0:break
            time.sleep(1)
        else:raise RuntimeError('Fresh PostgreSQL did not become ready')
        phase('fresh-initialization')
        with (directory/'init.private.log').open('w') as log:
            compose('run','--rm','--no-deps','-T','app','init',stdout=log,stderr=subprocess.STDOUT)
        assert sql('SELECT count(*) FROM account_move')=='0'
        assert sql('SELECT count(*) FROM jakh_wip_policy')=='0'
        assert sql('SELECT count(*) FROM jakh_payment_certificate')=='0'
        assert sql("SELECT count(*) FROM res_users WHERE login='admin'")=='0'
        assert sql(f"SELECT rolsuper::text||':'||rolcreatedb::text||':'||rolcreaterole::text FROM pg_roles WHERE rolname='{role}'",'postgres')=='false:false:false'
        sql('CREATE ROLE jakh_other_customer NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE','postgres')
        assert sql(f"SELECT has_database_privilege('jakh_other_customer','{database}','CONNECT')",'postgres')=='f'
        with (directory/'repeat-init.private.log').open('w') as log:
            second=subprocess.run(command+['run','--rm','--no-deps','-T','app','init'],env=env,stdout=log,stderr=subprocess.STDOUT)
        assert second.returncode!=0,'Initialization must refuse an enrolled database'
        phase('owner-access')
        compose('up','-d','--no-build','app',stdout=subprocess.DEVNULL)
        base=endpoint(cid('app'),project)
        password=(secret_dir/'owner-password').read_text().strip()
        for _ in range(120):
            try:
                client,ok=authenticate(base,database,owner,password)
                if ok:break
            except (OSError,ValueError):pass
            time.sleep(1)
        else:raise RuntimeError('Fresh owner sign-in failed')
        assert not authenticate(base,database,'admin','admin')[1]
        result=jsonrpc(client,base+'/web/session/get_session_info',{})
        assert result.get('result',{}).get('username')==owner
        wrong=authenticate(base,'postgres',owner,password)[1];assert not wrong
        compose('stop','app',stdout=subprocess.DEVNULL)
        phase('matched-backup-and-restore')
        before=fingerprint(database)
        dump=directory/'database.dump'
        with dump.open('wb') as stream:checked(['docker','exec',cid('db'),'pg_dump','-U','jakh_cluster_admin','-Fc',database],stdout=stream)
        data=directory/'application-data'
        checked(['docker','cp',cid('app')+':/var/lib/jakh-odoo',str(data)],stdout=subprocess.DEVNULL)
        # Root-owned volume files require a read-only helper to inventory consistently.
        store_inventory='''import hashlib,json;from pathlib import Path
p=Path('/data');print(json.dumps({str(x.relative_to(p)):hashlib.sha256(x.read_bytes()).hexdigest() for x in p.rglob('*') if x.is_file()},sort_keys=True))'''
        volume=project+'_filestore'
        def inventory(source,kind='volume'):
            return checked(['docker','run','--rm','--network','none','--mount',f'type={kind},src={source},dst=/data,readonly','--entrypoint','python',image,'-c',store_inventory],capture_output=True,text=True).stdout.strip()
        original_files=inventory(volume)
        assert inventory(str(data),'bind')==original_files,'Saved application checkpoint differs from stopped source'
        # Restore the same customer identity on a completely separate stack.
        # Database name, enrollment marker and filestore path remain matched;
        # no marker editing or re-enrollment of populated data is permitted.
        recovery_project=project+'-restore'
        recovery_command=command.copy();recovery_command[recovery_command.index('--project-name')+1]=recovery_project
        def recovery_compose(*args,**kwargs):return checked(recovery_command+list(args),env=env,**kwargs)
        recovery_compose('up','-d','db',stdout=subprocess.DEVNULL)
        recovery_db=selected_container_id(recovery_compose,'db')
        for _ in range(120):
            ready=checked(['docker','exec',recovery_db,'pg_isready','-h','127.0.0.1','-U','jakh_cluster_admin'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
            if ready.returncode==0:break
            time.sleep(1)
        else:raise RuntimeError('Recovery PostgreSQL did not become ready')
        def recovery_sql(query,db=None):
            return checked(['docker','exec',recovery_db,'psql','-X','-v','ON_ERROR_STOP=1','-U','jakh_cluster_admin','-d',db or database,'-At','-c',query],capture_output=True,text=True).stdout.strip()
        assert recovery_sql("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")=='0'
        with dump.open('rb') as stream:checked(['docker','exec','-i',recovery_db,'pg_restore','-U',role,'--exit-on-error','-d',database],stdin=stream)
        phase('restore-reconciliation')
        assert fingerprint(database,recovery_sql)==before
        recovery_compose('create','--no-build','app',stdout=subprocess.DEVNULL)
        restored_volume=recovery_project+'_filestore'
        checked(['docker','run','--rm','--network','none','--mount',f'type=bind,src={data},dst=/source,readonly','--mount',f'type=volume,src={restored_volume},dst=/target','--entrypoint','python',image,'-c',"import shutil,os;from pathlib import Path;shutil.copytree('/source','/target',dirs_exist_ok=True);[os.chown(p,101,101) for p in [Path('/target'),*Path('/target').rglob('*')]]"],stdout=subprocess.DEVNULL)
        assert inventory(restored_volume)==original_files
        recovery_sql('CREATE ROLE jakh_other_customer NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE','postgres')
        assert recovery_sql(f"SELECT has_database_privilege('jakh_other_customer','{database}','CONNECT')",'postgres')=='f'
        phase('restored-owner-access')
        recovery_compose('up','-d','--no-build','app',stdout=subprocess.DEVNULL)
        recovered_app=selected_container_id(recovery_compose,'app')
        base=endpoint(recovered_app,recovery_project)
        for _ in range(120):
            try:
                recovered_client,ok=authenticate(base,database,owner,password)
                if ok:break
            except (OSError,ValueError):pass
            time.sleep(1)
        else:raise RuntimeError('Restored owner sign-in failed')
        restored_session=jsonrpc(recovered_client,base+'/web/session/get_session_info',{})
        assert restored_session.get('result',{}).get('username')==owner
        phase('source-reconciliation')
        assert fingerprint(database)==before,'Source changed during restore test'
        proof.update(stage='passed',fresh_empty=True,default_admin_removed=True,owner_login_passed=True,
                     database_isolation=True,http_access_scope='runner to isolated internal bridge IP',reinitialization_refused=True,restored_rows_and_sequences_match=True,restored_database_permissions_match=True,
                     restored_application_files_match=True,restored_owner_login_passed=True,source_unchanged=True,dump_sha256=digest(dump),
                     application_files_sha256=hashlib.sha256(original_files.encode()).hexdigest())
        (directory/'proof.json').write_text(json.dumps(proof,indent=2)+'\n')
        print(json.dumps(proof,indent=2))
        return proof
    except Exception as error:
        proof.update(stage='failed',failed_phase=proof['stage'],error_type=type(error).__name__)
        (directory/'proof.json').write_text(json.dumps(proof,indent=2)+'\n')
        # A sign-in timeout alone cannot distinguish startup, routing or identity
        # failures. Keep bounded service diagnostics private and redact below.
        commands=[('source-app',command)]
        if recovery_command:commands.append(('restored-app',recovery_command))
        for name, diagnostic_command in commands:
            diagnostic=subprocess.run(diagnostic_command+['logs','--no-color','--tail','40','app'],env=env,capture_output=True,text=True,check=False)
            (directory/(name+'.private.log')).write_text(diagnostic.stdout+diagnostic.stderr)
        for log in directory.glob('*.private.log'):
            tail='\n'.join(log.read_text(errors='replace').splitlines()[-12:])
            for secret in secret_dir.iterdir():tail=tail.replace(secret.read_text().strip(),'[redacted]')
            print(log.name+':\n'+tail,file=sys.stderr)
        raise
    finally:
        if recovery_command:
            subprocess.run(recovery_command+['stop','app','db'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
        compose('stop','app','db' ,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--image',required=True)
    args=parser.parse_args();run(args.image)


if __name__=='__main__':main()
