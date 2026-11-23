"""Actual ordinary R47 serving/restart/reset/rollback checks on the isolated copy.

Uses only the existing demo host and labelled Docker rehearsal resources. Never
connects a test app to the public gateway network or modifies the live database.
"""
import configparser,fcntl,hashlib,http.client,importlib.util,json,os,secrets,signal,socket,sys,time,types
from pathlib import Path
OPS=Path('/opt/jakh-r47-existing-demo-20261123/r47-existing-operations')
spec=importlib.util.spec_from_file_location('existing_rehearsal',OPS/'rehearse-existing-host.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.PACKAGE=Path(os.environ.get('JAKH_R47_PACKAGE','/__jakh_release_package_required__'));m.SOURCE='ea6c41f41738f29331c0fe416fff4900af089e43'
sys.path.insert(0,str(OPS))
from deploy.release import demo_reset as reset
ROOT=Path(__file__).resolve().parent;STATE=m.STATE;APP='jakh-r47-existing-20261123-app';GATE='jakh-r47-existing-20261123-gateway';OLD='jakh-r47-existing-20261123-r43';PORT=28247
os.umask(0o077)
def require(x,msg):m.require(x,msg)
def receipt(name,data):return m.private(name,data)
def read(name):return json.loads((STATE/name).read_bytes())
def http_full(port,path,headers=None):
 c=http.client.HTTPConnection('127.0.0.1',port,timeout=180)
 try:
  c.request('GET',path,headers=headers or {});r=c.getresponse();return r.status,dict(r.getheaders()),r.read().decode(errors='replace')
 finally:c.close()
def wait_login(name=APP):
 for _ in range(100):
  info=m.inspect(name);require(info,'missing_test_app')
  if not info['State']['Running']:raise m.Stop('test_app_not_running:'+name)
  try:
   status,_,body=http_full(PORT,'/web/login');
   if status==200 and 'jakh-login-shell' in body:return
  except OSError:pass
  time.sleep(2)
 raise m.Stop('test_login_timeout')
def guard_check(name):
 info=m.inspect(name);require(info['Config'].get('Labels',{}).get('jakh.r47-existing-demo')=='20261123','unowned_guard_target')
 args=list(info['Config']['Cmd']);require('serve' in args,'wrong_entrypoint');args[args.index('serve')]='check'
 mounts=[]
 for mt in info['Mounts']:mounts+=['-v',(mt.get('Name') or mt['Source'])+':'+mt['Destination']+':ro']
 r=m.cmd('docker','run','--rm','--pull','never','--label',m.LABEL,'--network',m.NET,'--add-host','db:10.79.47.2','--read-only','--user','101:101','--tmpfs','/tmp:rw,nosuid,noexec,size=256m','--cap-drop','ALL','--security-opt','no-new-privileges',*mounts,'--entrypoint',info['Config']['Entrypoint'][0],info['Image'],*args,check=False,timeout=180,label='serving-restart-guard')
 return (r.returncode==0 and b'JAKH_PROMOTION_START_GUARD' in r.stdout,'guard_result')
def facts_for(version,image):
 facts=read('parent-facts.private.json');facts.update(db_ip='10.79.47.2',config_sha256=m.digest(STATE/'rehearsal.conf'))
 if version=='r47':
  r=json.loads((m.PACKAGE/'runtime-source-receipt.json').read_bytes());manifest=json.loads((m.PACKAGE/'runtime/runtime-manifest.json').read_bytes())
  facts.update(release=m.RELEASE,candidate_image_id=image,source_manifest_sha256=m.digest(m.PACKAGE/'runtime-source-receipt.json'),runtime_manifest_sha256=r['runtime_manifest_sha256'],launcher_sha256=m.digest(ROOT/'r47-launcher.py'),module_versions=r['module_versions'],required_modules=sorted(manifest['includedModules']))
 p=STATE/(version+'-serving-facts.private.json');receipt(p.name,facts);os.chown(p,101,101);p.chmod(0o400);return p

def create_app(name,version,image):
 require(not m.inspect(name),'test_app_name_in_use');parent=read('parent-container.private.json');facts=facts_for(version,image)
 launcher=ROOT/'r47-launcher.py' if version=='r47' else Path(next(v['Source'] for v in parent['Mounts'] if v['Destination']=='/run/control/promoted_launcher.py'))
 args=['docker','create','--pull','never','--name',name,'--label',m.LABEL,'--network',m.NET,'--network-alias','rehearsal-app','--add-host','db:10.79.47.2','--read-only','--user','101:101','--cpus','1','--memory','1800m','--tmpfs','/tmp:rw,nosuid,noexec,size=256m','--cap-drop','ALL','--security-opt','no-new-privileges','-v',str(STATE/'rehearsal.conf')+':/run/control/clone.conf:ro','-v',str(facts)+':/run/control/facts.json:ro','-v',str(STATE/'rehearsal-data')+':/var/lib/jakh-odoo']
 args+=['-v',str(launcher)+':/run/control/promoted_launcher.py:ro']
 launcher_command='/run/control/promoted_launcher.py'
 pdf_vars=[v for v in parent['Config']['Env'] if v.startswith(('JAKH_PDF_SERVICE_URL=','JAKH_PDF_SERVICE_TOKEN_FILE='))];require(len(pdf_vars)==2,'existing_pdf_configuration_required')
 token_dest=next(v.split('=',1)[1] for v in pdf_vars if v.startswith('JAKH_PDF_SERVICE_TOKEN_FILE='));mt=next(v for v in parent['Mounts'] if v['Destination']==token_dest)
 args+=['-v',mt['Source']+':'+token_dest+':ro']
 for v in pdf_vars:args+=['-e',v]
 m.cmd(*args,'--entrypoint','/usr/local/bin/python',image,'-B',launcher_command,'serve','--facts','/run/control/facts.json','--facts-sha256',m.digest(facts),'--config','/run/control/clone.conf','--workers','2','--cron-threads','0')
 require('jakh-pdf-net' in parent['NetworkSettings']['Networks'],'existing_pdf_network_required')
 m.cmd('docker','network','connect','jakh-pdf-net',name);m.cmd('docker','start',name)

def create_gateway():
 require(not m.inspect(GATE),'test_gateway_name_in_use');gateway=m.inspect('jakh-public-gateway-1');require(gateway and gateway['State']['Running'],'original_gateway_missing')
 conf=STATE/'rehearsal-nginx.conf';conf.write_text('events {}\nhttp { server { listen 8080; client_max_body_size 25m; location / { proxy_pass http://rehearsal-app:8069; proxy_set_header Host $http_host; proxy_read_timeout 300s; } location /websocket { proxy_pass http://rehearsal-app:8072; proxy_http_version 1.1; proxy_set_header Upgrade $http_upgrade; proxy_set_header Connection "upgrade"; proxy_set_header Host $http_host; proxy_read_timeout 300s; } } }\n');conf.chmod(0o444)
 m.cmd('docker','run','-d','--pull','never','--name',GATE,'--label',m.LABEL,'--network',m.NET,'--read-only','--tmpfs','/tmp:rw,nosuid,size=32m','--tmpfs','/var/cache/nginx:rw,nosuid,size=32m','--tmpfs','/var/run:rw,nosuid,size=8m','-p','127.0.0.1:'+str(PORT)+':8080','-v',str(conf)+':/etc/nginx/nginx.conf:ro',gateway['Image'])

def reset_setup():
 reset.STATE=STATE/'reset-rehearsal';reset.STATE.mkdir(mode=0o700,exist_ok=True)
 original=reset.db_user_and_image
 def db_adapter(cfg):
  require(cfg['db_container']==m.PG and cfg['database']==m.DB and cfg['data_volume']==str(STATE/'rehearsal-data'),'reset_scope_refused')
  pg=m.inspect(m.PG);require(pg['Config']['Labels'].get('jakh.r47-existing-demo')=='20261123','reset_database_not_owned');return 'postgres',pg['Image']
 reset.db_user_and_image=db_adapter
 cfg={'hostname':'demo.jakh.net','database':m.DB,'db_container':m.PG,'data_volume':str(STATE/'rehearsal-data'),'app_network':m.NET,'app_alias':'rehearsal-app'}
 adapter=types.SimpleNamespace(gateway_port=lambda:PORT,http_full=http_full,restart_check=guard_check)
 return cfg,adapter

def original_attachment_bindings():
 spec=importlib.util.spec_from_file_location('r47_strict_attachment_audit',ROOT/'attachment-binding-audit.py');audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)
 result=audit.verify(m);wait_login();return result

def matching_r43_backup(cfg):
 folder=STATE/'matched-R43';require(not folder.exists(),'R43_rehearsal_backup_already_exists');folder.mkdir(mode=0o700)
 import shutil,tarfile
 shutil.copyfile(STATE/'baseline/database.dump',folder/'database.dump')
 with tarfile.open(folder/'filestore.tar','w') as out:
  with tarfile.open(STATE/'baseline/filestore.tar.gz','r:gz') as source:
   for member in source:
    # The accepted reader stores filestore/jakh_prod/<hash>/<hash> entries.
    name=Path(member.name)
    require(not name.is_absolute() and '..' not in name.parts and (member.isdir() or member.isfile()),'unsafe_R43_rehearsal_archive')
    parts=name.parts
    if parts and parts[0]=='filestore':member.name='/'.join(parts[1:])
    elif not parts or parts[0]!=m.DB:member.name=m.DB+'/'+member.name.lstrip('./')
    out.addfile(member,source.extractfile(member) if member.isfile() else None)
 owner=read('parent-facts.private.json')['db_role'];manifest={'database':m.DB,'owner':owner,'files':{n:{'sha256':m.digest(folder/n),'bytes':(folder/n).stat().st_size} for n in ('database.dump','filestore.tar')}}
 (folder/'manifest.json').write_text(json.dumps(manifest));return folder

def run():
 require(os.geteuid()==0 and socket.gethostname()==m.HOST,'wrong_host');require(read('migration-result.json')['migration_passed'] is True,'migration_not_accepted');m.unaffected()
 require(not (STATE/'acceptance-result.json').exists(),'existing_acceptance_requires_review')
 for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,lambda *_:(_ for _ in ()).throw(m.Stop('acceptance_interrupted')))
 m.cmd('docker','start',m.PG)
 try:
  image=read('image.private.json')['image'];create_app(APP,'r47',image);create_gateway();wait_login();require(guard_check(APP)[0],'R47_restart_guard_failed')
  m.event('ordinary_R47_HTTP_and_restart_guard_passed',image=image,live_changed=False)
  attachment=original_attachment_bindings()
  cfg,adapter=reset_setup();golden=reset.STATE/'golden/r47'
  # Run real payroll HTTP actions using fresh synthetic accounts only in this copy.
  code="""import json,secrets
owner=env.ref('base.user_admin');password=secrets.token_urlsafe(40)
u=env['res.users'].sudo().with_context(no_reset_password=True,mail_create_nosubscribe=True,tracking_disable=True).create({'name':'R47 isolated HTTP acceptance','login':'r47-rehearsal-owner@synthetic.test','password':password,'company_id':owner.company_id.id,'company_ids':[(6,0,owner.company_ids.ids)],'group_ids':[(6,0,owner.group_ids.ids)]})
env.cr.commit()
print('R47_RESULT:'+json.dumps({'login':u.login,'password':password}))
"""
  credentials=m.shell('r47',code,'synthetic-http-owner');receipt('browser-owner.private.json',credentials)
  test_spec=importlib.util.spec_from_file_location('r47_actual_http',ROOT/'ordinary-http-checks.py');test=importlib.util.module_from_spec(test_spec);test_spec.loader.exec_module(test)
  op=types.SimpleNamespace(tenant='existing',record={'hostname':'127.0.0.1'},enrollment=STATE/'unused.json')
  result=test.run(op,{'http_owner':credentials},STATE);receipt('http-acceptance.json',result);m.event('ordinary_R47_payroll_HTTP_acceptance_passed',checks=result)
  # Company configuration belongs in golden. New accounts created afterwards must survive.
  m.cmd('docker','stop','--time','45',APP);reset.take_copy(cfg,golden)
  pointer={'stamp':'r47','erp':reset.erp_identity(APP)};reset.private_write(reset.STATE/'golden.json',json.dumps(pointer)+'\n');m.cmd('docker','start',APP);wait_login()
  m.shell('r47',"""import json,secrets
owner=env.ref('base.user_admin')
u=env['res.users'].sudo().with_context(no_reset_password=True,mail_create_nosubscribe=True,tracking_disable=True).create({'name':'Synthetic post-golden account','login':'r47-post-golden@synthetic.test','password':secrets.token_urlsafe(40),'company_id':owner.company_id.id,'company_ids':[(6,0,owner.company_ids.ids)],'group_ids':[(6,0,[env.ref('base.group_user').id])]})
env.cr.commit()
print('R47_RESULT:'+json.dumps({'post_golden_user_created':bool(u)}))
""",'post-golden-account')
  # The actual maintained reset restores golden and preserves post-golden accounts.
  outcome=reset.reset(cfg,adapter,reset.STATE/'normal-reset');require(not outcome['assets']['errors'],'reset_asset_warming_failed');m.event('ordinary_nightly_reset_core_passed',users=outcome['users'])
  before=m.facts();failure_copy=reset.take_copy
  def failed_copy(*a,**k):raise OSError('synthetic_private_backup_failure')
  reset.take_copy=failed_copy
  try:
   try:reset.reset(cfg,adapter,reset.STATE/'injected-backup-failure')
   except OSError as err:require(str(err)=='synthetic_private_backup_failure','unexpected_injected_error')
   else:raise m.Stop('injected_backup_failure_not_seen')
  finally:reset.take_copy=failure_copy
  wait_login();require(m.facts()==before,'failed_backup_changed_original_test_database');m.event('reset_backup_failure_recovery_passed')
  # Full R47 matched backup, then R43 matched restore and actual old-image startup.
  m.cmd('docker','stop','--time','45',APP);r47folder=STATE/'matched-R47';reset.take_copy(cfg,r47folder);r43folder=matching_r43_backup(cfg)
  reset.put_back(cfg,r43folder,reset.checked_copy(r43folder));create_app(OLD,'r43',m.PARENT)
  # Resolve changed rehearsal-app alias by replacing only the temporary gateway.
  m.cmd('docker','restart',GATE);wait_login(OLD);require(guard_check(OLD)[0],'R43_rollback_guard_failed');m.cmd('docker','stop','--time','45',OLD)
  reset.put_back(cfg,r47folder,reset.checked_copy(r47folder));m.cmd('docker','start',APP);m.cmd('docker','restart',GATE);wait_login();require(guard_check(APP)[0],'R47_forward_guard_failed')
  m.preserve(read('before.private.json'),m.facts());m.unaffected()
  receipt('acceptance-result.json',{'passed':True,'actual_normal_image':image,'http':result,'attachment_bindings':attachment,'restart_guard':True,'actual_nightly_reset_core':True,'reset_backup_failure_recovery':True,'matched_R43_rollback_R47_recovery':True,'browser_visual_review':'pending','production_wps_pending':True,'live_changed':False,'new_cloud_servers':False})
  m.event('ordinary_R47_serving_reset_rollback_passed',browser_visual_review='pending')
 except Exception as error:
  receipt('acceptance-failure.private.json',{'type':type(error).__name__,'detail':str(error)});m.event('ordinary_acceptance_incomplete',reason=str(error) if isinstance(error,m.Stop) else type(error).__name__);raise
 finally:m.stop_clone();m.unaffected()
if __name__=='__main__':
 with (STATE/'controller.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);run()
