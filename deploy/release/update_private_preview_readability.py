#!/usr/bin/env python3
"""Owner-run update of the ONE retained disposable preview; never public ERP.

Build a small image derived from the accepted R19 image. Cold-back up the exact
private PG/data/control directories before upgrade. Restore that matched checkpoint
and the old application on failure. No new ports, networks, passwords or enrollment.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import socket
import subprocess
import tarfile
import tempfile
import time

import preview_review_access as guard
import demo_r19_rehearsal as rehearsal

DIAGNOSTIC = None
PREFIX = guard.PREVIEW_ID[:12]
DB = 'jakh-r19-rehearsal-db-' + PREFIX
NETWORK = 'jakh-r19-review-' + PREFIX
OP = 'jakh-r19-readability-op-' + PREFIX
OLD = guard.APP + '-before-readability'
FILES = (
    'addons/jakh_operations/__manifest__.py', 'addons/jakh_operations/i18n/ar.po',
    'addons/jakh_operations/static/src/project_workspace.js',
    'addons/jakh_operations/static/src/project_workspace.xml',
    'addons/jakh_operations/static/src/project_workspace.scss',
    'addons/jakh_operations/static/src/construction_overview.scss',
    'addons/jakh_operations/views/operations_views.xml',
    'addons/jakh_operations/views/certificate_completion_views.xml',
    'addons/jakh_branding/__manifest__.py', 'addons/jakh_branding/i18n/ar.po',
    'addons/jakh_branding/static/src/readability.scss',
    'addons/jakh_branding/static/src/demo_banner.xml',
    'scripts/refine_sales_demo.py',
)
SAMPLES = rehearsal.LAUNCH.split("if mode=='check':")[0] + r'''
import jakh_erp
from jakh_erp import api,SUPERUSER_ID
from jakh_erp.modules.registry import Registry
jakh_erp.tools.config.parse_config(['-c',str(config),'--no-http'])
from refine_sales_demo import run
with Registry('jakh_prod').cursor() as cr:
    root=api.Environment(cr,SUPERUSER_ID,{})
    m=json.loads(root['ir.config_parameter'].get_str('jakh.sales_demo.manifest') or '{}')
    owner=root.ref('base.user_admin')
    env=api.Environment(cr,owner.id,{'allowed_company_ids':[m.get('company_id')],
        'lang':'en_US','tracking_disable':True,'mail_create_nolog':True,
        'mail_create_nosubscribe':True,'no_reset_password':True})
    result=run(env,commit=True)
    print('READABILITY_JSON:'+json.dumps({'tasks_added':len(result['task_ids']),
        'labels_cleaned':len(result['label_changes']),
        'financial_integrity':result['financial_integrity'],
        'existing_tasks_changed':False,'existing_users_and_groups_unchanged':result['existing_users_and_groups_unchanged'],'accounting_posted':False}))
'''


def manifest_script(source):
    runtime_files=[name for name in FILES if name.startswith('addons/')]
    return """
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,'/opt/jakh/scripts')
from build_framework_fork import verify_runtime
root=Path('/opt/jakh-runtime')
if sys.argv[1]=='check':
    verify_runtime(root)
else:
    path=root/'runtime-manifest.json'
    before=path.read_bytes();document=json.loads(before)
    changed=PATCH_FILES
    entries={row['path']:row for row in document['files']}
    if not set(changed).issubset(entries):raise RuntimeError('Patch adds an unreviewed runtime file')
    Path('/opt/jakh/readability-parent-runtime-manifest.json').write_bytes(before)
    for name in changed:
        data=(root/name).read_bytes()
        entries[name].update(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
    document['sourceOverlays']=list(document.get('sourceOverlays',[]))+[{
        'release':'private-preview-readability','source_commit':SOURCE_COMMIT,
        'parent_image_id':BASE_IMAGE,'parent_runtime_manifest_sha256':hashlib.sha256(before).hexdigest(),
        'files':[entries[name] for name in changed]}]
    path.write_text(json.dumps(document,indent=2)+'\\n')
    verify_runtime(root)
""".replace('PATCH_FILES',repr(runtime_files)).replace('SOURCE_COMMIT',repr(source)).replace('BASE_IMAGE',repr(guard.IMAGE))


def command(*args, timeout=60):
    answer=subprocess.run(args,capture_output=True,timeout=timeout)
    if answer.returncode:
        if DIAGNOSTIC is not None:
            with DIAGNOSTIC.open('ab') as log:log.write(answer.stdout+b'\n'+answer.stderr+b'\n')
        raise RuntimeError('Private preview operation failed: '+str(args[0:2]))
    return answer.stdout.decode().strip()


def inspect(name):
    return json.loads(command('docker','inspect',name))[0]


def validate_targets(app, db, network, work):
    guard.validate_container(app,work)
    binds={m['Destination']:m['Source'] for m in db.get('Mounts',[]) if m.get('Type')=='bind'}
    if (db.get('Name')!='/'+DB or db.get('Config',{}).get('Labels',{}).get('jakh.restore-check')!=guard.PREVIEW_ID
            or binds.get('/var/lib/postgresql/data')!=str(work/'pg')
            or binds.get('/var/run/postgresql')!=str(work/'socket')
            or db.get('HostConfig',{}).get('NetworkMode')!='none' or not db.get('State',{}).get('Running')):
        raise RuntimeError('Private database identity differs; no services changed')
    nets=app.get('NetworkSettings',{}).get('Networks',{})
    if (set(nets)!={NETWORK} or network.get('Name')!=NETWORK or network.get('Internal') is not True
            or app.get('HostConfig',{}).get('PortBindings')
            or network.get('ConfigFrom',{}).get('Network')):
        raise RuntimeError('Expected the existing internal preview network without published ports')
    ip=nets[NETWORK]['IPAddress']
    if not re.fullmatch(r'10\.81\.19\.[2-9]',ip):raise RuntimeError('Unexpected private application address')
    return ip


def check_archive(path):
    with tarfile.open(path) as archive:
        roots=set()
        for item in archive:
            name=PurePosixPath(item.name)
            if name.is_absolute() or '..' in name.parts or not name.parts or name.parts[0] not in {'pg','data','control'} or not (item.isfile() or item.isdir()):
                raise RuntimeError('Private checkpoint contains an unexpected path/link')
            roots.add(name.parts[0])
        if roots!={'pg','data','control'}:raise RuntimeError('Private checkpoint is incomplete')


def app_command(image, work, name=guard.APP, ip=None):
    args=rehearsal.app_args(image,name,guard.PREVIEW_ID,work)
    if ip:
        args[args.index('--network')+1]=NETWORK
        position=args.index('--entrypoint')
        args[position:position]=['-d','--ip',ip,'--network-alias','app','--label','jakh.private-preview=true',
            '--log-opt','max-size=5m','--log-opt','max-file=2',
            '-e','JAKH_PDF_SERVICE_URL=http://pdf:8070/render',
            '-e','JAKH_PDF_SERVICE_TOKEN_FILE=/rehearsal/pdf-token']
    return args


def main(checkout, source):
    global DIAGNOSTIC
    if os.getuid()!=0 or socket.gethostname().split('.')[0]!='instance-20261015-185136':
        raise RuntimeError('Run as root only on the recorded VM')
    if not re.fullmatch('[a-f0-9]{40}',source):raise RuntimeError('Expected full immutable source commit')
    os.umask(0o077)
    root,work=guard.private_receipt()
    app=inspect(guard.APP);db=inspect(DB)
    net=json.loads(command('docker','network','inspect',NETWORK))[0]
    ip=validate_targets(app,db,net,work)
    names=command('docker','ps','-a','--format','{{.Names}}').splitlines()
    if OLD in names or OP in names:raise RuntimeError('An earlier update is retained; inspect it instead of retrying blindly')
    if shutil.disk_usage(work).free<1536*1024**2:raise RuntimeError('At least 1.5 GiB free required for matched private checkpoint')
    context=Path(tempfile.mkdtemp(prefix='r19-readability-',dir=root))
    DIAGNOSTIC=context/'operations.private.log'
    hashes={}
    for relative in FILES:
        original=checkout/relative
        if original.is_symlink() or not original.is_file():raise RuntimeError('A reviewed patch input is missing')
        target=context/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(original,target)
        hashes[relative]=hashlib.sha256(target.read_bytes()).hexdigest()
    base_tag='jakh-r19-readability-base:'+source[:12]
    existing=subprocess.run(['docker','image','inspect','--format','{{.Id}}',base_tag],capture_output=True,text=True,timeout=30)
    if existing.returncode==0 and existing.stdout.strip()!=guard.IMAGE:
        raise RuntimeError('Existing private build-base tag differs')
    command('docker','tag',guard.IMAGE,base_tag)
    (context/'manifest_patch.py').write_text(manifest_script(source))
    dockerfile=['FROM '+base_tag,'USER root',
        'COPY manifest_patch.py /opt/jakh/scripts/readability_manifest.py',
        'RUN python -B /opt/jakh/scripts/readability_manifest.py check']
    for relative in FILES:
        dest='/opt/jakh-runtime/'+relative if relative.startswith('addons/') else '/opt/jakh/'+relative
        dockerfile.append('COPY --chown=101:101 '+relative+' '+dest)
    dockerfile+=['RUN python -B /opt/jakh/scripts/readability_manifest.py apply','USER 101:101']
    (context/'Dockerfile').write_text('\n'.join(dockerfile)+'\n')
    tag='jakh-r19-readability:'+source[:12]
    print('Private preview: build small presentation patch from the existing local R19 image',flush=True)
    command('docker','build','--network','none','--pull=false','-t',tag,str(context),timeout=300)
    image=command('docker','image','inspect','--format','{{.Id}}',tag)
    if not re.fullmatch('sha256:[a-f0-9]{64}',image):raise RuntimeError('Derived image identity missing')
    archive=context/'before.tar'
    changed=False;renamed=False;app_stopped=False;db_stopped=False
    try:
        print('Private preview: pause review copy and save matched database/files checkpoint',flush=True)
        command('docker','stop','--time','30',guard.APP);app_stopped=True
        command('docker','stop','--time','30',DB);db_stopped=True
        command('tar','--numeric-owner','-cpf',str(archive),'-C',str(work),'pg','data','control',timeout=180)
        check_archive(archive);backup_sha=hashlib.sha256(archive.read_bytes()).hexdigest()
        (context/'checkpoint.sha256').write_text(backup_sha+'\n')
        command('docker','start',DB);db_stopped=False
        for _ in range(60):
            ready=subprocess.run(['docker','exec',DB,'pg_isready','-U','jakh_restore_probe','-d','postgres'],capture_output=True)
            if ready.returncode==0:break
            time.sleep(1)
        else:raise RuntimeError('Private database did not restart')
        print('Private preview: update presentation modules and controlled sample records offline',flush=True)
        changed=True
        plan_path=work/'control/control.json'
        plan=json.loads(plan_path.read_text())
        plan['update']=['jakh_operations','jakh_branding'];plan['install']=[]
        plan_path.write_text(json.dumps(plan))
        command(*(app_command(image,work,OP)+['upgrade']),timeout=600)
        command('docker','rm',OP)
        args=app_command(image,work,OP);args[args.index(rehearsal.LAUNCH)]=SAMPLES
        sample=command(*(args+['samples']),timeout=180)
        lines=[line for line in sample.splitlines() if line.startswith('READABILITY_JSON:')]
        if len(lines)!=1:raise RuntimeError('Sample refinement did not return safe evidence')
        details=json.loads(lines[0].split(':',1)[1]);command('docker','rm',OP)
        command('docker','rename',guard.APP,OLD);renamed=True
        command('docker','network','disconnect',NETWORK,OLD)
        command(*(app_command(image,work,ip=ip)+['serve']),timeout=60)
        for _ in range(60):
            probe=subprocess.run(['docker','exec',guard.APP,'python','-c',"import urllib.request; r=urllib.request.urlopen('http://127.0.0.1:8069/web/login',timeout=5); assert r.status==200"],capture_output=True,timeout=15)
            if probe.returncode==0:break
            time.sleep(1)
        else:raise RuntimeError('Updated private application did not become ready')
        answer={'stage':'private-preview-readability-update','passed':True,'source':source,'image':image,
            'base_image':guard.IMAGE,'private_checkpoint_sha256':backup_sha,'private_checkpoint_directory':str(context),
            'source_files_sha256':hashes,'sample':details,'previous_container':OLD,
            'gateway_private_address_unchanged':True,'published_ports':[],
            'credentials_changed':False,'live_services_changed':False,'browser_acceptance_pending':True}
        (context/'receipt.private.json').write_text(json.dumps(answer,indent=2)+'\n')
        print(json.dumps(answer,indent=2))
    except Exception:
        # Only exact guarded private names/directories. Preserve failed files for diagnosis.
        if OP in command('docker','ps','-a','--format','{{.Names}}').splitlines():command('docker','rm','-f',OP)
        if renamed:
            if guard.APP in command('docker','ps','-a','--format','{{.Names}}').splitlines():command('docker','rm','-f',guard.APP)
            command('docker','rename',OLD,guard.APP)
            if NETWORK not in inspect(guard.APP)['NetworkSettings']['Networks']:
                command('docker','network','connect','--ip',ip,'--alias','app',NETWORK,guard.APP)
        if changed:
            command('docker','stop','--time','30',DB);db_stopped=True
            if hashlib.sha256(archive.read_bytes()).hexdigest()!=backup_sha:raise RuntimeError('Checkpoint digest changed; private copy remains stopped for recovery')
            check_archive(archive)
            failed=context/'failed';failed.mkdir()
            for name in ('pg','data','control'):(work/name).rename(failed/name)
            command('tar','--numeric-owner','-xpf',str(archive),'-C',str(work),timeout=180)
        if db_stopped:command('docker','start',DB)
        if app_stopped:command('docker','start',guard.APP)
        raise RuntimeError('Private update stopped; previous application and matched checkpoint restored. Public services unchanged. Private evidence: '+str(context)) from None


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--checkout',type=Path,required=True);parser.add_argument('--source',required=True)
    args=parser.parse_args()
    try:main(args.checkout.resolve(),args.source)
    except Exception as error:raise SystemExit(str(error))
