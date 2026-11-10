"""Archive/readback-verify confirmed obsolete demo release material before removal.

Called only after successful R19 cutover, daily restore and reset alignment.
Keeps current public services, named data volumes, R14 fast rollback, current
release controls and all mounted/reference-bearing source folders.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import time
import uuid

import rehearse_public_r19_recovery as R

OLD_CONTAINER=re.compile(r'jakh-(?:maintenance-r([1-9]|1[0-3])-live|pdf-r([1-9]|1[0-3]))')
OLD_FOLDER=re.compile(r'(?:maintenance-202610[0-9]{2}-r(?:[1-9]|1[0-3])|website-202610[0-9]{2}-r(?:[1-9]|1[0-2]))')
PRIVATE_RESTORE_ID='11930ae619fb4154ae0a75420ac10bcd'
BASE_ARCHIVE_SHA='c80e5ed064a0e267c46ec5ca57283dd9bb2607dda34201475c0360c1be6517f1'


def contains(root,path):return path==root or root in path.parents


def all_containers():
    ids=R.run('docker','ps','-aq').decode().split()
    return json.loads(R.run('docker','inspect',*ids)) if ids else []


def mounts(infos):
    return [Path(m['Source']).resolve() for info in infos for m in info.get('Mounts',[]) if m.get('Source')]


def referenced(path,sources,configuration):
    return any(contains(path,p) or contains(p,path) for p in sources) or str(path) in configuration


def signature(path):
    result=[]
    for parent,dirs,files in os.walk(path,followlinks=False):
        for name in sorted(dirs+files):
            p=Path(parent)/name;s=p.lstat()
            result.append((str(p.relative_to(path)),s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns,os.readlink(p) if p.is_symlink() else None))
    return sorted(result)


def archived_tree(path,work,bucket):
    if path.is_symlink() or not path.is_dir():raise RuntimeError('Ordinary obsolete release directory required')
    before=signature(path)
    target=work/(path.name+'-'+uuid.uuid4().hex[:8]+'.tar.gz')
    with tarfile.open(target,'w:gz',compresslevel=1,dereference=False) as archive:
        archive.add(path,arcname=path.name)
    if signature(path)!=before:raise RuntimeError('Historical folder changed while archiving; retained')
    sha=R.digest(target);size=target.stat().st_size
    R.verify_cloud(target,bucket+target.name)
    if signature(path)!=before:raise RuntimeError('Historical folder changed during cloud verification; retained')
    target.unlink()
    return {'name':path.name,'archive_name':target.name,'archive_sha256':sha,'archive_bytes':size,'cloud_readback_verified':True}


def eligible_old_container(info,home):
    name=info.get('Name','').lstrip('/')
    if not OLD_CONTAINER.fullmatch(name) or info.get('State',{}).get('Running') or not info.get('HostConfig',{}).get('ReadonlyRootfs'):
        return False
    if '-maintenance-' in name:
        return any(m.get('Name')==R.VOLUMES['data'] for m in info.get('Mounts',[]))
    tokens=[Path(m['Source']) for m in info.get('Mounts',[]) if m.get('Destination')=='/run/control/pdf-token']
    return len(tokens)==1 and contains(home,tokens[0]) and OLD_FOLDER.fullmatch(tokens[0].parent.name) is not None


def archive_containers(infos,path):
    path.mkdir(mode=0o700)
    for info in infos:
        name=info['Name'].lstrip('/')
        (path/(name+'.private.json')).write_text(json.dumps(info,indent=2)+'\n')
        # This preserves complete old operational logs privately, never in GitHub.
        with (path/(name+'.private.log')).open('wb') as stream:
            completed=subprocess.run(['docker','logs',name],stdout=stream,stderr=subprocess.STDOUT,timeout=180)
        if completed.returncode:raise RuntimeError('Could not archive an obsolete container log; container retained')


def cleanup(root,state):
    if not state.get('committed') or not state.get('checkpoint_cloud_verified') or not state.get('nightly_restore_guard_verified') or not state.get('daily_backup_restore_verified'):
        raise RuntimeError('Successful backed-up R19 cutover required before historical cleanup')
    if not all(state.get(k,{}).get('cloud_readback_verified') is True for k in ('original_control_backup','new_control_backup')):
        raise RuntimeError('Verified offsite private launch controls required')
    if {item.get('image') for item in state.get('runtime_images',[]) if item.get('cloud_readback_verified')}!={R.PARENT,R.IMAGE,R.PG_IMAGE}:
        raise RuntimeError('Verified offsite rollback/current runtime images required')
    live=R.inspect('jakh-demo-r19-live')
    if live['Image']!=R.IMAGE or not live['State']['Running'] or live['Config'].get('Labels',{}).get('jakh.public-release')!=root.name:
        raise RuntimeError('Current public R19 identity differs; nothing removed')
    home=root.parent;work=root/'cleanup';work.mkdir(mode=0o700,exist_ok=True)
    bucket=state['bucket']+'/release-history/'+root.name+'/'
    output={'retired_containers':[],'archived_folders':[],'retired_private_preview':False,'base_archive_removed':False,
            'named_volumes_removed':False,'r14_fast_rollback_retained':True,'disk_free_before':shutil.disk_usage('/').free}
    retired_images=set()
    old=[info for info in all_containers() if eligible_old_container(info,home)]
    if old:
        metadata=work/('retired-containers-'+uuid.uuid4().hex[:8]);archive_containers(old,metadata)
        archived_tree(metadata,work,bucket)
        for info in old:
            current=R.inspect(info['Id'])
            if current['Id']!=info['Id'] or not eligible_old_container(current,home):raise RuntimeError('Obsolete container changed; retained')
            R.run('docker','rm',info['Id']);retired_images.add(info['Image']);output['retired_containers'].append(info['Name'].lstrip('/'))
        shutil.rmtree(metadata)
    # Configuration references and all remaining container mounts protect source
    # directories, including stopped unrelated/customer containers.
    texts=[]
    for pattern in ('/etc/systemd/system/*.service','/etc/systemd/system/*.timer','/etc/cron.d/*','/etc/jakh-*/config.json'):
        import glob
        for value in glob.glob(pattern):
            p=Path(value)
            if p.is_file() and p.stat().st_size<1024*1024:texts.append(p.read_text(errors='replace'))
    configuration='\n'.join(texts)
    for path in sorted(home.iterdir()):
        if not OLD_FOLDER.fullmatch(path.name) or not path.is_dir() or path.is_symlink():continue
        if referenced(path,mounts(all_containers()),configuration):continue
        R.phase('archive and verify obsolete release '+path.name)
        item=archived_tree(path,work,bucket)
        if referenced(path,mounts(all_containers()),configuration):continue
        shutil.rmtree(path);output['archived_folders'].append(item)
    # The prior browser-preview is a synthetic copy with a preview-only review
    # account. Archive its entire current cold dataset; never copy that user live.
    prep=home/'demo-20261109-r19-preparation'
    infos=all_containers()
    bound=[info for info in infos if any(contains(prep,p) or contains(p,prep) for p in mounts([info]))]
    known=[]
    for info in bound:
        name=info['Name'].lstrip('/');label=info.get('Config',{}).get('Labels',{}).get('jakh.restore-check','')
        if not name.startswith('jakh-r19-') or not re.fullmatch('[a-f0-9]{32}',label):break
        if info['State']['Running'] and label!=PRIVATE_RESTORE_ID:break
        known.append(info)
    else:
        if prep.is_dir() and known:
            running=[info for info in known if info['State']['Running']]
            retired=False
            try:
                # App/gateway first, PostgreSQL last for a matched physical copy.
                for info in sorted(running,key=lambda c:'-db-' in c['Name']):R.run('docker','stop','--time','60',info['Id'])
                metadata=work/('private-preview-containers-'+uuid.uuid4().hex[:8]);archive_containers(known,metadata)
                archived_tree(metadata,work,bucket)
                archived_tree(prep,work,bucket)
                for info in known:
                    current=R.inspect(info['Id'])
                    if current['State']['Running']:raise RuntimeError('Private preview restarted while archiving; retained')
                    R.run('docker','rm',info['Id']);retired_images.add(info['Image'])
                retired=True;shutil.rmtree(metadata)
                if not referenced(prep,mounts(all_containers()),''):shutil.rmtree(prep)
                output['retired_private_preview']=True
            finally:
                if not retired:
                    for info in sorted(running,key=lambda c:0 if '-db-' in c['Name'] else 1):
                        if subprocess.run(['docker','inspect',info['Id']],capture_output=True).returncode==0:R.run('docker','start',info['Id'])
    # The completed original-role verification copy is disposable too. Its
    # source acceptance receipt has already been copied into current controls.
    proof=home/'public-r19-recovery-a9bf2208e7cd'
    proof_bound=[info for info in all_containers() if any(contains(proof,p) or contains(p,proof) for p in mounts([info]))]
    allowed_proof={'jakh-r19-recovery-a9bf2208e7cd-db','jakh-r19-recovery-a9bf2208e7cd-upgrade'}
    if proof.is_dir() and proof_bound and all(info['Name'].lstrip('/') in allowed_proof
            and not info['State']['Running'] and info['Config'].get('Labels',{}).get('jakh.public-r19-recovery')=='a9bf2208e7cd' for info in proof_bound):
        metadata=work/('completed-verification-containers-'+uuid.uuid4().hex[:8]);archive_containers(proof_bound,metadata)
        archived_tree(metadata,work,bucket);archived_tree(proof,work,bucket)
        for info in proof_bound:
            current=R.inspect(info['Id'])
            if current['State']['Running']:raise RuntimeError('Verification copy restarted; retained')
            R.run('docker','rm',info['Id']);retired_images.add(info['Image'])
        if not referenced(proof,mounts(all_containers()),''):shutil.rmtree(proof)
        shutil.rmtree(metadata);output['completed_verification_copy_archived']=True
    older=home/'demo-20261104-r16-preparation'
    if older.is_dir() and not referenced(older,mounts(all_containers()),configuration):
        item=archived_tree(older,work,bucket)
        if not referenced(older,mounts(all_containers()),configuration):
            shutil.rmtree(older);output['archived_folders'].append(item)
    archive=home/'demo-r19-transfer-dqq2iT/candidate.tar.gz'
    if archive.is_file() and not archive.is_symlink() and R.digest(archive)==BASE_ARCHIVE_SHA:
        if not referenced(archive,mounts(all_containers()),''):
            R.verify_cloud(archive,bucket+'base-r19-45271849-'+uuid.uuid4().hex[:8]+'.tar.gz')
            if R.digest(archive)!=BASE_ARCHIVE_SHA:raise RuntimeError('Base archive changed; retained')
            archive.unlink();output['base_archive_removed']=True
    output['unreferenced_retired_images_removed']=[]
    remaining=all_containers();used={info['Image'] for info in remaining}
    for image in sorted(retired_images-used-{R.PARENT,R.IMAGE,R.PG_IMAGE}):
        if image in configuration:continue
        if image=='sha256:45271849babf30fbf8a954c083628068b5b9c14f138f438ebfd738b3f2620140' and not output['base_archive_removed']:continue
        result=subprocess.run(['docker','image','rm',image],capture_output=True,timeout=120)
        if result.returncode==0:output['unreferenced_retired_images_removed'].append(image)
    # Empty known rehearsal networks hold no customer data and otherwise exhaust
    # Docker's default address pools. Current or stopped endpoints always protect.
    output['empty_test_networks_removed']=[]
    names=R.run('docker','network','ls','--format','{{.Name}}').decode().splitlines()
    for name in names:
        if not (name in ('jakh-r19-review-11930ae619fb','jakh-r19-recovery-a9bf2208e7cd') or name.startswith(('jakh-access-presets-r1-','jakh-control-fixes-r2-','jakh-login-r4-rehearsal-','jakh-rehearsal-jakh-connected-designer-','jakhreview_'))):continue
        info=json.loads(R.run('docker','network','inspect',name))[0]
        if info.get('Containers') or any(name in container.get('NetworkSettings',{}).get('Networks',{}) for container in all_containers()):continue
        R.run('docker','network','rm',name);output['empty_test_networks_removed'].append(name)
    output['disk_free_after']=shutil.disk_usage('/').free
    (work/'receipt.private.json').write_text(json.dumps(output,indent=2)+'\n')
    R.verify_cloud(work/'receipt.private.json',bucket+'cleanup-receipt-'+uuid.uuid4().hex[:8]+'.private.json')
    return output
