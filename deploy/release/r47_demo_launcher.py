"""Read-only startup guard for the R47 runtime on the existing demo host.

Does not initialize, upgrade, seed, grant roles or change passwords. Its facts
are private, pinned by the container command, and tied to the immutable image.
"""
import argparse
import configparser
import hashlib
import importlib
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import stat
import sys

RELEASE = 'jakh-demo-20261123-r47'
IMAGE = 'sha256:9d58b1fff714ddc87ec1e3fea7efdb242d9aceb054de1eb2c8816aee86eee26e'
RUNTIME = Path('/opt/jakh-runtime')
ADDONS = ['/opt/jakh-runtime/vendor/jakh_erp/addons', '/opt/jakh-runtime/addons']
VERSIONS = {'jakh_resources': '20.0.1.36.1', 'jakh_branding': '20.0.1.22.0', 'jakh_portal': '20.0.3.1.0', 'jakh_meeting': '20.0.1.1.0', 'jakh_core': '20.0.2.34.0', 'jakh_assurance': '20.0.2.4.0', 'jakh_ai': '20.0.1.4.2', 'jakh_designer': '20.0.1.3.0', 'jakh_workflow': '20.0.2.12.0', 'jakh_operations': '20.0.6.28.0', 'jakh_migration': '20.0.1.2.0', 'jakh_mcp': '20.0.1.2.0', 'jakh_estimate': '20.0.2.9.0'}
KEYS = {'candidate_image_id', 'company_id', 'company_name', 'config_sha256', 'currency', 'database', 'db_ip', 'db_role', 'launcher_sha256', 'marker_sha256', 'module_versions', 'owner_login', 'owner_uid', 'release', 'required_modules', 'runtime_manifest_sha256', 'schema', 'source_manifest_sha256'}
ENTRY_SHA256 = 'e9defedfa56628c5d841400b00c3a5bc9d0287f8a960f9bbb8ba4c14167a1df5'


class Hold(ValueError): pass


def digest(content): return hashlib.sha256(content).hexdigest()


def plain(path, private=False, maximum=16*1024*1024):
    path=Path(path); info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > maximum:
        raise Hold('Expected a bounded ordinary file')
    if private and (info.st_uid != 101 or stat.S_IMODE(info.st_mode) != 0o400):
        raise Hold('Expected UID101 read-only private facts/configuration')
    return path.read_bytes()


def validate_facts(facts):
    if not isinstance(facts,dict) or set(facts)!=KEYS or type(facts['schema']) is not int or facts['schema']!=1:
        raise Hold('Complete R47 facts required')
    if facts['release']!=RELEASE or facts['candidate_image_id']!=IMAGE or facts['module_versions']!=VERSIONS:
        raise Hold('Accepted R47 release and addon versions required')
    for key in ('runtime_manifest_sha256','config_sha256','launcher_sha256','marker_sha256','source_manifest_sha256'):
        if not re.fullmatch('[a-f0-9]{64}',facts.get(key) or ''): raise Hold('Pinned source/configuration hashes required')
    for key in ('database','db_role'):
        if not re.fullmatch('[a-z][a-z0-9_]{0,62}',facts.get(key) or ''): raise Hold('Safe database and existing role required')
    if facts['database']!='jakh_prod': raise Hold('This launcher belongs to the retained demo database')
    address=ipaddress.ip_address(facts['db_ip'])
    if address.version!=4 or not address.is_private or address.is_loopback or address.is_unspecified:
        raise Hold('Exact private PostgreSQL endpoint required')
    if type(facts['owner_uid']) is not int or facts['owner_uid']<=1 or type(facts['company_id']) is not int or facts['company_id']<=0:
        raise Hold('Ordinary retained owner and legal entity required')
    if not isinstance(facts['owner_login'],str) or not re.fullmatch(r'[^\s\x00-\x1f\x7f]{1,254}',facts['owner_login']):
        raise Hold('Retained owner login required')
    if not isinstance(facts['company_name'],str) or not facts['company_name'] or not re.fullmatch('[A-Z]{3}',facts['currency']):
        raise Hold('Retained company and currency required')
    names=facts['required_modules']
    if (not isinstance(names,list) or len(names)!=166 or len(set(names))!=166 or not {*VERSIONS,'base','web'}.issubset(names)
            or any(not isinstance(name,str) or not re.fullmatch('[a-z][a-z0-9_]*',name) for name in names)):
        raise Hold('Complete accepted clean module inventory required')
    return facts


def parse_config(content,facts):
    config=configparser.ConfigParser(interpolation=None);config.read_string(content.decode())
    if config.sections()!=['options']: raise Hold('One private native options section required')
    options=config['options']
    expected={'db_host':'db','db_port':'5432','db_name':facts['database'],'db_user':facts['db_role'],
              'dbfilter':'^'+facts['database']+'$','data_dir':'/var/lib/jakh-odoo'}
    if (any(options.get(k)!=v for k,v in expected.items()) or options.getboolean('list_db')
            or options.getint('workers')!=0 or [v.strip() for v in options.get('addons_path','').split(',')]!=ADDONS
            or any(k.startswith('smtp') for k in options)
            or min(len(options.get('db_password','')),len(options.get('admin_passwd','')))<32):
        raise Hold('Retained private runtime configuration differs')
    return options


def database_guard(cr,facts):
    cr.execute('SELECT host(inet_server_addr()),inet_server_port(),current_database(),current_user,'
               'r.rolsuper,r.rolcreatedb,r.rolcreaterole,r.rolinherit,pg_get_userbyid(d.datdba) '
               'FROM pg_roles r JOIN pg_database d ON d.datname=current_database() WHERE r.rolname=current_user')
    if cr.fetchone()!=(facts['db_ip'],5432,facts['database'],facts['db_role'],False,False,False,False,facts['db_role']):
        raise Hold('Original unprivileged application role/owner or DB endpoint differs')
    cr.execute('SELECT c.id,c.name,r.name FROM res_company c JOIN res_currency r ON r.id=c.currency_id WHERE c.id=%s',(facts['company_id'],))
    if cr.fetchone()!=(facts['company_id'],facts['company_name'],facts['currency']): raise Hold('Retained legal entity differs')
    cr.execute('SELECT u.active,u.login,u.company_id,u.share,ARRAY(SELECT cid FROM res_company_users_rel WHERE user_id=u.id ORDER BY cid),'
               "(SELECT res_id FROM ir_model_data WHERE module='base' AND name='user_admin' AND model='res.users') FROM res_users u WHERE u.id=%s",(facts['owner_uid'],))
    row=cr.fetchone()
    if (not row or row[0] is not True or row[1]!=facts['owner_login'] or row[3] is not False or row[5]!=facts['owner_uid']
            or facts['company_id'] not in row[4] or row[2] not in row[4]):
        raise Hold('Existing ordinary owner or company membership differs')
    cr.execute('WITH RECURSIVE g(id) AS (SELECT gid FROM res_groups_users_rel WHERE uid=%s UNION '
               'SELECT r.hid FROM res_groups_implied_rel r JOIN g ON g.id=r.gid) '
               "SELECT module||'.'||name FROM ir_model_data WHERE model='res.groups' AND res_id IN(SELECT id FROM g) AND "
               "((module='jakh_core' AND name IN ('group_platform_owner','group_manager')) OR (module='base' AND name='group_system'))",(facts['owner_uid'],))
    if {row[0] for row in cr.fetchall()}!={'jakh_core.group_platform_owner','jakh_core.group_manager','base.group_system'}:
        raise Hold('Existing native owner permissions differ; no roles granted')
    cr.execute("SELECT name,latest_version FROM ir_module_module WHERE state='installed'")
    versions=dict(cr.fetchall())
    if set(versions)!=set(facts['required_modules']) or any(versions.get(k)!=v for k,v in VERSIONS.items()):
        raise Hold('Installed clean inventory or maintained versions differ')
    cr.execute("SELECT count(*) FROM ir_module_module WHERE state IN ('to install','to upgrade','to remove')")
    if cr.fetchone()!=(0,): raise Hold('Pending native module operations require review')
    cr.execute("SELECT count(*) FROM res_users WHERE login=%s OR login LIKE 'jakh.private.http.%%' OR login LIKE 'control.http.%%' OR login LIKE 'access.http.%%'",('review.owner@jakh.test',))
    if cr.fetchone()!=(0,): raise Hold('Private preview/probe accounts cannot be promoted')


def guard(facts,config_path):
    if (os.getuid(),os.getgid())!=(101,101): raise Hold('Unprivileged application UID/GID101 required')
    if digest(plain(__file__))!=facts['launcher_sha256']: raise Hold('Launcher source differs')
    marker=plain('/var/lib/jakh-odoo/.owner-enrolled',maximum=4096)
    if digest(marker)!=facts['marker_sha256'] or marker.strip()!=facts['database'].encode(): raise Hold('Original enrollment marker differs')
    content=plain(config_path,private=True)
    if digest(content)!=facts['config_sha256']: raise Hold('Private configuration differs')
    options=parse_config(content,facts)
    source=plain('/opt/jakh-r47-release/runtime-source-receipt.json')
    if digest(source)!=facts['source_manifest_sha256']: raise Hold('Pinned R47 source receipt differs')
    receipt=json.loads(source)
    if (receipt.get('release')!=RELEASE or receipt.get('source_commit')!='ea6c41f41738f29331c0fe416fff4900af089e43'
            or receipt.get('parent_image_id')!='sha256:28b6ac06c6211f031709060f2b7d04fef41c9873c9923134a591ca417b7bca9c'
            or receipt.get('module_versions')!=VERSIONS or receipt.get('module_count')!=166
            or receipt.get('runtime_manifest_sha256')!=facts['runtime_manifest_sha256']
            or receipt.get('customer_host_protection_included') is not False):
        raise Hold('Exact ordinary R47 source identity required')
    if digest(plain(RUNTIME/'runtime-manifest.json'))!=facts['runtime_manifest_sha256']: raise Hold('Accepted clean manifest differs')
    sys.path.insert(0,'/opt/jakh-r47-release')
    from build_framework_fork import verify_runtime
    manifest,_=verify_runtime(RUNTIME)
    if set(manifest['includedModules'])!=set(facts['required_modules']): raise Hold('Runtime dependency closure differs')
    if {row[4][0] for row in socket.getaddrinfo('db',5432,socket.AF_INET,socket.SOCK_STREAM)}!={facts['db_ip']}:
        raise Hold('Hosts pin does not exclusively select the retained DB')
    import psycopg2
    connection=psycopg2.connect(host='db',port=5432,dbname=options['db_name'],user=options['db_user'],password=options['db_password'],
                              connect_timeout=10,options='-c statement_timeout=5000')
    try:
        connection.set_session(readonly=True,autocommit=False)
        with connection.cursor() as cr: database_guard(cr,facts)
    finally: connection.rollback();connection.close()
    if importlib.import_module('jakh_erp') is not importlib.import_module('odoo'): raise Hold('Canonical compatibility differs')


def serve_command(args,facts):
    entry=RUNTIME/'vendor/jakh-erp'
    if digest(plain(entry))!=ENTRY_SHA256: raise Hold('Canonical evented entry point differs')
    return [sys.executable,str(entry),'-c',args.config,'-d',facts['database'],'--http-interface','0.0.0.0','--http-port','8069',
            '--proxy-mode','--workers','2','--gevent-port','8072','--max-cron-threads',str(args.cron_threads),
            '--limit-time-cpu','600','--limit-time-real','1200','--limit-memory-soft',str(768*1024**2),'--limit-memory-hard',str(1024**3)]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('check','serve'));parser.add_argument('--facts',required=True)
    parser.add_argument('--facts-sha256',required=True);parser.add_argument('--config',required=True)
    parser.add_argument('--cron-threads',type=int,choices=(0,1),default=0)
    parser.add_argument('--workers',type=int,choices=(2,),default=2)
    args=parser.parse_args()
    try:
        content=plain(args.facts,private=True)
        if digest(content)!=args.facts_sha256: raise Hold('Pinned private facts differ')
        facts=validate_facts(json.loads(content));guard(facts,args.config)
        command=serve_command(args,facts)
        print('JAKH_PROMOTION_START_GUARD '+json.dumps({'verified':True,'release':RELEASE,'workers':2,'cron_threads':args.cron_threads}),flush=True)
        if args.mode=='serve': os.execv(sys.executable,command)
    except Exception as error:
        print('PROMOTION_START_REFUSED '+(str(error) if isinstance(error,Hold) else type(error).__name__),file=sys.stderr)
        raise SystemExit(2)


if __name__=='__main__': main()
