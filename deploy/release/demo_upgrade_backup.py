#!/usr/bin/env python3
"""Matched backup before the current demo upgrade; never upgrades or resets data.

The backup action briefly stops only the observed r14 application. It uses its
existing launcher's restart guard first, locks out the scheduled demo reset,
checks for other database clients, and always attempts to restart the same app.
All archives, counts and manifests stay root-only on the target VM.
"""
import argparse
from contextlib import contextmanager
import datetime
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import time

HERE = Path(__file__).resolve().parent
EXPECTED_APP = 'jakh-maintenance-r14-live'
EXPECTED_IMAGE = 'sha256:c27f8cbb186ec99c01ce68e597c7452dd631a5bad5d950daa1c01cdc5e511452'
PREPARATION = 'demo-20261104-r16-preparation'
RESET_LOCK = Path('/var/lib/jakh-demo-reset/reset.lock')
MIN_RESERVE = 2 * 1024**3
LIBRARY_HASHES = {
    'release.py': 'e5aff5e0684c12f5597a7b0c79a0a849eb0bbc282e35e0287947d00b6fce9161',
    'observed_demo_inventory.py': '9659cf22a0548febd1030204ffca0e388aebff0e2f19aef5e3718413401aca88',
}


def load(name, filename):
    path = HERE / filename
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != LIBRARY_HASHES[filename]:
        raise RuntimeError('Backup library differs from the reviewed source: ' + filename)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def engine():
    value = load('demo_backup_release_primitives', 'release.py')
    # Only reviewed backup/restart primitives are used, never old release stages.
    value.LIVE_APP = EXPECTED_APP
    value.PARENT_IMAGE = EXPECTED_IMAGE
    value.HOSTNAME = 'demo.jakh.net'
    return value


def validate_observation(facts):
    application = facts['application']
    if (application['name'].lstrip('/') != EXPECTED_APP
            or application['image'] != EXPECTED_IMAGE or not application['running']):
        raise RuntimeError('The active demo differs from the observed r14 parent; nothing was stopped')
    database = facts['database_inventory']
    if database['demonstration_flag'] != 'True' or database['pending_modules']:
        raise RuntimeError('Marked demo with no pending module operations required')
    return application


def require_capacity(free, data_bytes, pg_bytes):
    required = MIN_RESERVE + 2 * (data_bytes + pg_bytes)
    if free < required:
        raise RuntimeError('Not enough disk headroom for a backup and restored rehearsal; nothing was stopped')
    return required


def private_json(path, data):
    if path.exists() or path.is_symlink():
        raise RuntimeError('Private receipt already exists; refusing to overwrite it')
    with path.open('x', encoding='utf-8') as stream:
        os.fchmod(stream.fileno(), 0o600)
        json.dump(data, stream, indent=2)
        stream.write('\n')


@contextmanager
def reset_lock():
    if RESET_LOCK.is_symlink() or not RESET_LOCK.parent.is_dir():
        raise RuntimeError('Expected ordinary demo-reset lock directory')
    with RESET_LOCK.open('a') as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('A scheduled demo reset is running; nothing was stopped') from None
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def stop_backup_restart(controller, target, port):
    """A failure anywhere after the stop attempt must still attempt app recovery."""
    controller.require_restartable(EXPECTED_APP)
    attempted = False
    try:
        attempted = True
        controller.stop_app(EXPECTED_APP)
        others = controller.psql(controller.LIVE_DB, controller.DATABASE,
            "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid()")
        if others != '0':
            raise RuntimeError('Other database clients remain; backup was not taken')
        details = controller.backup_into(target, image=EXPECTED_IMAGE)
        if details['dump_entries'] <= 0 or details['dump_bytes'] <= 0 or details['data_bytes'] <= 1024:
            raise RuntimeError('Backup archive validation failed')
        return details
    finally:
        if attempted:
            controller.start_and_check(EXPECTED_APP, port)


def prepare():
    if os.getuid() != 0:
        raise RuntimeError('Run with sudo on the recorded VM; private backup files are root-only')
    inventory = load('demo_backup_observed_inventory', 'observed_demo_inventory.py')
    facts = inventory.collect()
    validate_observation(facts)
    controller = engine()
    for name in ('jakh-demo-reset.service', 'jakh-backup.service'):
        state = controller.out('systemctl', 'show', name, '--property=ActiveState', '--value')
        if state not in ('inactive', 'failed'):
            raise RuntimeError('A demo reset or backup service is active/unknown; nothing was stopped')
    data_mount = next(m for m in facts['application']['mounts'] if m.get('Name') == controller.DATA_VOLUME)
    pg_mount = next(m for m in facts['database']['mounts'] if m.get('Name') == 'jakh-access-presets-r1-a4-working-pg')
    def size(path):
        return int(controller.out('du', '--bytes', '--summarize', path).split()[0])
    data_bytes, pg_bytes = size(data_mount['Source']), size(pg_mount['Source'])
    required = require_capacity(shutil.disk_usage('/').free, data_bytes, pg_bytes)
    return controller, facts, {'data_bytes': data_bytes, 'pg_bytes': pg_bytes,
                               'required_free_bytes': required, 'free_bytes': shutil.disk_usage('/').free}


def main():
    global HERE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'backup'))
    parser.add_argument('--library-root', type=Path,
                        help='Reviewed release-library directory when the pinned helper is delivered on stdin')
    args = parser.parse_args()
    if args.library_root:
        HERE = args.library_root.resolve(strict=True)
    os.umask(0o077)
    controller, facts, capacity = prepare()
    if args.action == 'plan':
        print(json.dumps({'stage': 'plan', 'parent_matches': True, 'capacity': capacity,
                          'demo_changed': False, 'backup_created': False}, indent=2))
        return
    root = controller.RELEASES / PREPARATION
    # Shipping source may already have created the preparation root; never replace it.
    if root.is_symlink():
        raise RuntimeError('Preparation directory cannot be a link')
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = root / 'parent-backup'
    if target.exists() or (root / 'backup-intent.private.json').exists():
        raise RuntimeError('Backup/intent already exists; inspect it instead of repeating this action')
    with reset_lock():
        # Recheck identity inside the reset lock before a stop can be attempted.
        if controller.inspect(EXPECTED_APP)['Id'] != facts['application']['id']:
            raise RuntimeError('Demo container changed after inventory; nothing was stopped')
        private_json(root / 'backup-intent.private.json', {
            'parent': facts['application'], 'database': facts['database'],
            'website': facts['website'], 'gateway': facts['gateway'], 'capacity': capacity})
        started = time.monotonic()
        details = stop_backup_restart(controller, target, controller.gateway_port())
        # Filestore archive and DB inventory are private, and are never dumped to the terminal.
        for path in target.iterdir():
            if path.is_file():
                path.chmod(0o600)
        receipt = {'stage': 'matched-parent-backup', 'at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   'parent_app': EXPECTED_APP, 'parent_image': EXPECTED_IMAGE,
                   'backup_directory': str(target), 'application_restarted': True,
                   'paused_seconds': round(time.monotonic() - started, 1),
                   'backup': details, 'erp_upgraded': False, 'website_changed': False}
        private_json(root / 'parent-backup.private.json', receipt)
        summary = {k: v for k, v in receipt.items() if k != 'backup'}
        summary['backup'] = {k: v for k, v in details.items() if k not in ('counts', 'modules')}
        print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        raise SystemExit('BACKUP STOPPED: ' + str(error))
