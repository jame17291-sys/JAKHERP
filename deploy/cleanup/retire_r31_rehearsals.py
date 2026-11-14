#!/usr/bin/env python3
"""Archive/readback-verify five exact failed rehearsals; retain all services and recovery controls."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import socket
import subprocess
import tarfile
import uuid

LIVE = 'jakh-demo-r31-live'
LIVE_DIRECTORY = 'public-r31-live-ac172f816a9a'
LIVE_SOURCE = 'e3c4cbba0c82590fe5ca55d1d5be676aa75cc938'
LIVE_IMAGE_PREFIX = 'sha256:6f5921dc204c'
BUCKET = 'gs://jakh-erp-backups-312916931539'
R29_IMAGE = 'sha256:72220e724abf8d455a3386cf2f814a6d6cdb650256210c3fa6f55b09bc228362'
R25_IMAGE = 'sha256:8378898b332644e81665981cfc16156c08516dd0610697f2847a62fe2fb5d408'
ATTEMPTS = {
    'public-r28-live-09a6c4d3c6d5': ('jakh-demo-r25-live', R25_IMAGE),
    'public-r30-live-75e7f1a2bc31': ('jakh-demo-r29-live', R29_IMAGE),
    'public-r30-live-05deb0c32637': ('jakh-demo-r29-live', R29_IMAGE),
    'public-r30-live-5caaab3d37a2': ('jakh-demo-r29-live', R29_IMAGE),
    'public-r30-live-9da1539df6ce': ('jakh-demo-r29-live', R29_IMAGE),
}
COPIES = ('sandbox', 'preflight-before')


def run(*args, timeout=120):
    r = subprocess.run(list(map(str,args)), capture_output=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError('Host command failed: '+str(args[0]))
    return r.stdout


def require(value, message):
    if not value:
        raise RuntimeError(message)


def read_json(path):
    require(not path.is_symlink() and path.is_file() and path.stat().st_size < 8*1024*1024,
            'Ordinary bounded metadata required')
    return json.loads(path.read_text())


def private_write(path, value):
    temporary=path.with_name(path.name+'.new')
    with os.fdopen(os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as stream:
        json.dump(value,stream,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,path)


def containers():
    ids=run('docker','ps','-aq').decode().split()
    return json.loads(run('docker','inspect',*ids)) if ids else []


def fingerprint(infos):
    return sorted((r['Id'],r['Image'],r['State']['Running'],json.dumps(r.get('Mounts',[]),sort_keys=True)) for r in infos)


def references(infos):
    mounts=[Path(m['Source']).resolve() for r in infos for m in r.get('Mounts',[]) if m.get('Source')]
    config=json.dumps([{k:r.get(k) for k in ('Path','Args','Config')} for r in infos])
    for pattern in ('/etc/systemd/system/*.service','/etc/systemd/system/*.timer','/etc/cron.d/*','/etc/jakh-*/config.json'):
        import glob
        for name in glob.glob(pattern):
            p=Path(name)
            if p.is_file() and p.stat().st_size < 1024*1024:
                config+='\n'+p.read_text(errors='replace')
    return mounts, config


def referenced(path, infos):
    mounts,config=references(infos)
    return (any(path==p or path in p.parents or p in path.parents for p in mounts)
            or str(path) in config or str(path.parent) in config)


def signature(path):
    rows=[]
    for parent,dirs,files in os.walk(path,followlinks=False):
        for name in sorted(dirs+files):
            p=Path(parent)/name;s=p.lstat()
            rows.append((str(p.relative_to(path)),s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns,
                         os.readlink(p) if p.is_symlink() else None))
    return sorted(rows)


def verify_attempt(root):
    require(root.name in ATTEMPTS and not root.is_symlink() and root.resolve()==root and root.is_dir()
            and not root.stat().st_mode & 0o077,'Exact private retired attempt required')
    state=read_json(root/'state.private.json')
    parent,image=ATTEMPTS[root.name]
    expected={'committed':False,'database_changed':False,'original_stopped':False,'rolled_back':True,
              'parent_app':parent,'parent_image':image,'bucket':BUCKET,'root':root.name}
    require(all(state.get(k)==v for k,v in expected.items()),'Retired attempt recovery state differs: '+root.name)
    require(re.fullmatch('[a-f0-9]{40}',state.get('source','')) is not None,'Recorded source identity required')
    require(not (root/'public-result.private.json').exists(),'A successful release is never disposable')
    return state


def verify_live(home, infos):
    receipt=read_json(home/LIVE_DIRECTORY/'public-result.private.json')
    live=[r for r in infos if r['Name'].lstrip('/')==LIVE]
    require(len(live)==1 and live[0]['State']['Running'],'Exact R31 must be running')
    image=live[0]['Image']
    require(re.fullmatch('sha256:[a-f0-9]{64}',image) and image.startswith(LIVE_IMAGE_PREFIX)
            and receipt.get('image')==image and receipt.get('source')==LIVE_SOURCE
            and receipt.get('release')=='jakh-demo-20261114-r31','Live R31 receipt/image/source differs')
    for key in ('passed','nightly_restore_verified','daily_backup_restore_verified','timers_active',
                'studio_and_original_financial_facts_preserved','previous_release_rollback_retained'):
        require(receipt.get(key) is True,'R31 recovery acceptance required')
    require(run('systemctl','is-active','jakh-backup.timer','jakh-demo-reset.timer').decode().split()==['active','active'],
            'Backup/reset timers must stay active')
    units=run('systemctl','list-units','--state=active,activating','--type=service','--no-legend','--plain').decode()
    names=[line.split()[0] for line in units.splitlines() if line.split()]
    busy=[n for n in names if n.startswith('jakh-') and
          (any(x in n for x in ('review-','product-','readiness-','coverage-','material-lifecycle-'))
           or n in ('jakh-backup.service','jakh-demo-reset.service'))]
    require(not busy,'A deployment, rehearsal or backup/reset job is active; retry later')


def archive(path, work):
    target=work/(path.parent.name+'-'+path.name+'-'+uuid.uuid4().hex[:8]+'.tar.gz')
    with tarfile.open(target,'w:gz',compresslevel=1,dereference=False) as stream:
        stream.add(path,arcname=path.name)
    def digest(p):
        h=hashlib.sha256()
        with p.open('rb') as stream:
            for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
        return h.hexdigest()
    checksum=digest(target);size=target.stat().st_size
    destination=BUCKET+'/release-recovery/'+path.parent.name+'/retired-after-r31/'+target.name
    run('gcloud','storage','cp',target,destination,timeout=1800)
    # Download to a separate ordinary private file and compare the full bytes.
    readback=target.with_suffix('.readback')
    run('gcloud','storage','cp',destination,readback,timeout=1800)
    require(readback.is_file() and readback.stat().st_size==size and digest(readback)==checksum,
            'Offsite archive readback failed; no rehearsal copies removed')
    readback.unlink();target.unlink()
    return {'attempt':path.parent.name,'copy':path.name,'archive_uri':destination,
            'archive_bytes':size,'sha256':checksum,'cloud_readback_verified':True}


def cleanup(home,work):
    before=containers();verify_live(home,before)
    candidates=[]
    for name in ATTEMPTS:
        root=home/name
        if not root.exists() and not root.is_symlink():
            continue
        verify_attempt(root)
        for child in COPIES:
            path=root/child
            if not path.exists() and not path.is_symlink():continue
            require(not path.is_symlink() and path.resolve()==path and path.is_dir() and not referenced(path,before),
                    'Rehearsal copy linked or referenced; retained: '+name+'/'+child)
            candidates.append(path)
    signatures={p:signature(p) for p in candidates}
    result={'stage':'retired-r31-rehearsal-cleanup','services_changed':False,'images_removed':False,
            'volumes_removed':False,'rollback_releases_retained':True,'archives':[],'removed_copies':[],
            'free_bytes_before':shutil.disk_usage(home).free}
    receipt=work/'result.private.json'
    private_write(receipt,result)
    for p in candidates:
        require(shutil.disk_usage(home).free>=2*1024**3,'Retain 2 GiB archive headroom; no further work')
        print('Archive and readback verify: '+p.parent.name+'/'+p.name,flush=True)
        verified=archive(p,work)
        require(verified.get('cloud_readback_verified') is True,'Every archive needs full readback verification')
        result['archives'].append(verified);private_write(receipt,result)
    current=containers();verify_live(home,current)
    require(fingerprint(current)==fingerprint(before),'Container inventory changed; nothing removed')
    # All archives and all identities are revalidated before the first deletion.
    for p in candidates:
        verify_attempt(p.parent)
        require(not referenced(p,current) and signature(p)==signatures[p],
                'Copy changed or acquired a reference; nothing removed')
    for p in candidates:
        # Recheck immediately before removal, even after earlier copies are retired.
        current=containers();verify_live(home,current)
        require(fingerprint(current)==fingerprint(before) and not referenced(p,current)
                and signature(p)==signatures[p],'Concurrent change; remaining copies retained')
        shutil.rmtree(p)
        result['removed_copies'].append(str(p.relative_to(home)));private_write(receipt,result)
    after=containers();verify_live(home,after)
    require(fingerprint(after)==fingerprint(before),'Final service inventory differs; inspect')
    result.update(passed=True,free_bytes_after=shutil.disk_usage(home).free,
                  all_cloud_readbacks_verified=all(r['cloud_readback_verified'] for r in result['archives']))
    private_write(receipt,result)
    return result


def main():
    require(os.getuid()==0 and socket.gethostname()=='instance-20261015-185136','Exact owner-operated VM required')
    os.umask(0o077)
    home=Path(pwd.getpwnam('jame17291').pw_dir)/'.jakh-releases'
    with open('/var/lib/jakh-demo-reset/reset.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        work=home/('retired-after-r31-'+uuid.uuid4().hex[:12]);work.mkdir(mode=0o700)
        result=cleanup(home,work)
        print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':
    try:main()
    except Exception as error:
        print(json.dumps({'passed':False,'error_type':type(error).__name__,
                          'reason':str(error) if isinstance(error,RuntimeError) else 'Private host operation failed; inspect saved receipt'}),flush=True)
        raise SystemExit(1)
