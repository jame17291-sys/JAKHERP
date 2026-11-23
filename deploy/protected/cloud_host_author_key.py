"""Prepare only the fresh internal-test author key; no VM or key grants.

Called by the owner's authorized Cloud Shell browser session. A software key
version has a small prorated charge until destroyed. The retired fixture key
is never touched. Only the PUBLIC key and sanitized resource state are printed.
"""
import argparse
import base64
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import re
import socket
import subprocess

AUTHOR='jakh-protection-keys-261119'
NAME='source-unlock'
RETIRED_RING='jakh-erp-host-eval-261120'


def call(*args,parse=True):
    result=subprocess.run(['gcloud',*args,'--format=json','--quiet'],
        capture_output=True,text=True,timeout=120)
    if result.returncode:raise RuntimeError('Cloud command failed: '+' '.join(args[:3]))
    if not parse:return None
    try:return json.loads(result.stdout) if result.stdout.strip() else None
    except ValueError:raise RuntimeError('Unexpected cloud JSON: '+' '.join(args[:3])) from None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ring',required=True,help='Name of the fresh internal evaluation key ring and identity pool')
    parser.add_argument('--expires-utc',required=True,help='UTC deadline for this preparation command')
    args=parser.parse_args()
    ring=args.ring
    if ring==RETIRED_RING or not re.fullmatch(r'jakh-erp-host-eval-[a-z0-9-]{1,35}',ring):
        raise RuntimeError('Use a fresh internal evaluation ring name.')
    root=Path.home()/ring
    os.umask(0o077)
    if socket.gethostname()=='instance-20261015-185136':raise RuntimeError('Use Cloud Shell, not live server.')
    expires=datetime.fromisoformat(args.expires_utc.replace('Z','+00:00'))
    if expires.tzinfo is None or expires.utcoffset()!=timezone.utc.utcoffset(expires):
        raise RuntimeError('Preparation deadline must be in UTC.')
    if datetime.now(timezone.utc)>=expires:
        raise RuntimeError('Fresh host-evaluation preparation window expired.')
    project=call('projects','describe',AUTHOR)
    if str(project.get('projectNumber'))!='862604638262' or project.get('lifecycleState')!='ACTIVE':
        raise RuntimeError('Unexpected author project.')
    account=subprocess.run(['gcloud','config','get-value','account'],capture_output=True,text=True,check=True).stdout.strip()
    if account!='jame17291@gmail.com':raise RuntimeError('Unexpected active owner account.')
    marker={'purpose':'jakh-internal-host-evaluation','author':AUTHOR,'ring':ring,'key':NAME}
    ring_name=f'projects/{AUTHOR}/locations/global/keyRings/{ring}'
    rings=call('kms','keyrings','list','--location=global','--project='+AUTHOR)
    ring_exists=any(row.get('name')==ring_name for row in rings)
    if root.exists():
        if root.is_symlink() or json.loads((root/'marker.json').read_text())!=marker:
            raise RuntimeError('Existing evaluation directory differs.')
    else:
        if ring_exists:raise RuntimeError('Existing key ring lacks this test preparation marker.')
        root.mkdir(mode=0o700)
        (root/'marker.json').write_text(json.dumps(marker,sort_keys=True)+'\n')
    if not ring_exists:
        call('kms','keyrings','create',ring,'--location=global','--project='+AUTHOR,parse=False)
    key_name=ring_name+'/cryptoKeys/'+NAME
    keys=call('kms','keys','list','--keyring='+ring,'--location=global','--project='+AUTHOR)
    if not any(row.get('name')==key_name for row in keys):
        call('kms','keys','create',NAME,'--keyring='+ring,'--location=global','--project='+AUTHOR,
            '--purpose=asymmetric-encryption','--default-algorithm=rsa-decrypt-oaep-3072-sha256',
            '--protection-level=software','--destroy-scheduled-duration=24h',parse=False)
    key=call('kms','keys','describe',NAME,'--keyring='+ring,'--location=global','--project='+AUTHOR)
    if (key.get('purpose')!='ASYMMETRIC_DECRYPT' or key.get('destroyScheduledDuration')!='86400s'
        or key.get('versionTemplate',{}).get('algorithm')!='RSA_DECRYPT_OAEP_3072_SHA256'
        or key.get('versionTemplate',{}).get('protectionLevel')!='SOFTWARE'):
        raise RuntimeError('Unexpected key parameters; no key modified.')
    public=call('kms','keys','versions','describe','1','--key='+NAME,'--keyring='+ring,
                '--location=global','--project='+AUTHOR)
    if public.get('name')!=key_name+'/cryptoKeyVersions/1':raise RuntimeError('Unexpected key version.')
    if public.get('state')!='ENABLED':raise RuntimeError('Fresh key version is not enabled.')
    call('kms','keys','versions','get-public-key','1','--key='+NAME,'--keyring='+ring,
         '--location=global','--project='+AUTHOR,'--output-file='+str(root/'author-public-key.pem'),parse=False)
    public['pem']=(root/'author-public-key.pem').read_text()
    allowed={k:public[k] for k in ('name','pem','algorithm','protectionLevel')}
    target=root/'author-public-key.json'
    if target.exists() and json.loads(target.read_text())!=allowed:raise RuntimeError('Public key changed.')
    target.write_text(json.dumps(allowed,sort_keys=True)+'\n')
    print('JAKH_PUBLIC_KEY='+base64.b64encode(json.dumps(allowed,sort_keys=True).encode()).decode(),flush=True)
    print('Fresh software key ready. No VM, access grant, or private-key export.',flush=True)


if __name__=='__main__':
    try:main()
    except Exception as error:
        print('STOP: '+(str(error) if isinstance(error,RuntimeError) else type(error).__name__),flush=True)
        raise SystemExit(1)
