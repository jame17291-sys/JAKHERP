"""Measured headless full-R47 hardware workload. No author key files or HTTP.

A successful statement needs its source-key HMAC, exact VM measurements and the
independent author KMS audit. Host-project logs alone cannot establish acceptance.
"""
import base64
from datetime import datetime,timezone
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from .attested_release import open_release_key
from .host_component_workload import Refused
from .erp_vault import canonical,unlock
from .host_proof import fields,make

ROOT=Path('/opt/jakh-eval')
RUN=Path('/tmp/jakh-hardware-run')
PG=Path('/usr/lib/postgresql/15/bin')


def quiet(command,timeout=45):
    p=subprocess.run(list(map(str,command)),capture_output=True,timeout=timeout)
    if p.returncode: raise Refused('synthetic_database_command_refused')


def native(vault,manifest,signer,policy,*,initialize):
    pid=os.fork()
    if pid==0:
        try:
            fd=os.open(RUN/('initialize.log' if initialize else 'checks.log'),os.O_CREAT|os.O_WRONLY|os.O_EXCL,0o600)
            os.dup2(fd,1);os.dup2(fd,2);os.close(fd)
            sys.path.insert(0,str(ROOT/'release/runtime'))
            sys.meta_path.insert(0,vault)
            import jakh_runtime_protection as guard
            guard._vault=vault
            if not initialize:
                guard.configure(policy,signer,manifest['source_commit'],vault)
                os.environ['JAKH_PROTECTED_REQUIRED']='1'
            import odoo.cli
            sys.argv=['odoo'] if initialize else ['odoo','shell','--shell-interface=python']
            sys.argv+=['-c',str(RUN/'erp.conf'),'-d','jakh_hardware','--no-http','--max-cron-threads=0','--without-demo']
            if initialize:
                modules=json.loads((ROOT/'build-receipt.json').read_bytes())['initialization_modules']
                sys.argv+=['--addons-path',','.join(str(ROOT/p) for p in (
                    'release/runtime/jakh_erp/addons','release/addons','release/bootstrap_addons')),
                    '--stop-after-init','-i',','.join(modules)]
            else:
                sys.stdin=io.StringIO('import json\nfrom jakh_eval.hardware_r47_checks import run\nr=run(env)\n'
                    'open("/tmp/jakh-hardware-run/result.json","x").write(json.dumps(r))\n')
            odoo.cli.main();os._exit(0)
        except SystemExit as error: os._exit(error.code or 0)
        except BaseException: os._exit(1)
    deadline=time.monotonic()+900
    while time.monotonic()<deadline:
        done,status=os.waitpid(pid,os.WNOHANG)
        if done:
            if os.waitstatus_to_exitcode(status): raise Refused('native_initialize_refused' if initialize else 'native_checks_refused')
            return
        time.sleep(1)
    os.kill(pid,signal.SIGKILL);os.waitpid(pid,0)
    raise Refused('native_run_timeout')


def main():
    os.umask(0o077);resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    spec=json.loads((ROOT/'spec.json').read_bytes())
    raw=(ROOT/'release/erp.bundle.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=spec['bundle_sha256']: raise Refused('bundle_hash_refused')
    # Token identity is used only after Google STS + independently controlled KMS
    # have authorized the exact measured image, service account and original VM.
    try:
        token=Path('/run/container_launcher/attestation_verifier_claims_token').read_text().strip()
        encoded=token.split('.')[1]
        claims=json.loads(base64.urlsafe_b64decode(encoded+'='*(-len(encoded)%4)))
        gce=claims['submods']['gce']
        token_issued_at=int(claims['iat'])
        if token_issued_at > time.time()+60 or time.time()-token_issued_at > 900:
            raise Refused('stale_launcher_token')
    except (OSError,ValueError,IndexError,KeyError):
        raise Refused('launcher_token_unavailable') from None
    instance_name=gce['instance_name']
    key=None;last=None
    for attempt in range(30):
        try:
            key,instance_id=open_release_key(raw,json.loads((ROOT/'wrapped-key.json').read_bytes()),
                spec['authority_ring'],instance_name=instance_name)
            break
        except Refused as error:
            last=error
            if error.stage not in ('federation_refused','key_decryption_refused'): raise
            time.sleep(3)
    if key is None: raise last
    print(json.dumps({'event':'r47_hardware_key_released','instance_id':instance_id}),flush=True)
    manifest=json.loads((ROOT/'expected-manifest.json').read_bytes())
    signer=Ed25519PublicKey.from_public_bytes((ROOT/'release-public-key.bin').read_bytes())
    vault=unlock(json.loads(raw),key,signer,manifest,ROOT/'release/addons')
    policy=json.loads((ROOT/'runtime-policy.json').read_bytes())
    RUN.mkdir(mode=0o700,exist_ok=False);(RUN/'socket').mkdir(mode=0o700)
    pg_started=False
    try:
        quiet([PG/'initdb','-D',RUN/'pgdata','-U','jakh','--auth-local=trust','--auth-host=reject','--no-locale','-E','UTF8'])
        quiet([PG/'pg_ctl','-D',RUN/'pgdata','-l',RUN/'postgres.log','-o',
               "-h '' -k /tmp/jakh-hardware-run/socket -p 5432 -c shared_buffers=128MB -c max_connections=20",'-w','start'])
        pg_started=True
        quiet([PG/'createdb','-h',RUN/'socket','-U','jakh','jakh_hardware'])
        config='[options]\nadmin_passwd = synthetic-unused\ndb_host = /tmp/jakh-hardware-run/socket\ndb_port = 5432\ndb_user = jakh\ndb_name = jakh_hardware\nlist_db = False\nhttp_enable = False\nmax_cron_threads = 0\nwithout_demo = all\nlog_level = warn\ndata_dir = /tmp/jakh-hardware-run/data\naddons_path = /opt/jakh-eval/release/runtime/jakh_erp/addons,/opt/jakh-eval/release/addons\n'
        (RUN/'erp.conf').write_text(config)
        print(json.dumps({'event':'r47_hardware_initializing','instance_id':instance_id}),flush=True)
        native(vault,manifest,signer,policy,initialize=True)
        native(vault,manifest,signer,policy,initialize=False)
        result=json.loads((RUN/'result.json').read_bytes())
        quiet([PG/'pg_ctl','-D',RUN/'pgdata','-m','fast','-w','stop'])
        pg_started=False
        result['database_stopped']=True
        # Bind the source-key proof to this Google-issued boot token without
        # exporting the bearer token. The author must reject reused fingerprints
        # and require this timestamp inside the independently recorded run.
        result['attestation_issued_at']=token_issued_at
        result['attestation_sha256']=hashlib.sha256(token.encode()).hexdigest()
        result['completed_utc']=datetime.now(timezone.utc).isoformat()
        digest=hashlib.sha256(canonical(result)).hexdigest()
        scope=fields(instance_id=instance_id,run_nonce=spec['run_nonce'],bundle_sha256=spec['bundle_sha256'],
            source_commit=manifest['source_commit'],result_sha256=digest,encrypted_python_files=manifest['module_count'])
        print(json.dumps({'event':'r47_hardware_native_result','instance_id':instance_id,'source_commit':manifest['source_commit'],
            'encrypted_python_files':manifest['module_count'],'result':result,'result_sha256':digest,
            'result_proof':dict(scope,hmac_sha256=make(key,scope)),'customer_distribution_approved':False},sort_keys=True),flush=True)
    finally:
        if pg_started: quiet([PG/'pg_ctl','-D',RUN/'pgdata','-m','fast','-w','stop'])


if __name__=='__main__':
    try: main()
    except Exception as error:
        print(json.dumps({'event':'r47_hardware_refused','stage':error.stage if isinstance(error,Refused) else type(error).__name__}),flush=True)
        raise SystemExit(1) from None
