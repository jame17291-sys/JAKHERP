"""Fresh private login rehearsal; final cutover is a separate explicit action."""
import argparse,configparser,hashlib,ipaddress,json,os,re,secrets,shutil,stat,subprocess,tarfile,time,traceback
from pathlib import Path,PurePosixPath

RELEASE='jakh-login-option1-20261020-r4'
PARENT='sha256:7be66828af1f7f084a09b2e487a9e2576172c30fc33504a10dd3b06641ca8afb'
IMAGE='sha256:fbbbd25b2c0680ece15224af83a5c52d76db000da557c47c5d3e340ecda19b88'
MANIFEST='5be24ed484271bd6a94b5a1846201295d2d825033d56be814a8eff97fe24831a'
RUNTIME='675feca53194a64326c826bc86cbb85a39d8bc36a36e0a136f7db85cdb1f6750'
OLDAPP='jakh-access-presets-r1-erp-a4-live'
OLDAPP_ID='2933afaaa5ef817d5d9bdb366c3cb6465ec4f75f1d8d4f908a6f925b37246d53'
OLDDB='jakh-access-presets-r1-a4-working-db'
OLDDB_ID='1bdf082e639caef5d144a6aacdb4c7d41363c70fba55fe12863b5952b5d4abfe'
PGIMAGE='sha256:0ea6700a3b4f0ae6ce746519073558aed4d88a79d8d07622a9a644946c7319c4'
ROOT=Path('/home/jame17291/.jakh-releases/login-option1-20261020-r4-runtime-a4')
HERE=Path(__file__).resolve().parent
SOURCE=HERE.with_name('login-option1-20261020-r4-source')
IDENT=re.compile(r'[a-z][a-z0-9_]{0,62}')


def sha(data):return hashlib.sha256(data).hexdigest()
def docker(*args,**kw):return subprocess.run(['docker',*args],check=True,**kw)
def inspect(name):return json.loads(subprocess.check_output(['docker','inspect',name]))[0]
def write_private(p,data,uid=101):
    p.write_bytes(data);os.chown(p,uid,uid);p.chmod(0o400)
def quoted(s):return "'"+s.replace("'","''")+"'"
def identifier(s):
    assert IDENT.fullmatch(s);return '"'+s+'"'
def run_logged(args,log,*,data=None):
    with log.open('ab') as f:r=subprocess.run(args,input=data,stdout=f,stderr=subprocess.STDOUT)
    if r.returncode:raise RuntimeError('Component failed; private '+log.name+' retained')
def filestore(root):
    result={}
    for p in sorted((root/'filestore').rglob('*')):
        assert not p.is_symlink(),'Linked filestore refused'
        if p.is_file():result[str(p.relative_to(root))]=(p.stat().st_size,sha(p.read_bytes()))
    return result


def verify_operator(expected):
    data=(HERE/'operator-manifest.json').read_bytes();assert sha(data)==expected
    manifest=json.loads(data)
    assert set(manifest)=={'controller.py','migrate_login.py','promoted_launcher.py','parent-template.xml','login_recovery.py'}
    for name,digest in manifest.items():assert sha((HERE/name).read_bytes())==digest
    assert manifest['promoted_launcher.py']=='b787d0463543dfed726276b3a5387a6b41b0fb5f94968165b537488fbc3cd056'
    assert manifest['migrate_login.py']=='112bbcaead773ac72f019d8c605a14543504a46cc5ca8868d1cf709e77e158a0'
    assert manifest['login_recovery.py']=='8b04dd1c6341329ffec7ed9aaf56870dc5b75013d19539bfbc783d2f658a9e76'
    assert sha((SOURCE/'source-review-manifest.json').read_bytes())==MANIFEST
    assert (SOURCE/'candidate-image.id').read_text().strip()==IMAGE


def source_facts():
    app=inspect(OLDAPP);db=inspect(OLDDB)
    assert app['Id']==OLDAPP_ID and app['Image']==PARENT and app['State']['Running']
    assert db['Id']==OLDDB_ID and db['Image']==PGIMAGE and db['State']['Running']
    mounts={m['Destination']:m for m in app['Mounts']}
    data=Path(mounts['/var/lib/jakh-odoo']['Source'])
    assert mounts['/var/lib/jakh-odoo']['Type']=='volume'
    assert data==Path('/var/lib/docker/volumes/jakh-access-presets-r1-a4-working-data/_data')
    raw=Path(mounts['/run/control/facts.json']['Source']).read_bytes()
    assert sha(raw)==app['Args'][app['Args'].index('--facts-sha256')+1]
    facts=json.loads(raw);config=Path(mounts['/run/control/clone.conf']['Source']).read_bytes()
    assert sha(config)==facts['config_sha256'] and facts['candidate_image_id']==PARENT
    assert facts['runtime_manifest_sha256']=='53e57e8c32e815ad92822f87b7f8767078e70243bae4d8b13618bc57ccfe0083'
    assert facts['db_ip'] in [n['IPAddress'] for n in db['NetworkSettings']['Networks'].values()]
    parser=configparser.ConfigParser(interpolation=None);parser.read_string(config.decode());opts=parser['options']
    assert opts['db_name']==facts['database'] and opts['db_user']==facts['db_role']
    assert opts['db_host']=='db' and not any(k.startswith('smtp') for k in opts)
    assert IDENT.fullmatch(facts['database']) and IDENT.fullmatch(facts['db_role'])
    bootstrap=next(v.split('=',1)[1] for v in db['Config']['Env'] if v.startswith('POSTGRES_USER='))
    assert IDENT.fullmatch(bootstrap)
    return app,db,data,facts,config,opts['db_password'],bootstrap


# Finite logical catalog fingerprints: no physical OIDs or business row values.
CATALOG = {'columns': "SELECT table_name,ordinal_position,column_name,column_default,is_nullable,data_type,character_maximum_length,numeric_precision,numeric_scale,datetime_precision,udt_schema,udt_name,collation_schema,collation_name,is_identity,identity_generation,identity_start,identity_increment,identity_maximum,identity_minimum,identity_cycle,is_generated,generation_expression FROM information_schema.columns WHERE table_schema='public'", 'relations': "SELECT c.relname,c.relkind,pg_get_userbyid(c.relowner) AS owner,c.relpersistence,c.relrowsecurity,c.relforcerowsecurity,c.relreplident,c.reloptions,c.relacl,pg_get_partkeydef(c.oid) AS partition_key,pg_get_expr(c.relpartbound,c.oid) AS partition_bound FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('r','p','v','m','S','f')", 'constraints': "SELECT c.relname AS table_name,k.conname,k.contype,k.condeferrable,k.condeferred,k.convalidated,pg_get_constraintdef(k.oid,true) AS definition FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'", 'indexes': "SELECT c.relname AS table_name,i.relname AS index_name,pg_get_indexdef(i.oid) AS definition,x.indisvalid,x.indisready,x.indisreplident FROM pg_index x JOIN pg_class i ON i.oid=x.indexrelid JOIN pg_class c ON c.oid=x.indrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'", 'views': "SELECT c.relname,c.relkind,pg_get_viewdef(c.oid,true) AS definition FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('v','m')", 'triggers': "SELECT c.relname AS table_name,t.tgname,t.tgenabled,pg_get_triggerdef(t.oid,true) AS definition FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND NOT t.tgisinternal", 'functions': "SELECT p.proname,pg_get_function_identity_arguments(p.oid) AS arguments,pg_get_userbyid(p.proowner) AS owner,p.proacl,pg_get_functiondef(p.oid) AS definition FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public' AND p.prokind IN ('f','p','w')", 'policies': "SELECT c.relname AS table_name,p.polname,p.polcmd,p.polpermissive,ARRAY(SELECT pg_get_userbyid(r) FROM unnest(p.polroles) r ORDER BY pg_get_userbyid(r)) AS roles,pg_get_expr(p.polqual,p.polrelid) AS qualifier,pg_get_expr(p.polwithcheck,p.polrelid) AS checker FROM pg_policy p JOIN pg_class c ON c.oid=p.polrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public'", 'types': "SELECT t.typname,t.typtype,t.typnotnull,t.typdefault,pg_get_userbyid(t.typowner) AS owner,format_type(t.typbasetype,t.typtypmod) AS base_type,ARRAY(SELECT e.enumlabel FROM pg_enum e WHERE e.enumtypid=t.oid ORDER BY e.enumsortorder) AS enum_labels FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace WHERE n.nspname='public' AND t.typtype IN ('d','e')", 'sequence_definitions': "SELECT sequencename,sequenceowner,data_type,start_value,min_value,max_value,increment_by,cycle,cache_size FROM pg_sequences WHERE schemaname='public'", 'schema': "SELECT nspname,pg_get_userbyid(nspowner) AS owner,nspacl FROM pg_namespace WHERE nspname='public'", 'extensions': 'SELECT extname,pg_get_userbyid(extowner) AS owner,extnamespace::regnamespace::text AS namespace,extrelocatable,extversion,ARRAY(SELECT x::regclass::text FROM unnest(extconfig) x) AS config_tables,extcondition FROM pg_extension'}


def private_select(container,admin,database,query,log):
    command=['docker','exec','-i','--user','999:999',container,'psql','-X','-qAt',
             '-v','ON_ERROR_STOP=1','-U',admin,'-d',database]
    statement=("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY; SET LOCAL search_path=pg_catalog,public; "
               "SET LOCAL TimeZone='UTC'; SET LOCAL DateStyle='ISO,YMD'; SET LOCAL IntervalStyle='iso_8601'; "
               "SET LOCAL extra_float_digits=3; "+query+"; ROLLBACK;")
    result=subprocess.run(command,input=statement.encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    if result.returncode:
        with log.open('ab') as out:out.write(result.stdout+result.stderr)
        raise RuntimeError('Read-only catalog inspection failed; private diagnostics retained')
    return json.loads(result.stdout)


def database_policy(container,admin,database,log):
    query="""SELECT json_build_object(
      'owner',pg_get_userbyid(d.datdba),'allow_connections',d.datallowconn,'connection_limit',d.datconnlimit,
      'acl',(SELECT json_agg(json_build_array(CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE pg_get_userbyid(a.grantee) END,
          pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable)
          ORDER BY a.grantee,a.grantor,a.privilege_type,a.is_grantable)
        FROM aclexplode(coalesce(d.datacl,acldefault('d',d.datdba))) a),
      'referenced_roles',(SELECT json_agg(role_name ORDER BY role_name) FROM (
          SELECT DISTINCT pg_get_userbyid(s.refobjid) AS role_name FROM pg_shdepend s
          WHERE s.dbid=d.oid AND s.refclassid='pg_authid'::regclass) roles))
      FROM pg_database d WHERE d.datname=current_database()"""
    return private_select(container,admin,database,query,log)


def catalog_fingerprint(container,admin,database,log):
    pieces=[]
    for name,query in CATALOG.items():
        pieces.append("SELECT "+quoted(name)+" AS section,(SELECT jsonb_build_array(count(*),"
          "encode(sha256(convert_to(coalesce(string_agg(h,'' ORDER BY h),''),'UTF8')),'hex')) FROM ("
          "SELECT encode(sha256(convert_to(row_to_json(r)::text,'UTF8')),'hex') AS h FROM ("+query+") r) hashes) AS fingerprint")
    query="SELECT jsonb_object_agg(section,fingerprint) FROM ("+' UNION ALL '.join(pieces)+") sections"
    return private_select(container,admin,database,query,log)


def require_source_database_policy(policy,role,bootstrap):
    assert policy['owner']==role and policy['allow_connections'] is True and policy['connection_limit']==-1,'Unsupported source database ownership/connection policy'
    assert sorted(policy['acl'])==[[role,role,p,False] for p in ('CONNECT','CREATE','TEMPORARY')],'Unsupported source database ACL; no grants discarded'
    assert set(policy['referenced_roles'] or [])<={role,bootstrap,'pg_database_owner'},'Unsupported source object owner/grant role; no grants discarded'


def file_sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
    return digest.hexdigest()


def cluster_prerequisites(admin,database,log):
    names=['data_directory','config_file','hba_file','ident_file','wal_level','max_wal_senders','full_page_writes','port']
    query="SELECT json_build_object('settings',(SELECT json_object_agg(name,setting) FROM pg_settings WHERE name=ANY(ARRAY["+','.join(quoted(x) for x in names)+"])),"
    query+="'tablespaces',(SELECT json_agg(json_build_array(spcname,pg_tablespace_location(oid)) ORDER BY spcname) FROM pg_tablespace),"
    query+="'backup_role',(SELECT rolsuper OR rolreplication FROM pg_roles WHERE rolname=current_user),"
    query+="'auth_config_hashes',json_build_object("
    config_files=['postgresql.conf','pg_hba.conf','pg_ident.conf','postgresql.auto.conf']
    query+=','.join(quoted(name)+",encode(sha256(pg_read_binary_file('/var/lib/postgresql/data/"+name+"')),'hex')" for name in config_files)+"))"
    facts=private_select(OLDDB,admin,database,query,log);settings=facts['settings']
    expected={'data_directory':'/var/lib/postgresql/data','config_file':'/var/lib/postgresql/data/postgresql.conf',
      'hba_file':'/var/lib/postgresql/data/pg_hba.conf','ident_file':'/var/lib/postgresql/data/pg_ident.conf','port':'5432'}
    assert all(settings.get(key)==value for key,value in expected.items()),'Nonstandard source cluster paths/settings refused'
    assert settings['wal_level'] in ('replica','logical') and int(settings['max_wal_senders'])>0 and settings['full_page_writes']=='on'
    assert facts['tablespaces']==[['pg_default',''],['pg_global','']] and facts['backup_role'] is True,'Source cluster base-backup prerequisites differ'
    return facts


def role_auth_fingerprint(container,admin,database,log):
    # Encrypted authentication fields are hashed only inside PostgreSQL.
    parts=[]
    for table in ('pg_authid','pg_auth_members'):
        parts.append("SELECT "+quoted(table)+" AS name,(SELECT jsonb_build_array(count(*),encode(sha256(convert_to(coalesce(string_agg(h,'' ORDER BY h),''),'UTF8')),'hex')) FROM (SELECT encode(sha256(convert_to(to_jsonb(r)::text,'UTF8')),'hex') AS h FROM pg_catalog."+table+" r) hashed) AS value")
    return private_select(container,admin,database,"SELECT jsonb_object_agg(name,value) FROM ("+' UNION ALL '.join(parts)+") roles",log)


def extract_base_backup(archive_path,pgpath,auth_hashes):
    assert not any(pgpath.iterdir()),'New cluster volume must be empty'
    seen=set();total=0;maximum=archive_path.stat().st_size
    with tarfile.open(archive_path,'r:') as archive:
        for member in archive:
            parts=PurePosixPath(member.name).parts
            assert parts and not PurePosixPath(member.name).is_absolute() and '..' not in parts and '\x00' not in member.name,'Unsafe backup archive path'
            assert member.isdir() or member.isfile(),'Only regular backup files/directories accepted'
            assert member.mode&~0o777==0 and member.size>=0,'Special backup permissions refused'
            key='/'.join(parts);assert key not in seen,'Duplicate backup path refused';seen.add(key)
            target=pgpath.joinpath(*parts)
            assert target!=pgpath and target.is_relative_to(pgpath)
            if member.isdir():target.mkdir(parents=True,exist_ok=True)
            else:
                total+=member.size;assert total<=maximum,'Backup member bytes exceed archive bounds'
                target.parent.mkdir(parents=True,exist_ok=True)
                with archive.extractfile(member) as source,target.open('xb') as dest:shutil.copyfileobj(source,dest,1024*1024)
                assert target.stat().st_size==member.size
            os.chown(target,999,999);target.chmod(member.mode&0o777)
    assert (pgpath/'PG_VERSION').read_text().strip()=='16'
    assert (pgpath/'backup_label').is_file() and (pgpath/'backup_manifest').is_file(),'Complete verified base backup metadata required'
    assert not (pgpath/'standby.signal').exists() and not (pgpath/'recovery.signal').exists(),'Standby/recovery configuration refused'
    assert not any((pgpath/'pg_tblspc').iterdir()),'Additional physical tablespaces refused'
    for name,digest in auth_hashes.items():assert file_sha(pgpath/name)==digest,'Copied source authentication/configuration differs'
    for folder,dirs,files in os.walk(pgpath):
        os.chown(folder,999,999)
        for name in dirs+files:
            target=Path(folder)/name;info=target.lstat()
            assert stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)
            os.chown(target,999,999)
    pgpath.chmod(0o700)


def rehearse():
    app,db,data,old,config,password,boot=source_facts()
    assert not ROOT.exists(),'A previous attempt exists; retain it and use a fresh reviewed attempt'
    ROOT.mkdir(mode=0o700);stage=ROOT/'rehearsal';stage.mkdir(mode=0o700)
    log=stage/'controller-private.log'
    prefix='jakh-login-r4-rehearsal-a4';net=prefix+'-net';pgvol=prefix+'-pg';datavol=prefix+'-data'
    subnet=ipaddress.ip_network('10.64.16.32/28');dbip=str(subnet[2]);appip=str(subnet[3])
    for n in json.loads(subprocess.check_output(['docker','network','inspect',*subprocess.check_output(['docker','network','ls','-q']).decode().split()])):
        for cfg in n['IPAM']['Config'] or []:
            if cfg.get('Subnet') and ':' not in cfg['Subnet']:assert not subnet.overlaps(ipaddress.ip_network(cfg['Subnet']))
    routes=json.loads(subprocess.check_output(['ip','-j','-4','route','show','table','all']))
    for route in routes:
        dst=route.get('dst','default')
        if dst!='default':assert not subnet.overlaps(ipaddress.ip_network(dst,strict=False)),'Rehearsal subnet overlaps a host route'
    measured=0
    for folder,dirs,files in os.walk(data,followlinks=False):
        for name in dirs+files:
            info=(Path(folder)/name).lstat()
            assert stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode),'Linked or special application data refused'
            assert info.st_uid==101 and info.st_gid==101,'Unexpected source application ownership'
            if stat.S_ISREG(info.st_mode):measured+=info.st_size
    prerequisites=cluster_prerequisites(boot,old['database'],log)
    pgmount=next(m for m in db['Mounts'] if m['Destination']=='/var/lib/postgresql/data')
    assert pgmount['Type']=='volume'
    source_pg=Path(pgmount['Source']);cluster_bytes=0
    for folder,dirs,files in os.walk(source_pg,followlinks=False):
        for name in dirs+files:
            info=(Path(folder)/name).lstat()
            assert stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode),'Linked or special source cluster paths refused'
            if stat.S_ISREG(info.st_mode):cluster_bytes+=info.st_size
    assert cluster_bytes>0 and shutil.disk_usage(ROOT).free>max(2_000_000_000,measured*4+cluster_bytes*3+1_000_000_000),'Insufficient safe physical-backup space'
    policy=database_policy(OLDDB,boot,old['database'],log)
    require_source_database_policy(policy,old['db_role'],boot)
    source_catalog=catalog_fingerprint(OLDDB,boot,old['database'],log)
    source_auth=role_auth_fingerprint(OLDDB,boot,old['database'],log)
    source_receipt=stage/'source-cluster.private.json'
    source_receipt.write_text(json.dumps({'prerequisites':prerequisites,'catalog':source_catalog,'database_policy':policy,'role_auth_fingerprint':source_auth},sort_keys=True,indent=2)+'\n');source_receipt.chmod(0o600)
    dump=stage/'source-cluster-base.tar'
    with dump.open('xb') as output,log.open('ab') as diagnostics:
        result=subprocess.run(['docker','exec','--user','999:999',OLDDB,'pg_basebackup','-h','/var/run/postgresql','-p','5432','-U',boot,'-w','-D','-','-Ft','-X','fetch','--checkpoint=fast','--manifest-checksums=SHA256'],stdout=output,stderr=diagnostics)
    assert result.returncode==0,'Read-only source physical backup failed; diagnostics retained'
    dump.chmod(0o600)
    assert shutil.disk_usage(ROOT).free>dump.stat().st_size+measured*2+1_000_000_000,'Insufficient safe extraction space'
    # This rehearsal copy is deliberately ineligible for production promotion.
    docker('network','create','--internal','--subnet',str(subnet),net,stdout=subprocess.DEVNULL)
    docker('volume','create',pgvol,stdout=subprocess.DEVNULL);docker('volume','create',datavol,stdout=subprocess.DEVNULL)
    pgpath=Path(json.loads(subprocess.check_output(['docker','volume','inspect',pgvol]))[0]['Mountpoint']);os.chown(pgpath,999,999)
    newdata=Path(json.loads(subprocess.check_output(['docker','volume','inspect',datavol]))[0]['Mountpoint'])
    for item in data.iterdir():
        assert not item.is_symlink(),'Linked application data refused'
        target=newdata/item.name
        if item.is_dir():shutil.copytree(item,target,copy_function=shutil.copy2)
        else:shutil.copy2(item,target)
    # copy2 cannot preserve ownership; the new dedicated app volume has the same UID/GID policy.
    for folder,dirs,files in os.walk(newdata):
        os.chown(folder,101,101)
        for name in files:os.chown(Path(folder)/name,101,101)
    assert (newdata/'.owner-enrolled').read_bytes()==(data/'.owner-enrolled').read_bytes()
    existing_filestore=filestore(newdata)
    extract_base_backup(dump,pgpath,prerequisites['auth_config_hashes'])
    run_logged(['docker','run','--name',prefix+'-backup-verifier','--network','none','--user','999:999','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--mount','type=volume,src='+pgvol+',dst=/var/lib/postgresql/data,readonly',PGIMAGE,'pg_verifybackup','/var/lib/postgresql/data'],stage/'backup-verification.private.log')
    docker('run','-d','--name',prefix+'-db','--network',net,'--ip',dbip,'--user','999:999','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--tmpfs','/tmp:rw,noexec,nosuid,size=32m','--tmpfs','/var/run/postgresql:rw,noexec,nosuid,size=16m,uid=999,gid=999','--mount','type=volume,src='+pgvol+',dst=/var/lib/postgresql/data',PGIMAGE,stdout=subprocess.DEVNULL)
    for _ in range(60):
        if subprocess.run(['docker','exec','--user','999:999',prefix+'-db','pg_isready','-h','127.0.0.1','-p','5432','-U',boot,'-d','postgres'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:break
        time.sleep(1)
    else:raise RuntimeError('Isolated physical PostgreSQL clone did not become ready')
    assert database_policy(prefix+'-db',boot,old['database'],log)==policy,'Physical clone database policy/role references differ; retained'
    assert role_auth_fingerprint(prefix+'-db',boot,old['database'],log)==source_auth,'Physical clone authentication/role catalog differs; retained'
    assert catalog_fingerprint(prefix+'-db',boot,old['database'],log)==source_catalog,'Physical clone exact logical schema/ACL/owners/view definitions differ; retained'
    restore_receipt=stage/'restore-cluster-proof.private.json'
    restore_receipt.write_text(json.dumps({'physical_basebackup':True,'native_backup_verified':True,'exact_raw_catalog_equal':True,'exact_auth_role_catalog_equal':True,'auth_config_preserved':True,'source_receipt_sha256':file_sha(source_receipt)},sort_keys=True,indent=2)+'\n');restore_receipt.chmod(0o600)
    cfg=stage/'serving.conf';write_private(cfg,config)
    facts=dict(old);facts.update(release=RELEASE,candidate_image_id=IMAGE,source_manifest_sha256=MANIFEST,runtime_manifest_sha256=RUNTIME,db_ip=dbip,config_sha256=sha(config),launcher_sha256=sha((HERE/'promoted_launcher.py').read_bytes()))
    facts['module_versions']={**old['module_versions'],'jakh_branding':'20.0.1.9.0'}
    factfile=stage/'launcher-facts.private.json';fb=(json.dumps(facts,sort_keys=True,indent=2)+'\n').encode();write_private(factfile,fb)
    mounts=['--mount','type=volume,src='+datavol+',dst=/var/lib/jakh-odoo']
    for src,dest in [(cfg,'clone.conf'),(factfile,'facts.json'),(HERE/'promoted_launcher.py','promoted_launcher.py'),(HERE/'migrate_login.py','migrate_login.py'),(HERE/'parent-template.xml','parent-template.xml'),(HERE/'login_recovery.py','login_recovery.py')]:mounts+=['--mount','type=bind,src='+str(src)+',dst=/run/control/'+dest+',readonly']
    recovery=stage/'recovery';recovery.mkdir(mode=0o700);os.chown(recovery,101,101)
    base=['docker','run','--network',net,'--add-host','db:'+dbip,'--user','101:101','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--tmpfs','/tmp:rw,noexec,nosuid,size=128m',*mounts,'--mount','type=bind,src='+str(recovery)+',dst=/run/control/recovery','--entrypoint','/usr/local/bin/python']
    run_logged([*base,'--name',prefix+'-migration',IMAGE,'-B','/run/control/login_recovery.py','migrate','--facts-sha256',sha(fb),'--worker-sha256','112bbcaead773ac72f019d8c605a14543504a46cc5ca8868d1cf709e77e158a0'],stage/'migration-private.log')
    paired={}
    for kind in ('before','after'):
        receipt_path=recovery/(kind+'-migration.private.json');info=receipt_path.lstat()
        assert stat.S_ISREG(info.st_mode) and info.st_uid==101 and info.st_gid==101 and stat.S_IMODE(info.st_mode)==0o400 and info.st_size<=16*1024*1024,'Bounded private paired recovery receipt required'
        paired[kind]={'sha256':file_sha(receipt_path),'data':json.loads(receipt_path.read_bytes())}
        assert paired[kind]['data']['facts_sha256']==sha(fb) and paired[kind]['data']['candidate_image_id']==IMAGE and paired[kind]['data']['database']==old['database'] and paired[kind]['data']['db_ip']==dbip,'Recovery receipt release/endpoint differs'
    assert paired['before']['data']['worker_sha256']=='112bbcaead773ac72f019d8c605a14543504a46cc5ca8868d1cf709e77e158a0'
    assert paired['after']['data']['before_sha256']==paired['before']['sha256'] and paired['after']['data']['worker_completed'] is True and paired['after']['data']['bounded_recovery_permitted'] is True and paired['after']['data']['native_template_signal_appends']==1,'Successful bounded migration recovery pair required'
    assert filestore(newdata)==existing_filestore,'Filestore content changed during view migration'
    docker('run','-d','--name',prefix+'-app','--network',net,'--ip',appip,'--add-host','db:'+dbip,'--user','101:101','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--tmpfs','/tmp:rw,noexec,nosuid,size=128m','-p','127.0.0.1:18069:8069',*mounts,'--entrypoint','/usr/local/bin/python',IMAGE,'-B','/run/control/promoted_launcher.py','serve','--facts','/run/control/facts.json','--facts-sha256',sha(fb),'--config','/run/control/clone.conf','--cron-threads','0',stdout=subprocess.DEVNULL)
    receipt={'release':RELEASE,'status':'private-rehearsal-running','promotable':False,'source_app_id':OLDAPP_ID,'source_db_id':OLDDB_ID,'candidate_image_id':IMAGE,'source_manifest_sha256':MANIFEST,'backup_sha256':file_sha(dump),'new_app':prefix+'-app','new_db':prefix+'-db','network':net,'db_ip':dbip,'app_ip':appip,'data_volume':datavol,'pg_volume':pgvol,'config':str(cfg),'facts':str(factfile),'facts_sha256':sha(fb),'filestore_preserved':True,'source_stayed_live':inspect(OLDAPP)['State']['Running'],'source_cluster_receipt':str(source_receipt),'source_cluster_receipt_sha256':file_sha(source_receipt),'restore_cluster_proof':str(restore_receipt),'restore_cluster_proof_sha256':file_sha(restore_receipt),'recovery_dir':str(recovery),'recovery_before_sha256':paired['before']['sha256'],'recovery_after_sha256':paired['after']['sha256'],'worker_completed':True,'bounded_recovery_permitted':True}
    (stage/'receipt.private.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    print('LOGIN_REHEARSAL_READY '+json.dumps({'release':RELEASE,'port':18069,'source_stayed_live':receipt['source_stayed_live'],'filestore_preserved':True,'promotable':False}),flush=True)


def main():
    assert os.getuid()==0,'Root is required only for private Docker volumes/configuration'
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['rehearse']);parser.add_argument('--operator-sha256',required=True);args=parser.parse_args()
    verify_operator(args.operator_sha256)
    try:rehearse()
    except Exception as error:
        if ROOT.exists():(ROOT/'REHEARSAL-HELD.txt').write_text(traceback.format_exc())
        print('LOGIN_REHEARSAL_HELD '+type(error).__name__+'; private target and diagnostics retained',flush=True)
        raise SystemExit(2)

if __name__=='__main__':main()
