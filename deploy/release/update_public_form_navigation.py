"""Owner-run R20 form/navigation update of the exact adopted R19 demo only.

Builds a small immutable overlay without network access, rehearses it on a cold
physical copy, then backs up fresh live data and switches the unchanged gateway.
No approvals, accounting entries, existing credentials or website/OPS are edited.
"""
import argparse
import ast
import configparser
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import signal
import socket
import subprocess
import sys
import uuid

import publish_public_r19 as P
R=P.R
reset=P.reset
C=P.C
review=P.review
BASE=R.IMAGE
OLD='jakh-demo-r19-live'
APP='jakh-demo-r20-live'
PDF='jakh-pdf-r19'
RELEASE='jakh-demo-20261110-r20'
VERSIONS={'jakh_operations':'20.0.6.21.0','jakh_estimate':'20.0.2.6.0','jakh_workflow':'20.0.2.11.0'}
FILES=(
 'addons/jakh_operations/__manifest__.py','addons/jakh_operations/i18n/ar.po',
 'addons/jakh_operations/views/operations_views.xml','addons/jakh_operations/views/certificate_completion_views.xml',
 'addons/jakh_operations/static/src/project_workspace.scss',
 'addons/jakh_estimate/__manifest__.py','addons/jakh_estimate/i18n/ar.po','addons/jakh_estimate/models/crm_lead.py',
 'addons/jakh_estimate/views/crm_views.xml','addons/jakh_estimate/views/tender_views.xml',
 'addons/jakh_workflow/__manifest__.py','addons/jakh_workflow/i18n/ar.po','addons/jakh_workflow/views/journey_views.xml')
FORM_CHECK=r'''
import json
from lxml import etree
from jakh_erp import api
cr=env.cr
cr.execute('SET TRANSACTION READ ONLY')
owner=env.ref('base.user_admin')
user=api.Environment(cr,owner.id,{'allowed_company_ids':owner.company_ids.ids,'lang':'en_US'})
for lang in ('en_US','ar_001'):
    scoped=user(context=dict(user.context,lang=lang))
    for model in ('crm.lead','project.project','jakh.project.contract','sale.order'):
        form=etree.fromstring(scoped[model].get_view(view_type='form')['arch'])
        if model in ('crm.lead','project.project'):
            nodes=form.xpath("//field[@name='jakh_journey']")
            assert len(nodes)==1 and nodes[0].getparent().get('name')=='jakh_workflow'
        if model=='project.project':
            assert form.xpath('//notebook/page')[0].get('name')!='map'
            if lang=='ar_001':assert form.xpath("//page[@name='map']")[0].get('string')=='الموقع'
        if lang=='ar_001' and model in ('crm.lead','project.project'):
            assert form.xpath("//page[@name='jakh_workflow']")[0].get('string')=='سير العمل'
        if model=='jakh.project.contract':assert form.xpath("//group[@name='certificate_approvals']/div[@colspan='2']")
lead=user['crm.lead'].search([('type','=','opportunity')],limit=1)
assert lead
for method in ('action_jakh_linked_contracts','action_jakh_linked_projects'):
    action=getattr(lead,method)()
    assert action['res_model'] in ('jakh.project.contract','project.project')
print('FORM_NAV_JSON:'+json.dumps({'compiled_owner_forms':8,'journey_secondary':True,'map_not_first':True,'approval_guidance_full_width':True,'direct_link_actions':True,'languages':['en_US','ar_001']}))
'''


def build_overlay(source,root,ref):
    context=root/'build';context.mkdir(mode=0o700)
    hashes={}
    for relative in FILES:
        path=source/relative
        if path.is_symlink() or not path.is_file():raise RuntimeError('Ordinary reviewed patch file required')
        target=context/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
        hashes[relative]=R.digest(path)
    script=r'''
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,'/opt/jakh/scripts')
from build_framework_fork import verify_runtime,transform_python,root_module_names
root=Path('/opt/jakh-runtime')
if sys.argv[1]=='check':verify_runtime(root)
else:
    path=root/'runtime-manifest.json';before=path.read_bytes();m=json.loads(before)
    rows={r['path']:r for r in m['files']}
    changed=PATCH_FILES
    if not set(changed).issubset(rows):raise RuntimeError('Overlay adds an unreviewed runtime file')
    roots=root_module_names(root/'vendor/jakh_erp')
    for name in changed:
        p=root/name
        if name.endswith('.py'):p.write_bytes(transform_python(p.read_bytes(),name,roots)[0])
        content=p.read_bytes();rows[name].update(bytes=len(content),sha256=hashlib.sha256(content).hexdigest())
    m['sourceOverlays']=list(m.get('sourceOverlays',[]))+[{'release':RELEASE_NAME,'source_commit':SOURCE_REF,'parent_image_id':BASE_IMAGE,
      'parent_runtime_manifest_sha256':hashlib.sha256(before).hexdigest(),'files':[rows[n] for n in changed]}]
    path.write_text(json.dumps(m,indent=2)+'\n');verify_runtime(root)
'''.replace('PATCH_FILES',repr(FILES)).replace('RELEASE_NAME',repr(RELEASE)).replace('SOURCE_REF',repr(ref)).replace('BASE_IMAGE',repr(BASE))
    (context/'overlay.py').write_text(script)
    tag='jakh-form-navigation-base:'+root.name.rsplit('-',1)[-1]
    R.run('docker','tag',BASE,tag)
    dockerfile=['FROM '+tag,'USER root','COPY overlay.py /opt/jakh/scripts/form_navigation_overlay.py',
                'RUN python -B /opt/jakh/scripts/form_navigation_overlay.py check']
    dockerfile+=['COPY --chown=101:101 '+name+' /opt/jakh-runtime/'+name for name in FILES]
    dockerfile+=['RUN python -B /opt/jakh/scripts/form_navigation_overlay.py apply','USER 101:101']
    (context/'Dockerfile').write_text('\n'.join(dockerfile)+'\n')
    image_tag='jakh-form-navigation:'+ref[:12]
    R.run('docker','build','--network','none','--pull=false','-t',image_tag,context,timeout=600)
    image=R.run('docker','image','inspect','--format','{{.Id}}',image_tag).decode().strip()
    if not re.fullmatch('sha256:[a-f0-9]{64}',image):raise RuntimeError('Immutable overlay image required')
    return image,hashes


def updated_guard(original,image):
    if original.count(BASE)!=1 or original.count(P.guard.RELEASE)!=1:raise RuntimeError('Exact accepted parent guard required')
    text=original.replace(BASE,image).replace(P.guard.RELEASE,RELEASE)
    for name,version in VERSIONS.items():
        old=P.guard.VERSIONS[name]
        if text.count(repr(old))!=1:raise RuntimeError('Parent maintained version differs')
        text=text.replace(repr(old),repr(version))
    ast.parse(text)
    return text


def configure(image):
    R.PARENT=BASE;R.IMAGE=image;R.OLD=OLD
    P.APP=APP;P.PDF='jakh-pdf-r20-unused';P.OLD_PDF=PDF
    P.UPGRADE_APP='jakh-form-navigation-upgrade';P.REFINE_APP='jakh-form-navigation-unused'


def cold_copy(root,folder,user,bucket,restart):
    folder.mkdir(mode=0o700)
    R.run('docker','update','--restart','no',OLD)
    R.run('docker','stop','--time','60',OLD)
    try:
        if R.sql(R.DB,user,"SELECT count(*) FROM pg_stat_activity WHERE datname='jakh_prod' AND pid<>pg_backend_pid() AND backend_type='client backend'")!='0':
            raise RuntimeError('Another client still uses the demo database')
        R.run('docker','stop','--time','60',R.DB)
        for name,volume in R.VOLUMES.items():P.tar_volume(volume,folder/(name+'.tar'))
    finally:
        if not R.inspect(R.DB)['State']['Running']:R.run('docker','start',R.DB);review.ready(R.DB,user)
        if restart:
            R.run('docker','update','--restart','unless-stopped',OLD);R.run('docker','start',OLD)
    hashes={name+'.tar':R.digest(folder/(name+'.tar')) for name in R.VOLUMES}
    for name in R.VOLUMES:R.verify_cloud(folder/(name+'.tar'),bucket+folder.name+'/'+name+'.tar')
    return hashes


def cli(image,config,data,code=None,socket_dir=None,name=None,update=False):
    args=['docker','run','--rm' if not name else '--name']+([name] if name else [])
    if name:args+=['--label','jakh.public-release='+R.WORK.name]
    args+=['-i','--network','none' if socket_dir else P.DB_NET,*R.legacy.APP_HARDENING,'--memory','3g',
           '-v',str(config)+':/run/control/clone.conf:ro','-v',str(data)+':/var/lib/jakh-odoo']
    if socket_dir:args+=['-v',str(socket_dir)+':/run/postgresql']
    else:args+=['--add-host','db:'+P.DB_IP]
    args+=['--entrypoint','python',image,'-B','-m','jakh_erp']
    if code:args+=['shell']
    args+=['-c','/run/control/clone.conf','--no-http','--max-cron-threads','0']
    if update:args+=['-u',','.join(VERSIONS),'--stop-after-init','--i18n-overwrite']
    answer=R.run(*args,input=code.encode() if code else None,timeout=1200)
    if name:R.run('docker','rm',name)
    return answer


def upgrade_checked(db,user,config,data,socket_dir=None,name=None):
    columns=P.business_columns(db,user)
    for table in ('jakh_estimate','jakh_estimate_line','jakh_estimate_version','jakh_project_contract','jakh_project_contract_line','jakh_wbs'):
        names=json.loads(R.sql(db,user,"SELECT coalesce(json_agg(column_name ORDER BY ordinal_position),'[]') FROM information_schema.columns WHERE table_schema='public' AND table_name='%s'" % table))
        if names:columns[table]=[P.valid_name(name) for name in names]
    before=P.business_hashes(db,user,columns)
    scalar=P.scalar_state(db,user);audit=P.audit_state(db,user)
    start=R.sql(db,user,"SELECT timezone('UTC',clock_timestamp())::text")
    cli(R.IMAGE,config,data,socket_dir=socket_dir,name=name,update=True)
    end=R.sql(db,user,"SELECT timezone('UTC',clock_timestamp())::text")
    P.verify_audit(audit,P.audit_state(db,user),start,end)
    if P.business_hashes(db,user,columns)!=before:raise RuntimeError('Original business values or custom fields changed')
    P.check_scalar(scalar,P.scalar_state(db,user))
    return C.marker_json(cli(R.IMAGE,config,data,FORM_CHECK,socket_dir=socket_dir),'FORM_NAV_JSON:')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',required=True);parser.add_argument('--rollback')
    args=parser.parse_args()
    if os.getuid()!=0 or socket.gethostname()!='instance-20261015-185136' or not re.fullmatch('[a-f0-9]{40}',args.source):
        raise RuntimeError('Exact owner-operated VM/source required')
    os.umask(0o077)
    lock=open('/var/lib/jakh-demo-reset/reset.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    home=Path(pwd.getpwnam('jame17291').pw_dir)/'.jakh-releases'
    if args.rollback:
        if not re.fullmatch('public-r20-live-[a-f0-9]{12}',args.rollback):raise RuntimeError('Exact interrupted release folder required')
        root=home/args.rollback;R.WORK=root
        state=json.loads((root/'state.private.json').read_text());configure(state['image']);P.rollback(root,state)
        for name,active in state['timers'].items():
            if active:R.run('systemctl','start',name)
        print(json.dumps({'rollback_passed':True,'restored_release':'R19'}));return
    if P.exists(APP):raise RuntimeError('R20 already exists; inspect its receipt instead of rerunning')
    source=Path(__file__).resolve().parents[2]
    root=home/('public-r20-live-'+uuid.uuid4().hex[:12]);root.mkdir(mode=0o700);R.WORK=root
    R.phase('form/navigation release journal '+str(root))
    old=R.inspect(OLD);db=R.inspect(R.DB)
    if old['Image']!=BASE or not old['State']['Running'] or db['Image']!=R.PG_IMAGE or not db['State']['Running']:
        raise RuntimeError('Exact running R19/PG parent required')
    cfg=reset.config();P.require_reset_target(cfg)
    if reset.demo_app(cfg)!=OLD:raise RuntimeError('Exclusive public R19 alias required')
    if reset.golden_pointer().get('erp',{}).get('image')!=BASE:raise RuntimeError('Matching R19 nightly golden required')
    R.legacy.require_restartable(OLD)
    mounts={m['Destination']:Path(m['Source']) for m in old['Mounts'] if m.get('Type')=='bind'}
    config=mounts['/run/control/clone.conf'];facts_path=mounts['/run/control/facts.json'];facts=json.loads(facts_path.read_text())
    if R.digest(facts_path)!=old['Config']['Cmd'][old['Config']['Cmd'].index('--facts-sha256')+1] or R.digest(config)!=facts['config_sha256']:
        raise RuntimeError('Parent facts/config pins differ')
    if R.digest(source/'deploy/release/public_r19_launcher.py')!=P.GUARD_SHA or R.digest(mounts['/run/control/promoted_launcher.py'])!=facts['launcher_sha256']:
        raise RuntimeError('Accepted parent startup guard source differs')
    if R.VOLUMES['data'] not in {m.get('Name') for m in old['Mounts']} or R.VOLUMES['pg'] not in {m.get('Name') for m in db['Mounts']}:
        raise RuntimeError('Original public named volumes required')
    if db['NetworkSettings']['Networks'][P.DB_NET]['IPAddress']!=P.DB_IP:raise RuntimeError('Recorded public DB address differs')
    user=dict(v.split('=',1) for v in db['Config']['Env'] if '=' in v)['POSTGRES_USER']
    bcfg=json.loads(Path('/etc/jakh-backup/config.json').read_text())
    if any(bcfg.get(k)!=cfg[k] for k in ('db_container','database','data_volume')) or bcfg['bucket'].rstrip('/')!=cfg['bucket'].rstrip('/'):
        raise RuntimeError('Backup/reset destinations differ')
    bucket=bcfg['bucket'].rstrip('/')+'/release-recovery/'+root.name+'/'
    if shutil.disk_usage(root).free<3*1024**3:raise RuntimeError('At least 3 GiB recovery headroom required')
    protected={n:R.inspect(n)['Image'] for n in ('jakh-crm-live','jakh-public-website-1','jakh-public-gateway-1')}
    gateway=R.legacy.gateway_conf_path()
    if R.digest(gateway)!=P.GATEWAY_SHA:raise RuntimeError('Recorded gateway configuration differs')
    baseline=P.shell(OLD,C.NATIVE_CHECK,'R19_NATIVE_JSON:')
    R.phase('build verified thirteen-file overlay without downloading or changing services')
    image,hashes=build_overlay(source,root,args.source);configure(image)
    (root/'public_r19_launcher.py').write_text(updated_guard((source/'deploy/release/public_r19_launcher.py').read_text(),image))
    os.chown(root/'public_r19_launcher.py',101,101);(root/'public_r19_launcher.py').chmod(0o400)
    shutil.copyfile(mounts['/run/control/pdf-token'],root/'pdf-token');os.chown(root/'pdf-token',101,101);(root/'pdf-token').chmod(0o400)
    state={'release':RELEASE,'image':image,'source':args.source,'root':root.name,'bootstrap_user':user,'bucket':bcfg['bucket'].rstrip('/'),
           'committed':False,'database_changed':False,'original_stopped':False,'source_files_sha256':hashes}
    P.save(root/'state.private.json',state)
    reset.private_write(root/'golden-before.private.json',(reset.STATE/'golden.json').read_text())
    controls={'serving.conf':config,'facts.json':facts_path,'launcher.py':mounts['/run/control/promoted_launcher.py'],
              'pdf-token':mounts['/run/control/pdf-token']}
    P.save(root/'parent-container.private.json',old);controls['parent-container.private.json']=root/'parent-container.private.json'
    state['parent_controls']=P.control_archive(root,controls,bucket,'parent-control.tar.gz')
    state['runtime_image']=P.export_image(root,image,bucket);P.save(root/'state.private.json',state)
    timers={n:R.run('systemctl','show',n,'-p','ActiveState','--value').decode().strip()=='active' for n in ('jakh-demo-reset.timer','jakh-backup.timer','jakh-backup-verify.timer')}
    if not all(timers.values()):raise RuntimeError('Existing backup/reset/verification timers must be active')
    for service in ('jakh-backup.service','jakh-backup-verify.service','jakh-demo-reset.service'):
        if R.run('systemctl','show',service,'-p','ActiveState','--value').decode().strip() not in ('inactive','failed'):
            raise RuntimeError('A maintenance job is already active')
    state['timers']=timers;P.save(root/'state.private.json',state)
    clone_db='jakh-form-navigation-'+root.name.rsplit('-',1)[-1]+'-db'
    try:
        for timer in timers:R.run('systemctl','stop',timer)
        R.phase('briefly pause demo for a matched private rehearsal copy, then restart R19')
        cold_copy(root,root/'preflight-before',user,bucket,restart=True)
        R.legacy.HOSTNAME='demo.jakh.net'
        if not R.legacy.wait_http(R.legacy.gateway_port(),attempts=60):raise RuntimeError('Original demo restart failed')
        clone=root/'sandbox';clone.mkdir(mode=0o700);R.restore_pair(root/'preflight-before',clone)
        sockets=clone/'socket';sockets.mkdir();sockets.chmod(0o777)
        R.run('docker','run','-d','--name',clone_db,'--label','jakh.form-navigation='+root.name,'--network','none','--memory','768m',
              '-e','POSTGRES_USER='+user,'-v',str(clone/'pg')+':/var/lib/postgresql/data','-v',str(sockets)+':/var/run/postgresql',R.PG_IMAGE)
        review.ready(clone_db,user)
        cp=configparser.ConfigParser(interpolation=None);cp.read(config);cp['options']['db_host']='/run/postgresql'
        clone_config=clone/'clone.conf'
        with clone_config.open('w') as stream:cp.write(stream)
        os.chown(clone_config,101,101);clone_config.chmod(0o400)
        R.phase('upgrade isolated original-role copy and compile bilingual CRM/order/contract/project forms')
        preflight=upgrade_checked(clone_db,user,clone_config,clone/'data',sockets)
        R.phase('rehearsal passed; take a fresh cloud-verified final rollback checkpoint')
        state['original_stopped']=True;P.save(root/'state.private.json',state)
        state['checkpoint']=cold_copy(root,root/'before',user,bucket,restart=False)
        state['checkpoint_cloud_verified']=True;P.save(root/'state.private.json',state)
        state['database_changed']=True;P.save(root/'state.private.json',state)
        live_forms=upgrade_checked(R.DB,user,config,R.VOLUMES['data'],name=P.UPGRADE_APP)
        payload=json.loads(R.run('docker','run','--rm','--network','none','--entrypoint','python',image,'-c',
          "import hashlib,json;from pathlib import Path;p=Path('/opt/jakh-runtime/runtime-manifest.json');print(json.dumps({'sha':hashlib.sha256(p.read_bytes()).hexdigest(),'modules':json.loads(p.read_bytes())['includedModules']}))"))
        newfacts={**facts,'release':RELEASE,'candidate_image_id':image,'launcher_sha256':R.digest(root/'public_r19_launcher.py'),'runtime_manifest_sha256':payload['sha'],
                  'module_versions':{**facts['module_versions'],**VERSIONS}}
        nf=root/'facts.json';nf.write_text(json.dumps(newfacts,sort_keys=True)+'\n');os.chown(nf,101,101);nf.chmod(0o400)
        R.run(*P.app_args(root,config,nf,R.VOLUMES['data'],P.DB_NET,P.DB_IP,APP,0))
        R.run('docker','network','connect',P.PDF_NET,APP);P.wait_app(APP);R.legacy.require_restartable(APP)
        native=P.shell(APP,C.NATIVE_CHECK,'R19_NATIVE_JSON:');pdfs=P.shell(APP,C.PDF_CHECK,'R19_PDF_JSON:')
        performance=C.performance_guard(baseline['dashboard_ms'],native['dashboard_ms'])
        if not R.legacy.pdf_refuses_without_token(APP):raise RuntimeError('Governed PDF authentication failed')
        R.run('docker','stop','--time','60',APP)
        R.phase('create matching R20 nightly golden and rehearse its restore on the disposable copy')
        stamp=reset.stamp();golden=reset.STATE/'golden'/stamp;manifest=reset.take_copy(cfg,golden)
        destination=bcfg['bucket'].rstrip('/')+'/demo-golden/'+stamp+'/'
        for name in ('database.dump','filestore.tar','manifest.json'):R.verify_cloud(golden/name,destination+name)
        clone_cfg={**cfg,'db_container':clone_db,'data_volume':str(clone/'data')}
        if R.inspect(clone_db)['Config']['Labels'].get('jakh.form-navigation')!=root.name:raise RuntimeError('Disposable restore identity differs')
        reset.put_back(clone_cfg,golden,manifest)
        restored_forms=C.marker_json(cli(image,clone_config,clone/'data',FORM_CHECK,socket_dir=sockets),'FORM_NAV_JSON:')
        spec=importlib.util.spec_from_file_location('jakh_current_backup','/opt/jakh-backup/jakh_backup.py')
        backup=importlib.util.module_from_spec(spec);spec.loader.exec_module(backup)
        backup.backup(backup.load_config());backup.verify(backup.load_config())
        reset.private_write(reset.STATE/'golden.json',json.dumps({'stamp':stamp,'bucket':destination,'erp':{'app':APP,'image':image,'release':RELEASE}})+'\n')
        reset.receipt('golden',{'stamp':stamp,'bucket':destination,'erp':{'app':APP,'image':image,'release':RELEASE},'source':'authorized form/navigation update','cloud_readback_verified':True})
        state['new_controls']=P.control_archive(root,{'serving.conf':config,'facts.json':nf,'launcher.py':root/'public_r19_launcher.py','pdf-token':root/'pdf-token'},bucket,'r20-control.tar.gz')
        R.run('docker','rm',APP)
        R.run(*P.app_args(root,config,nf,R.VOLUMES['data'],P.DB_NET,P.DB_IP,APP,1))
        R.run('docker','network','connect',P.PDF_NET,APP);P.wait_app(APP)
        R.run('docker','network','connect','--alias','app',P.PUBLIC_NET,APP)
        if reset.demo_app(cfg)!=APP or not R.legacy.reload_gateway():raise RuntimeError('New public routing identity differs')
        if not R.legacy.wait_http(R.legacy.gateway_port(),attempts=60) or not R.legacy.websocket_accepted(lambda:R.legacy.websocket_status(R.legacy.gateway_port()),attempts=15,delay=2):
            raise RuntimeError('Public HTTP/evented verification failed')
        if R.digest(gateway)!=P.GATEWAY_SHA:raise RuntimeError('Existing gateway config changed')
        for name,expected in protected.items():
            info=R.inspect(name)
            if info['Image']!=expected or not info['State']['Running']:raise RuntimeError('Protected website/OPS/gateway state differs')
        R.run('docker','update','--restart','unless-stopped',APP)
        state.update(committed=True,nightly_golden=stamp,nightly_restore_verified=True,daily_backup_restore_verified=True,
                     native_performance_guard=performance,preflight=preflight,live_forms=live_forms,restored_forms=restored_forms,
                     governed_pdfs=pdfs,studio_and_business_values_preserved=True,website_ops_unchanged=True,browser_acceptance_completed=False)
        P.save(root/'state.private.json',state)
    except BaseException:
        R.phase('update stopped; restore original R19 when required')
        P.rollback(root,state)
        raise
    finally:
        if P.exists(clone_db):
            info=R.inspect(clone_db)
            if info['Config'].get('Labels',{}).get('jakh.form-navigation')==root.name:R.run('docker','rm','-f',clone_db)
        if state.get('committed') or state.get('rolled_back') or not state.get('original_stopped'):
            for timer,active in timers.items():
                if active:R.run('systemctl','start',timer)
    if not all(R.run('systemctl','show',n,'-p','ActiveState','--value').decode().strip()=='active' for n in timers):
        raise RuntimeError('Committed update needs timer activation review')
    if (root/'sandbox').exists():shutil.rmtree(root/'sandbox')
    if (root/'preflight-before').exists():shutil.rmtree(root/'preflight-before')  # Already cloud verified; final matched pair retained.
    output={'stage':'public-form-navigation-update','passed':True,'release':RELEASE,'image':image,'source':args.source,
            'preflight':preflight,'live_forms':live_forms,'governed_pdfs':pdfs,'native_performance_guard':performance,
            'studio_and_business_values_preserved':True,'nightly_golden':stamp,'nightly_restore_verified':True,'daily_backup_restore_verified':True,
            'timers_active':True,'website_ops_unchanged':True,'r19_rollback_retained':True,'browser_acceptance_completed':False,'receipt_directory':str(root)}
    P.save(root/'public-result.private.json',output);R.verify_cloud(root/'public-result.private.json',bucket+'public-result.private.json')
    print(json.dumps(output,indent=2),flush=True)


if __name__=='__main__':
    def terminate(_signum,_frame):raise KeyboardInterrupt('Maintenance interrupted')
    signal.signal(signal.SIGTERM,terminate)
    try:main()
    except (Exception,KeyboardInterrupt) as error:
        print(json.dumps(R.failure_report(error),indent=2),flush=True)
        R.phase('FORM UPDATE STOPPED: '+(str(error) if isinstance(error,RuntimeError) else type(error).__name__))
        raise SystemExit(1)
