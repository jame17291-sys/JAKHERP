#!/usr/bin/env python3
"""Guard a customer system's enrolled ERP before every start (clean customer images).

Runs as UID101 inside a JAKH ERP image built from one commit of main with deploy/Dockerfile
(deploy/release/customer_image.py build; owner decision 19 December 2026: customers run a
clean image built from main, never the demo's image). Reads only its private serving
configuration, performs read-only database identity/company/role checks, then execs jakh_erp.
Never initializes, upgrades, seeds, grants roles, resets passwords or copies secrets.

Derived from promoted_launcher.py (release r15). That launcher's provenance checks belong to
the October overlay images built over jakh.net's running release. A clean image has no source
overlays: its provenance is its verified runtime manifest (scripts/build_clean_runtime.py),
pinned by SHA-256 in the facts, with the clean build receipt and every JAKH addon manifest
exactly as that manifest records them, and the addon versions equal to the facts. The facts
file is pinned by SHA-256 in the container command. The reviewed release identity is one
block below; a new customer release changes that block and nothing else.
"""
import argparse
import ast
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

KEYS={'schema','release','candidate_image_id','source_revision','runtime_root','python_executable','import_aliases',
 'data_destination','marker_sha256','config_sha256','database','db_role','db_ip','owner_uid','owner_login','company_id',
 'company_name','currency','addons_paths','launcher_sha256','required_modules','runtime_manifest_sha256','module_versions'}
SCHEMA=3
# The owner's login comes from the customer record (an email).
OWNER_LOGIN=re.compile(r'[^\s\x00-\x1f\x7f]{1,254}')
SHA=re.compile(r'[0-9a-f]{64}')
REVISION=re.compile(r'[0-9a-f]{40}')
VERSION=re.compile(r'20\.0(?:\.[0-9]+){1,4}')
# ---- reviewed release identity (the only block that changes per customer release)
EXPECTED_RELEASE='jakh-customer-20261219-c1'
RELEASE_FOLDER='customer-20261219-c1'
# Every JAKH addon this release carries: exactly the addons/ folder of the commit it is built from.
JAKH_MODULES=frozenset({'jakh_ai','jakh_assistant','jakh_assurance','jakh_branding','jakh_core','jakh_designer',
 'jakh_estimate','jakh_health','jakh_manufacturing','jakh_mcp','jakh_meeting','jakh_migration','jakh_operations','jakh_portal','jakh_resources',
 'jakh_workflow'})
# Standard modules releases r4 onwards added to every system (as promoted_launcher.ADDED_REQUIRED_MODULES).
STANDARD_MODULES=frozenset({'hr','hr_holidays','hr_attendance','hr_timesheet','maintenance','fleet','purchase_requisition'})
# ---- end of release identity
IDENT=re.compile(r'[a-z][a-z0-9_]{0,62}')
CLEAN_RECEIPT='clean-build-receipt.json'
# HTTP workers: 0 for a one-off check, 3 beside another system, or server_size.py's for a server of its own.
WORKER_CHOICES=(0,3,5,8)
EVENTED_PORT=8072
# With workers, Odoo starts its evented process by re-running sys.argv[0]; the runtime's own start
# script can (scripts/build_framework_fork.py CANONICAL_EXECUTABLE writes exactly this text).
ENTRY_SCRIPT='vendor/jakh-erp'
ENTRY_TEXT=(b'#!/usr/bin/env python3\n'
 b'"""JAKH ERP runtime entry point; engine version/provenance remain unchanged."""\n'
 b'from jakh_erp.cli.command import main\n'
 b"if __name__ == '__main__':\n"
 b'    main()\n')
WORKER_LIMITS=('--limit-time-cpu','600','--limit-time-real','1200',
 '--limit-memory-soft',str(2048*1024*1024),'--limit-memory-hard',str(2560*1024*1024))
# Each process keeps its own pool of database connections, the engine's default being up to 64: with
# these limits every pool full at once still fits PostgreSQL's max_connections (server_size.py).
DB_MAXCONN,DB_MAXCONN_EVENTED=16,64


class Hold(ValueError):pass


def digest(value):return hashlib.sha256(value).hexdigest()


def plain(path, *, private=False, maximum=1024*1024):
    path=Path(path);info=path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_size>maximum
            or private and (info.st_uid!=101 or stat.S_IMODE(info.st_mode)!=0o400)):
        raise Hold('Expected bounded ordinary UID101 private source/configuration file')
    return path.read_bytes()


def validate_facts(facts):
    if not isinstance(facts,dict) or set(facts)!=KEYS or type(facts['schema']) is not int or facts['schema']!=SCHEMA:
        raise Hold('Complete clean-image launcher facts required')
    for name in ('marker_sha256','config_sha256','launcher_sha256','runtime_manifest_sha256'):
        if not SHA.fullmatch(facts.get(name) or ''):raise Hold('Exact runtime/marker/config hash required')
    if not REVISION.fullmatch(facts.get('source_revision') or ''):raise Hold('Exact source commit required')
    if not re.fullmatch(r'sha256:[0-9a-f]{64}',facts.get('candidate_image_id') or ''):
        raise Hold('Exact immutable customer image required')
    for name in ('database','db_role'):
        if not IDENT.fullmatch(facts.get(name) or ''):raise Hold('Exact safe database/role required')
    if type(facts['owner_uid']) is not int or facts['owner_uid']<=1 or type(facts['company_id']) is not int or facts['company_id']<=0:
        raise Hold('An ordinary existing owner and exact legal entity are required')
    ip=ipaddress.ip_address(facts['db_ip'])
    if ip.version!=4 or not ip.is_private or ip.is_loopback or ip.is_unspecified:
        raise Hold('Exact private PostgreSQL IPv4 required')
    if facts['runtime_root']!='/opt/jakh-runtime' or facts['python_executable']!='/usr/local/bin/python':
        raise Hold('Reviewed canonical runtime required')
    if facts['addons_paths']!=['/opt/jakh-runtime/vendor/jakh_erp/addons','/opt/jakh-runtime/addons']:
        raise Hold('Fork-aware serving addon paths differ')
    if facts['data_destination']!='/var/lib/jakh-odoo' or not facts['company_name'] or not re.fullmatch('[A-Z]{3}',facts['currency']):
        raise Hold('Exact data/company/currency required')
    aliases=facts['import_aliases']
    if (not isinstance(aliases,list) or ['jakh_erp','odoo'] not in aliases
            or any(not isinstance(pair,list) or len(pair)!=2 or pair[0]==pair[1]
              or any(not isinstance(name,str) or not re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*',name) for name in pair) for pair in aliases)):
        raise Hold('Canonical same-object compatibility contract missing')
    required=facts['required_modules']
    if (not isinstance(required,list) or len(required)!=len(set(required))
            or any(not isinstance(name,str) or not IDENT.fullmatch(name) for name in required)
            or not (JAKH_MODULES|STANDARD_MODULES)<=set(required)):
        raise Hold('Every JAKH addon and standard module of this release must be required')
    versions=facts['module_versions']
    if (not isinstance(versions,dict) or set(versions)!=JAKH_MODULES
            or any(not isinstance(value,str) or not VERSION.fullmatch(value) for value in versions.values())):
        raise Hold('Exact versions of every JAKH addon of this release required')
    if not isinstance(facts['owner_login'],str) or not OWNER_LOGIN.fullmatch(facts['owner_login']):
        raise Hold('Owner login fact required')
    if facts['release']!=EXPECTED_RELEASE:
        raise Hold('Facts of the reviewed customer release required')
    return facts


def parse_config(data,facts):
    config=configparser.ConfigParser(interpolation=None);config.read_string(data.decode())
    if config.sections()!=['options']:raise Hold('One private native options section required')
    options=config['options']
    expected={'db_host':'db','db_port':'5432','db_user':facts['db_role'],'db_name':facts['database'],
      'dbfilter':'^'+facts['database']+'$','data_dir':facts['data_destination']}
    if any(options.get(key)!=value for key,value in expected.items()):
        raise Hold('Private database/role/data configuration differs')
    if ([v.strip() for v in options['addons_path'].split(',')]!=facts['addons_paths']
            or options.getboolean('list_db') or options.getint('workers')!=0
            or any(k.startswith('smtp') for k in options)
            or len(options.get('db_password',''))<32 or len(options.get('admin_passwd',''))<32):
        raise Hold('Reviewed single-company serving configuration differs')
    return options


def owner_membership_ok(row,facts):
    """The owner: active internal user with the reviewed login, member of the legal entity and of
    the company it works in (other companies of this customer's database may be added)."""
    if not row or len(row)!=6:return False
    active,login,company,share,companies,admin_uid=row
    return (active is True and login==facts['owner_login'] and share is False and admin_uid==facts['owner_uid']
      and isinstance(companies,list) and facts['company_id'] in companies and company in companies)


def identity_query(cr,facts):
    cr.execute('SELECT host(inet_server_addr()),inet_server_port(),current_database(),current_user,'
      'r.rolsuper,r.rolcreatedb,r.rolcreaterole,r.rolinherit,pg_get_userbyid(d.datdba) '
      'FROM pg_roles r JOIN pg_database d ON d.datname=current_database() WHERE r.rolname=current_user')
    if cr.fetchone()!=(facts['db_ip'],5432,facts['database'],facts['db_role'],False,False,False,False,facts['db_role']):
        raise Hold('Actual database endpoint/owner privileges differ')
    cr.execute('SELECT c.id,c.name,r.name FROM res_company c JOIN res_currency r ON r.id=c.currency_id WHERE c.id=%s',(facts['company_id'],))
    if cr.fetchone()!=(facts['company_id'],facts['company_name'],facts['currency']):
        raise Hold('Legal entity or currency differs')
    cr.execute('SELECT u.active,u.login,u.company_id,u.share,ARRAY(SELECT cid FROM res_company_users_rel WHERE user_id=u.id ORDER BY cid),'
      "(SELECT res_id FROM ir_model_data WHERE module='base' AND name='user_admin' AND model='res.users') FROM res_users u WHERE u.id=%s",(facts['owner_uid'],))
    if not owner_membership_ok(cr.fetchone(),facts):
        raise Hold('Existing ordinary owner/company membership differs')
    cr.execute("WITH RECURSIVE g(id) AS (SELECT gid FROM res_groups_users_rel WHERE uid=%s UNION SELECT r.hid FROM res_groups_implied_rel r JOIN g ON g.id=r.gid) "
      "SELECT module||'.'||name FROM ir_model_data WHERE model='res.groups' AND res_id IN(SELECT id FROM g) AND "
      "((module='jakh_core' AND name IN ('group_platform_owner','group_manager')) OR (module='base' AND name='group_system'))",(facts['owner_uid'],))
    if {row[0] for row in cr.fetchall()}!={'jakh_core.group_platform_owner','jakh_core.group_manager','base.group_system'}:
        raise Hold('Approved owner native roles are absent; no roles granted')
    cr.execute('SELECT name FROM ir_module_module WHERE name=ANY(%s) AND state=%s',(facts['required_modules'],'installed'))
    if {v[0] for v in cr.fetchall()}!=set(facts['required_modules']):raise Hold('Expected installed modules differ')
    cr.execute("SELECT name,latest_version FROM ir_module_module WHERE name=ANY(%s) AND state='installed'", (list(facts['module_versions']),))
    if dict(cr.fetchall())!=facts['module_versions']:raise Hold('All reviewed addon versions must be installed together')
    cr.execute("SELECT count(*) FROM res_users WHERE login LIKE 'jakh.private.http.%%' OR login LIKE 'control.http.%%' OR login LIKE 'access.http.%%'")
    if cr.fetchone()!=(0,):raise Hold('An HTTP-only probe user is present')


def clean_image(facts):
    """The image is a clean build whose verified runtime manifest is the one the facts pin: no source
    overlays, its clean build receipt and every JAKH addon manifest exactly as listed, with the facts' versions."""
    root=Path(facts['runtime_root'])
    data=plain(root/'runtime-manifest.json',maximum=16*1024*1024)
    if digest(data)!=facts['runtime_manifest_sha256']:raise Hold('Verified runtime manifest differs')
    manifest=json.loads(data)
    if manifest.get('sourceOverlays') or manifest.get('cleanBuildReceipt')!=CLEAN_RECEIPT:
        raise Hold('A clean build from source is required, not an overlay release')
    listed={entry.get('path'):entry.get('sha256') for entry in manifest.get('files') or [] if isinstance(entry,dict)}
    if digest(plain(root/CLEAN_RECEIPT))!=listed.get(CLEAN_RECEIPT):raise Hold('Clean build receipt differs')
    if not set(facts['required_modules'])<=set(manifest.get('includedModules') or []):
        raise Hold('A required module is not in this image')
    for name,version in sorted(facts['module_versions'].items()):
        relative='addons/%s/__manifest__.py'%name
        source=plain(root/relative)
        if digest(source)!=listed.get(relative):raise Hold('Addon %s differs from the runtime manifest'%name)
        if ast.literal_eval(source.decode()).get('version')!=version:raise Hold('Addon %s version differs from the facts'%name)


def guard(facts,config_path):
    if os.getuid()!=101 or os.getgid()!=101:raise Hold('Application UID/GID101 required')
    if digest(plain(__file__))!=facts['launcher_sha256']:raise Hold('Guard source changed')
    marker=Path(facts['data_destination'])/'.owner-enrolled'
    marker_data=plain(marker)
    if digest(marker_data)!=facts['marker_sha256'] or marker_data.strip()!=facts['database'].encode():
        raise Hold('Authentic enrollment marker differs; nothing was initialized')
    config=plain(config_path,private=True)
    if digest(config)!=facts['config_sha256']:raise Hold('Durable private configuration changed')
    options=parse_config(config,facts)
    clean_image(facts)
    resolved={v[4][0] for v in socket.getaddrinfo('db',5432,socket.AF_INET,socket.SOCK_STREAM)}
    if resolved!={facts['db_ip']}:raise Hold('Hosts pin does not exclusively select this PostgreSQL')
    import psycopg2
    connection=psycopg2.connect(host='db',port=5432,dbname=options['db_name'],user=options['db_user'],
      password=options['db_password'],connect_timeout=10,options='-c statement_timeout=5000')
    try:
        connection.set_session(readonly=True,autocommit=False)
        with connection.cursor() as cr:identity_query(cr,facts)
    finally:
        connection.rollback();connection.close()
    importlib.import_module('jakh_erp.init')
    for first,second in facts['import_aliases']:
        if importlib.import_module(first) is not importlib.import_module(second):raise Hold('Framework alias objects differ')


def entry_script(facts):
    """The runtime's start script, only if it is exactly the reviewed text."""
    path=Path(facts['runtime_root'])/ENTRY_SCRIPT
    if plain(path)!=ENTRY_TEXT:raise Hold('Runtime start script differs from the reviewed entry point')
    return str(path)


def serve_command(facts,args):
    entry=[entry_script(facts)] if args.workers else ['-m','jakh_erp']
    command=[facts['python_executable'],*entry,'-c',args.config,'-d',facts['database'],
      '--http-interface','0.0.0.0','--http-port','8069','--proxy-mode',
      '--workers',str(args.workers),'--max-cron-threads',str(args.cron_threads)]
    if args.workers:
        command+=['--gevent-port',str(EVENTED_PORT),*WORKER_LIMITS,
          '--db_maxconn',str(DB_MAXCONN),'--db_maxconn_gevent',str(DB_MAXCONN_EVENTED)]
    return command


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('check','serve'))
    parser.add_argument('--facts',required=True);parser.add_argument('--facts-sha256',required=True)
    parser.add_argument('--config',required=True);parser.add_argument('--cron-threads',type=int,choices=(0,1),default=0)
    parser.add_argument('--workers',type=int,choices=WORKER_CHOICES,default=0)
    args=parser.parse_args()
    try:
        data=plain(args.facts,private=True)
        if digest(data)!=args.facts_sha256:raise Hold('Pinned launcher facts differ')
        facts=validate_facts(json.loads(data));guard(facts,args.config)
        # The same markers as promoted_launcher.py: release.restart_check and the stage checks read them.
        print('JAKH_PROMOTION_START_GUARD '+json.dumps({'verified':True,'company_id':facts['company_id'],
          'cron_threads':args.cron_threads,'workers':args.workers,'credential_values_printed':False}),flush=True)
        if args.mode=='serve':
            os.execv(facts['python_executable'],serve_command(facts,args))
    except Exception as error:
        print('PROMOTION_START_REFUSED '+(str(error) if isinstance(error,Hold) else type(error).__name__),file=sys.stderr)
        raise SystemExit(2)


if __name__=='__main__':main()
