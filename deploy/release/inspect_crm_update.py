#!/usr/bin/env python3
"""Owner-run OPS diagnostic: test the candidate on a private backup copy, offline.

Never mounts the live data volume, changes its ownership, stops live OPS or
prints credentials/customer records. Keeps its private copy/log for inspection.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time


def command(*args, check=True):
    return subprocess.run(list(args),capture_output=True,text=True,check=check,timeout=60)


def inspect(name):
    return json.loads(command('docker','inspect',name).stdout)[0]


def digest(path):
    result=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):result.update(block)
    return result.hexdigest()


HEALTH="fetch('http://127.0.0.1:8090/healthz').then(r=>process.exit(r.ok?0:1),()=>process.exit(1))"
METADATA="""const fs=require('node:fs');const {DatabaseSync}=require('node:sqlite');
const p=process.env.CRM_DB;const db=new DatabaseSync(p,{readOnly:true});
const info=p=>{const s=fs.statSync(p);return {uid:s.uid,gid:s.gid,mode:(s.mode&511).toString(8)}};
console.log(JSON.stringify({schema:db.prepare('PRAGMA user_version').get().user_version,
version:JSON.parse(fs.readFileSync('package.json','utf8')).version,node:process.version,
data_directory:info('/data'),database_file:info(p)}));db.close();"""


def main(tag, backup_directory=None, environment=None):
    if os.geteuid()!=0:raise SystemExit('Run with sudo from the owner account')
    if not re.fullmatch(r'jakh-crm:[a-f0-9]{12}',tag):raise ValueError('Use the built CRM candidate tag')
    image=inspect(tag)['Id']
    if not re.fullmatch(r'sha256:[a-f0-9]{64}',image):raise ValueError('Invalid immutable image ID')
    live=inspect('jakh-crm-live')
    if not live['State']['Running']:raise ValueError('Live OPS must be running; diagnostic will not start or stop it')
    metadata=json.loads(command('docker','exec','jakh-crm-live','node','-e',METADATA).stdout)
    parent=Path('/var/backups/jakh/crm')
    folders=sorted(p for p in parent.iterdir() if re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{6}Z',p.name) and p.is_dir() and not p.is_symlink())
    if not folders:raise ValueError('No existing checked local backup; nothing was changed')
    selected=Path(backup_directory) if backup_directory is not None else folders[-1]
    if selected.is_symlink() or selected.parent.resolve()!=parent.resolve() or selected not in folders:
        raise ValueError('Select an existing checked local CRM backup folder')
    databases=sorted(p for p in selected.iterdir() if re.fullmatch(r'crm-\d{8}T\d{6}Z\.sqlite',p.name) and p.is_file() and not p.is_symlink())
    if len(databases)!=1:raise ValueError('Expected one SQLite backup in the latest backup folder')
    backup=databases[0];before=digest(backup)
    os.umask(0o077)
    root=Path('/var/lib/jakh-crm/candidate-checks');root.mkdir(mode=0o700,exist_ok=True)
    directory=root/secrets.token_hex(6);directory.mkdir(mode=0o700)
    data=directory/'data';data.mkdir(mode=0o700);os.chown(data,1000,1000)
    copied=data/'crm.sqlite';shutil.copy2(backup,copied);copied.chmod(0o600);os.chown(copied,1000,1000)
    env_file=directory/'candidate.env'
    env_file.write_text(environment if environment is not None else Path('/var/lib/jakh-crm/crm.env').read_text())
    values=dict(line.split('=',1) for line in env_file.read_text().splitlines() if '=' in line)
    if values.get('CRM_DB')!='/data/crm.sqlite':raise ValueError('Unexpected CRM_DB configuration; diagnostic stopped')
    old_values=dict(line.split('=',1) for line in live['Config']['Env'] if '=' in line)
    proof={'scope':'offline CRM candidate on a private existing-backup copy; no live data volume mounted',
           'image':image,'candidate_user':inspect(image)['Config']['User'],'live_user':live['Config']['User'],
           'live_metadata':metadata,'changed_environment_keys':sorted(k for k,v in values.items() if old_values.get(k)!=v),
           'backup_sha256':before,'candidate_health':False,'private_evidence_directory':str(directory)}
    name='jakh-crm-backup-check-'+secrets.token_hex(6)
    try:
        command('docker','run','--detach','--name',name,'--pull','never','--network','none','--read-only',
                '--tmpfs','/tmp:rw,noexec,nosuid,size=16m','--cap-drop','ALL','--security-opt','no-new-privileges',
                '--memory','512m','--pids-limit','128','--volume',str(data)+':/data','--env-file',str(env_file),image)
        for _ in range(30):
            if command('docker','exec',name,'node','-e',HEALTH,check=False).returncode==0:
                proof['candidate_health']=True;break
            if not inspect(name)['State']['Running']:break
            time.sleep(2)
        state=inspect(name)['State'];proof['candidate_state']={k:state.get(k) for k in ('Status','ExitCode','OOMKilled','Error')}
        log=command('docker','logs','--tail','80',name,check=False)
        raw=log.stdout+log.stderr
        for value in values.values():
            if len(value)>=8:raw=raw.replace(value,'[redacted]')
        (directory/'startup.private.log').write_text(raw)
        proof['error_codes']=sorted(set(re.findall(r'\b(?:EACCES|ENOENT|SQLITE_[A-Z_]+|ERR_[A-Z_]+|EADDRINUSE)\b',raw)))
        newer=re.search(r'The database is newer \(schema (\d+)\).*?schema (\d+)',raw)
        if newer:proof['schema_mismatch']={'backup':int(newer[1]),'candidate':int(newer[2])}
    finally:
        command('docker','rm','--force',name,check=False)
    proof['source_backup_unchanged']=digest(backup)==before
    proof['live_health_after']=command('docker','exec','jakh-crm-live','node','-e',HEALTH,check=False).returncode==0
    (directory/'proof.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps(proof,indent=2))
    return proof


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--tag',required=True)
    main(parser.parse_args().tag)
