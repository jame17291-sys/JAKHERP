"""Backup-first ordinary R47 cutover on the existing R43 host, no new servers.

Requires real-image serving/reset/rollback AND browser acceptance. Retains the
original app/image, fresh matched rollback pair and original nightly golden.
No test fixtures, test credentials or copy databases are restored to live.
"""
import ast,configparser,fcntl,hashlib,importlib.util,json,os,shutil,signal,socket,subprocess,sys,time
from http.client import HTTPConnection
from datetime import datetime,timezone
from pathlib import Path
BASE=Path('/opt/jakh-r47-existing-demo-20261123');OPS=BASE/'r47-existing-operations';ACCEPT=BASE/'r47-existing-acceptance';REHEARSAL=Path('/var/lib/jakh-r47-existing-demo-20261123');STATE=Path('/var/lib/jakh-r47-live-20261123');APP='jakh-demo-r47-live';OLD='jakh-demo-r43-live';SOURCE='ea6c41f41738f29331c0fe416fff4900af089e43';HOST='instance-20261015-185136'
os.umask(0o077)
sys.path.insert(0,str(OPS));from deploy.release import demo_reset as reset
s=importlib.util.spec_from_file_location('r47_reviewed',OPS/'rehearse-existing-host-v2.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m.PACKAGE=Path(os.environ.get('JAKH_R47_PACKAGE','/__jakh_release_package_required__'));m.SOURCE='ea6c41f41738f29331c0fe416fff4900af089e43'
def require(x,msg):m.require(x,msg)
def read(path):return json.loads(Path(path).read_bytes())
def private(path,value):reset.private_write(Path(path),json.dumps(value,indent=2,sort_keys=True,default=str)+'\n')
def event(stage,**kw):
 value={'stage':stage,'at_utc':datetime.now(timezone.utc).isoformat(),'new_cloud_servers':False,**kw};private(STATE/'latest.json',value)
 with (STATE/'events.jsonl').open('a') as f:f.write(json.dumps(value)+'\n')
 print(json.dumps(value),flush=True)
def http(port,path='/web/login'):
 c=HTTPConnection('127.0.0.1',port,timeout=180)
 try:c.request('GET',path,headers={'Host':'demo.jakh.net'});r=c.getresponse();return r.status,r.read().decode(errors='replace')
 finally:c.close()
def wait(port):
 for _ in range(90):
  try:
   code,body=http(port)
   if code==200 and 'jakh-login-shell' in body:return
  except OSError:pass
  time.sleep(2)
 raise m.Stop('R47_signin_not_ready')
def gateway_port(cfg):
 ports=m.inspect(cfg['gateway'])['NetworkSettings']['Ports'].get('8080/tcp') or []
 require(len(ports)==1 and ports[0].get('HostIp')=='127.0.0.1','expected_single_loopback_gateway_binding')
 port=ports[0].get('HostPort','')
 require(isinstance(port,str) and port.isdigit() and 1<=int(port)<=65535,'invalid_gateway_port')
 return int(port)
def immutable_services(allow_erp_stop=False):
 for name,before in read(REHEARSAL/'unaffected.private.json').items():
  current=m.ident(m.inspect(name))
  if name==OLD:
   require(current['id']==before['id'] and current['image']==before['image'],'original_ERP_identity_changed')
   require(allow_erp_stop or current['running'],'original_ERP_not_running')
  else:require(current==before,'unrelated_service_changed:'+name)
def guard(name,network):
 info=m.inspect(name);args=list(info['Config']['Cmd']);require('serve' in args,'unrecognized_ERP_command');args[args.index('serve')]='check';mounts=[]
 for mt in info['Mounts']:mounts+=['-v',(mt.get('Name') or mt['Source'])+':'+mt['Destination']+':ro']
 hosts=[x for host in info['HostConfig'].get('ExtraHosts',[]) for x in ('--add-host',host)]
 r=m.cmd('docker','run','--rm','--pull','never','--network',network,'--read-only','--user','101:101','--tmpfs','/tmp:rw,nosuid,noexec,size=256m','--cap-drop','ALL','--security-opt','no-new-privileges',*hosts,*mounts,'--entrypoint',info['Config']['Entrypoint'][0],info['Image'],*args,check=False,timeout=180)
 require(r.returncode==0 and b'JAKH_PROMOTION_START_GUARD' in r.stdout,'ERP_restart_guard_refused:'+name)
def cloud_pair(folder,destination):
 manifest=reset.checked_copy(folder)
 reset.run('gcloud','storage','cp',folder/'database.dump',folder/'filestore.tar',folder/'manifest.json',destination)
 # Fetch each uploaded object back and compare exact SHA-256, not only its size.
 verify=folder/'cloud-readback';verify.mkdir(mode=0o700)
 for name,expected in manifest['files'].items():
  reset.run('gcloud','storage','cp',destination+name,verify/name)
  require((verify/name).stat().st_size==expected['bytes'] and m.digest(verify/name)==expected['sha256'],'cloud_backup_readback_mismatch')
 private(folder/'cloud-verified.json',{'destination':destination,'files':manifest['files'],'sha256_readback':True})
 return manifest

def preflight():
 require(os.geteuid()==0 and socket.gethostname()==HOST,'existing_host_root_required');require(datetime.now(timezone.utc).hour not in (20,21,22),'nightly_window_refused')
 acceptance=read(REHEARSAL/'acceptance-result.json');browser=read(REHEARSAL/'browser-acceptance.json')
 require(acceptance['passed'] is True and acceptance['production_wps_pending'] is True and browser['passed'] is True and browser['image']==acceptance['actual_normal_image'],'final_rehearsal_and_browser_required')
 require(browser['source_commit']==SOURCE and acceptance['matched_R43_rollback_R47_recovery'] is True,'exact_R47_evidence_required')
 package=read(m.PACKAGE/'PACKAGE-MANIFEST.json');require(package['source_commit']==SOURCE,'cutover_source_commit_changed')
 for name,row in package['files'].items():
  target=m.PACKAGE/name;require(target.is_file() and not target.is_symlink() and target.stat().st_size==row['bytes'] and m.digest(target)==row['sha256'],'cutover_package_fingerprint_changed')
 cfg=read('/etc/jakh-demo-reset/config.json');require(cfg['hostname']=='demo.jakh.net' and cfg['database']=='jakh_prod','wrong_live_tenant')
 app=m.inspect(OLD);require(app['Image']==m.PARENT and app['State']['Running'],'exact_R43_must_be_live');require(not m.inspect(APP),'R47_live_name_already_exists')
 immutable_services();require(reset.out('systemctl','is-active','jakh-demo-reset.timer')=='active','original_nightly_timer_not_active');require(reset.out('systemctl','is-active','jakh-demo-reset.service',check=False)!='active','nightly_reset_running')
 facts=read(next(mt['Source'] for mt in app['Mounts'] if mt['Destination']=='/run/control/facts.json'))
 dbnet=[n for n,v in m.inspect(cfg['db_container'])['NetworkSettings']['Networks'].items() if v['IPAddress']==facts['db_ip']];require(len(dbnet)==1,'live_database_network_not_unique');guard(OLD,dbnet[0])
 require(shutil.disk_usage('/').free>3*1024**3,'insufficient_rollback_disk_space')
 image=acceptance['actual_normal_image'];require(m.inspect(image,'image')['Config']['Labels']['org.opencontainers.image.revision']==SOURCE,'wrong_accepted_image')
 status,body=http(gateway_port(cfg));require(status==200 and 'jakh-login-shell' in body,'original_live_gateway_not_ready')
 return cfg,app,facts,image

def configure_migration(cfg,app,facts,image):
 """Use the exact rehearsed phase recipe, bound exclusively to the retained live DB/files."""
 m.STATE=STATE;private(STATE/'image.private.json',{'image':image});private(STATE/'parent-facts.private.json',facts)
 dbinfo=m.inspect(cfg['db_container']);dbid=dbinfo['Id'];env=dict(v.split('=',1) for v in dbinfo['Config']['Env']);admin=env['POSTGRES_USER']
 # Select the actual DB network by its pinned database IP, not by name order.
 matches=[n for n,v in dbinfo['NetworkSettings']['Networks'].items() if v['IPAddress']==facts['db_ip']];require(len(matches)==1,'live_database_network_not_unique');network=matches[0]
 config=next(mt['Source'] for mt in app['Mounts'] if mt['Destination']=='/run/control/clone.conf');data=next(mt for mt in app['Mounts'] if mt['Destination']=='/var/lib/jakh-odoo');require(data['Type']=='volume' and data['Name']==cfg['data_volume'],'live_data_volume_differs')
 require(m.digest(config)==facts['config_sha256'],'live_config_changed');shutil.copyfile(config,STATE/'serving.conf');os.chown(STATE/'serving.conf',101,101);(STATE/'serving.conf').chmod(0o400)
 mount=Path(data['Source']);inventory={}
 for item in json.loads(sql_for(cfg,dbid,admin,"SELECT COALESCE(json_agg(json_build_object('name',store_fname,'size',file_size,'checksum',checksum)),'[]'::json) FROM ir_attachment WHERE store_fname IS NOT NULL;")):
  relative=item['name'];require(isinstance(relative,str) and len(relative.split('/'))==2 and all(c in '0123456789abcdef/' for c in relative),'unsafe_original_attachment_reference');p=mount/'filestore/jakh_prod'/relative
  require(p.is_file() and hashlib.sha1(p.read_bytes()).hexdigest()==item['checksum'],'original_live_attachment_invalid');inventory[relative]={'bytes':p.stat().st_size,'sha1':item['checksum']}
 (STATE/'baseline').mkdir(mode=0o700);private(STATE/'baseline/manifest.json',{'attachment_inventory':inventory})
 # preserve() looks at this private stable bind path; it resolves to the same retained volume.
 (STATE/'rehearsal-data').symlink_to(mount,target_is_directory=True)
 def sql(q,database='jakh_prod'):return sql_for(cfg,dbid,admin,q,database)
 def native(args,code=None,label='native'):
  require(not m.inspect(OLD)['State']['Running'] and m.inspect(cfg['db_container'])['Id']==dbid,'migration_requires_exact_quiesced_live_app')
  return m.cmd('docker','run','--rm','-i','--pull','never','--network',network,'--add-host','db:'+facts['db_ip'],'--read-only','--user','101:101','--cpus','1','--memory','1600m','--tmpfs','/tmp:rw,nosuid,noexec,size=256m','--cap-drop','ALL','--security-opt','no-new-privileges','-v',str(STATE/'serving.conf')+':/run/control/clone.conf:ro','-v',cfg['data_volume']+':/var/lib/jakh-odoo','--entrypoint','/usr/local/bin/python',image,'-B','-m','jakh_erp',*args,input=code.encode() if code is not None else None,timeout=900,label=label)
 m.sql=sql;m.native=native;m.unaffected=lambda:immutable_services(True)
 m.event=lambda stage,**kw:event(stage,live_changed=True,**{k:v for k,v in kw.items() if k!='live_changed'})
 return network,data,config

def sql_for(cfg,dbid,admin,q,database='jakh_prod'):
 require(m.inspect(cfg['db_container'])['Id']==dbid and database in ('jakh_prod','postgres'),'live_sql_scope_changed')
 return m.output('docker','exec','-i',cfg['db_container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-U',admin,'-d',database,input=q.encode())

def create_live(cfg,parent,facts,image,network):
 receipt=read(m.PACKAGE/'runtime-source-receipt.json');manifest=read(m.PACKAGE/'runtime/runtime-manifest.json');launcher_source=Path(__file__).resolve().parent/'r47-launcher.py';launcher=STATE/'promoted_launcher.py';shutil.copyfile(launcher_source,launcher);os.chown(launcher,0,101);launcher.chmod(0o440);require(m.digest(launcher)==m.digest(launcher_source),'durable_launcher_copy_differs');facts=dict(facts)
 facts.update(release=m.RELEASE,candidate_image_id=image,config_sha256=m.digest(STATE/'serving.conf'),source_manifest_sha256=m.digest(m.PACKAGE/'runtime-source-receipt.json'),runtime_manifest_sha256=receipt['runtime_manifest_sha256'],launcher_sha256=m.digest(launcher),module_versions=receipt['module_versions'],required_modules=sorted(manifest['includedModules']))
 factfile=STATE/'launcher-facts.private.json';private(factfile,facts);os.chown(factfile,101,101);factfile.chmod(0o400)
 args=['docker','create','--pull','never','--name',APP,'--restart','unless-stopped','--network',network,'--read-only','--user','101:101','--tmpfs','/tmp:rw,nosuid,noexec,size=256m','--cap-drop','ALL','--security-opt','no-new-privileges','--add-host','db:'+facts['db_ip'],'-p','127.0.0.1:28249:8069','-v',str(STATE/'serving.conf')+':/run/control/clone.conf:ro','-v',str(factfile)+':/run/control/facts.json:ro','-v',str(launcher)+':/run/control/promoted_launcher.py:ro','-v',cfg['data_volume']+':/var/lib/jakh-odoo']
 for v in parent['Config']['Env']:
  if v.startswith(('JAKH_PDF_SERVICE_URL=','JAKH_PDF_SERVICE_TOKEN_FILE=')):args+=['-e',v]
 for mt in parent['Mounts']:
  if mt['Destination'].endswith('/pdf-token'):args+=['-v',mt['Source']+':'+mt['Destination']+':ro']
 workers=parent['Config']['Cmd'];workers=workers[workers.index('--workers')+1] if '--workers' in workers else '0';require(workers in ('2','3'),'expected_original_evented_worker_count')
 m.cmd(*args,'--entrypoint','/usr/local/bin/python',image,'-B','/run/control/promoted_launcher.py','serve','--facts','/run/control/facts.json','--facts-sha256',m.digest(factfile),'--config','/run/control/clone.conf','--workers',workers,'--cron-threads','1')
 m.cmd('docker','network','connect','jakh-pdf-net',APP);m.cmd('docker','network','connect',cfg['app_network'],APP);m.cmd('docker','start',APP);wait(28249);guard(APP,network)
 m.cmd('docker','network','disconnect',cfg['app_network'],APP)
 m.cmd('docker','network','connect','--alias',cfg['app_alias'],cfg['app_network'],APP)
 m.cmd('docker','exec',cfg['gateway'],'nginx','-t');m.cmd('docker','exec',cfg['gateway'],'nginx','-s','reload');wait(gateway_port(cfg))
 return facts

def prove_new_golden_on_isolated_copy(cfg,golden,network):
 """Restore the actual newly captured live pair to the existing isolated copy."""
 spec=importlib.util.spec_from_file_location('r47_final_proof',OPS/'rehearse-existing-host-v2.py');proof=importlib.util.module_from_spec(spec);spec.loader.exec_module(proof)
 pg=proof.inspect(proof.PG);app=proof.inspect('jakh-r47-existing-20261123-app');gateway=proof.inspect('jakh-r47-existing-20261123-gateway')
 require(pg and app and gateway and all(v['Config']['Labels'].get('jakh.r47-existing-demo')=='20261123' for v in (pg,app,gateway)),'isolated_restore_resources_not_exact')
 require(app['Image']==m.inspect(APP)['Image'],'proof_app_image_differs')
 original_db=reset.db_user_and_image
 clone_cfg={'database':'jakh_prod','db_container':proof.PG,'data_volume':str(REHEARSAL/'rehearsal-data')}
 def scoped_db(target):
  require(target==clone_cfg,'final_restore_target_must_be_the_isolated_copy');return 'postgres',pg['Image']
 reset.db_user_and_image=scoped_db
 try:
  proof.stop_clone();m.cmd('docker','start',proof.PG)
  for _ in range(60):
   if m.cmd('docker','exec',proof.PG,'pg_isready','-U','postgres',check=False).returncode==0:break
   time.sleep(1)
  else:raise m.Stop('isolated_restore_database_not_ready')
  reset.put_back(clone_cfg,golden,reset.checked_copy(golden))
  m.cmd('docker','start','jakh-r47-existing-20261123-app');m.cmd('docker','start','jakh-r47-existing-20261123-gateway');m.cmd('docker','restart','jakh-r47-existing-20261123-gateway')
  wait(28247);guard('jakh-r47-existing-20261123-app',proof.NET)
  current=m.facts();restored=proof.facts()
  for table in ('account_move','account_move_line','jakh_project_control_entry','users','modules'):
   require(current[table]==restored[table],'new_golden_restored_records_differ:'+table)
  actual=next(mt['Source'] for mt in m.inspect(APP)['Mounts'] if mt['Destination']=='/var/lib/jakh-odoo')
  original_files=Path(actual)/'filestore/jakh_prod';copy_files=REHEARSAL/'rehearsal-data/filestore/jakh_prod';count=0
  for file in original_files.rglob('*'):
   if file.is_file():
    target=copy_files/file.relative_to(original_files);require(target.is_file() and m.digest(target)==m.digest(file),'new_golden_restored_attachment_differs');count+=1
  private(STATE/'final-golden-restore-proof.json',{'passed':True,'source_commit':SOURCE,'image':app['Image'],'restored_to_isolated_copy':True,'all_accounting_and_account_values_match':True,'attachment_files_verified':count,'live_database_overwritten':False,'new_cloud_servers':False})
 finally:
  proof.stop_clone();reset.db_user_and_image=original_db

def run():
 require(not STATE.exists(),'existing_cutover_state_requires_review');m.STATE=STATE
 cfg,parent,facts,image=preflight();STATE.mkdir(mode=0o700);
 for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,lambda *_:(_ for _ in ()).throw(m.Stop('cutover_interrupted_recovering_R43')))
 private(STATE/'original-live-config.private.json',cfg);private(STATE/'original-parent.private.json',parent);private(STATE/'original-golden.private.json',read('/var/lib/jakh-demo-reset/golden.json'))
 reset.CONFIG=Path('/etc/jakh-demo-reset/config.json');rollback=STATE/'rollback-R43';stopped=False;changed=False;accepted=False
 timer_was_active=True
 try:
  # The lock is also held by the installed nightly reset; the timer schedule itself stays unchanged.
  stopped=True;m.cmd('docker','stop','--time','45',OLD)
  reset.take_copy(cfg,rollback);cloud_pair(rollback,cfg['bucket'].rstrip('/')+'/r47-rollbacks/'+datetime.now(timezone.utc).strftime('%Y-%m-%dT%H%M%SZ')+'/')
  event('fresh_matched_R43_rollback_verified',database_and_attachments=True,old_image_retained=True)
  network,data,config=configure_migration(cfg,parent,facts,image);changed=True;m.migrate()
  migration=read(STATE/'migration-result.json');migration['live_changed']=True;private(STATE/'migration-result.json',migration)
  menu_proof=m.shell('r47',"import json\nmenu=env.ref('jakh_resources.menu_wps_company');action=env.ref('jakh_resources.wps_company_action')\nassert menu.action==action\nassert menu.with_context(lang='en_US').name=='Company WPS providers'\nlabel=action.with_context(lang='ar_001').name\nassert label!='Company WPS providers' and any('\\u0600'<=c<='\\u06ff' for c in label)\nbefore=menu.with_context(lang='ar_001').name\nif before!=label:menu.with_context(lang='ar_001').write({'name':label})\nassert menu.with_context(lang='ar_001').name==label\nenv.cr.commit()\nprint('R47_RESULT:'+json.dumps({'menu_xmlid':'jakh_resources.menu_wps_company','arabic_label_matches_existing_action':True,'english_label_unchanged':True,'configuration_only':True}))\n",'wps-provider-menu-ar-config');private(STATE/'wps-provider-menu-ar-config.json',menu_proof)
  binding_spec=importlib.util.spec_from_file_location('r47_live_attachment_audit',Path(__file__).resolve().parent/'attachment-binding-audit.py');binding_module=importlib.util.module_from_spec(binding_spec);binding_spec.loader.exec_module(binding_module);binding_module.verify(m)
  create_live(cfg,parent,facts,image,network);event('R47_running_on_existing_host',image=image,production_wps_pending=True)
  # Copy only the tested backup-failure recovery correction; keep tenant config and the existing timer.
  reset_install=Path('/opt/jakh-demo-reset/demo_reset.py');shutil.copy2(reset_install,STATE/'previous-demo-reset.py');shutil.copy2(OPS/'deploy/release/demo_reset.py',reset_install)
  reset.STATE=Path('/var/lib/jakh-demo-reset');require(reset.demo_app(cfg)==APP,'public_route_does_not_select_R47')
  from types import SimpleNamespace
  adapter=SimpleNamespace(gateway_port=lambda:gateway_port(cfg),http_full=lambda port,path,headers=None:(lambda r:(r[0],{},r[1]))(http(port,path)),restart_check=lambda name:(guard(name,network) is None,''))
  warm=reset.warm_assets(cfg,adapter);require(not warm['errors'],'live_asset_warming_failed')
  stamp=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H%M%SZ');golden=reset.STATE/'golden'/stamp;m.cmd('docker','stop','--time','45',APP)
  try:reset.take_copy(cfg,golden)
  finally:m.cmd('docker','start',APP);wait(gateway_port(cfg))
  destination=cfg['bucket'].rstrip('/')+'/demo-golden/'+stamp+'/';cloud_pair(golden,destination)
  # Do not prune the R43 golden or rollback. Publication follows a separate restore proof.
  private(STATE/'proposed-golden.json',{'stamp':stamp,'bucket':destination,'erp':reset.erp_identity(APP)})
  event('R47_live_and_new_golden_uploaded',image=image,final_restore_proof='pending',original_golden_retained=True)
  prove_new_golden_on_isolated_copy(cfg,golden,network)
  private('/var/lib/jakh-demo-reset/golden.json',read(STATE/'proposed-golden.json'))
  require(reset.golden_mismatch(reset.golden_pointer(),reset.erp_identity(APP)) is None,'new_nightly_golden_identity_differs')
  private(STATE/'deployment-result.json',{'passed':True,'source_commit':SOURCE,'image':image,'live_url':'https://demo.jakh.net/','existing_GCP_host_retained':True,'database_and_attachments_preserved':True,'fresh_R43_rollback':str(rollback),'new_golden_restore_verified':True,'production_wps_pending':True,'customer_host_protection_separate':True,'new_servers':False})
  event('R47_existing_host_deployment_passed',image=image,production_wps_pending=True,nightly_reset_ready=True,rollback_backup_preserved=True)
  accepted=True
 except BaseException as error:
  event('cutover_recovery_started',error_type=type(error).__name__)
  if m.inspect(APP) and m.inspect(APP)['State']['Running']:m.cmd('docker','stop','--time','45',APP)
  if m.inspect(APP) and cfg['app_network'] in m.inspect(APP)['NetworkSettings']['Networks']:m.cmd('docker','network','disconnect',cfg['app_network'],APP)
  if changed:reset.put_back(cfg,rollback,reset.checked_copy(rollback))
  if stopped:m.cmd('docker','start',OLD)
  m.cmd('docker','exec',cfg['gateway'],'nginx','-t');m.cmd('docker','exec',cfg['gateway'],'nginx','-s','reload');wait(gateway_port(cfg))
  previous=read(STATE/'original-golden.private.json');private('/var/lib/jakh-demo-reset/golden.json',previous)
  if (STATE/'previous-demo-reset.py').exists():shutil.copy2(STATE/'previous-demo-reset.py','/opt/jakh-demo-reset/demo_reset.py')
  event('R43_matched_rollback_restored',R47_live=False,reason=str(error) if isinstance(error,m.Stop) else type(error).__name__);raise
 finally:
  immutable_services(True)
  require(reset.out('systemctl','is-active','jakh-demo-reset.timer')=='active','nightly_timer_state_changed')
if __name__=='__main__':
 require(os.geteuid()==0 and socket.gethostname()==HOST,'wrong_host')
 with Path('/var/lib/jakh-demo-reset/reset.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);run()
