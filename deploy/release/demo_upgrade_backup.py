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
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tarfile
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
# The maintained controller differs from the immutable R13 copy only in its
# source-module version expectations. Its backup/restart primitives are unchanged.
# Retain the original pin so the operator's existing R13 library-root still works.
CURRENT_RELEASE_LIBRARY = '054a5fc8efbcac8bcf05894e9291dee5d379743541c13601823d8e1fd02c20f1'


def preparation_name(value):
    """A later candidate needs a new backup, without replacing earlier evidence."""
    if not re.fullmatch(r'demo-[0-9]{8}-r[0-9]+-preparation', value):
        raise argparse.ArgumentTypeError('Expected demo-YYYYMMDD-rN-preparation, without a path')
    return value


def load(name, filename):
    path = HERE / filename
    accepted = {LIBRARY_HASHES[filename]}
    if filename == 'release.py':
        accepted.add(CURRENT_RELEASE_LIBRARY)
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() not in accepted:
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
    # The ERP image need not contain PostgreSQL client binaries. Always validate
    # with the same database container that produces the dump.
    value.backup_into = lambda target, image=None: create_matched_archives(value, target)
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


def native_dump_catalogue(controller, dump):
    with dump.open('rb') as stream:
        result = subprocess.run(['docker', 'exec', '-i', controller.LIVE_DB,
                                 'pg_restore', '--list'], stdin=stream,
                                capture_output=True, timeout=300)
    if result.returncode:
        lines = (result.stderr or b'').decode(errors='replace').strip().splitlines()
        reason = lines[0][:240] if lines else 'no diagnostic returned'
        raise RuntimeError('Database-container pg_restore failed (exit %s): %s' % (result.returncode, reason))
    entries = [line for line in result.stdout.decode(errors='replace').splitlines()
               if line.strip() and not line.startswith(';')]
    if not entries:
        raise RuntimeError('Database-container pg_restore returned an empty catalogue')
    return len(entries)


def data_archive_contents(path, database):
    files = filestore_files = 0
    marker = None
    with tarfile.open(path, 'r:') as archive:
        for member in archive:
            name = PurePosixPath(member.name)
            if name.is_absolute() or '..' in name.parts or not (member.isfile() or member.isdir()):
                raise RuntimeError('Unsafe entry in application-data archive')
            if not member.isfile():
                continue
            files += 1
            filestore_files += name.parts[:2] == ('filestore', database)
            stream = archive.extractfile(member)
            remaining = member.size
            marker_bytes = b''
            while remaining:
                chunk = stream.read(min(remaining, 1024 * 1024))
                if not chunk:
                    raise RuntimeError('Truncated application-data archive member')
                remaining -= len(chunk)
                if name == PurePosixPath('.owner-enrolled'):
                    if member.size > 1024:
                        raise RuntimeError('Oversized enrollment marker in archive')
                    marker_bytes += chunk
            if name == PurePosixPath('.owner-enrolled'):
                marker = marker_bytes.strip()
    if marker != database.encode() or not filestore_files:
        raise RuntimeError('Archive lacks the matching enrollment marker or database filestore')
    return {'data_files': files, 'filestore_files': filestore_files, 'enrollment_marker_matches': True}


def validate_archives(controller, target):
    if target.is_symlink() or not target.is_dir() or target.stat().st_mode & 0o077:
        raise RuntimeError('Expected private ordinary backup directory')
    paths = [target / 'jakh_prod.dump', target / 'data.tar']
    for path in paths:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_size <= 0:
            raise RuntimeError('Expected nonempty operator-owned ordinary backup archives')
    entries = native_dump_catalogue(controller, paths[0])
    data = data_archive_contents(paths[1], controller.DATABASE)
    return {'dump_sha256': controller.file_sha(paths[0]), 'dump_bytes': paths[0].stat().st_size,
            'data_sha256': controller.file_sha(paths[1]), 'data_bytes': paths[1].stat().st_size,
            'dump_entries': entries, **data,
            'validation_client': controller.out('docker', 'exec', controller.LIVE_DB, 'pg_restore', '--version')}


def create_matched_archives(controller, target):
    target.mkdir(mode=0o700, parents=True)
    with (target / 'jakh_prod.dump').open('xb') as stream:
        result = subprocess.run(['docker', 'exec', controller.LIVE_DB, 'pg_dump',
                                 '-U', controller.db_env(), '-Fc', controller.DATABASE],
                                stdout=stream, stderr=subprocess.PIPE, timeout=1800)
    if result.returncode:
        raise RuntimeError('Native database pg_dump failed; incomplete archives retained for inspection')
    controller.run('docker', 'run', '--rm', '--network', 'none',
                   '-v', '%s:/data:ro' % controller.DATA_VOLUME,
                   '-v', '%s:/backup' % target, '--entrypoint', 'tar', EXPECTED_IMAGE,
                   '-C', '/data', '-cf', '/backup/data.tar', '.')
    details = validate_archives(controller, target)
    details['counts'] = controller.table_counts(controller.LIVE_DB, controller.DATABASE)
    details['modules'] = controller.module_versions(controller.LIVE_DB, controller.DATABASE)
    return details


def verify_existing(controller, facts, root):
    """Validate the earlier archives in place; never pause/restart or create a new dump."""
    intent_path = root / 'backup-intent.private.json'
    if (intent_path.is_symlink() or not intent_path.is_file()
            or intent_path.stat().st_size > 1024 * 1024):
        raise RuntimeError('Original guarded backup intent is required')
    intent = json.loads(intent_path.read_text())
    if (intent['parent']['id'] != facts['application']['id']
            or intent['parent']['image'] != EXPECTED_IMAGE
            or intent['database']['id'] != facts['database']['id']):
        raise RuntimeError('Backup intent does not match the observed parent application/database')
    target = root / 'parent-backup'
    details = validate_archives(controller, target)
    receipt_path = root / 'parent-backup.private.json'
    if receipt_path.exists():
        previous = json.loads(receipt_path.read_text())
        if any(previous['backup'][key] != details[key] for key in ('dump_sha256', 'data_sha256')):
            raise RuntimeError('Archives differ from their completed private receipt')
        return {**previous, 'previously_verified': True}
    for name in ('jakh_prod.dump', 'data.tar'):
        (target / name).chmod(0o600)
    receipt = {'stage': 'existing-parent-backup-verified',
               'at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
               'parent_app': EXPECTED_APP, 'parent_image': EXPECTED_IMAGE,
               'backup_directory': str(target), 'original_backup_intent_retained': True,
               'application_running': True, 'demo_paused_for_verification': False,
               'new_backup_created': False, 'restore_rehearsal': 'pending',
               'backup': details, 'erp_upgraded': False, 'website_changed': False}
    private_json(receipt_path, receipt)
    return receipt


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


def prepare(check_capacity=True):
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
    required = MIN_RESERVE + 2 * (data_bytes + pg_bytes)
    if check_capacity:
        require_capacity(shutil.disk_usage('/').free, data_bytes, pg_bytes)
    return controller, facts, {'data_bytes': data_bytes, 'pg_bytes': pg_bytes,
                               'required_free_bytes': required, 'free_bytes': shutil.disk_usage('/').free}


def main():
    global HERE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'backup', 'verify'))
    parser.add_argument('--library-root', type=Path,
                        help='Reviewed release-library directory when the pinned helper is delivered on stdin')
    parser.add_argument('--preparation', type=preparation_name, default=PREPARATION,
                        help='New release-specific backup folder; existing archives/intents are never overwritten')
    args = parser.parse_args()
    if args.library_root:
        HERE = args.library_root.resolve(strict=True)
    os.umask(0o077)
    controller, facts, capacity = prepare(check_capacity=args.action != 'verify')
    if args.action == 'plan':
        print(json.dumps({'stage': 'plan', 'parent_matches': True, 'capacity': capacity,
                          'demo_changed': False, 'backup_created': False}, indent=2))
        return
    root = controller.RELEASES / args.preparation
    # Shipping source may already have created the preparation root; never replace it.
    if root.is_symlink():
        raise RuntimeError('Preparation directory cannot be a link')
    if args.action == 'verify':
        with reset_lock():
            print(json.dumps(verify_existing(controller, facts, root), indent=2))
        return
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
