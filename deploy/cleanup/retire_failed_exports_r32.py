#!/usr/bin/env python3
"""Owner Cloud Shell: generation-conditional retirement of exact obsolete failed-attempt exports.
No VM access, services, bucket policies, successful releases or daily/golden backups modified.
"""
import argparse
import json
import re
import subprocess
import sys

BUCKET='gs://jakh-erp-backups-312916931539'
PROJECT='project-ac4b53c4-ae4e-44ca-a52'
TARGETS=(('gs://jakh-erp-backups-312916931539/release-recovery/public-r21-live-0d480002286d/runtime-480e55dd2899.tar.gz',
  468750222),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r21-live-0d480002286d/preflight-before/data.tar',
  132311040),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r21-live-0d480002286d/preflight-before/pg.tar',
  252221440),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r21-live-0d480002286d/retired-rehearsal/preflight-before-d30ce366.tar.gz',
  99248271),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r21-live-0d480002286d/retired-rehearsal/sandbox-c763ba1e.tar.gz',
  99905521),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r22-live-b2d28c152157/runtime-5002d1b06325.tar.gz',
  468755051),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r22-live-b2d28c152157/preflight-before/data.tar',
  145674240),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r22-live-b2d28c152157/preflight-before/pg.tar',
  252282880),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r22-live-b2d28c152157/retired-rehearsal/preflight-before-6cbd66fb.tar.gz',
  103779247),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r22-live-b2d28c152157/retired-rehearsal/sandbox-409c45b2.tar.gz',
  104102973),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r23-live-085b6f24fe7d/runtime-dd4cea50ecf0.tar.gz',
  468783567),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r23-live-085b6f24fe7d/preflight-before/data.tar',
  149585920),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r23-live-085b6f24fe7d/preflight-before/pg.tar',
  252282880),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r23-live-085b6f24fe7d/retired-rehearsal/preflight-before-53d2778e.tar.gz',
  104866186),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r23-live-085b6f24fe7d/retired-rehearsal/sandbox-310a2f6c.tar.gz',
  105336626),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r24-live-af350265e826/runtime-db5bce00eade.tar.gz',
  470184833),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r24-live-af350265e826/preflight-before/data.tar',
  149278720),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r24-live-af350265e826/preflight-before/pg.tar',
  247541760),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r24-live-af350265e826/retired-rehearsal/preflight-before-c0e5f3e1.tar.gz',
  103734884),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r24-live-af350265e826/retired-rehearsal/sandbox-69c87f8a.tar.gz',
  102600305),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-09a6c4d3c6d5/runtime-49d47beee956.tar.gz',
  472472495),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-09a6c4d3c6d5/preflight-before/data.tar',
  92528640),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-09a6c4d3c6d5/preflight-before/pg.tar',
  258846720),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-ac386edac69f/runtime-b09eb4c2ca80.tar.gz',
  472469522),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-ac386edac69f/preflight-before/data.tar',
  92528640),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-ac386edac69f/preflight-before/pg.tar',
  275619840),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-ac386edac69f/retired-rehearsal/preflight-before-d4b0d46e.tar.gz',
  91076104),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-ac386edac69f/retired-rehearsal/sandbox-10ad6a11.tar.gz',
  90822330),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-05deb0c32637/runtime-dd003b63c55b.tar.gz',
  474307925),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-05deb0c32637/preflight-before/data.tar',
  93030400),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-05deb0c32637/preflight-before/pg.tar',
  276664320),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-5caaab3d37a2/runtime-64efbded04d8.tar.gz',
  474306994),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-5caaab3d37a2/preflight-before/data.tar',
  93030400),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-5caaab3d37a2/preflight-before/pg.tar',
  276664320),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-75e7f1a2bc31/runtime-9711e0a7891c.tar.gz',
  474299342),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-75e7f1a2bc31/preflight-before/data.tar',
  93030400),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-75e7f1a2bc31/preflight-before/pg.tar',
  276654080),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-9da1539df6ce/runtime-1fa4d36f7b9a.tar.gz',
  474307776),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-9da1539df6ce/preflight-before/data.tar',
  93030400),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-9da1539df6ce/preflight-before/pg.tar',
  276664320))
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

def command(*args):
    return subprocess.run(['gcloud','--project',PROJECT,*args],capture_output=True,text=True,timeout=120)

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


def validate_inventory():
    require(len(TARGETS)==40 and len(set(u for u,_ in TARGETS))==40,'Expected exact failed-attempt inventory')
    require(not ({u for u,_ in TARGETS}&{u for u,_ in PROTECTED}),'Protected target overlap')
    folders=set()
    for uri,size in TARGETS:
        require(uri.startswith(BUCKET+'/release-recovery/'),'Unexpected bucket/prefix')
        suffix=uri[len(BUCKET+'/release-recovery/'):];folder,tail=suffix.split('/',1);folders.add(folder)
        require(re.fullmatch(r'public-r(?:21|22|23|24|28|30)-live-[a-f0-9]{12}',folder),'Unexpected release')
        require(re.fullmatch(r'runtime-[a-f0-9]{12}\.tar\.gz|preflight-before/(?:data|pg)\.tar|retired-rehearsal/(?:sandbox|preflight-before)-[a-f0-9]{8}\.tar\.gz',tail),'Unexpected archive class')
        require(isinstance(size,int) and 0<size<600_000_000,'Unbounded object')
    require(len(folders)==10,'Expected ten failed attempt folders')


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


def recovery_proof():
    receipts=[receipt('public-r32-live-838deb5877cd','e3eb49c41696c723445b196ea2a4fc66345f1498',
        'sha256:0b2ca326f227397b77c5ba41e4e48858a0c8af5c88619ebebd37190daa5ec6c4'),
        receipt('public-r31-live-ac172f816a9a','e3c4cbba0c82590fe5ca55d1d5be676aa75cc938',
        'sha256:6f5921dc204c')]
    generations=[object_generation(u,s) for u,s in PROTECTED]
    require(all(g is not None for g in generations),'Current/rollback/PDF recovery object missing')
    return receipts,generations


def retire(apply=False):
    validate_inventory();policy=protection();proof=recovery_proof()
    planned=[(u,s,object_generation(u,s)) for u,s in TARGETS]
    require(protection()==policy and recovery_proof()==proof,'Protected recovery/policy changed')
    result={'stage':'failed-export-retirement-after-r32','apply':apply,'protected_recovery_objects':len(PROTECTED),
        'candidate_bytes':sum(s for _,s,g in planned if g is not None),'already_absent':sum(g is None for _,_,g in planned),
        'removed_live_generations':[],'bucket_policy_changed':False,'successful_release_sets_targeted':False,
        'soft_delete_retention_days':7,'permanent_erasure_confirmed':False,
        'scope':'Only exact failed-attempt runtime, preflight and retired rehearsal archives; parent controls retained.'}
    for index,(uri,size,generation) in enumerate(planned):
        if generation is None:continue
        if index%5==0:
            require(protection()==policy and recovery_proof()==proof,'Protected recovery/policy changed; remaining targets retained')
        require(object_generation(uri,size)==generation,'Candidate generation changed; remaining targets retained')
        if apply:
            r=command('storage','rm',uri,'--if-generation-match='+generation,'--quiet')
            require(r.returncode==0,'Conditional deletion failed; remaining targets retained')
            require(description(uri,missing_ok=True) is None,'Live object still present; inspect')
            row={'uri':uri,'generation':generation,'bytes':size}
            result['removed_live_generations'].append(row)
            print('REMOVED_LIVE_GENERATION:'+json.dumps(row,sort_keys=True),flush=True)
        else:print('READ_ONLY_CANDIDATE:'+json.dumps({'uri':uri,'bytes':size,'generation':generation}),flush=True)
    require(protection()==policy and recovery_proof()==proof,'Protected recovery/policy changed; inspect')
    result.update(passed=True,removed_live_bytes=sum(r['bytes'] for r in result['removed_live_generations']))
    result['remaining_live_storage']=remaining_live_usage()
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true')
    try:print(json.dumps(retire(parser.parse_args().apply),indent=2),flush=True)
    except Exception as error:
        print(json.dumps({'passed':False,'error_type':type(error).__name__,
            'reason':str(error) if isinstance(error,RuntimeError) else 'Stopped; inspect before retry'}),flush=True)
        sys.exit(1)
