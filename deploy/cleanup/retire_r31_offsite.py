#!/usr/bin/env python3
"""Owner Cloud Shell only: retire ten verified failed-rehearsal archives, never backup policy."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import threading

BUCKET='gs://jakh-erp-backups-312916931539'
PROJECT='project-ac4b53c4-ae4e-44ca-a52'
# Immutable inventory from the successful owner-provided cleanup receipt.
ARCHIVES=(('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-09a6c4d3c6d5/retired-after-r31/public-r28-live-09a6c4d3c6d5-sandbox-6a6a6fa4.tar.gz',
  86127276,
  '9c239f07e761f0be1d8f6180d8ee5ffdc4cc5f1465ac914adc33e42bbe76d81f'),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r28-live-09a6c4d3c6d5/retired-after-r31/public-r28-live-09a6c4d3c6d5-preflight-before-d7492acc.tar.gz',
  86244159,
  '5fd7137686c024fc6f09b1f552a674a1f9731e57b640c6807153c38b94f5133c'),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-75e7f1a2bc31/retired-after-r31/public-r30-live-75e7f1a2bc31-sandbox-18480ffa.tar.gz',
  91782917,
  '4aed99ef985f9f7de9dcc05e618e88370912d0d1aff002bb0c27d2b738d2630f'),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-75e7f1a2bc31/retired-after-r31/public-r30-live-75e7f1a2bc31-preflight-before-6e473ca5.tar.gz',
  87996133,
  '1e964ff5c765bdf01b163af976cc0f5255640d07acebea8ff174caa6cb7c7dd2'),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-05deb0c32637/retired-after-r31/public-r30-live-05deb0c32637-sandbox-07cc8338.tar.gz',
  154856474,
  '21d29a90e8fd417303cafc5c5efbc13b4ac2003563110e45f059af54df998813'),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-05deb0c32637/retired-after-r31/public-r30-live-05deb0c32637-preflight-before-9b49196c.tar.gz',
  88194247,
  '9d60fd17f5f7823b21cfb5c9e756059788d5779c25ee9c0497436dd9b039cc62'),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-5caaab3d37a2/retired-after-r31/public-r30-live-5caaab3d37a2-sandbox-9cd301ee.tar.gz',
  148862087,
  'a3baff2b6762d89c6c1c9b51b84d692fb2f26dd8c5b7c25b2e18ae2a0b52df41'),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-5caaab3d37a2/retired-after-r31/public-r30-live-5caaab3d37a2-preflight-before-9ad108fa.tar.gz',
  88103378,
  '863a2f5d4e2325ae6d6c32c898d7fc66386d062f79a26e4691002f8a0c786953'),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-9da1539df6ce/retired-after-r31/public-r30-live-9da1539df6ce-sandbox-c5602513.tar.gz',
  152686772,
  'a065832c33def48df32c592a8a0582c43074c1a976082feeec8f8c51fba9a40b'),
 ('gs://jakh-erp-backups-312916931539/release-recovery/public-r30-live-9da1539df6ce/retired-after-r31/public-r30-live-9da1539df6ce-preflight-before-90cd8dff.tar.gz',
  88049689,
  '14a475cc0c01cf042795e33dd2f5e2d03003923672f52432d912e55492640c66'))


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


def validate_inventory():
    require(len(ARCHIVES)==10 and len({row[0] for row in ARCHIVES})==10,'Exact ten-object receipt required')
    for uri,size,sha in ARCHIVES:
        require(re.fullmatch(re.escape(BUCKET)+r'/release-recovery/public-r(?:28|30)-live-[a-f0-9]{12}/retired-after-r31/public-r(?:28|30)-live-[a-f0-9]{12}-(?:sandbox|preflight-before)-[a-f0-9]{8}\.tar\.gz',uri),
                'Only exact retired rehearsal objects may be considered')
        require(isinstance(size,int) and 0<size<256*1024*1024 and re.fullmatch('[a-f0-9]{64}',sha),
                'Bounded verified archive metadata required')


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


def hash_generation(uri,generation):
    p=subprocess.Popen(['gcloud','--project',PROJECT,'storage','cat',uri+'#'+generation],
                       stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    deadline=threading.Timer(900,p.kill);deadline.start()
    digest=hashlib.sha256();size=0
    try:
        for chunk in iter(lambda:p.stdout.read(1024*1024),b''):digest.update(chunk);size+=len(chunk)
        require(p.wait()==0,'Archive readback failed; no deletions authorized')
        return size,digest.hexdigest()
    finally:
        deadline.cancel();p.stdout.close()
        if p.poll() is None:p.kill();p.wait()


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


def retire(apply=False):
    validate_inventory();baseline=protection();planned=[]
    # Check every current generation and full SHA-256 before the first delete.
    for uri,size,sha in ARCHIVES:
        generation=object_generation(uri,size)
        if generation is not None:
            print('Readback verification: '+uri,flush=True)
            require(hash_generation(uri,generation)==(size,sha),'Archive checksum differs; nothing removed')
        planned.append((uri,size,generation))
    result={'stage':'r31-temporary-offsite-retirement','apply':apply,'bucket_policy_changed':False,
            'essential_backups_targeted':False,'verified_live_objects':sum(g is not None for _,_,g in planned),
            'already_absent':sum(g is None for _,_,g in planned),'removed_live_generations':[],
            'soft_delete_retention_days':7,'permanent_erasure_confirmed':False}
    require(protection()==baseline,'Bucket settings changed; nothing removed')
    for uri,size,generation in planned:
        if generation is None:continue
        require(object_generation(uri,size)==generation,'Object changed; remaining objects retained')
        if apply:
            require(protection()==baseline,'Bucket settings changed; remaining objects retained')
            r=command('storage','rm',uri,'--if-generation-match='+generation,'--quiet')
            require(r.returncode==0,'Generation-conditional deletion failed; remaining objects retained')
            require(description(uri,missing_ok=True) is None,'A live object still exists; inspect before continuing')
            row={'uri':uri,'generation':generation,'bytes':size}
            result['removed_live_generations'].append(row)
            print('REMOVED_LIVE_GENERATION:'+json.dumps(row,sort_keys=True),flush=True)
    require(protection()==baseline,'Bucket policy changed; inspect')
    result.update(passed=True,removed_live_bytes=sum(row['bytes'] for row in result['removed_live_generations']))
    result['remaining_live_storage']=remaining_live_usage()
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    try:print(json.dumps(retire(args.apply),indent=2),flush=True)
    except Exception as error:
        print(json.dumps({'passed':False,'error_type':type(error).__name__,
                          'reason':str(error) if isinstance(error,RuntimeError) else 'Operation stopped; inspect before retry'}),flush=True)
        sys.exit(1)
