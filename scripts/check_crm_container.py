"""Start the actual CRM image with an empty private tmpfs; no live volume or network."""
import argparse
import json
import re
import secrets
import subprocess
import sys
import time


def call(args, **kwargs):
    kwargs.setdefault('check', True)
    return subprocess.run(args, capture_output=True, text=True, **kwargs)


def run(image):
    if not re.fullmatch(r'sha256:[a-f0-9]{64}', image):
        raise ValueError('Use an immutable locally inspected CRM image ID')
    name='jakh-crm-check-'+secrets.token_hex(6)
    health="fetch('http://127.0.0.1:8090/healthz').then(async r=>{console.log(await r.text());process.exit(r.ok?0:1)},()=>process.exit(1))"
    try:
        call(['docker','run','--detach','--name',name,'--pull','never','--network','none',
              '--read-only','--user','1000:1000','--tmpfs','/data:rw,noexec,nosuid,size=64m,uid=1000,gid=1000,mode=0700',
              '--tmpfs','/tmp:rw,noexec,nosuid,size=16m','--cap-drop','ALL','--security-opt','no-new-privileges',
              '--memory','512m','--pids-limit','128','--env','PUBLIC_ORIGIN=https://ops.jakh.net',
              '--env','PORTAL_ORIGIN=https://my.jakh.net','--env','TRUST_PROXY_IP=10.79.0.2',image])
        for _ in range(30):
            result=call(['docker','exec',name,'node','-e',health],check=False)
            if result.returncode==0:
                assert result.stdout.strip()=='ok','Unexpected health response'
                proof={'status':'passed','image':image,'health':result.stdout.strip(),'scope':'empty synthetic CRM container; production restrictions; no live volume or external network'}
                print(json.dumps(proof,indent=2));return proof
            state=json.loads(call(['docker','inspect','--format','{{json .State}}',name]).stdout)
            if not state['Running']:break
            time.sleep(2)
        # This fixture has no credentials or real records; its startup log is safe.
        log=call(['docker','logs','--tail','40',name],check=False)
        print(log.stdout+log.stderr,file=sys.stderr)
        raise RuntimeError('Packaged CRM did not become healthy under production restrictions')
    finally:
        call(['docker','rm','--force',name],check=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--image',required=True)
    run(parser.parse_args().image)
