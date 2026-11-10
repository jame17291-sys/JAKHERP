"""Review only the retained failed R19 sandbox, without another public pause.

Restore the verified cold PG archive to a private comparison instance. Query
both copies in read-only transactions; report field names/counts, never values,
record identities, credentials or field hashes. No acceptance override exists.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import socket
import signal
import subprocess
import time
import uuid

import rehearse_public_r19_recovery as R


def summarize(before, after):
    counts={}
    changed=0
    for key in before.keys() & after.keys():
        fields={name for name in before[key].keys() | after[key].keys() if before[key].get(name)!=after[key].get(name)}
        changed+=bool(fields)
        for name in fields: counts[name]=counts.get(name,0)+1
    return {'added_rows':len(after.keys()-before.keys()),'removed_rows':len(before.keys()-after.keys()),
            'changed_existing_rows':changed,'changed_columns':dict(sorted(counts.items()))}


def field_hashes(container,user,table,names):
    if table not in R.TABLES or any(not re.fullmatch('[A-Za-z_][A-Za-z0-9_]*',name) for name in names):
        raise RuntimeError('Unsafe original column inventory')
    fields=','.join("'"+name+"'" for name in names)
    return json.loads(R.sql(container,user,"SELECT coalesce(json_object_agg(id,field_hashes),'{}'::json) FROM "
        "(SELECT t.id,(SELECT jsonb_object_agg(c.key,md5(c.value::text)) FROM jsonb_each(to_jsonb(t)) c "
        "WHERE c.key=ANY(ARRAY["+fields+"])) AS field_hashes FROM \""+table+"\" t) s"))


def require_sandbox(info,token,pg_path):
    binds=[m for m in info.get('Mounts',[]) if m.get('Destination')=='/var/lib/postgresql/data']
    if (info.get('Image')!=R.PG_IMAGE or info.get('State',{}).get('Running') is not False
            or info.get('Config',{}).get('Labels',{}).get('jakh.public-r19-recovery')!=token
            or len(binds)!=1 or Path(binds[0]['Source']).resolve()!=pg_path.resolve()):
        raise RuntimeError('Expected the exact stopped failed-sandbox PostgreSQL; no changes made')


def ready(name,user):
    for _ in range(120):
        p=subprocess.run(['docker','exec',name,'pg_isready','-h','127.0.0.1','-U',user],capture_output=True)
        if p.returncode==0:return
        time.sleep(1)
    raise RuntimeError('Private comparison PostgreSQL did not become ready')


def main(*, lock_held=False):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--token',required=True)
    args=parser.parse_args()
    if os.getuid()!=0 or socket.gethostname()!='instance-20261015-185136' or not re.fullmatch('[a-f0-9]{12}',args.token):
        raise RuntimeError('Expected root on the recorded VM and an exact recovery token')
    root=Path(pwd.getpwnam('jame17291').pw_dir)/'.jakh-releases'
    work=root/('public-r19-recovery-'+args.token)
    if work.resolve()!=work or not work.is_dir() or work.stat().st_mode & 0o077:
        raise RuntimeError('Exact ordinary private recovery directory required')
    if not lock_held:
        operation_lock=open(work/'review.lock','a')
        fcntl.flock(operation_lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
    baseline=json.loads((work/'baseline.private.json').read_text())
    checkpoint=json.loads((work/'checkpoint.private.json').read_text())
    if checkpoint.get('cloud_readback_verified') is not True or checkpoint.get('original_demo_restarted') is not True:
        raise RuntimeError('Verified matched cold checkpoint required')
    archive=work/'checkpoint/pg.tar'
    if archive.is_symlink() or R.digest(archive)!=checkpoint['archives_sha256']['pg.tar']:
        raise RuntimeError('Cold PG archive checksum differs')
    if shutil.disk_usage(work).free<archive.stat().st_size+512*1024**2:
        raise RuntimeError('Insufficient room for a temporary cold comparison copy')
    review=work/('record-review-'+uuid.uuid4().hex[:12]);review.mkdir(mode=0o700)
    R.WORK=review;os.umask(0o077)
    original=R.inspect(R.OLD)
    if original['Image']!=R.PARENT or original['State']['Running'] is not True:
        raise RuntimeError('Public original identity differs; no review started')
    live_db=R.inspect(R.DB)
    user=dict(value.split('=',1) for value in live_db['Config']['Env'] if '=' in value)['POSTGRES_USER']
    upgraded='jakh-r19-recovery-'+args.token+'-db'
    require_sandbox(R.inspect(upgraded),args.token,work/'sandbox/pg')
    upgrade_app=R.inspect('jakh-r19-recovery-'+args.token+'-upgrade')
    if upgrade_app['State']['Running'] or upgrade_app['Image']!=R.IMAGE or upgrade_app['Config'].get('Labels',{}).get('jakh.public-r19-recovery')!=args.token:
        raise RuntimeError('Expected the stopped completed upgrade container')
    R.phase('restore original cold PostgreSQL for a read-only field comparison; public ERP stays running')
    pg=review/'pg';pg.mkdir(mode=0o700)
    R.safe_archive(archive)
    R.run('docker','run','--rm','--network','none','--user','0:0','-v',str(archive.parent)+':/copy:ro',
          '-v',str(pg)+':/restore','--entrypoint','tar',R.IMAGE,'-C','/restore','-xf','/copy/pg.tar')
    token=uuid.uuid4().hex
    source='jakh-r19-record-review-'+token[:12]
    source_created=False;upgraded_started=False
    try:
        R.run('docker','create','--name',source,'--label','jakh.public-r19-record-review='+token,'--network','none',
              '--memory','768m','-v',str(pg)+':/var/lib/postgresql/data',R.PG_IMAGE,
              'postgres','-c','default_transaction_read_only=on')
        source_created=True;R.run('docker','start',source);ready(source,user)
        if R.sql(source,user,R.ACL_SQL)!=baseline['acl'] or R.fingerprints(source,user,baseline['columns'])!=baseline['fingerprints']:
            raise RuntimeError('Recovered original comparison does not match its recorded baseline')
        upgraded_started=True;R.run('docker','start',upgraded);ready(upgraded,user)
        after=R.fingerprints(upgraded,user,baseline['columns'])
        changed=[table for table in baseline['fingerprints'] if baseline['fingerprints'][table]!=after[table]]
        report={}
        for table in changed:
            report[table]=summarize(field_hashes(source,user,table,baseline['columns'][table]),
                                    field_hashes(upgraded,user,table,baseline['columns'][table]))
        output={'stage':'r19-protected-record-review','token':args.token,'comparison_original_matches_checkpoint':True,
                'changed_tables':report,'unchanged_table_count':len(after)-len(changed),
                'values_or_record_ids_printed':False,'acceptance_granted':False,'public_services_changed':False,
                'source_archives_unchanged':R.digest(archive)==checkpoint['archives_sha256']['pg.tar']}
        (review/'result.private.json').write_text(json.dumps(output,indent=2)+'\n')
    finally:
        if upgraded_started:R.run('docker','stop','--time','30',upgraded)
        if source_created:
            info=R.inspect(source)
            if info['Config'].get('Labels',{}).get('jakh.public-r19-record-review')!=token:
                raise RuntimeError('Comparison cleanup identity differs')
            R.run('docker','rm','-f',source)
        shutil.rmtree(pg)
    print(json.dumps(output,indent=2),flush=True)
    return output


if __name__=='__main__':
    def terminate(_signum,_frame): raise KeyboardInterrupt('Review interrupted')
    signal.signal(signal.SIGTERM,terminate)
    try:main()
    except (Exception,KeyboardInterrupt) as error:
        print(json.dumps(R.failure_report(error),indent=2),flush=True)
        R.phase('RECORD REVIEW STOPPED: '+(str(error) if isinstance(error,RuntimeError) else type(error).__name__))
        raise SystemExit(1)
