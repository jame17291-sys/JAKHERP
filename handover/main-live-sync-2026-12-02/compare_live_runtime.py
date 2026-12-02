"""Read-only: compare the JAKH ERP files inside the running demo image with this branch's fingerprints.

Run on the JAKH VM as root (sent from Cloud Shell; see README.md beside this file):
    python3 -B compare_live_runtime.py expected-jakh-runtime.json
It starts a throwaway copy of the live image with no network, hashes every file under
/opt/jakh-runtime/addons/jakh_*, compares, prints one summary line and the differing paths, and packs the
live versions of the differing and live-only files into /root/jakh-live-diff-20261202.tgz (root only) for
the next step. It changes no container, image, database or service.
"""
import hashlib
import json
import os
import socket
import subprocess
import sys

assert os.geteuid() == 0 and socket.gethostname() == 'instance-20261015-185136', 'Run as root on the JAKH VM'
APP = 'jakh-demo-r47-native-pdf-live'
OUT = '/root/jakh-live-diff-20261202.tgz'
expected = json.load(open(sys.argv[1]))['files']
image = subprocess.check_output(['docker', 'inspect', '--format', '{{.Image}}', APP], text=True).strip()
HASH = ("import hashlib,json,pathlib;r=pathlib.Path('/opt/jakh-runtime');"
        "print(json.dumps({str(p.relative_to(r)):hashlib.sha256(p.read_bytes()).hexdigest() "
        "for p in sorted(r.glob('addons/jakh_*/**/*')) if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc'}))")
live = json.loads(subprocess.check_output(['docker', 'run', '--rm', '--network', 'none', '--entrypoint', '/usr/local/bin/python',
                                           image, '-c', HASH]))
differ = sorted(p for p in expected if p in live and live[p] != expected[p])
only_live = sorted(p for p in live if p not in expected)
only_expected = sorted(p for p in expected if p not in live)
same = len(expected) - len(differ) - len(only_expected)
keep = differ + only_live
if keep:
    tar = subprocess.run(['docker', 'run', '--rm', '-i', '--network', 'none', '--entrypoint', 'tar', image,
                          '-czf', '-', '-C', '/opt/jakh-runtime', '-T', '-'],
                         input='\n'.join(keep).encode(), capture_output=True, check=True).stdout
    old = os.umask(0o077)
    with open(OUT, 'wb') as stream:
        stream.write(tar)
    os.umask(old)
summary = {'image': image, 'live_files': len(live), 'expected_files': len(expected), 'same': same,
           'differ': len(differ), 'only_live': len(only_live), 'only_expected': len(only_expected),
           'archive': OUT if keep else None,
           'archive_sha256': hashlib.sha256(open(OUT, 'rb').read()).hexdigest() if keep else None,
           'archive_bytes': os.path.getsize(OUT) if keep else 0}
print('JAKH_COMPARE ' + json.dumps(summary), flush=True)
by_addon = {}
for tag, items in (('differ', differ), ('only_live', only_live), ('only_expected', only_expected)):
    for path in items:
        addon = path.split('/')[1]
        by_addon.setdefault(addon, {}).setdefault(tag, 0)
        by_addon[addon][tag] += 1
print('JAKH_BY_ADDON ' + json.dumps(by_addon, sort_keys=True))
for tag, items in (('DIFFER', differ), ('ONLY_LIVE', only_live), ('ONLY_EXPECTED', only_expected)):
    for path in items[:60]:
        print(tag, path)
    if len(items) > 60:
        print(tag, '... and', len(items) - 60, 'more')
