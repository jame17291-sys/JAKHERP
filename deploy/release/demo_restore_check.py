#!/usr/bin/env python3
"""Restore only the verified 4 November parent backup into a disposable sandbox.

Run manually with sudo on the recorded VM. No live database/volume is mounted,
no network/ports are enabled, and the ERP application is never launched/stopped.
This tests backup recovery, not the replacement ERP's functional acceptance.
"""
import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import pwd
import shutil
import socket
import stat
import subprocess
import tarfile
import tempfile
import time
import uuid

ROOT = None  # Resolved from the recorded VM operator's account only inside main.
PG_IMAGE = 'sha256:0ea6700a3b4f0ae6ce746519073558aed4d88a79d8d07622a9a644946c7319c4'
HASHES = {'jakh_prod.dump': '9beade39ab87e59c2110ae12c05cd8fbae2d8e859ee437c955ad12acf4af28af',
          'data.tar': '09d9bff0c33e11cb83a93f9ff084414c23f0f971d0649351afb0ca9fcb5889a9'}
ROLE = 'jakh_restore_probe'
DATABASE = 'jakh_prod'
EXPECTED_COUNTS = {'users': 43, 'companies': 2, 'journal_entries': 431,
                   'journal_lines': 1016, 'installed_modules': 142}


def digest(path, algorithm='sha256'):
    value = hashlib.new(algorithm)
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()


def command(*args, timeout=600):
    result = subprocess.run(args, capture_output=True, timeout=timeout)
    if result.returncode:
        # Database errors can include record values: retain them only in a private log.
        raise CommandFailure(args[:3], result.stderr)
    return result.stdout.decode().strip()


class CommandFailure(RuntimeError):
    def __init__(self, args, diagnostic):
        super().__init__('Sandbox command failed: ' + ' '.join(args))
        self.diagnostic = diagnostic


def check_archives(root):
    if root.is_symlink() or not root.is_dir():
        raise RuntimeError('Expected ordinary preparation directory')
    backup = root / 'parent-backup'
    if backup.is_symlink() or not backup.is_dir() or backup.stat().st_mode & 0o077:
        raise RuntimeError('Expected private backup directory')
    receipt = root / 'parent-backup.private.json'
    if receipt.is_symlink() or not receipt.is_file():
        raise RuntimeError('Completed backup verification receipt required')
    details = json.loads(receipt.read_text())['backup']
    for name, expected in HASHES.items():
        path = backup / name
        info = path.lstat()
        key = 'dump_sha256' if name.endswith('.dump') else 'data_sha256'
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or details[key] != expected or digest(path) != expected):
            raise RuntimeError('Backup does not match its pinned verification: ' + name)
    return backup


def restore_files(archive_path, destination):
    """Copy only regular files/directories; never apply archive ownership or links."""
    count = 0
    seen = set()
    with tarfile.open(archive_path, 'r:') as archive:
        for member in archive:
            name = PurePosixPath(member.name)
            if name.is_absolute() or '..' in name.parts or not (member.isfile() or member.isdir()):
                raise RuntimeError('Unsafe archive member refused')
            target = destination.joinpath(*name.parts)
            if member.isdir():
                target.mkdir(mode=0o700, parents=True, exist_ok=True)
                continue
            if name in seen:
                raise RuntimeError('Duplicate archive file refused')
            seen.add(name)
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            source = archive.extractfile(member)
            expected = hashlib.sha256()
            total = 0
            with target.open('xb') as output:
                for chunk in iter(lambda: source.read(1024 * 1024), b''):
                    total += len(chunk)
                    expected.update(chunk)
                    output.write(chunk)
            target.chmod(0o600)
            if total != member.size or digest(target) != expected.hexdigest():
                raise RuntimeError('Extracted file differs from archive')
            count += 1
    if (destination / '.owner-enrolled').read_text().strip() != DATABASE:
        raise RuntimeError('Restored enrollment marker differs')
    if count != 330:
        raise RuntimeError('Restored file count differs from verified archive')
    return count


def sql(container, query):
    return command('docker', 'exec', container, 'psql', '-X', '-q', '-U', ROLE,
                   '-d', DATABASE, '-v', 'ON_ERROR_STOP=1', '-Atc', query)


def validate_database(container, data):
    counts = json.loads(sql(container, """SELECT json_build_object(
        'users',(SELECT count(*) FROM res_users),
        'companies',(SELECT count(*) FROM res_company),
        'journal_entries',(SELECT count(*) FROM account_move),
        'journal_lines',(SELECT count(*) FROM account_move_line),
        'installed_modules',(SELECT count(*) FROM ir_module_module WHERE state='installed'))"""))
    if counts != EXPECTED_COUNTS:
        raise RuntimeError('Restored counts differ from the recorded parent inventory')
    if sql(container, "SELECT value FROM ir_config_parameter WHERE key='jakh_branding.demonstration_database'") != 'True':
        raise RuntimeError('Restored demo flag differs')
    if sql(container, "SELECT count(*) FROM ir_module_module WHERE state IN ('to install','to upgrade','to remove')") != '0':
        raise RuntimeError('Restored database has pending module operations')
    rows = json.loads(sql(container, "SELECT coalesce(json_agg(json_build_array(store_fname,checksum)), '[]'::json) FROM ir_attachment WHERE store_fname IS NOT NULL"))
    for filename, checksum in rows:
        name = PurePosixPath(filename)
        if not name.parts or name.is_absolute() or '..' in name.parts:
            raise RuntimeError('Unsafe restored attachment path')
        path = data / 'filestore' / DATABASE / filename
        if not path.is_file() or not checksum or digest(path, 'sha1') != checksum:
            raise RuntimeError('Restored database attachment is missing or has a checksum mismatch')
    return {'counts_match_recorded_parent': True, 'counts': counts,
            'checked_database_attachments': len(rows), 'attachment_checksums_match': True}


def sandbox_args(name, token, work, backup):
    return ['docker', 'create', '--name', name, '--label', 'jakh.restore-check=' + token,
            '--network', 'none', '--memory', '768m', '--cpus', '1', '--pids-limit', '256',
            '--security-opt', 'no-new-privileges',
            '--mount', 'type=bind,src=%s,dst=/var/lib/postgresql/data' % (work / 'pg'),
            '--mount', 'type=bind,src=%s,dst=/backup,readonly' % backup,
            '-e', 'POSTGRES_HOST_AUTH_METHOD=trust', '-e', 'POSTGRES_USER=' + ROLE,
            '-e', 'POSTGRES_DB=postgres', PG_IMAGE, 'postgres',
            '-c', 'listen_addresses=', '-c', 'shared_buffers=64MB']


def cleanup(name, token, work):
    result = subprocess.run(['docker', 'inspect', '--format',
                             '{{index .Config.Labels "jakh.restore-check"}}', name],
                            capture_output=True, timeout=30)
    if result.returncode == 0:
        if result.stdout.decode().strip() != token:
            raise RuntimeError('Sandbox ownership differs; refusing cleanup')
        command('docker', 'rm', '-f', name)
    else:
        # Distinguish absence from a daemon error before deleting its bind directory.
        names = command('docker', 'ps', '-a', '--format', '{{.Names}}').splitlines()
        if name in names:
            raise RuntimeError('Cannot confirm sandbox identity; files retained')
    shutil.rmtree(work)


def main():
    global ROOT
    if os.getuid() != 0 or socket.gethostname().split('.')[0] != 'instance-20261015-185136':
        raise RuntimeError('Run with sudo only on the recorded VM')
    if ROOT is None:
        ROOT = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases' / 'demo-20261104-r16-preparation'
    os.umask(0o077)
    backup = check_archives(ROOT)
    if shutil.disk_usage(ROOT).free < 2 * 1024**3:
        raise RuntimeError('At least 2 GiB free required; no sandbox created')
    command('docker', 'image', 'inspect', PG_IMAGE)
    token = uuid.uuid4().hex
    name = 'jakh-backup-restore-check-' + token[:12]
    work = Path(tempfile.mkdtemp(prefix='restore-check-', dir=ROOT))
    result = None
    try:
        (work / 'pg').mkdir(mode=0o700)
        data = work / 'data'
        data.mkdir(mode=0o700)
        files = restore_files(backup / 'data.tar', data)
        command(*sandbox_args(name, token, work, backup))
        command('docker', 'start', name)
        for _ in range(90):
            ready = subprocess.run(['docker', 'exec', name, 'sh', '-c',
                'test "$(cat /proc/1/comm)" = postgres && pg_isready -U jakh_restore_probe -d postgres'],
                capture_output=True, timeout=15)
            if ready.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError('Isolated PostgreSQL did not become ready')
        command('docker', 'exec', name, 'createdb', '-U', ROLE, DATABASE)
        command('docker', 'exec', name, 'pg_restore', '-U', ROLE, '--no-owner',
                '--no-privileges', '--exit-on-error', '-d', DATABASE,
                '/backup/jakh_prod.dump', timeout=1200)
        checks = validate_database(name, data)
        result = {'stage': 'parent-backup-restore-check', 'passed': True,
                  'at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  'archive_sha256': HASHES, 'restored_data_files': files, **checks,
                  'network': 'none', 'application_started': False,
                  'live_erp_changed': False, 'erp_upgraded': False}
    except CommandFailure as error:
        log = ROOT / ('restore-error-' + token + '.private.log')
        log.write_bytes(error.diagnostic)
        log.chmod(0o600)
        raise RuntimeError(str(error) + '; diagnostic retained privately at ' + str(log)) from None
    finally:
        cleanup(name, token, work)
    result['sandbox_removed'] = True
    receipt = ROOT / ('restore-check-' + token + '.private.json')
    with receipt.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        raise SystemExit('RESTORE CHECK STOPPED: ' + str(error))
