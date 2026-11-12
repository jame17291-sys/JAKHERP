"""Back up and switch only this thread's marked local synthetic preview."""
from pathlib import Path
import configparser, hashlib, importlib.util, io, json, os, secrets, shutil, socket, subprocess, sys
import psycopg2

ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp')
BASE=ERP.parent/'wt-continuity-base'; WORK=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work')
RUNTIME=ERP/'work/clean-runtime-20261103-v2'
sys.path.insert(0,str(ERP/'scripts'))
import native_staging as current
from regenerate_rtl_assets import compiler_health
spec=importlib.util.spec_from_file_location('retained_preview_staging',BASE/'scripts/native_staging.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
ROOT=BASE/'work/cup';cfg=old.settings(ROOT)
test=json.loads((WORK/'cleanup-native-result.json').read_text())
assert test['tests']>=862 and test['failures']==0 and test['errors']==0
assert cfg['customers']['a']['initialized'] and cfg['customers']['a']['httpPort']==10330
for c in cfg['customers'].values():
    try:
        with socket.create_connection(('127.0.0.1',c['httpPort']),timeout=1):raise RuntimeError('Stop this local preview before backup and source switch')
    except ConnectionRefusedError:pass
def options(c):
    p=configparser.ConfigParser(interpolation=None);p.read(c['config']);return p
def connect(c):
    o=options(c)['options']
    return psycopg2.connect(host=o['db_host'],port=o['db_port'],user=o['db_user'],password=o['db_password'],dbname=c['database'])
customer=cfg['customers']['a'];p=options(customer);o=p['options'];conn=connect(customer)
assert o['http_interface']=='127.0.0.1'
with conn.cursor() as cr:
    cr.execute("SELECT value FROM ir_config_parameter WHERE key='jakh_branding.demonstration_database'")
    assert cr.fetchone()==('True',)
    cr.execute("SELECT name FROM ir_module_module WHERE state='installed' ORDER BY name")
    installed=[v[0] for v in cr.fetchall()]
assert set(installed)==set(json.loads((ERP/'deploy/runtime-modules.json').read_text())['installedModules'])
current.validate_runtime(RUNTIME,installed)
for key,c in cfg['customers'].items():
    if key=='a':continue
    assert not c['initialized'],'This task switches one enrolled local preview only'
    with connect(c) as other, other.cursor() as cr:
        cr.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")
        assert cr.fetchone()[0]==0,'An unenrolled secondary database contains state; investigate before changing its source paths'
candidate=dict(cfg);candidate['source']=str(RUNTIME/'vendor')
candidate['rtlcssBin']=str(ERP.parent/'.local-tools/rtlcss/node_modules/.bin')
health=compiler_health(candidate)
backup=WORK/'cleanup-preview-before';backup.mkdir(mode=0o700,exist_ok=False)
def facts():
    result={}
    with conn.cursor() as cr:
        for table in ['jakh_project_control_entry','account_move','account_move_line']:
            cr.execute('SELECT to_jsonb(t)::text FROM '+table+' t ORDER BY id');rows=cr.fetchall()
            result[table]={'rows':len(rows),'sha256':hashlib.sha256(json.dumps(rows).encode()).hexdigest()}
        cr.execute("SELECT to_jsonb(t)::text FROM ir_attachment t WHERE NOT (public IS TRUE AND COALESCE(url,'') LIKE '/web/assets/%%' AND COALESCE(res_model,'')='ir.ui.view' AND COALESCE(res_id,-1)=0 AND COALESCE(create_uid,-1)=1) ORDER BY id")
        rows=cr.fetchall();result['business_attachments']={'rows':len(rows),'sha256':hashlib.sha256(json.dumps(rows).encode()).hexdigest()}
    conn.rollback();return result
before=facts();(backup/'integrity-before.json').write_text(json.dumps(before,indent=2)+'\n')
env=old.environment(cfg);env['PGPASSWORD']=o['db_password']
subprocess.run([str(Path(cfg['postgres'])/'bin/pg_dump'),'-h',o['db_host'],'-p',o['db_port'],'-U',o['db_user'],
    '-Fc','-f',str(backup/'database.dump'),customer['database']],env=env,check=True)
filestore=Path(o['data_dir'])/'filestore'/customer['database'];assert filestore.is_dir() and not filestore.is_symlink()
shutil.copytree(filestore,backup/'filestore')
shutil.copyfile(ROOT/'staging.json',backup/'prior-staging.json')
for key,c in cfg['customers'].items():shutil.copyfile(c['config'],backup/('prior-'+key+'.conf'))
for path in backup.rglob('*'):
    assert not path.is_symlink();path.chmod(0o700 if path.is_dir() else 0o600)
previous={'source':cfg['source'],'configs':{k:c['config'] for k,c in cfg['customers'].items()},
    **{field:cfg[field] for field in ('activeRuntime','runtimeRollback','rtlcssBin','rtlcssReady') if field in cfg}}
for key,c in cfg['customers'].items():
    parser=options(c);parser['options']['addons_path']=str(RUNTIME/'vendor/jakh_erp/addons')+','+str(RUNTIME/'addons')
    data=io.StringIO();parser.write(data)
    path=ROOT/('customer-'+key+'-clean-'+secrets.token_hex(6)+'.conf');current.write_private(path,data.getvalue());c['config']=str(path)
cfg.update(source=candidate['source'],activeRuntime=str(RUNTIME),rtlcssBin=candidate['rtlcssBin'],rtlcssReady=True,runtimeRollback=previous)
temporary=ROOT/('staging-clean-'+secrets.token_hex(8)+'.json');current.write_private(temporary,json.dumps(cfg,indent=2)+'\n');os.replace(temporary,ROOT/'staging.json')
assert facts()==before,'Runtime configuration changes must not alter business data'
receipt={'local_synthetic_only':True,'runtime':str(RUNTIME),'installed_modules':len(installed),
    'compiler':health,'financial_and_business_attachments_unchanged':True,'tables':before,
    'private_database_filestore_backup':True,'database_schema_upgraded':False,
    'database_backup_sha256':hashlib.sha256((backup/'database.dump').read_bytes()).hexdigest()}
(WORK/'cleanup-preview-integrity.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
