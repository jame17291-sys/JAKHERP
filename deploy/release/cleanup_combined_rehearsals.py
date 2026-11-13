"""Archive exact superseded failed rehearsal copies before combined R28.

Owner inventory on 13 November proved six ordinary unreferenced copies (~2.21
GiB). Re-prove all identities/references now, cloud-readback all archives before
deleting any copy, then recheck identity/signatures. Keep metadata and rollback.
"""
import fcntl
import json
import os
from pathlib import Path
import pwd
import shutil
import socket
import uuid

import cleanup_public_history as H
R = H.R
ATTEMPTS = {
    'public-r21-live-0d480002286d': '9b381d5f3f9b9ddf4f07b35f7e23991db195faab',
    'public-r22-live-b2d28c152157': '8fc10b686beb309e5ca7504f0efc4e5e76bf049a',
    'public-r23-live-085b6f24fe7d': 'c141f95c5c5411531154c5d2acc838c8a630b26c',
    # Owner-reviewed preflight failure: committed/database_changed/original_stopped
    # false, rolled_back true. Keep the newer 09a6c4d3c6d5 acceptance failure intact.
    'public-r28-live-ac386edac69f': 'c7da55e1ea6955965ba98b15cc40cd520a54ca34',
}
OLD_IMAGE = 'sha256:68a508aaa469b616a831fa574e37774cf968016e736a6dd9a039695a1461440a'
LIVE_IMAGE = 'sha256:8378898b332644e81665981cfc16156c08516dd0610697f2847a62fe2fb5d408'
BUCKET = 'gs://jakh-erp-backups-312916931539'


def verify_state(root, source):
    if root.is_symlink() or root.resolve() != root or not root.is_dir() or root.stat().st_mode & 0o077:
        raise RuntimeError('Exact private failed attempt directory required')
    state = json.loads((root / 'state.private.json').read_text())
    if ATTEMPTS.get(root.name) != source:
        raise RuntimeError('Only the exact retired attempt allowlist is eligible')
    parent_app, parent_image = ('jakh-demo-r25-live', LIVE_IMAGE) if root.name == 'public-r28-live-ac386edac69f' else ('jakh-demo-r19-live', OLD_IMAGE)
    expected = {'source': source, 'committed': False, 'database_changed': False,
        'original_stopped': False, 'rolled_back': True, 'parent_app': parent_app,
        'parent_image': parent_image, 'bucket': BUCKET}
    if any(state.get(key) != value for key, value in expected.items()):
        raise RuntimeError('Failed attempt identity/recovery differs; nothing removed')


def references():
    infos = H.all_containers()  # Includes stopped rollback containers and shared PDFs.
    return H.mounts(infos), json.dumps([{key: item.get(key) for key in ('Path', 'Args', 'Config')} for item in infos])


def cleanup(home):
    parent = R.inspect('jakh-demo-r25-live')
    if parent['Image'] != LIVE_IMAGE or not parent['State']['Running']:
        raise RuntimeError('Exact running R25 required; nothing removed')
    candidates = []
    sources, config = references()
    for folder, source in ATTEMPTS.items():
        root = home / folder
        verify_state(root, source)
        for name in ('sandbox', 'preflight-before'):
            path = root / name
            if not path.exists():
                continue
            if path.is_symlink() or path.resolve() != path or not path.is_dir() or H.referenced(path, sources, config):
                raise RuntimeError('Copy is linked or container-referenced; nothing removed')
            candidates.append(path)
    signatures = {path: H.signature(path) for path in candidates}
    archives = []
    for path in candidates:
        receipt = H.archived_tree(path, R.WORK,
            BUCKET + '/release-recovery/' + path.parent.name + '/retired-rehearsal/')
        if receipt.get('cloud_readback_verified') is not True:
            raise RuntimeError('Every archive requires cloud readback; nothing removed')
        archives.append({'attempt': path.parent.name, **receipt})
    for folder, source in ATTEMPTS.items():
        verify_state(home / folder, source)
    sources, config = references()
    parent = R.inspect('jakh-demo-r25-live')
    if parent['Image'] != LIVE_IMAGE or not parent['State']['Running']:
        raise RuntimeError('Parent changed during archival; nothing removed')
    for path in candidates:
        if H.referenced(path, sources, config) or H.signature(path) != signatures[path]:
            raise RuntimeError('Copy changed/acquired a reference; nothing removed')
    # Persist cloud evidence before removal, including disconnect/crash recovery.
    result = {'stage': 'combined-retired-rehearsal-cleanup', 'archives': archives,
        'all_cloud_readbacks_verified': True, 'services_changed': False,
        'live_volumes_or_images_removed': False,
        'removed_copies': []}
    receipt = R.WORK / 'cleanup.receipt.json'
    receipt.write_text(json.dumps(result, indent=2) + '\n')
    for path in candidates:
        shutil.rmtree(path)
        result['removed_copies'].append(str(path.relative_to(home)))
        receipt.write_text(json.dumps(result, indent=2) + '\n')
    result['free_bytes'] = shutil.disk_usage(home).free
    receipt.write_text(json.dumps(result, indent=2) + '\n')
    return result


def run():
    if os.getuid() != 0 or socket.gethostname() != 'instance-20261015-185136':
        raise RuntimeError('Exact owner-operated VM required')
    os.umask(0o077)
    home = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases'
    with open('/var/lib/jakh-demo-reset/reset.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        R.WORK = home / ('combined-retired-cleanup-' + uuid.uuid4().hex[:12])
        R.WORK.mkdir(mode=0o700)
        print(json.dumps(cleanup(home), indent=2), flush=True)
