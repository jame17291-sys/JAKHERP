#!/usr/bin/env python3
"""Server cleanup after website R15 (16 November 2026): archive first, then retire history.

Owner decisions (16 November 2026): "do it up to 100% perfect clean the server", "Yes, start
cleanup", and the old October OPS ERP removed for good with its own runbook step
(`tenant.py --tenant ops retire-remove`) BEFORE this tool runs. Run on the VM as root through
`run_server_cleanup.sh`:

  plan               read-only: checks every kept service, lists exactly what would be archived and
                     removed, what is kept because something still refers to it, and what writes
                     the system log; ends with PLAN <sha256>.
  run --plan SHA256  the list must still give that plan. Every item is streamed to the backup bucket
                     (no temporary archive on the live database's disk) and read back from the cloud
                     before ANYTHING is removed; then identities, references and contents are checked
                     again; only then are the items removed.

Kept, never touched: the live ERP (R40) with its database, files and R39 checkpoint; the stopped R39
rollback parent; website R15 and R14 (its rollback); the gateway; OPS (JAKH CRM) and its previous
version; both running PDF services and the latest stopped PDF container; the nightly golden copy
and reset history; daily backups; named volumes and every folder that a remaining container,
service, timer, mount or process refers to. Archives stay in the bucket for its lifecycle (35 days).
"""
import argparse
import datetime
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import stat
import subprocess
import tarfile
import threading
import uuid

VM = 'instance-20261015-185136'
BUCKET = 'gs://jakh-erp-backups-312916931539'
PREFIX = BUCKET + '/release-recovery/server-cleanup-20261116/'
HOME = Path('/home/jame17291')
REL = HOME / '.jakh-releases'
TOOLS = HOME / 'jakh-tools'
RESET = Path('/var/lib/jakh-demo-reset')
LOCK = RESET / 'reset.lock'
LOG = Path('/var/log')
BACKUP_CONFIG = Path('/etc/jakh-backup/config.json')
# Live configuration searched for references: whole trees (symlink targets included), then folders whose
# top-level files only are read (the reset folder also holds the 2 GB golden copy).
CONFIG_TREES = (Path('/etc/systemd/system'), Path('/run/systemd/transient'), Path('/usr/local/bin'), Path('/opt'),
                Path('/var/spool/cron'), HOME / '.config/systemd', Path('/root/.config/systemd'))
CONFIG_TOP = (RESET, Path('/var/lib/jakh-crm'))
ETC = Path('/etc')  # plus /etc/cron* and /etc/jakh*
PROC = Path('/proc')
CUTOFF = datetime.datetime(2026, 11, 16, tzinfo=datetime.timezone.utc).timestamp()  # small items older than this
RESERVE = 1 << 30  # always left free beside the live database
# UTC minutes when nothing starts: the nightly reset (22:00) with the release blackout, and the backups
# (02:30 and 02:50 ERP, 03:10 CRM, Sunday 04:20 restore test is after this window ends at 04:00).
QUIET = ((20 * 60, 22 * 60 + 45), (2 * 60, 4 * 60))

# name: (running, image id prefix). Every one must be exactly so, or nothing happens.
KEEP_CONTAINERS = {
    'jakh-demo-r40-live': (True, '0b0533b9f3a5e706f1ee1cdea59e2feef254702d7112d73b3b2d6f80a8f218fd'),
    'jakh-access-presets-r1-a4-working-db': (True, '0ea6700a3b4f'),
    'jakh-public-website-1': (True, 'cd41c6fa588bb2b169032146bb4d4cc047df94e04f2c3976119dd927dee6b714'),
    'jakh-public-gateway-1': (True, '970364228b1e'),
    'jakh-crm-live': (True, '67e23293d0d1'),
    'jakh-pdf-crm': (True, '90d92f9e8ce2'),
    'jakh-pdf-r19': (True, '49d260382a4f'),
    'jakh-demo-r39-live': (False, '49d260382a4f26428264d8341dadd8009bf05b883a57d4ba5093bf4ab1710034'),
    'jakh-crm-previous': (False, '3b95c144cefd'),
    'jakh-pdf-r19-before-init-960430233c3a': (False, 'e928ad9f2857'),
}
# Stopped history removed (configuration without environment values, and logs, archived first). Named
# volumes stay: `docker rm` is never given -v or -f.
REMOVE_CONTAINERS = {
    'jakh-demo-r19-live': '68a508aaa469', 'jakh-demo-r23-live': '7e30bbb9a47a', 'jakh-demo-r24-live': '6fc3254a438a',
    'jakh-demo-r25-live': '8378898b3326', 'jakh-demo-r28-live': 'a77ef04db8d2', 'jakh-demo-r29-live': '72220e724abf',
    'jakh-demo-r30-live': '948df81fd23f', 'jakh-demo-r31-live': '6f5921dc204c', 'jakh-demo-r32-live': '0b2ca326f227',
    'jakh-demo-r33-live': '438bd095cde3', 'jakh-demo-r34-live': 'fe01e989a59c', 'jakh-demo-r35-live': '00756bc4d3fa',
    'jakh-demo-r36-live': 'fec0fc9c9d14', 'jakh-demo-r37-live': '97f98dd9e820', 'jakh-demo-r38-live': 'e928ad9f2857',
    'jakh-maintenance-r14-live': 'c27f8cbb186e', 'jakh-pdf-r14': 'c27f8cbb186e',
    'jakh-pdf-r19-before-init-742517b423f2': '68a508aaa469',
}
# Superseded passed releases: the whole folder (with its checkpoint of the release before it).
PASSED = {
    'public-r23-live-350f59b9a7f5': 'jakh-demo-20261110-r23', 'public-r24-live-a14dde2933bd': 'jakh-demo-20261111-r24',
    'public-r25-live-fa9dde4515a2': 'jakh-demo-20261111-r25', 'public-r28-live-d58d8dc10816': 'jakh-demo-20261113-r28',
    'public-r29-live-138663fff911': 'jakh-demo-20261113-r29', 'public-r30-live-0fc79938e308': 'jakh-demo-20261114-r30',
    'public-r31-live-ac172f816a9a': 'jakh-demo-20261114-r31', 'public-r32-live-838deb5877cd': 'jakh-demo-20261114-r32',
    'public-r33-live-5b913aafe806': 'jakh-demo-20261115-r33', 'public-r34-live-b2878fd6fc45': 'jakh-demo-20261115-r34',
    'public-r35-live-c9a74c247ba7': 'jakh-demo-20261115-r35', 'public-r36-live-10b2d5ed7835': 'jakh-demo-20261115-r36',
    'public-r37-live-dd7625a20cf5': 'jakh-demo-20261115-r37', 'public-r38-live-69bfccb5b8a1': 'jakh-demo-20261115-r38',
}
# Stopped or rolled-back runs (None: stopped before it wrote a state file).
FAILED = {
    'public-r21-live-0d480002286d': 'jakh-demo-20261110-r21', 'public-r22-live-b2d28c152157': 'jakh-demo-20261110-r22',
    'public-r23-live-085b6f24fe7d': 'jakh-demo-20261110-r23', 'public-r24-live-af350265e826': 'jakh-demo-20261111-r24',
    'public-r25-live-196a08892288': None, 'public-r27-live-7806fde01820': None,
    'public-r28-live-ac386edac69f': 'jakh-demo-20261113-r28', 'public-r28-live-09a6c4d3c6d5': 'jakh-demo-20261113-r28',
    'public-r30-live-75e7f1a2bc31': 'jakh-demo-20261114-r30', 'public-r30-live-05deb0c32637': 'jakh-demo-20261114-r30',
    'public-r30-live-5caaab3d37a2': 'jakh-demo-20261114-r30', 'public-r30-live-9da1539df6ce': 'jakh-demo-20261114-r30',
    'public-r35-live-2b3391409743': None, 'public-r38-live-4baba456fd38': 'jakh-demo-20261115-r38',
    'public-r38-live-1c1f1c183299': 'jakh-demo-20261115-r38', 'public-r39-live-a77275e9ff5b': 'jakh-demo-20261115-r39',
}
WHOLE = ('maintenance-20261030-r14',)  # old public R14 runtime, used only by the two removed R14 containers
# Kept folders whose superseded database checkpoint alone goes: (folder, release).
CHECKPOINTS = (('public-r19-live-1ecde7de5a73', 'jakh-demo-20261110-r19'),
               ('public-r39-live-700a17a1c1d6', 'jakh-demo-20261115-r39'))
# Older than the cutoff but kept: the live sign-in settings, the gateway, the live database's setup, the
# R19 folder (the running PDF service's token), website R14 (R15's rollback) and the OPS update record.
KEEP_NAMES = frozenset({'login-option1-20261020-r4-final-runtime', 'maintenance-20261021-r1',
                        'access-presets-20261019-r1-runtime', 'public-r19-live-1ecde7de5a73', 'website-20261115-r14',
                        'ops-update-d8700541b062', 'public-r39-live-700a17a1c1d6', 'public-r40-live-0fbf4490dff7'})
LIVE_FOLDER, LIVE_RELEASE = 'public-r40-live-0fbf4490dff7', 'jakh-demo-20261115-r40'
# Unused leaf images with one tag: failed trial builds, old CRM versions and the old R14 runtime (after its
# containers). An image with more than one tag, or named in live configuration, is left alone.
IMAGES = ('480e55dd2899', '5002d1b06325', 'dd4cea50ecf0', 'db5bce00eade', 'b09eb4c2ca80', '49d47beee956',
          '9711e0a7891c', '1fa4d36f7b9a', '64efbded04d8', 'dd003b63c55b', '015f8c50ea9b', '829491842aa8',
          '25f1537e749f', '78c1f78e6892', 'c27f8cbb186e')
EXTRA = ('apt-get clean (downloaded package files)', 'docker builder prune -f (dangling build cache only)')

WORK = None


class Stop(Exception):
    pass


def say(text):
    try:
        print('server cleanup: ' + text, flush=True)
    except BrokenPipeError:  # Cloud Shell went away; the systemd unit keeps going
        os.dup2(os.open(os.devnull, os.O_WRONLY), 1)


def note(args, returncode, stderr):
    """Command, exit code and error tail only: never command output (docker inspect carries settings)."""
    if WORK is not None:
        with (WORK / 'operations.private.log').open('ab') as log:
            log.write(('$ %s -> %s\n' % (' '.join(str(a) for a in args), returncode)).encode() + (stderr or b'')[-2000:] + b'\n')


def run(*args, check=True, timeout=1800):
    result = subprocess.run([str(a) for a in args], capture_output=True, timeout=timeout)
    note(args, result.returncode, result.stderr)
    if check and result.returncode:
        raise Stop('%s %s failed (exit %d); see operations.private.log' % (args[0], args[1], result.returncode))
    return result


# ------------------------------------------------------------------ cloud
class Sink:
    """Counts and hashes exactly the bytes sent to the bucket."""
    def __init__(self, stream):
        self.stream, self.hash, self.bytes = stream, hashlib.sha256(), 0

    def write(self, data):
        self.hash.update(data)
        self.bytes += len(data)
        self.stream.write(data)
        return len(data)

    def flush(self):
        self.stream.flush()


def upload_members(members, destination, missing_ok=False):
    """Stream a gzip tar of the members straight to the bucket: nothing is written to the VM's disk."""
    upload = subprocess.Popen(['gcloud', 'storage', 'cp', '-', destination], stdin=subprocess.PIPE,
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    skipped, failure = [], None
    try:
        sink = Sink(upload.stdin)
        with gzip.GzipFile(fileobj=sink, mode='wb', compresslevel=1, mtime=0) as packed:
            with tarfile.open(fileobj=packed, mode='w|') as tar:
                for path, arcname in members:
                    if missing_ok and not path.exists():
                        skipped.append(arcname)  # journald removed its own archived file meanwhile
                        continue
                    tar.add(str(path), arcname=arcname)
        upload.stdin.close()
    except (BrokenPipeError, OSError) as error:
        failure = error
    finally:
        try:
            upload.stdin.close()
        except OSError:
            pass
        stderr = upload.stderr.read()
        upload.stderr.close()
        upload.wait(timeout=1800)
        note(['gcloud', 'storage', 'cp', '-', destination], upload.returncode, stderr)
    if failure is not None or upload.returncode:
        raise Stop('Upload of %s failed (%s); nothing removed' % (Path(destination).name,
                                                               type(failure).__name__ if failure else upload.returncode))
    return sink.hash.hexdigest(), sink.bytes, skipped


def cloud_sha(destination):
    remote = subprocess.Popen(['gcloud', 'storage', 'cat', destination], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    value = hashlib.sha256()
    deadline = threading.Timer(1800, remote.kill)
    deadline.start()
    try:
        for block in iter(lambda: remote.stdout.read(1 << 20), b''):
            value.update(block)
        if remote.wait(timeout=120):
            raise Stop('Cloud readback of %s failed; nothing removed' % Path(destination).name)
    finally:
        deadline.cancel()
        if remote.poll() is None:
            remote.kill()
            remote.wait()
        remote.stdout.close()
    return value.hexdigest()


# ------------------------------------------------------------------ server state
def containers():
    ids = run('docker', 'ps', '-aq').stdout.decode().split()
    return json.loads(run('docker', 'inspect', *ids).stdout) if ids else []


def images():
    ids = sorted(set(run('docker', 'images', '-q', '--no-trunc').stdout.decode().split()))
    return json.loads(run('docker', 'image', 'inspect', *ids).stdout) if ids else []


def name_of(info):
    return info['Name'].lstrip('/')


def has_image(info, prefix):
    return info['Image'].startswith('sha256:' + prefix)


def free_bytes():
    return shutil.disk_usage(REL).free


def quiet_time(now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    minute = now.hour * 60 + now.minute
    return any(start <= minute < end for start, end in QUIET)


def check_services(infos):
    by = {name_of(c): c for c in infos}
    for name, (running, image) in KEEP_CONTAINERS.items():
        info = by.get(name)
        if info is None or info['State']['Running'] is not running or not has_image(info, image):
            raise Stop('Kept service %s is not as recorded; nothing changed' % name)
    for name, image in REMOVE_CONTAINERS.items():
        info = by.get(name)
        if info is not None and (info['State']['Running'] or not has_image(info, image)):
            raise Stop('%s is running or runs another image; nothing changed' % name)
    unknown = sorted(set(by) - set(KEEP_CONTAINERS) - set(REMOVE_CONTAINERS))
    if any(name.startswith('jakh-ops') for name in unknown):
        raise Stop('The old OPS ERP is still there (%s): run its removal step first; nothing changed' % ', '.join(unknown))
    if unknown:
        raise Stop('Containers not in the reviewed inventory: %s; nothing changed' % ', '.join(unknown))
    live = state(REL / LIVE_FOLDER)
    if not live or live.get('committed') is not True or live.get('release') != LIVE_RELEASE \
            or not (REL / LIVE_FOLDER / 'before').is_dir():
        raise Stop('The live R40 folder and its R39 checkpoint must be intact; nothing changed')
    if not (RESET / 'golden.json').is_file():
        raise Stop('The nightly golden pointer is missing; nothing changed')
    return by


def ordinary(path):
    if path.is_symlink() or path.resolve() != path:
        raise Stop('Linked path refused; nothing changed: ' + str(path))
    return path


def state(folder):
    path = folder / 'state.private.json'
    return json.loads(path.read_text()) if path.is_file() else None


def checked_folder(name, release, committed):
    folder = ordinary(REL / name)
    if not folder.is_dir():
        raise Stop('Expected a release folder; nothing changed: ' + name)
    current = state(folder)
    if current is None:
        if release is not None or committed:
            raise Stop('Release state missing; nothing changed: ' + name)
        return folder
    if current.get('committed') is not committed or current.get('release') != (release or current.get('release')) \
            or current.get('root', name) != name:
        raise Stop('Release identity differs from the inventory; nothing changed: ' + name)
    return folder


# ------------------------------------------------------------------ the list
def journal_files():
    found = []
    for path in sorted((LOG / 'journal').glob('*/*')):
        if path.is_file() and not path.is_symlink() and ('@' in path.name or path.name.endswith('.journal~')):
            found.append(path)
    return found


def build_items():
    """Every candidate, as {kind, archive, members: [(path, arcname)], remove: [paths]}."""
    items = []
    for name, release in PASSED.items():
        if (REL / name).exists():
            folder = checked_folder(name, release, True)
            items.append({'kind': 'release', 'archive': name, 'members': [(folder, name)], 'remove': [folder]})
    for name, release in FAILED.items():
        if (REL / name).exists():
            folder = checked_folder(name, release, False)
            items.append({'kind': 'stopped-run', 'archive': name, 'members': [(folder, name)], 'remove': [folder]})
    for name in WHOLE:
        if (REL / name).exists():
            folder = ordinary(REL / name)
            items.append({'kind': 'old-runtime', 'archive': name, 'members': [(folder, name)], 'remove': [folder]})
    for name, release in CHECKPOINTS:
        folder = checked_folder(name, release, True)
        before = ordinary(folder / 'before')
        if before.is_dir():
            items.append({'kind': 'checkpoint', 'archive': name + '-before', 'members': [(before, name + '/before')],
                          'remove': [before]})
    known = KEEP_NAMES | set(PASSED) | set(FAILED) | set(WHOLE) | {name for name, _ in CHECKPOINTS}
    small = sorted(path for path in REL.iterdir() if path.name not in known and path.lstat().st_mtime < CUTOFF)
    if small:
        items.append({'kind': 'small', 'archive': 'tools-drafts-transfers', 'members': [(p, p.name) for p in small],
                      'remove': list(small)})
    if TOOLS.exists():
        tools = ordinary(TOOLS)
        items.append({'kind': 'tools', 'archive': 'jakh-tools', 'members': [(tools, 'jakh-tools')], 'remove': [tools]})
    files = journal_files()
    if files:
        items.append({'kind': 'journal', 'archive': 'journal-archived',
                      'members': [(f, f.parent.name + '/' + f.name) for f in files], 'remove': files})
    old = LOG / 'syslog.1'
    if old.is_file() and not old.is_symlink() and old.stat().st_size:
        items.append({'kind': 'syslog', 'archive': 'syslog.1', 'members': [(old, 'syslog.1')], 'truncate': [old]})
    return items


# ------------------------------------------------------------------ references
def config_texts():
    texts = []

    def read(path):
        try:
            if path.is_symlink():
                texts.append(('link ' + str(path), os.readlink(path)))
                return
            if not path.is_file() or path.name.endswith(('.receipt.json', '.log')) or path.stat().st_size > 2_000_000:
                return
            data = path.read_bytes()
        except OSError:
            return
        if b'\0' not in data:
            texts.append((str(path), data.decode('utf-8', 'replace')))

    trees = CONFIG_TREES + tuple(sorted(ETC.glob('cron*'))) + tuple(sorted(ETC.glob('jakh*')))
    for root in trees:
        if root.is_symlink() or root.is_file():
            read(root)
        elif root.is_dir():
            for path in root.rglob('*'):
                read(path)
    for root in CONFIG_TOP:
        if root.is_dir():
            for path in root.iterdir():
                read(path)
    return texts


def process_texts():
    """Command line, working folder, environment and open files of every other process (never printed)."""
    texts = []
    for entry in PROC.iterdir():
        if not entry.name.isdigit() or entry.name == str(os.getpid()):
            continue
        parts = []
        for name in ('cmdline', 'environ'):
            try:
                parts.append((entry / name).read_bytes().replace(b'\0', b' ').decode('utf-8', 'replace'))
            except OSError:
                pass
        try:
            parts.append(os.readlink(entry / 'cwd'))
        except OSError:
            pass
        try:
            for fd in os.listdir(entry / 'fd'):
                try:
                    parts.append(os.readlink(entry / 'fd' / fd))
                except OSError:
                    pass
        except OSError:
            pass
        texts.append(('process ' + entry.name, '\n'.join(parts)))
    return texts


def mount_points():
    points = []
    try:
        for line in (PROC / 'self/mountinfo').read_text().splitlines():
            fields = line.split()
            if len(fields) > 4:
                points.append(Path(fields[4].replace('\\040', ' ')))
    except OSError:
        pass
    return points


def needles(path):
    """What a reference to this path looks like in configuration text."""
    if path == TOOLS:
        return ['jakh-tools']
    if REL not in path.parents:
        return [str(path)]
    relative = path.relative_to(REL)
    return [str(relative)] if len(relative.parts) > 1 else [relative.name]


def contains(outer, inner):
    return inner == outer or outer in inner.parents


def referenced(path, infos, configs, processes, mounts):
    """Why something still uses this path, or None. Only containers that stay count."""
    for point in mounts:
        if contains(path, point):
            return 'mount point ' + str(point)
    for info in infos:
        if name_of(info) in REMOVE_CONTAINERS:
            continue
        for mount in info.get('Mounts') or []:
            source = Path(mount.get('Source') or '/nonexistent-mount')
            for candidate in {source, source.resolve()}:
                if contains(path, candidate) or contains(candidate, path):
                    return 'mounted by ' + name_of(info)
        text = json.dumps({key: info.get(key) for key in ('Path', 'Args', 'Config', 'HostConfig')})
        if str(path) in text:
            return 'named by ' + name_of(info)
    for label, text in configs:
        if any(needle in text for needle in needles(path)):
            return 'named in ' + label
    for label, text in processes:
        if str(path) in text:
            return 'used by ' + label
    return None


def screen(items, infos, configs):
    """Drop every referenced member (whole item for single-member items); report why."""
    processes, mounts = process_texts(), mount_points()
    kept, excluded = [], []
    for item in items:
        members, removes = [], []
        for (path, arcname), target in zip(item['members'], item.get('remove') or item.get('truncate')):
            reason = referenced(path, infos, configs, processes, mounts)
            if reason:
                excluded.append({'path': str(path), 'why': reason})
            else:
                members.append((path, arcname))
                removes.append(target)
        if members:
            key = 'truncate' if 'truncate' in item else 'remove'
            kept.append({**item, 'members': members, key: removes})
    return kept, excluded


def removable_images(infos, configs):
    staying = {info['Image'] for info in infos if name_of(info) not in REMOVE_CONTAINERS}
    found, held = [], []
    for image in images():
        if not any(image['Id'].startswith('sha256:' + prefix) for prefix in IMAGES):
            continue
        tags = image.get('RepoTags') or []
        names = tags + [image['Id'][7:19]]
        if image['Id'] in staying:
            held.append({'image': image['Id'][7:19], 'why': 'used by a remaining container'})
        elif len(tags) > 1:
            held.append({'image': image['Id'][7:19], 'why': 'more than one tag'})
        elif any(name in text for name in names for _, text in configs):
            held.append({'image': image['Id'][7:19], 'why': 'named in live configuration'})
        else:
            found.append({'id': image['Id'], 'tag': tags[0] if tags else None})
    return sorted(found, key=lambda i: i['id']), held


# ------------------------------------------------------------------ plan
def document(by, items, excluded, found, held):
    removing = sorted((name, by[name]['Image']) for name in REMOVE_CONTAINERS if name in by)
    listed = [{'kind': item['kind'], 'archive': item['archive'], 'members': [arc for _, arc in item['members']]}
              for item in items]
    return {'keep': sorted(KEEP_CONTAINERS), 'containers': removing, 'items': listed, 'images': found,
            'images_kept': held, 'excluded': excluded, 'extra': list(EXTRA)}


def plan_sha(doc):
    return hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).hexdigest()


def without_journal(doc):
    return dict(doc, items=[item for item in doc['items'] if item['kind'] != 'journal'])


def tree_bytes(path):
    if path.is_symlink():
        return 0
    if not path.is_dir():
        return path.stat().st_size if path.exists() else 0
    total = 0
    for parent, _dirs, files in os.walk(path, followlinks=False):
        for name in files:
            info = os.lstat(os.path.join(parent, name))
            if stat.S_ISREG(info.st_mode):
                total += info.st_size
    return total


def make_plan():
    if socket.gethostname() != VM:
        raise Stop('Exact owner-operated VM required')
    bucket = json.loads(BACKUP_CONFIG.read_text())['bucket'].rstrip('/')
    if bucket != BUCKET:
        raise Stop('Recorded backup bucket differs; nothing changed')
    infos = containers()
    by = check_services(infos)
    configs = config_texts()
    items, excluded = screen(build_items(), infos, configs)
    found, held = removable_images(infos, configs)
    return document(by, items, excluded, found, held), items, infos


def noise():
    """Read-only: which programs write most of the current system log, and the ops agent's largest files."""
    counts, host = {}, socket.gethostname()
    path = LOG / 'syslog'
    if path.is_file():
        with path.open('rb') as stream:
            stream.seek(max(0, path.stat().st_size - (64 << 20)))
            for raw in stream.read().splitlines()[1:]:
                parts = raw.decode('utf-8', 'replace').split(None, 5)
                if host in parts[:4]:
                    at = parts.index(host)
                    if at + 1 < len(parts):
                        tag = parts[at + 1].split('[')[0].rstrip(':')
                        counts[tag] = counts.get(tag, 0) + 1
    total = sum(counts.values()) or 1
    top = sorted(counts.items(), key=lambda pair: -pair[1])[:8]
    agent = LOG / 'google-cloud-ops-agent'
    largest = []
    if agent.is_dir():
        files = [p for p in agent.rglob('*') if p.is_file() and not p.is_symlink()]
        largest = sorted(((p.stat().st_size >> 20, str(p.relative_to(agent))) for p in files), reverse=True)[:5]
    return {'syslog_lines_sampled': sum(counts.values()), 'top': [(tag, round(100 * n / total)) for tag, n in top],
            'ops_agent_largest_mb': largest}


def stage_plan(_args):
    doc, items, _ = make_plan()
    say('kept services verified: ' + ', '.join(doc['keep']))
    say('stopped containers to remove (%d): %s' % (len(doc['containers']), ', '.join(n for n, _ in doc['containers'])))
    total = 0
    for item in items:
        size = sum(tree_bytes(path) for path, _ in item['members'])
        total += size
        shown = len(item['members'])
        say('%-12s %-36s %6d MB  %s' % (item['kind'], item['archive'], size >> 20,
                                         '%d items' % shown if shown > 1 else item['members'][0][1]))
    say('unused images to remove (%d): %s' % (len(doc['images']), ', '.join(
        '%s %s' % (i['id'][7:19], i['tag'] or '<untagged>') for i in doc['images'])))
    for entry in doc['images_kept']:
        say('image kept: %s (%s)' % (entry['image'], entry['why']))
    for entry in doc['excluded']:
        say('KEPT, still used: %s (%s)' % (entry['path'], entry['why']))
    say('also: ' + '; '.join(EXTRA))
    say('to archive and remove: %d MB; free now %d MB' % (total >> 20, free_bytes() >> 20))
    found = noise()
    say('system log writers (share of %d recent lines): %s' % (found['syslog_lines_sampled'],
        ', '.join('%s %d%%' % pair for pair in found['top'])))
    say('ops agent largest files (MB): %s' % ', '.join('%s %d' % (name, size) for size, name in found['ops_agent_largest_mb']))
    print('PLAN ' + plan_sha(doc), flush=True)


# ------------------------------------------------------------------ run
def signature(path):
    def entry(p, label):
        info = p.lstat()
        return (label, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns,
                os.readlink(p) if p.is_symlink() else None)
    if path.is_symlink() or not path.is_dir():
        return [entry(path, '')]
    result = []
    for parent, dirs, files in os.walk(path, followlinks=False):
        for name in sorted(dirs + files):
            child = Path(parent) / name
            result.append(entry(child, str(child.relative_to(path))))
    return sorted(result)


def archive(item):
    if free_bytes() < RESERVE:
        raise Stop('Less than 1 GB free beside the live database; nothing removed')
    destination = '%s%s-%s.tar.gz' % (PREFIX, item['archive'], uuid.uuid4().hex[:8])
    sha, size, skipped = upload_members(item['members'], destination, missing_ok=item['kind'] == 'journal')
    if cloud_sha(destination) != sha:
        raise Stop('Cloud readback differs for %s; nothing removed' % Path(destination).name)
    return {'archive': destination, 'sha256': sha, 'bytes': size, 'skipped_gone': skipped, 'cloud_readback_verified': True}


def container_item(by):
    """The removed containers' configuration (environment names only, no values) and their log files."""
    saved, members = [], []
    for name in sorted(REMOVE_CONTAINERS):
        if name in by:
            info = json.loads(json.dumps(by[name]))
            config = info.get('Config') or {}
            config['Env'] = [value.split('=', 1)[0] + '=<not kept>' for value in config.get('Env') or []]
            saved.append(info)
            log = Path(by[name].get('LogPath') or '/nonexistent-log')
            if log.is_file() and log.stat().st_size:
                members.append((log, 'logs/%s.log' % name))
    path = WORK / 'removed-containers.private.json'
    path.write_text(json.dumps(saved, indent=1))
    os.chmod(path, 0o600)
    return {'kind': 'containers', 'archive': 'removed-containers', 'members': [(path, path.name)] + members, 'remove': []}


def write(receipt):
    path = WORK / 'cleanup.receipt.json'
    path.write_text(json.dumps(receipt, indent=1) + '\n')
    os.chmod(path, 0o600)


def unchanged(item, signatures):
    for path, _ in item['members']:
        if item['kind'] == 'journal' and not path.exists():
            continue  # journald removed its own archived file: nothing of ours to remove
        if signature(path) != signatures[str(path)]:
            return path
    return None


def empty_archived(path, recorded):
    """Empty the archived syslog.1 only if it is still the very file that was archived."""
    with open(path, 'r+b') as handle:
        info = os.fstat(handle.fileno())
        _label, ino, _mode, size, mtime, _ctime, _link = recorded[0]
        if (info.st_ino, info.st_size, info.st_mtime_ns) != (ino, size, mtime):
            return False
        handle.truncate(0)
    return True


def stage_run(args):
    global WORK
    if os.geteuid() != 0:
        raise Stop('Run as root on the VM')
    if quiet_time():
        raise Stop('Not between 20:00 and 22:45 or 02:00 and 04:00 UTC (reset, releases, backups); nothing changed')
    with open(LOCK, 'a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop('The nightly reset or a release holds the lock; nothing changed') from None
        WORK = REL / ('server-cleanup-' + uuid.uuid4().hex[:12])
        WORK.mkdir(mode=0o700)
        doc, items, infos = make_plan()
        if plan_sha(doc) != args.plan:
            raise Stop('The server no longer matches the reviewed plan; run plan again. Nothing changed')
        by = {name_of(info): info for info in infos}
        signatures = {str(path): signature(path) for item in items for path, _ in item['members']}
        receipt = {'stage': 'server-cleanup-20261116', 'plan': args.plan, 'free_before_mb': free_bytes() >> 20,
                   'archives': [], 'removal_started': False, 'removed': [], 'containers_removed': [], 'images': []}
        write(receipt)
        for item in [container_item(by)] + items:
            if quiet_time():
                raise Stop('Reached a quiet hour before every archive was read back; nothing removed. Run plan again later')
            say('archive and read back %s (%s)' % (item['archive'], item['kind']))
            receipt['archives'].append({'item': item['archive'], **archive(item)})
            write(receipt)
        # Everything again, after the last readback and before the first removal.
        # journald may rotate new files or drop old ones meanwhile; only the reviewed, archived ones are removed.
        doc_again, _items, infos = make_plan()
        if plan_sha(without_journal(doc_again)) != plan_sha(without_journal(doc)):
            raise Stop('The server changed during archiving; nothing removed')
        for item in items:
            changed = unchanged(item, signatures)
            if changed is not None:
                raise Stop('%s changed while it was archived; nothing removed' % changed)
        receipt['removal_started'] = True
        write(receipt)
        for item in items:
            for path in item.get('truncate') or []:
                emptied = empty_archived(path, signatures[str(path)])
                receipt['removed'].append(str(path) + (' (emptied; content archived)' if emptied else ' (rotated meanwhile; left)'))
        write(receipt)
        by = {name_of(info): info for info in infos}
        for name, image in doc['containers']:
            info = by.get(name)
            if info is None or info['State']['Running'] or info['Image'] != image:
                raise Stop('%s changed before removal; stopped here (see the receipt)' % name)
            run('docker', 'rm', name)
            receipt['containers_removed'].append(name)
            write(receipt)
        for item in items:
            for path in item.get('remove') or []:
                if path.is_dir() and not path.is_symlink():
                    shutil.rmtree(path)
                elif path.exists() or path.is_symlink():
                    path.unlink()
                else:
                    continue  # gone by itself (journald rotating its own archived files)
                receipt['removed'].append(str(path))
            write(receipt)
        for image in doc['images']:
            run('docker', 'image', 'rm', image['tag'] or image['id'], check=False)  # refused while still needed
            gone = image['id'] not in {i['Id'] for i in images()}
            receipt['images'].append({'image': image['id'][7:19], 'removed': gone})
            write(receipt)
        receipt['apt_clean'] = run('apt-get', 'clean', check=False).returncode == 0
        receipt['build_cache_pruned'] = run('docker', 'builder', 'prune', '-f', check=False).returncode == 0
        receipt['free_after_mb'] = free_bytes() >> 20
        receipt['passed'] = True
        write(receipt)
        say('removed %d containers, %d paths, %d of %d images; free %d MB -> %d MB' % (
            len(receipt['containers_removed']), len(receipt['removed']), sum(i['removed'] for i in receipt['images']),
            len(receipt['images']), receipt['free_before_mb'], receipt['free_after_mb']))
        try:
            members = [(WORK / 'cleanup.receipt.json', 'cleanup.receipt.json')]
            sha, _size, _ = upload_members(members, PREFIX + 'cleanup.receipt.tar.gz')
            if cloud_sha(PREFIX + 'cleanup.receipt.tar.gz') != sha:
                raise Stop('receipt readback differs')
        except Stop:
            say('receipt kept on the VM only')
        print('SERVER CLEANUP PASSED; receipt ' + str(WORK / 'cleanup.receipt.json'), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=('plan', 'run'))
    parser.add_argument('--plan', help='run: the PLAN sha256 the owner reviewed')
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.stage == 'run':
            if not args.plan or len(args.plan) != 64:
                raise Stop('run needs --plan <the 64-character PLAN value>')
            stage_run(args)
        else:
            stage_plan(args)
    except Stop as error:
        print('SERVER CLEANUP STOPPED: %s' % error, flush=True)
        raise SystemExit(1)
    except Exception as error:  # an unexpected failure is still a clear stop line, never a silent traceback
        print('SERVER CLEANUP STOPPED (unexpected %s: %s); see the receipt for what, if anything, was removed'
              % (type(error).__name__, str(error)[:200]), flush=True)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
