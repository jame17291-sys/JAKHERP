"""Archive, cloud-verify and remove the copies left by three stopped release runs (15 November 2026).

Retires exactly these failed attempts, nothing else:
- public-r38-live-4baba456fd38: first R38 run, stopped by the speed guard after the cutover had
  started; rolled back to R37 (its database checkpoint was restored). R38 later passed.
- public-r38-live-1c1f1c183299: second R38 run (PDF service HTTP 422). Its recorded state, observed on the VM
  at 23:19 UTC on 15 November, shows it also reached the cutover (original stopped, database changed) and
  was rolled back to R37 with its checkpoint already cloud-verified. R38 later passed.
- public-r39-live-a77275e9ff5b: first R39 run, stopped in the rehearsal (inherited acceptance pin).

Only the large copies inside each folder are removed: the private rehearsal copy (sandbox), the
matched pre-rehearsal copy (preflight-before) and, for the two R38 runs that reached the cutover, their
superseded rollback checkpoints (before). Each copy is archived to the backup bucket and read back
from the cloud before ANY copy is deleted; identities, references and contents are checked again
just before removal. State, receipts, logs and control archives stay in each folder.

Each copy is packed into a temporary archive on the VM disk before upload (one at a time, deleted after
readback). The live database shares that disk, so the cleanup refuses unless the copy's full size plus a
1 GiB reserve is free, before the first upload and again before each copy.

Never touched: the running R38 (jakh-demo-r38-live), the retained R37 rollback container, R38's
passed folder public-r38-live-69bfccb5b8a1 (with the R37 rollback checkpoint), nightly golden and
backups, named volumes, Docker images and every other release folder.
"""
import fcntl
import json
import os
from pathlib import Path
import pwd
import shutil
import socket
import stat
import subprocess
import uuid

import cleanup_public_history as H
R = H.R

LIVE_APP = 'jakh-demo-r38-live'
LIVE_IMAGE = 'sha256:e928ad9f2857c8296ddbf58215a64288055632b61823e4f47b726646675b1591'
LIVE_FOLDER = 'public-r38-live-69bfccb5b8a1'
LIVE_RELEASE = 'jakh-demo-20261115-r38'
ROLLBACK_APP = 'jakh-demo-r37-live'
ROLLBACK_RELEASE = 'jakh-demo-20261115-r37'
R38_SOURCE = '37d2e7b520b16fbd819258d19304c846a02e683b'
R39_SOURCE = '14d71b0bb8989cf263cb27b2e0ad02b02517c32a'
BUCKET = 'gs://jakh-erp-backups-312916931539'
ATTEMPTS = {
    'public-r38-live-4baba456fd38': {'source': R38_SOURCE, 'release': LIVE_RELEASE, 'parent_app': ROLLBACK_APP,
                                     'parent_release': ROLLBACK_RELEASE, 'cutover_started': True},
    'public-r38-live-1c1f1c183299': {'source': R38_SOURCE, 'release': LIVE_RELEASE, 'parent_app': ROLLBACK_APP,
                                     'parent_release': ROLLBACK_RELEASE, 'cutover_started': True},
    'public-r39-live-a77275e9ff5b': {'source': R39_SOURCE, 'release': 'jakh-demo-20261115-r39', 'parent_app': LIVE_APP,
                                     'parent_release': LIVE_RELEASE, 'cutover_started': False},
}
COPIES = ('sandbox', 'preflight-before', 'before')
RESERVE_BYTES = 1 << 30  # Left free beside the live database while one archive exists.


def private_folder(root):
    if root.is_symlink() or root.resolve() != root or not root.is_dir() or root.stat().st_mode & 0o077:
        raise RuntimeError('Exact private release folder required; nothing removed: ' + root.name)
    return json.loads((root / 'state.private.json').read_text())


def parents(home):
    """The live R38 and its passed folder and the retained R37 rollback must be exactly as recorded."""
    live = R.inspect(LIVE_APP)
    if live['Image'] != LIVE_IMAGE or not live['State']['Running']:
        raise RuntimeError('Exact running R38 required; nothing removed')
    passed = private_folder(home / LIVE_FOLDER)
    if (passed.get('committed') is not True or passed.get('source') != R38_SOURCE or passed.get('release') != LIVE_RELEASE
            or passed.get('image') != LIVE_IMAGE or passed.get('parent_app') != ROLLBACK_APP
            or passed.get('parent_release') != ROLLBACK_RELEASE or not (home / LIVE_FOLDER / 'before').is_dir()):
        raise RuntimeError('R38 passed folder and its R37 rollback checkpoint must be intact; nothing removed')
    rollback = R.inspect(ROLLBACK_APP)
    if rollback['Image'] != passed.get('parent_image') or rollback['State']['Running']:
        raise RuntimeError('Retained stopped R37 rollback parent required; nothing removed')
    return {LIVE_APP: LIVE_IMAGE, ROLLBACK_APP: rollback['Image']}


def verify_state(root, images, bucket):
    expected = ATTEMPTS[root.name]
    state = private_folder(root)
    cutover = expected['cutover_started']
    exact = {'root': root.name, 'source': expected['source'], 'release': expected['release'],
             'parent_app': expected['parent_app'], 'parent_release': expected['parent_release'],
             'parent_image': images[expected['parent_app']], 'bucket': bucket, 'committed': False,
             'rolled_back': True, 'original_stopped': cutover, 'database_changed': cutover}
    if any(state.get(key) != value for key, value in exact.items()):
        raise RuntimeError('Failed attempt identity/recovery differs; nothing removed: ' + root.name)
    if cutover and state.get('checkpoint_cloud_verified') is not True:
        raise RuntimeError('Rolled-back cutover checkpoint must already be cloud-verified; nothing removed')
    return state


def references():
    infos = H.all_containers()  # Includes stopped rollback containers and the shared PDF service.
    return H.mounts(infos), json.dumps([{key: item.get(key) for key in ('Name', 'Path', 'Args', 'Config')} for item in infos])


def free_bytes(home):
    return shutil.disk_usage(home).free


def disk(home):
    line = subprocess.run(['df', '-h', '/'], capture_output=True, text=True, timeout=60).stdout.strip().splitlines()[-1]
    return {'free_bytes': free_bytes(home), 'df': line}


def tree_bytes(signature):
    """Uncompressed size of a copy. Its temporary archive (compressed) stays within this plus tar headers, which the reserve covers."""
    return sum(entry[3] for entry in signature if stat.S_ISREG(entry[2]))


def require_room(home, need, label):
    free = free_bytes(home)
    if free < need + RESERVE_BYTES:
        raise RuntimeError('Not enough free disk to archive %s safely (%d MB needed with reserve, %d MB free); '
                           'nothing removed' % (label, (need + RESERVE_BYTES) >> 20, free >> 20))


def cleanup(home, bucket):
    before = disk(home)
    R.phase('free space before: ' + before['df'])
    images = parents(home)
    for folder in ATTEMPTS:
        verify_state(home / folder, images, bucket)
    sources, config = references()
    candidates = []
    for folder in ATTEMPTS:
        for name in COPIES:
            path = home / folder / name
            if not path.exists() and not path.is_symlink():
                continue
            if path.is_symlink() or path.resolve() != path or not path.is_dir() or H.referenced(path, sources, config):
                raise RuntimeError('Copy is linked or container-referenced; nothing removed: ' + folder + '/' + name)
            candidates.append(path)
    signatures = {path: H.signature(path) for path in candidates}
    sizes = {path: tree_bytes(signatures[path]) for path in candidates}
    if candidates:
        require_room(home, max(sizes.values()), 'the largest copy')
    archives = []
    for path in candidates:
        label = path.parent.name + '/' + path.name
        require_room(home, sizes[path], label)
        R.phase('archive and read back %s (%d MB)' % (label, sizes[path] >> 20))
        receipt = H.archived_tree(path, R.WORK, bucket + '/release-recovery/' + path.parent.name + '/retired-attempt/')
        if receipt.get('cloud_readback_verified') is not True:
            raise RuntimeError('Every archive requires cloud readback; nothing removed')
        archives.append({'attempt': path.parent.name, **receipt})
    # Everything again, after the last upload and before the first removal.
    images = parents(home)
    for folder in ATTEMPTS:
        verify_state(home / folder, images, bucket)
    sources, config = references()
    for path in candidates:
        if H.referenced(path, sources, config) or H.signature(path) != signatures[path]:
            raise RuntimeError('Copy changed/acquired a reference; nothing removed')
    result = {'stage': 'failed-r38-r39-attempt-cleanup', 'archives': archives, 'all_cloud_readbacks_verified': True,
              'services_changed': False, 'live_volumes_or_images_removed': False, 'kept': [LIVE_FOLDER, LIVE_APP, ROLLBACK_APP],
              'free_before': before, 'removed_copies': []}
    receipt = R.WORK / 'cleanup.receipt.json'
    receipt.write_text(json.dumps(result, indent=2) + '\n')  # Cloud evidence persists before removal.
    for path in candidates:
        shutil.rmtree(path)
        result['removed_copies'].append(str(path.relative_to(home)))
        receipt.write_text(json.dumps(result, indent=2) + '\n')
    result['free_after'] = disk(home)
    receipt.write_text(json.dumps(result, indent=2) + '\n')
    R.phase('free space after: ' + result['free_after']['df'])
    return result


def run():
    if os.getuid() != 0 or socket.gethostname() != 'instance-20261015-185136':
        raise RuntimeError('Exact owner-operated VM required')
    os.umask(0o077)
    home = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases'
    bucket = json.loads(Path('/etc/jakh-backup/config.json').read_text())['bucket'].rstrip('/')
    if bucket != BUCKET:
        raise RuntimeError('Recorded backup bucket differs; nothing removed')
    with open('/var/lib/jakh-demo-reset/reset.lock', 'a') as lock:
        # Held by the nightly reset and by every release run: never runs beside either.
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        R.WORK = home / ('failed-attempt-cleanup-' + uuid.uuid4().hex[:12])
        R.WORK.mkdir(mode=0o700)
        print(json.dumps(cleanup(home, bucket), indent=2), flush=True)


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        print('FAILED ATTEMPT CLEANUP STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__), flush=True)
        raise SystemExit(1)
