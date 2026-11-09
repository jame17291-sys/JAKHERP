#!/usr/bin/env python3
"""Owner-run Cloud Shell driver. Secret input uses getpass, never chat or argv."""
import argparse
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

TOOL_SHA='755f39032a3197530befad23a7b20c9d92462ea8de0448a77ece55f5fab3a4d6'


def main(ref):
    if not re.fullmatch('[a-f0-9]{40}',ref):
        raise RuntimeError('Use one full reviewed source commit')
    checkout=Path.home()/'jakh-publish-dcwaWA/source'
    source=subprocess.check_output(['git','-C',str(checkout),'show',ref+':deploy/release/preview_review_access.py'])
    if hashlib.sha256(source).hexdigest()!=TOOL_SHA:
        raise RuntimeError('Review access tool differs from its checked source')
    if not sys.stdin.isatty():
        raise RuntimeError('Run this saved script in an interactive Cloud Shell terminal')
    print('Private R19 review username: review.owner@jakh.test')
    print('Choose a password (16–256 characters). If already set up, use the SAME review password.')
    print('The password stays private; this tool creates or verifies access and never resets passwords.')
    password=getpass.getpass('Private-review password: ')
    if not 16<=len(password)<=256 or any(c in password for c in '\r\n\x00'):
        raise RuntimeError('Password must have 16–256 characters without line breaks')
    if password!=getpass.getpass('Confirm private-review password: '):
        raise RuntimeError('Passwords do not match; no remote action started')
    # The bootstrap contains only a source checksum. The credential and code go
    # through the encrypted SSH stdin channel, never argv, environment or files.
    bootstrap="import hashlib,json,sys;p=json.loads(sys.stdin.read(65536));s=p['source'];assert hashlib.sha256(s.encode()).hexdigest()=='"+TOOL_SHA+"';g={'__name__':'private_review_tool'};exec(compile(s,'<reviewed-private-preview-tool>','exec'),g);g['run'](p['password'])"
    command='sudo python3 -B -c '+shlex.quote(bootstrap)
    print('Preparing access on the existing private copy; public ERP and OPS are not changed.',flush=True)
    result=subprocess.run(['gcloud','compute','ssh','jame17291@instance-20261015-185136',
        '--zone','us-central1-a','--project','project-ac4b53c4-ae4e-44ca-a52','--command',command],
        input=json.dumps({'source':source.decode(),'password':password}),stdout=subprocess.PIPE,text=True,timeout=420)
    password=None
    if result.returncode:
        raise RuntimeError('Private review setup stopped; do not paste passwords or raw terminal logs')
    # Parse only the strict safe receipt, not arbitrary subprocess output.
    answer=json.loads(result.stdout)
    if answer.get('passed') is not True or answer.get('login')!='review.owner@jakh.test':
        raise RuntimeError('Expected private review access receipt was not returned')
    print(json.dumps(answer,indent=2))
    print('Sign in to the private preview as review.owner@jakh.test using the password you just chose.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',required=True)
    args=parser.parse_args()
    try:main(args.source)
    except Exception as error:raise SystemExit('PRIVATE REVIEW ACCESS STOPPED: '+str(error))
