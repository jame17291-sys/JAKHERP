"""R47 ordinary Docker rehearsal, ONLY on the existing JAKH demo host.

No cloud VM, IAM, DNS, public gateway change or live database writes. The existing
R43 app and other containers must retain their IDs, images and start times. A
snapshot-consistent read-only copy is restored to named isolated Docker resources.
Full matched live cutover is a separate command, not implemented in this tool.
"""
import argparse,ast,configparser,fcntl,hashlib,http.client,importlib.util,io,ipaddress,json,os,re,secrets,shutil,signal,socket,subprocess,sys,tarfile,time,types
from pathlib import Path
from datetime import datetime,timezone
HOST='instance-20261015-185136';APP='jakh-demo-r43-live';PARENT='sha256:28b6ac06c6211f031709060f2b7d04fef41c9873c9923134a591ca417b7bca9c';SOURCE='ea6c41f41738f29331c0fe416fff4900af089e43'
PACKAGE=Path(os.environ.get('JAKH_R47_PACKAGE','/__jakh_release_package_required__'));OPS=Path(__file__).resolve().parent
STATE=Path('/var/lib/jakh-r47-existing-demo-20261123');NET='jakh-r47-existing-20261123-rehearsal';PG='jakh-r47-existing-20261123-db';PGVOL='jakh-r47-existing-20261123-pg';DATA='jakh-r47-existing-20261123-data';LABEL='jakh.r47-existing-demo=20261123';DB='jakh_prod';RELEASE='jakh-demo-20261123-r47'
os.umask(0o077)
class Stop(RuntimeError):pass
def require(x,msg):
 if not x:raise Stop(msg)
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def private(name,value):
 p=STATE/name;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True);p.write_text(json.dumps(value,sort_keys=True,indent=2,default=str)+'\n');p.chmod(0o600);return p
def event(stage,**kw):
 v={'stage':stage,'at_utc':datetime.now(timezone.utc).isoformat(),'live_changed':False,'new_cloud_servers':False,**kw}
 with (STATE/'progress.jsonl').open('a') as f:f.write(json.dumps(v,sort_keys=True)+'\n')
 print(json.dumps(v,sort_keys=True),flush=True)
def cmd(*a,input=None,timeout=180,check=True,label=None):
 p=subprocess.run(list(map(str,a)),input=input,capture_output=True,timeout=timeout)
 if label:(STATE/(label+'.private.log')).write_bytes(p.stdout+b'\n'+p.stderr)
 if check and p.returncode:raise Stop('subprocess_failed:'+str(label or Path(str(a[0])).name))
 return p
def output(*a,**kw):return cmd(*a,**kw).stdout.decode().strip()
def inspect(n,kind=None):
 p=cmd('docker',*(('volume','inspect') if kind=='volume' else ('image','inspect') if kind=='image' else ('inspect',)),n,check=False)
 if p.returncode:return None
 v=json.loads(p.stdout);require(len(v)==1,'ambiguous_docker_resource');return v[0]
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
def ident(v):return {'id':v['Id'],'image':v['Image'],'started':v['State']['StartedAt'],'running':v['State']['Running']}
def unaffected():
 old=json.loads((STATE/'unaffected.private.json').read_bytes())
 require(all(ident(inspect(n))==v for n,v in old.items()),'an_existing_service_identity_changed')
def preflight():
 require(os.geteuid()==0 and socket.gethostname()==HOST,'root_on_existing_demo_host_required')
 require(not (datetime.now(timezone.utc).hour in (21,22)),'nightly_reset_window_refused')
 require(PACKAGE.is_dir() and not PACKAGE.is_symlink(),'verified_package_required')
 expected=json.loads((PACKAGE/'PACKAGE-MANIFEST.json').read_bytes());require(expected['source_commit']==SOURCE and expected['no_new_servers'] is True,'wrong_source_package')
 for name,row in expected['files'].items():
  p=PACKAGE/name;require(not p.is_symlink() and p.is_file() and p.stat().st_size==row['bytes'] and digest(p)==row['sha256'],'source_file_fingerprint_mismatch')
 cfg=json.loads(Path('/etc/jakh-demo-reset/config.json').read_bytes());require(cfg['hostname']=='demo.jakh.net' and cfg['database']==DB,'wrong_demo_record')
 app=inspect(APP);require(app and app['Image']==PARENT and app['State']['Running'],'exact_live_R43_required')
 require(cfg['app_alias'] in app['NetworkSettings']['Networks'][cfg['app_network']]['Aliases'],'public_route_not_exact_R43')
 require(not output('systemctl','is-active','jakh-demo-reset.service',check=False)=='active','reset_is_running')
 require(shutil.disk_usage('/').free>5*1024**3,'at_least_5_GiB_free_required')
 mem={k:int(v.split()[0]) for k,v in (line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines())}
 require(mem['MemAvailable']>3*1024**2,'at_least_3_GiB_available_RAM_required')
 for n in (NET,PG,PGVOL,DATA):
  kind='volume' if n in (PGVOL,DATA) else None
  exists=output('docker','network','ls','--filter','name=^'+NET+'$','--format','{{.ID}}') if n==NET else inspect(n,kind)
  require(not exists,'rehearsal_resource_already_exists:'+n)
 facts_mount=next(m['Source'] for m in app['Mounts'] if m['Destination']=='/run/control/facts.json');facts=json.loads(Path(facts_mount).read_bytes())
 require(digest(facts_mount)==app['Config']['Cmd'][app['Config']['Cmd'].index('--facts-sha256')+1],'parent_facts_not_pinned')
 require(facts['release']=='jakh-demo-20261117-r43' and facts['candidate_image_id']==PARENT,'wrong_parent_release_facts')
 names=output('docker','ps','--format','{{.Names}}').splitlines();baseline={n:ident(inspect(n)) for n in names};private('unaffected.private.json',baseline)
 private('live-config.private.json',cfg);private('parent-facts.private.json',facts)
 # The parent's existing launcher/config/token mounts remain unchanged on host.
 private('parent-container.private.json',app)
 event('preflight_passed',original_running_containers=len(baseline),free_disk_GiB=round(shutil.disk_usage('/').free/1024**3,2),available_RAM_MiB=mem['MemAvailable']//1024)
 return cfg,app,facts

def build():
 receipt=json.loads((PACKAGE/'runtime-source-receipt.json').read_bytes());require(receipt['source_commit']==SOURCE and receipt['module_count']==166,'runtime_receipt_refused')
 context=STATE/'build-context';context.mkdir(mode=0o700)
 for name in ('runtime','source','migration'):shutil.copytree(PACKAGE/name,context/name,symlinks=False)
 shutil.copytree(OPS/'r46-addons',context/'migration/r46/addons')
 for name in ('promoted_launcher.py','runtime-source-receipt.json','build_framework_fork.py'):shutil.copyfile(PACKAGE/name,context/name)
 fork=load('r47_normal_fork',context/'build_framework_fork.py');roots=[n for n in fork.root_module_names(context/'runtime/vendor/jakh_erp') if n!='__init__']
 for rel in ('r44','r45'):
  for p in (context/'migration'/rel/'addons').rglob('*.py'):
   p.write_bytes(fork.transform_python(p.read_bytes(),p.relative_to(context/'migration'/rel).as_posix(),roots)[0])
 base_tag='jakh-r47-parent:28b6ac06c621-20261123'
 existing=inspect(base_tag,'image');require(not existing or existing['Id']==PARENT,'base_tag_conflict')
 cmd('docker','tag',PARENT,base_tag);require(inspect(base_tag,'image')['Id']==PARENT,'base_tag_identity_changed')
 dockerfile='''FROM '''+base_tag+'''
USER 0:0
RUN rm -rf /opt/jakh-runtime /opt/jakh/scripts
COPY runtime/ /opt/jakh-runtime/
COPY source/scripts/ /opt/jakh/scripts/
COPY migration/ /opt/jakh-r47-migration/
COPY promoted_launcher.py runtime-source-receipt.json build_framework_fork.py /opt/jakh-r47-release/
RUN chmod -R a+rX /opt/jakh-runtime /opt/jakh/scripts /opt/jakh-r47-migration /opt/jakh-r47-release && python -m pip --disable-pip-version-check check
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/jakh-runtime/vendor
LABEL org.opencontainers.image.revision="'''+SOURCE+'''" jakh.normal-demo-release="'''+RELEASE+'''"
USER 101:101
'''
 (context/'Dockerfile').write_text(dockerfile)
 tag='jakh-demo-candidate:r47-ea6c41f4-20261123'
 require(not inspect(tag,'image'),'candidate_tag_already_exists')
 cmd('docker','build','--network','none','--pull=false','--label','jakh.normal-demo-candidate=20261123','-t',tag,context,timeout=900,label='image-build')
 child=inspect(tag,'image');image=child['Id'];require(re.fullmatch(r'sha256:[a-f0-9]{64}',image),'invalid_candidate_identity')
 parent=inspect(PARENT,'image');require(child['RootFS']['Layers'][:len(parent['RootFS']['Layers'])]==parent['RootFS']['Layers'] and inspect(base_tag,'image')['Id']==PARENT,'child_does_not_extend_exact_parent')
 code="from pathlib import Path;import sys;sys.path.insert(0,'/opt/jakh-r47-release');from build_framework_fork import verify_runtime;m,_=verify_runtime(Path('/opt/jakh-runtime'));assert len(m['includedModules'])==166;import jakh_erp;from odoo import api;import pypdf;print('NORMAL_R47_RUNTIME_VERIFIED')"
 p=cmd('docker','run','--rm','--network','none','--read-only','--tmpfs','/tmp:rw,nosuid,noexec,size=256m','--user','101:101','--cap-drop','ALL','--security-opt','no-new-privileges','--entrypoint','/usr/local/bin/python',image,'-B','-c',code,timeout=120,label='runtime-check')
 require(b'NORMAL_R47_RUNTIME_VERIFIED' in p.stdout,'runtime_check_failed')
 private('image.private.json',{'image':image,'source_commit':SOURCE,'tag':tag,'business_receipt':receipt,'runtime_verified':True})
 event('normal_R47_image_built_and_runtime_verified',image=image,modules=166)
 return image

def snapshot(cfg,app,facts):
 sys.path.insert(0,str(OPS))
 from deploy.release import read_only_demo_copy as producer,receive_demo_copy as consumer
 source={'app':APP,'container_id':app['Id'],'image':PARENT,'facts_sha256':hashlib.sha256(json.dumps(facts).encode()).hexdigest(),'release':facts['release']}
 facts_path=next(m['Source'] for m in app['Mounts'] if m['Destination']=='/run/control/facts.json');source['facts_sha256']=digest(facts_path)
 expected=types.SimpleNamespace(app=APP,image=PARENT,facts=source['facts_sha256']);stream=STATE/'R43-copy.private.frames'
 with stream.open('xb') as target:producer.collect(expected,target)
 with stream.open('rb') as raw:checked=consumer.receive(raw,STATE/'baseline',source)
 private('snapshot-receipt.private.json',checked);unaffected();event('fresh_R43_snapshot_verified',physical_attachment_files=checked['attachments'],live_stopped=False)

def literal(s):return "'"+str(s).replace("'","''")+"'"
def sql(q,database=DB):
 require(PG.startswith('jakh-r47-existing-') and inspect(PG)['Config']['Labels'].get('jakh.r47-existing-demo')=='20261123','non_rehearsal_database_refused')
 return output('docker','exec','-i',PG,'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-U','postgres','-d',database,input=q.encode())
def create_clone(app,facts):
 require(output('docker','network','ls','--filter','name=^'+NET+'$','--format','{{.ID}}')=='','rehearsal_network_exists')
 subnet=ipaddress.ip_network('10.79.47.0/28')
 for n in output('docker','network','ls','-q').splitlines():
  v=json.loads(output('docker','network','inspect',n))[0]
  for c in v.get('IPAM',{}).get('Config',[]) or []:
   if c.get('Subnet'):
    other=ipaddress.ip_network(c['Subnet'])
    require(other.version!=4 or not subnet.overlaps(other),'rehearsal_subnet_collision')
 cmd('docker','network','create','--internal','--subnet',str(subnet),'--label',LABEL,NET)
 for name in (PGVOL,DATA):cmd('docker','volume','create','--label',LABEL,name)
 db_parent=inspect(json.loads((STATE/'live-config.private.json').read_bytes())['db_container']);pg_image=db_parent['Image'];require(pg_image.startswith('sha256:'),'database_image_not_immutable')
 env=STATE/'postgres-env.private';env.write_text('POSTGRES_PASSWORD='+secrets.token_urlsafe(48)+'\nPOSTGRES_DB=postgres\n')
 cmd('docker','run','-d','--pull','never','--name',PG,'--label',LABEL,'--network',NET,'--ip','10.79.47.2','--cpus','0.75','--memory','768m','--env-file',env,'-v',PGVOL+':/var/lib/postgresql/data',pg_image,'-c','shared_buffers=64MB','-c','max_connections=30',timeout=120)
 for _ in range(60):
  if cmd('docker','exec',PG,'pg_isready','-U','postgres',check=False).returncode==0:break
  time.sleep(2)
 else:raise Stop('rehearsal_postgresql_not_ready')
 config_mount=next(m['Source'] for m in app['Mounts'] if m['Destination']=='/run/control/clone.conf');c=configparser.ConfigParser(interpolation=None);c.read(config_mount)
 require(digest(config_mount)==facts['config_sha256'],'parent_config_fingerprint_changed')
 password=secrets.token_urlsafe(48);c['options']['db_password']=password;role=facts['db_role'];require(re.fullmatch(r'[a-z][a-z0-9_]{0,62}',role),'parent_role_scope_refused')
 sql('CREATE ROLE '+role+' LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD '+literal(password)+';',database='postgres')
 cmd('docker','exec',PG,'createdb','-U','postgres','-O',role,DB)
 cmd('docker','exec','-i',PG,'pg_restore','-U','postgres','--no-owner','--no-acl','--role='+role,'--exit-on-error','-d',DB,input=(STATE/'baseline/database.dump').read_bytes(),timeout=600,label='restore-baseline')
 from deploy.release.receive_demo_copy import restore_referenced_files
 verified=restore_referenced_files(STATE/'baseline',STATE/'rehearsal-data')
 for p in [STATE/'rehearsal-data',*(STATE/'rehearsal-data').rglob('*')]:os.chown(p,101,101)
 # A private bind directory holds only the restored rehearsal files, never the live volume.
 conf=STATE/'rehearsal.conf';c['options']['workers']='0';c['options']['max_cron_threads']='0';c['options']['http_enable']='True';c['options']['list_db']='False';c['options']['data_dir']='/var/lib/jakh-odoo';c['options']['db_host']='db';c['options']['db_port']='5432';c['options']['db_name']=DB;c['options']['dbfilter']='^'+DB+'$'
 c['options']['addons_path']='/opt/jakh-runtime/vendor/jakh_erp/addons,/opt/jakh-runtime/addons'
 with conf.open('w') as f:c.write(f)
 conf.chmod(0o400);os.chown(conf,101,101)
 private('clone.private.json',{'database_container':PG,'network':NET,'db_ip':'10.79.47.2','data_dir':str(STATE/'rehearsal-data'),'config':str(conf),'database':DB,'image':json.loads((STATE/'image.private.json').read_bytes())['image']})
 event('isolated_database_and_attachment_restore_verified',physical_attachment_files=verified['attachments'],live_data_volume_mounted=False)

def native(args,code=None,label='native'):
 image=json.loads((STATE/'image.private.json').read_bytes())['image'];conf=STATE/'rehearsal.conf';data=STATE/'rehearsal-data'
 return cmd('docker','run','--rm','-i','--pull','never','--label',LABEL,'--network',NET,'--add-host','db:10.79.47.2','--read-only','--user','101:101','--cpus','1','--memory','1600m','--tmpfs','/tmp:rw,nosuid,noexec,size=256m','--cap-drop','ALL','--security-opt','no-new-privileges','-v',str(conf)+':/run/control/clone.conf:ro','-v',str(data)+':/var/lib/jakh-odoo','--entrypoint','/usr/local/bin/python',image,'-B','-m','jakh_erp',*args,input=code.encode() if code is not None else None,timeout=900,label=label)
def paths(stage):return '/opt/jakh-runtime/vendor/jakh_erp/addons,'+('/opt/jakh-runtime/addons' if stage=='r47' else '/opt/jakh-r47-migration/'+stage+'/addons')+',/opt/jakh-runtime/bootstrap_addons'
def shell(stage,code,label):
 p=native(['shell','-c','/run/control/clone.conf','-d',DB,'--no-http','--max-cron-threads=0','--log-level=warn','--addons-path',paths(stage)],code,label)
 rows=[x[len('R47_RESULT:'):] for x in p.stdout.decode().splitlines() if x.startswith('R47_RESULT:')];require(len(rows)==1,'native_result_missing:'+label);return json.loads(rows[0])
def facts():
 fields={}
 for table in ('account_move','account_move_line','jakh_project_control_entry'):
  fields[table]=json.loads(sql('SELECT COALESCE(json_agg(row_to_json(t) ORDER BY id),\'[]\'::json) FROM '+table+' t;'))
 fields['users']=json.loads(sql("SELECT COALESCE(json_agg(row_to_json(t) ORDER BY id),'[]'::json) FROM (SELECT id,login,password,active,share,partner_id FROM res_users)t;"))
 fields['attachments']=json.loads(sql("SELECT COALESCE(json_agg(row_to_json(t) ORDER BY id),'[]'::json) FROM (SELECT id,res_model,res_id,res_field,url,store_fname,checksum,file_size FROM ir_attachment)t;"))
 fields['modules']=json.loads(sql("SELECT json_object_agg(name,latest_version) FROM ir_module_module WHERE state='installed';"))
 return fields

def preserve(before,after):
 counts={}
 for table in ('account_move','account_move_line','jakh_project_control_entry','users'):
  index={row['id']:row for row in after[table]};changed={}
  for row in before[table]:
   new=index.get(row['id']);require(new is not None,'original_row_missing:'+table)
   differences={k for k,v in row.items() if new.get(k)!=v}
   allowed={'invoice_partner_display_name','write_uid','write_date'} if table=='account_move' else set()
   require(differences<=allowed,'original_business_or_account_values_changed:'+table)
   if differences:changed[row['id']]=sorted(differences)
  counts[table]={'original_rows':len(before[table]),'preserved':True,'display_label_only_updates':len(changed)}
 inventory=json.loads((STATE/'baseline/manifest.json').read_bytes())['attachment_inventory']
 for relative,row in inventory.items():
  p=STATE/'rehearsal-data/filestore'/DB/relative
  require(p.is_file() and p.stat().st_size==row['bytes'] and hashlib.sha1(p.read_bytes()).hexdigest()==row['sha1'],'original_physical_attachment_changed')
 counts['physical_attachments']={'original_files':len(inventory),'preserved':True}
 return counts

def phase(stage,name,apply=True):
 folder='/opt/jakh-r47-migration/'+stage+'/scripts'
 code="""import importlib,json,sys
from jakh_erp import api
sys.path.insert(0,FOLDER)
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only
owner=env.ref('base.user_admin');manifest=json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest') or '{}')
assert type(manifest.get('company_id')) is int
normal=api.Environment(env.cr,owner.id,{'allowed_company_ids':[manifest['company_id']],'lang':'en_US','tz':'Asia/Dubai'})
require_demo(normal)
with offline_only():
 module=importlib.import_module(NAME)
 result=CALL
 env.cr.rollback()
print('R47_RESULT:'+json.dumps(result,sort_keys=True,default=str))
""".replace('FOLDER',repr(folder)).replace('NAME',repr(name)).replace('CALL','module.run(normal,commit=True)' if apply else 'module.verify(normal)')
 result=shell(stage,code,name+('-apply' if apply else '-verify'))
 if apply:
  require(result.get('mail_queued') is False,'demo_phase_mail_not_blocked:'+name)
 else:require(result.get('new_rows_created')==0,'demo_phase_not_idempotent:'+name)
 return result

def migrate():
 before=facts();private('before.private.json',before);versions={}
 for stage in ('r44','r45','r46','r47'):
  addons=PACKAGE/'migration'/stage/'addons' if stage in ('r44','r45') else OPS/'r46-addons' if stage=='r46' else PACKAGE/'runtime/addons'
  target={p.parent.name:ast.literal_eval(p.read_text())['version'] for p in addons.glob('*/__manifest__.py')};require(len(target)==13,'incomplete_stage_source')
  args=['-c','/run/control/clone.conf','-d',DB,'--no-http','--max-cron-threads=0','--log-level=warn','--addons-path',paths(stage),'--without-demo','--i18n-overwrite','--stop-after-init','-u',','.join(sorted(target))]
  if stage=='r46':args+=['-i','product_expiry,product_margin,project_stock_landed_costs,sale_stock_product_expiry,stock_dropshipping,stock_landed_costs']
  event('upgrade_stage_started',release=stage);native(args,label=stage+'-upgrade')
  installed=facts()['modules'];require({k:v for k,v in installed.items() if k.startswith('jakh_')}==target,'stage_module_versions_differ:'+stage)
  if stage=='r44':
   names=['demo_walkthrough_fixes','demo_view_as_dashboards']+['demo_r44_'+x for x in ('approvers','team','leave','delegation','setup','studio','automation','clock','history','budgets','settings','expenses')]
   for name in names:
    phase(stage,name);phase(stage,name,False);unaffected();event('reviewed_R44_demo_phase_verified',phase=name)
   for name in names:phase(stage,name,False)
  elif stage=='r45':
   names=['demo_r45_'+x for x in ('partners','screens','people','employee','walkthrough','pictures')]
   for name in names:phase(stage,name);phase(stage,name,False);unaffected();event('reviewed_R45_demo_phase_verified',phase=name)
   for name in names:phase(stage,name,False)
  if stage in ('r46','r47'):require(len(installed)==166,'complete_166_module_inventory_required')
  versions[stage]=target;unaffected();event('upgrade_stage_passed',release=stage,modules=len(installed))
 after=facts();preserved=preserve(before,after);private('after.private.json',after)
 check=shell('r47',"""import json
assert 'jakh.payroll' in env.registry.models and 'jakh.wps.company' in env.registry.models
assert not env['jakh.wps.company'].sudo().search_count([('accepted_test_id','!=',False)])
assert not env['jakh.wps.export'].sudo().search_count([('purpose','=','production')])
assert env['ir.module.module'].search_count([('state','in',['to install','to upgrade','to remove'])])==0
print('R47_RESULT:'+json.dumps({'payroll_models_available':True,'production_wps_pending':True,'pending_module_operations':False}))
env.cr.rollback()
""",'R47-readonly-acceptance')
 result={'source_commit':SOURCE,'migration_stages':versions,'migration_passed':True,'source_protection_included':False,'original_records_preserved':preserved,'models':check,'live_changed':False,'new_cloud_servers':False,'runtime_and_recovery_acceptance':'pending'}
 private('migration-result.json',result);event('fresh_live_copy_migration_passed',preserved=preserved,production_wps_pending=True)

def stop_clone():
 value=inspect(PG)
 if value:require(value.get('Config',{}).get('Labels',{}).get('jakh.r47-existing-demo')=='20261123','refuse_to_stop_unowned_container')
 # The serving IMAGE deliberately does not inherit this rehearsal-only label.
 # Stop only running temporary containers on our unique isolated network.
 for identifier in output('docker','ps','--filter','label='+LABEL,'--format','{{.ID}}').splitlines():
  candidate=inspect(identifier)
  require(candidate['Config'].get('Labels',{}).get('jakh.r47-existing-demo')=='20261123' and candidate['HostConfig']['NetworkMode']==NET,'refuse_unscoped_container_stop')
  if candidate['Name'].lstrip('/')!=PG:cmd('docker','stop','--time','15',identifier,timeout=60)
 if value and value['State']['Running']:cmd('docker','stop','--time','40',PG,timeout=90)

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=['rehearse','stop-rehearsal']);a=parser.parse_args()
 require(os.geteuid()==0 and socket.gethostname()==HOST,'wrong_host_or_operator');STATE.mkdir(mode=0o700,parents=True,exist_ok=True);STATE.chmod(0o700)
 with (STATE/'controller.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  if a.action=='stop-rehearsal':stop_clone();return
  require(not (STATE/'progress.jsonl').exists(),'existing_rehearsal_state_requires_review_not_rerun')
  for s in (signal.SIGINT,signal.SIGTERM):signal.signal(s,lambda *_:(_ for _ in ()).throw(Stop('rehearsal_interrupted')))
  try:
   cfg,app,existing=preflight();build();snapshot(cfg,app,existing);create_clone(app,existing);migrate();unaffected()
  except Exception as error:
   private('failure.private.json',{'type':type(error).__name__,'detail':str(error)});event('rehearsal_incomplete',reason=str(error) if isinstance(error,Stop) else type(error).__name__);raise SystemExit(1) from None
  finally:
   stop_clone()
   if (STATE/'unaffected.private.json').exists():unaffected()
if __name__=='__main__':main()
