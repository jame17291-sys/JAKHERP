#!/usr/bin/env python3
"""Owner Cloud Shell: generation-conditional retirement of exact superseded release exports.
No VM access, services, bucket policies, current/previous releases or daily/golden backups modified.
"""
import argparse
import json
import re
import subprocess
import sys
import threading

BUCKET='gs://jakh-erp-backups-312916931539'
PROJECT='project-ac4b53c4-ae4e-44ca-a52'
TARGETS=(('gs://jakh-erp-backups-312916931539/release-recovery/public-r23-live-350f59b9a7f5/runtime-7e30bbb9a47a.tar.gz',
  468779602),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r23-live-350f59b9a7f5/before/data.tar',
  149585920),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r23-live-350f59b9a7f5/before/pg.tar',
  252303360),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r23-live-350f59b9a7f5/preflight-before/data.tar',
  149585920),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r23-live-350f59b9a7f5/preflight-before/pg.tar',
  252303360),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r24-live-a14dde2933bd/runtime-6fc3254a438a.tar.gz',
  470187477),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r24-live-a14dde2933bd/before/data.tar',
  149278720),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r24-live-a14dde2933bd/before/pg.tar',
  247552000),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r24-live-a14dde2933bd/preflight-before/data.tar',
  149278720),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r24-live-a14dde2933bd/preflight-before/pg.tar',
  247552000),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r25-live-fa9dde4515a2/runtime-8378898b3326.tar.gz',
  471132632),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r25-live-fa9dde4515a2/before/data.tar',
  106567680),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r25-live-fa9dde4515a2/before/pg.tar',
  252385280),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r25-live-fa9dde4515a2/preflight-before/data.tar',
  106567680),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r25-live-fa9dde4515a2/preflight-before/pg.tar',
  252385280),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-d58d8dc10816/runtime-a77ef04db8d2.tar.gz',
  472467889),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-d58d8dc10816/before/data.tar',
  92528640),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-d58d8dc10816/before/pg.tar',
  258846720),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-d58d8dc10816/preflight-before/data.tar',
  92528640),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-d58d8dc10816/preflight-before/pg.tar',
  258846720),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r29-live-138663fff911/runtime-72220e724abf.tar.gz',
  473202063),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r29-live-138663fff911/before/data.tar',
  107079680),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r29-live-138663fff911/before/pg.tar',
  266946560),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r29-live-138663fff911/preflight-before/data.tar',
  107079680),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r29-live-138663fff911/preflight-before/pg.tar',
  266946560),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-0fc79938e308/runtime-948df81fd23f.tar.gz',
  474313913),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-0fc79938e308/before/data.tar',
  93030400),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-0fc79938e308/before/pg.tar',
  276664320),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-0fc79938e308/preflight-before/data.tar',
  93030400),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-0fc79938e308/preflight-before/pg.tar',
  276664320),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/maintenance-20261021-r2-703aa196.tar.gz',
  36217488),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/maintenance-20261022-r3-e2a05ad5.tar.gz',
  85646360),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/maintenance-20261022-r4-ab065157.tar.gz',
  78435430),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/maintenance-20261022-r5-4e3ff69c.tar.gz',
  82156874),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/maintenance-20261023-r6-948d864f.tar.gz',
  98157282),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/maintenance-20261023-r7-6ed959cc.tar.gz',
  54352939),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/maintenance-20261024-r8-bd775f2f.tar.gz',
  46867008),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/maintenance-20261025-r9-62be00e5.tar.gz',
  47494553),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/maintenance-20261026-r10-381615d0.tar.gz',
  61670891),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/maintenance-20261026-r11-8f96a9ef.tar.gz',
  54370029),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/maintenance-20261026-r12-f1b2da6a.tar.gz',
  49282935),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/maintenance-20261026-r13-2319d9f9.tar.gz',
  54254685),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/website-20261016-r2-729cabce.tar.gz',
  2686258),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/website-20261023-r7-0a67372d.tar.gz',
  22145714),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/website-20261023-r8-58756d5b.tar.gz',
  24026269),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/website-20261023-r9-a5a2a9ae.tar.gz',
  28596345),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/website-20261024-r10-3e6192fd.tar.gz',
  29347739),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/website-20261024-r11-c175534e.tar.gz',
  29502468),
 ('gs://jakh-erp-backups-312916931539/release-history/public-r19-live-1ecde7de5a73/website-20261030-r12-da1ba21a.tar.gz',
  35984204))
PROTECTED=(('gs://jakh-erp-backups-312916931539/release-recovery/public-r19-live-1ecde7de5a73/runtime-68a508aaa469.tar.gz',
  467554704),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r31-live-ac172f816a9a/parent-control.tar.gz',
  10302),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r31-live-ac172f816a9a/public-result.private.json',
  21043),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r31-live-ac172f816a9a/r31-control.tar.gz',
  6796),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r31-live-ac172f816a9a/runtime-6f5921dc204c.tar.gz',
  475301750),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r31-live-ac172f816a9a/before/data.tar',
  96614400),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r31-live-ac172f816a9a/before/pg.tar',
  267960320),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r31-live-ac172f816a9a/preflight-before/data.tar',
  96614400),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r31-live-ac172f816a9a/preflight-before/pg.tar',
  267960320),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r32-live-838deb5877cd/parent-control.tar.gz',
  10300),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r32-live-838deb5877cd/public-result.private.json',
  21274),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r32-live-838deb5877cd/r32-control.tar.gz',
  6806),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r32-live-838deb5877cd/runtime-0b2ca326f227.tar.gz',
  476271925),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r32-live-838deb5877cd/before/data.tar',
  125849600),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r32-live-838deb5877cd/before/pg.tar',
  259092480),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r32-live-838deb5877cd/preflight-before/data.tar',
  125849600),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r32-live-838deb5877cd/preflight-before/pg.tar',
  259082240))

def require(condition,message):
    if not condition:raise RuntimeError(message)

_cloud_checks=0
_progress={'deletion_started':False,'confirmed_removed_objects':0}


def command(*args):
    global _cloud_checks
    _cloud_checks+=1
    if _cloud_checks==1 or _cloud_checks%10==0:
        print('Progress: cloud operation '+str(_cloud_checks)+'; checking exact archive/recovery metadata',flush=True)
    done=threading.Event()
    def heartbeat():
        while not done.wait(20):
            print('Progress: cloud operation '+str(_cloud_checks)+' still waiting for gcloud',flush=True)
    worker=threading.Thread(target=heartbeat,daemon=True);worker.start()
    try:
        return subprocess.run(['gcloud','--project',PROJECT,*args],capture_output=True,text=True,timeout=120)
    finally:
        done.set();worker.join()


def description(uri,*,bucket=False,missing_ok=False):
    args=('storage','buckets','describe',uri,'--format=json') if bucket else (
        'storage','objects','describe',uri,'--raw','--format=json')
    r=command(*args)
    if r.returncode and missing_ok and re.search(r'\b404\b|\bNOT_FOUND\b',r.stderr):return None
    require(r.returncode==0,'Object/bucket metadata unavailable; no unsafe retry')
    return json.loads(r.stdout)

def protection():
    row=description(BUCKET,bucket=True)
    require(row.get('name')==BUCKET[5:] and row.get('public_access_prevention')=='enforced'
            and row.get('uniform_bucket_level_access') is True,'Expected private backup bucket required')
    require(str(row.get('soft_delete_policy',{}).get('retentionDurationSeconds'))=='604800',
            'Recorded seven-day soft delete policy differs')
    require(not row.get('retention_policy') and not row.get('versioning_enabled')
            and not row.get('versioning',{}).get('enabled'),'Unexpected bucket retention/versioning; inspect first')
    require(row.get('lifecycle_config')=={'rule':[{'action':{'type':'Delete'},'condition':{'age':35}}]},
            'Recorded backup lifecycle differs')
    require(str(row.get('metageneration','')).isdigit(),'Bucket metageneration required')
    return {k:row.get(k) for k in ('name','generation','metageneration','public_access_prevention',
            'uniform_bucket_level_access','soft_delete_policy','lifecycle_config','retention_policy','versioning','versioning_enabled')}

def object_generation(uri,size):
    row=description(uri,missing_ok=True)
    if row is None:return None
    require(row.get('bucket')==BUCKET[5:] and row.get('name')==uri[len(BUCKET)+1:],
            'Object identity differs')
    require(str(row.get('size'))==str(size) and str(row.get('generation','')).isdigit(),
            'Object size/generation differs')
    require(not row.get('temporaryHold') and not row.get('eventBasedHold') and not row.get('retention'),
            'Object hold/retention requires review')
    return str(row['generation'])

def remaining_live_usage():
    r=command('storage','ls','--long','--recursive',BUCKET)
    if r.returncode:return {'available':False}
    groups={};count=0
    for line in r.stdout.splitlines():
        match=re.fullmatch(r'\s*(\d+)\s+\S+\s+(gs://\S+)\s*',line)
        if not match:continue
        size,uri=match.groups()
        require(uri.startswith(BUCKET+'/'),'Unexpected inventory bucket')
        prefix=uri[len(BUCKET)+1:].split('/',1)[0]
        category=prefix if prefix in ('daily','release-recovery','release-history','historical-20261022','demo-reset') else 'other'
        row=groups.setdefault(category,{'objects':0,'bytes':0})
        row['objects']+=1;row['bytes']+=int(size);count+=1
    return {'available':True,'objects':count,'bytes':sum(r['bytes'] for r in groups.values()),
            'groups':groups,'includes_soft_deleted_objects':False,'includes_noncurrent_versions':False}


OLD_RELEASES={
 'public-r23-live-350f59b9a7f5':('1d912265709ee59a0d929fc47908c7db32bf660e','sha256:7e30bbb9a47a'),
 'public-r24-live-a14dde2933bd':('a3ca92a997a5081d2c1efdc8ae36a3bb8e0fbea8','sha256:6fc3254a438a'),
 'public-r25-live-fa9dde4515a2':('907265e1b1f37f6ab0d7122ccca6fd403b498ffb','sha256:8378898b3326'),
 'public-r28-live-d58d8dc10816':('36e156ac9feb4495b92d63942079be89209be8a5','sha256:a77ef04db8d2'),
 'public-r29-live-138663fff911':('9f571e7ec0cbecdcdff913309d14bc224881892e','sha256:72220e724abf'),
 'public-r30-live-0fc79938e308':('47a7c9edef7e3bbf359be5c18308b2a7182ad304','sha256:948df81fd23f'),
}


def validate_inventory():
    require(len(TARGETS)==49 and len({u for u,_ in TARGETS})==49,'Expected exact 49-object inventory')
    require(not ({u for u,_ in TARGETS}&{u for u,_ in PROTECTED}),'Protected target overlap')
    history=0;recovery=0
    for uri,size in TARGETS:
        if uri.startswith(BUCKET+'/release-recovery/'):
            suffix=uri[len(BUCKET+'/release-recovery/'):];folder,tail=suffix.split('/',1)
            require(folder in OLD_RELEASES,'Only six superseded successful releases permitted')
            require(re.fullmatch(r'runtime-[a-f0-9]{12}\.tar\.gz|(?:before|preflight-before)/(?:data|pg)\.tar',tail),'Unexpected recovery archive')
            recovery+=1
        else:
            require(uri.startswith(BUCKET+'/release-history/public-r19-live-1ecde7de5a73/'),'Unexpected history prefix')
            require(re.fullmatch(r'(?:maintenance|website)-202610[0-9]{2}-r[0-9]+-[a-f0-9]{8}\.tar\.gz',uri.rsplit('/',1)[1]),'Unexpected history archive')
            history+=1
        require(isinstance(size,int) and 0<size<600_000_000,'Unbounded object')
    require((recovery,history)==(30,19),'Unexpected recovery/history counts')


def history_proof():
    uri=BUCKET+'/release-history/public-r19-live-1ecde7de5a73/cleanup-receipt-4fa5a8bf.private.json'
    meta=description(uri);require(int(meta.get('size',0))==8741,'Retired-history receipt differs')
    generation=str(meta.get('generation',''));require(generation.isdigit(),'Receipt generation missing')
    response=command('storage','cat',uri+'#'+generation)
    require(response.returncode==0,'Retired-history evidence unavailable')
    data=json.loads(response.stdout)
    rows={r['archive_name']:r for r in data.get('archived_folders',[]) if isinstance(r,dict) and 'archive_name' in r}
    for uri,size in TARGETS:
        if '/release-history/' not in uri:continue
        name=uri.rsplit('/',1)[1];row=rows.get(name,{})
        require(row.get('cloud_readback_verified') is True and row.get('archive_bytes')==size
                and re.fullmatch('[a-f0-9]{64}',row.get('archive_sha256','')) is not None,
                'History retirement/readback evidence missing; nothing eligible for deletion')
    return generation


def receipt(release,source,image):
    uri=BUCKET+'/release-recovery/'+release+'/public-result.private.json'
    meta=description(uri)
    require(int(meta.get('size',0))<100_000,'Unexpected recovery receipt size')
    generation=str(meta.get('generation',''))
    require(generation.isdigit(),'Receipt generation missing')
    r=command('storage','cat',uri+'#'+generation)
    require(r.returncode==0,'Protected recovery receipt unavailable')
    data=json.loads(r.stdout)
    require(data.get('passed') is True and data.get('source')==source
            and re.fullmatch(r'sha256:[a-f0-9]{64}',data.get('image','')) is not None
            and (data['image']==image if len(image)==71 else data['image'].startswith(image)),
            'Current/rollback receipt identity differs; inspect before cleanup')
    for gate in ('nightly_restore_verified','daily_backup_restore_verified','previous_release_rollback_retained','timers_active'):
        require(data.get(gate) is True,'Protected recovery acceptance missing')
    return generation


R33_FOLDER='public-r33-live-5b913aafe806'
R33_SOURCE='efc050280f445bc0a6cac204b7aba50c58413d7f'


def r33_proof():
    prefix=BUCKET+'/release-recovery/'+R33_FOLDER+'/'
    meta=description(prefix+'public-result.private.json')
    require(0<int(meta.get('size',0))<100_000,'R33 receipt size differs')
    generation=str(meta.get('generation',''));require(generation.isdigit(),'R33 receipt generation missing')
    response=command('storage','cat',prefix+'public-result.private.json#'+generation)
    require(response.returncode==0,'R33 recovery receipt unavailable')
    data=json.loads(response.stdout);image=data.get('image','')
    require(data.get('passed') is True and data.get('source')==R33_SOURCE
            and re.fullmatch(r'sha256:[a-f0-9]{64}',image) is not None
            and str(data.get('release','')).endswith('-r33')
            and str(data.get('receipt_directory','')).endswith('/'+R33_FOLDER),'Accepted R33 identity required')
    for gate in ('nightly_restore_verified','daily_backup_restore_verified','previous_release_rollback_retained','timers_active'):
        require(data.get(gate) is True,'R33 recovery acceptance missing')
    names=('public-result.private.json','parent-control.tar.gz','r33-control.tar.gz',
           'runtime-'+image[7:19]+'.tar.gz','before/data.tar','before/pg.tar',
           'preflight-before/data.tar','preflight-before/pg.tar')
    protected=[]
    for name in names:
        uri=prefix+name;row=description(uri)
        require(row.get('bucket')==BUCKET[5:] and row.get('name')==uri[len(BUCKET)+1:],'R33 recovery object identity differs')
        require(0<int(row.get('size',0))<700_000_000 and str(row.get('generation','')).isdigit(),'R33 recovery metadata invalid')
        require(not row.get('temporaryHold') and not row.get('eventBasedHold') and not row.get('retention'),'R33 recovery policy requires review')
        protected.append((uri,str(row['generation']),int(row['size'])))
    require(protected[0][1]==generation,'R33 receipt changed while reading')
    return protected


def recovery_proof():
    receipts=[receipt('public-r32-live-838deb5877cd','e3eb49c41696c723445b196ea2a4fc66345f1498',
        'sha256:0b2ca326f227397b77c5ba41e4e48858a0c8af5c88619ebebd37190daa5ec6c4'),
        receipt('public-r31-live-ac172f816a9a','e3c4cbba0c82590fe5ca55d1d5be676aa75cc938',
        'sha256:6f5921dc204c')]
    generations=[object_generation(u,s) for u,s in PROTECTED]
    require(all(g is not None for g in generations),'Current/rollback/PDF recovery object missing')
    return receipts,generations,history_proof(),[receipt(folder,*identity) for folder,identity in OLD_RELEASES.items()],r33_proof()


def retire(apply=False):
    print('Phase 1/4: verify bucket policy and protected recovery evidence; no deletions yet',flush=True)
    validate_inventory();policy=protection();proof=recovery_proof()
    print('Phase 2/4: inspect 49 exact candidate generations; no deletions yet',flush=True)
    planned=[(u,s,object_generation(u,s)) for u,s in TARGETS]
    print('Phase 3/4: recheck protected recovery before deletion; no deletions yet',flush=True)
    require(protection()==policy and recovery_proof()==proof,'Protected recovery/policy changed')
    result={'stage':'superseded-export-retirement-after-r32','apply':apply,'protected_recovery_objects':len(PROTECTED)+8,'current_release':'R33','immediate_rollback':'R32',
        'candidate_bytes':sum(s for _,s,g in planned if g is not None),'already_absent':sum(g is None for _,_,g in planned),
        'removed_live_generations':[],'bucket_policy_changed':False,'superseded_successful_release_sets_targeted':6,'current_and_previous_sets_targeted':False,
        'soft_delete_retention_days':7,'permanent_erasure_confirmed':False,
        'scope':'Six superseded release checkpoints plus 19 receipt-verified obsolete maintenance/website exports; controls and original historical datasets retained.'}
    print('Phase 4/4: '+('generation-conditional removal' if apply else 'read-only plan')+'; protected recovery rechecked every five targets',flush=True)
    for index,(uri,size,generation) in enumerate(planned):
        if generation is None:continue
        if index%5==0:
            require(protection()==policy and recovery_proof()==proof,'Protected recovery/policy changed; remaining targets retained')
        require(object_generation(uri,size)==generation,'Candidate generation changed; remaining targets retained')
        if apply:
            _progress['deletion_started']=True
            r=command('storage','rm',uri,'--if-generation-match='+generation,'--quiet')
            require(r.returncode==0,'Conditional deletion failed; remaining targets retained')
            require(description(uri,missing_ok=True) is None,'Live object still present; inspect')
            row={'uri':uri,'generation':generation,'bytes':size}
            result['removed_live_generations'].append(row)
            _progress['confirmed_removed_objects']+=1
            print('REMOVED_LIVE_GENERATION:'+json.dumps(row,sort_keys=True),flush=True)
        else:print('READ_ONLY_CANDIDATE:'+json.dumps({'uri':uri,'bytes':size,'generation':generation}),flush=True)
    require(protection()==policy and recovery_proof()==proof,'Protected recovery/policy changed; inspect')
    result.update(passed=True,removed_live_bytes=sum(r['bytes'] for r in result['removed_live_generations']))
    result['remaining_live_storage']=remaining_live_usage()
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true')
    try:print(json.dumps(retire(parser.parse_args().apply),indent=2),flush=True)
    except KeyboardInterrupt:
        print(json.dumps({'passed':False,'interrupted':True,**_progress,
            'reason':'Stopped by Ctrl+C; exact absent targets are safe no-ops on replay. Do not launch concurrent copies.'}),flush=True)
        sys.exit(130)
    except Exception as error:
        print(json.dumps({'passed':False,'error_type':type(error).__name__,
            'reason':str(error) if isinstance(error,RuntimeError) else 'Stopped; inspect before retry'}),flush=True)
        sys.exit(1)
