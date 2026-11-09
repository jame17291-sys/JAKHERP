#!/usr/bin/env python3
"""Restore a pinned, verified parent backup into a disposable sandbox.

Run manually with sudo on the recorded VM. No live database/volume is mounted,
no network/ports are enabled, and the ERP application is never launched/stopped.
This tests backup recovery, not the replacement ERP's functional acceptance.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import pwd
import re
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
SNAPSHOTS = {
    'r16-20261104': {'preparation': 'demo-20261104-r16-preparation',
                     'hashes': HASHES, 'data_files': 330},
    'r19-20261109': {'preparation': 'demo-20261109-r19-preparation', 'data_files': 327,
                    'hashes': {
                        'jakh_prod.dump': '353bd1de93471d4cdaced6d5a8aad437e1c6873e6ffd39c36daa38b4f2177dc0',
                        'data.tar': '0e717b9421a9ee3f2c91bd92d7e57a19d4776ba381cced6dd5553b1e70067e5d'}},
}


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


def check_archives(root, hashes=None):
    if root.is_symlink() or not root.is_dir():
        raise RuntimeError('Expected ordinary preparation directory')
    backup = root / 'parent-backup'
    if backup.is_symlink() or not backup.is_dir() or backup.stat().st_mode & 0o077:
        raise RuntimeError('Expected private backup directory')
    receipt = root / 'parent-backup.private.json'
    if receipt.is_symlink() or not receipt.is_file():
        raise RuntimeError('Completed backup verification receipt required')
    details = json.loads(receipt.read_text())['backup']
    for name, expected in (HASHES if hashes is None else hashes).items():
        path = backup / name
        info = path.lstat()
        key = 'dump_sha256' if name.endswith('.dump') else 'data_sha256'
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or details[key] != expected or digest(path) != expected):
            raise RuntimeError('Backup does not match its pinned verification: ' + name)
    return backup


def restore_files(archive_path, destination, expected_files=330):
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
    if count != expected_files:
        raise RuntimeError('Restored file count differs from verified archive')
    return count


def sql(container, query):
    return command('docker', 'exec', container, 'psql', '-X', '-q', '-U', ROLE,
                   '-d', DATABASE, '-v', 'ON_ERROR_STOP=1', '-Atc', query)


def recorded_table_counts(root):
    """Use the stopped parent's private inventory, never guessed future counts."""
    receipt = json.loads((root / 'parent-backup.private.json').read_text())
    if (receipt.get('parent_app') != 'jakh-maintenance-r14-live'
            or receipt.get('parent_image') != 'sha256:c27f8cbb186ec99c01ce68e597c7452dd631a5bad5d950daa1c01cdc5e511452'
            or receipt.get('application_restarted') is not True):
        raise RuntimeError('Expected the completed r14 parent backup receipt')
    counts = receipt['backup'].get('counts')
    if (not isinstance(counts, dict)
            or not {'res_users', 'res_company', 'account_move', 'account_move_line', 'ir_module_module'}.issubset(counts)
            or any(not isinstance(key, str) or not re.fullmatch(r'[a-z_][a-z_0-9]*', key)
                   or type(value) is not int or value < 0 for key, value in counts.items())):
        raise RuntimeError('Expected the complete private parent table inventory')
    return counts


def validate_table_counts(container, expected):
    names = json.loads(sql(container, "SELECT coalesce(json_agg(tablename ORDER BY tablename), '[]'::json) FROM pg_tables WHERE schemaname='public'"))
    if sorted(expected) != names:
        raise RuntimeError('Restored tables differ from the parent inventory')
    # Names came from the validated private receipt; never interpolate arbitrary SQL.
    if any(not re.fullmatch(r'[a-z_][a-z_0-9]*', name) for name in names):
        raise RuntimeError('Unexpected restored table identifier')
    union = ' UNION ALL '.join("SELECT '%s' AS name, count(*) AS total FROM \"%s\"" % (name, name) for name in names)
    actual = json.loads(sql(container, 'SELECT json_object_agg(name,total) FROM (' + union + ') AS counts'))
    if actual != expected:
        raise RuntimeError('Restored table counts differ from the parent inventory')
    return len(names)


def validate_database(container, data, expected_tables=None):
    counts = json.loads(sql(container, """SELECT json_build_object(
        'users',(SELECT count(*) FROM res_users),
        'companies',(SELECT count(*) FROM res_company),
        'journal_entries',(SELECT count(*) FROM account_move),
        'journal_lines',(SELECT count(*) FROM account_move_line),
        'installed_modules',(SELECT count(*) FROM ir_module_module WHERE state='installed'))"""))
    expected = EXPECTED_COUNTS if expected_tables is None else {
        name: expected_tables[table] for name, table in (
            ('users', 'res_users'), ('companies', 'res_company'),
            ('journal_entries', 'account_move'), ('journal_lines', 'account_move_line'))}
    if {name: counts.get(name) for name in expected} != expected:
        raise RuntimeError('Restored counts differ from the recorded parent inventory')
    checked_tables = validate_table_counts(container, expected_tables) if expected_tables is not None else None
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
            'checked_public_tables': checked_tables,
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


def main(snapshot='r16-20261104'):
    global ROOT
    if os.getuid() != 0 or socket.gethostname().split('.')[0] != 'instance-20261015-185136':
        raise RuntimeError('Run with sudo only on the recorded VM')
    if snapshot not in SNAPSHOTS:
        raise RuntimeError('Unknown backup snapshot')
    profile = SNAPSHOTS[snapshot]
    if ROOT is None:
        ROOT = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases' / profile['preparation']
    os.umask(0o077)
    backup = check_archives(ROOT, profile['hashes'])
    expected_tables = recorded_table_counts(ROOT) if snapshot == 'r19-20261109' else None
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
        files = restore_files(backup / 'data.tar', data, profile['data_files'])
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
        checks = validate_database(name, data, expected_tables)
        check_archives(ROOT, profile['hashes'])  # The read-only source archives must stay unchanged.
        result = {'stage': 'parent-backup-restore-check', 'passed': True,
                  'snapshot': snapshot,
                  'at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  'archive_sha256': profile['hashes'], 'restored_data_files': files, **checks,
                  'network': 'none', 'application_started': False,
                  'database_ownership_and_privileges_rehearsed': False,
                  'source_archives_unchanged': True,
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', choices=sorted(SNAPSHOTS), default='r16-20261104')
    args = parser.parse_args()
    try:
        main(args.snapshot)
    except Exception as error:
        raise SystemExit('RESTORE CHECK STOPPED: ' + str(error))
