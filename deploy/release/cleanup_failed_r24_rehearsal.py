"""Archive and remove only the exact failed, unmounted R24 rehearsal copies."""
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
FOLDER = 'public-r24-live-af350265e826'
SOURCE = '1c562c35dc063655db1f8b2c52e2a4667a28e3a4'
PARENT = 'jakh-demo-r23-live'
IMAGE = 'sha256:7e30bbb9a47a537d83b628abb234951ca27d2d3b302c161b3c519d0e9d6c9907'
BUCKET = 'gs://jakh-erp-backups-312916931539'


def cleanup(home):
    root = home / FOLDER
    if root.is_symlink() or root.resolve() != root or root.stat().st_mode & 0o077:
        raise RuntimeError('Exact private failed rehearsal folder required')
    state = json.loads((root / 'state.private.json').read_text())
    if (state.get('source') != SOURCE or state.get('committed') is not False
            or state.get('database_changed') is not False or state.get('original_stopped') is not False
            or state.get('rolled_back') is not True or state.get('parent_app') != PARENT
            or state.get('parent_image') != IMAGE or state.get('bucket') != BUCKET):
        raise RuntimeError('Failed rehearsal identity or recovery state differs; nothing removed')
    parent = R.inspect(PARENT)
    if parent['Image'] != IMAGE or not parent['State']['Running']:
        raise RuntimeError('Original accepted R23 must be running; nothing removed')
    candidates = [root / name for name in ('sandbox', 'preflight-before') if (root / name).exists()]
    infos = H.all_containers()  # Stopped rollback containers count too.
    sources = H.mounts(infos)
    configuration = json.dumps([{'Path': c.get('Path'), 'Args': c.get('Args'), 'Config': c.get('Config')} for c in infos])
    for path in candidates:
        if path.is_symlink() or path.resolve() != path or not path.is_dir() or H.referenced(path, sources, configuration):
            raise RuntimeError('Rehearsal copy is linked or container-referenced; nothing removed')
    summaries = []
    signatures = {path: H.signature(path) for path in candidates}
    # Verify all cloud copies before deleting any directory.
    for path in candidates:
        archive = H.archived_tree(path, R.WORK, BUCKET + '/release-recovery/' + FOLDER + '/retired-rehearsal/')
        if archive.get('cloud_readback_verified') is not True:
            raise RuntimeError('Cloud readback evidence required; nothing removed')
        summaries.append(archive)
    current = H.all_containers()
    current_sources = H.mounts(current)
    current_config = json.dumps([{'Path': c.get('Path'), 'Args': c.get('Args'), 'Config': c.get('Config')} for c in current])
    for path in candidates:
        if H.referenced(path, current_sources, current_config) or H.signature(path) != signatures[path]:
            raise RuntimeError('Rehearsal changed or acquired a container reference; nothing removed')
    for path in candidates:
        shutil.rmtree(path)
    result = {'stage': 'failed-r24-copy-cleanup', 'removed_directories': [p.name for p in candidates],
              'cloud_verified_archives': summaries, 'live_data_or_images_removed': False,
              'services_changed': False, 'free_bytes': shutil.disk_usage(home).free}
    (R.WORK / 'cleanup.receipt.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


def run():
    if os.getuid() != 0 or socket.gethostname() != 'instance-20261015-185136':
        raise RuntimeError('Exact owner-operated VM required')
    os.umask(0o077)
    home = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases'
    with open('/var/lib/jakh-demo-reset/reset.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        R.WORK = home / ('r24-failed-copy-cleanup-' + uuid.uuid4().hex[:12])
        R.WORK.mkdir(mode=0o700)
        print(json.dumps(cleanup(home), indent=2), flush=True)
