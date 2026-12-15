"""Read-only: what is the live JAKH ERP release made of? (15 December 2026)

Runs on the JAKH VM as root, sent from Cloud Shell. It only reads: the running containers, the source receipt
inside each live app, the role-centre-fix and dashboard-followups release folders (names, sizes, SHA-256, their
payload.json and description) and the names of the files in their state folders. It changes nothing, starts and
stops nothing, and never reads database copies. Every result is one "CHECK <name> <json>" line to paste back.
"""
import glob
import hashlib
import json
import os
import socket
import subprocess

PREFIX = ''
assert PREFIX or socket.gethostname() == 'instance-20261015-185136', 'Run this on the JAKH VM only'


def show(label, value, limit=6000):
    print('CHECK %s %s' % (label, json.dumps(value, ensure_ascii=False, default=str)[:limit]), flush=True)


def sh(*args):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 'ERROR: %s' % error
    return (result.stdout + result.stderr).strip()


def sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def tree(root):
    """Every file with its size; SHA-256 for files up to 5 MB, except payload/ (its names are the SHA-256)."""
    out = []
    for folder, dirs, files in os.walk(root):
        dirs.sort()
        for name in sorted(files):
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, root)
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            small = size <= 5_000_000 and not rel.startswith('payload' + os.sep)
            out.append([rel, size, sha(path) if small else '-'])
            if len(out) >= 150:
                return out + [['... more files not listed']]
    return out


def small_json(path):
    try:
        if os.path.getsize(path) <= 50_000:
            return json.load(open(path))
    except (OSError, ValueError) as error:
        return 'ERROR: %s' % error
    return 'larger than 50 KB, not read'


# 1. Which ERP apps exist and which runs
apps = sh('docker', 'ps', '-a', '--format', '{{.Names}}|{{.Image}}|{{.State}}|{{.Status}}')
rows = [line.split('|') for line in apps.splitlines() if line.startswith('jakh-demo-r47-')]
show('apps', rows)

# 2. The source receipt inside each running ERP app (release, source commit, module versions, payload digest)
for row in rows:
    if len(row) > 2 and row[2] == 'running':
        show('receipt ' + row[0], sh('docker', 'exec', row[0], 'cat', '/opt/jakh-r47-release/runtime-source-receipt.json'))
        show('image ' + row[0], sh('docker', 'inspect', row[0], '--format', '{{.Image}} created {{.Created}}'))

# 3. The two unrecorded releases' folders
for folder in sorted(glob.glob(PREFIX + '/opt/jakh-role-centre-fix-*') + glob.glob(PREFIX + '/opt/jakh-dashboard-followups-*')):
    show('folder ' + folder, tree(folder))
    for name in ('payload.json', 'release.json'):
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            show(name + ' ' + folder, small_json(path))
    for name in ('erp-rollout.py', 'rollout.py'):
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            text = open(path, encoding='utf-8', errors='replace').read()
            show('description ' + folder, text.split('"""')[1][:2500] if text.count('"""') >= 2 else text[:1500])
            break

# 4. Their state folders: file names and sizes, and the small JSON receipts (no database copies are read)
for folder in sorted(glob.glob(PREFIX + '/var/lib/jakh-role-centre-fix-*') + glob.glob(PREFIX + '/var/lib/jakh-dashboard-followups-*')):
    listing, receipts = [], {}
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        listing.append([name, os.path.getsize(path) if os.path.isfile(path) else 'folder'])
        if name.endswith('.json') and os.path.isfile(path) and not name.startswith('media-manifest'):
            receipts[name] = small_json(path)
    show('state ' + folder, listing)
    show('receipts ' + folder, receipts, limit=8000)

# 5. Releases folder names on the server, in case the fix was made under another name
show('opt', sorted(n for n in os.listdir(PREFIX + '/opt') if n.startswith('jakh-')))
print('CHECK done', flush=True)
