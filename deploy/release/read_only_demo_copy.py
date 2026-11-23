"""Stream a snapshot-consistent demo copy without stopping or writing to the host.

Run over an already authenticated SSH connection as root, with expected
container/image/facts pins from a separate read-only inspection. Standard output
is a framed PRIVATE database/filestore stream, never a terminal or Git artifact.
The receiver must reject partial streams and require the final checked manifest.
"""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import resource
import selectors
import socket
import struct
import subprocess
import sys
import tarfile
import time

CONFIG = Path('/etc/jakh-demo-reset/config.json')
HOST = 'instance-20261015-185136'
DATABASE = 'jakh_prod'
MAGIC = b'JAKH_READONLY_COPY_V1\n'
MAX_BYTES = 1024 * 1024 * 1024
FILE = re.compile(r'[0-9a-f]{2}/[0-9a-f]{40}')


def require(test):
    if not test:
        raise ValueError('readonly_copy_precondition_failed')


def sha(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def command(*args):
    result = subprocess.run(args, capture_output=True, timeout=60)
    require(result.returncode == 0)
    return result.stdout


def inspect(name):
    rows = json.loads(command('docker', 'inspect', name))
    require(len(rows) == 1)
    return rows[0]


def identity(cfg, expected):
    app = inspect(expected.app)
    require(app['Name'].lstrip('/') == expected.app and app['State']['Running'] is True
            and app['Image'] == expected.image)
    aliases = app.get('NetworkSettings', {}).get('Networks', {}).get(cfg['app_network'], {}).get('Aliases') or []
    require(cfg['app_alias'] in aliases)
    args = app.get('Config', {}).get('Cmd') or []
    require('--facts-sha256' in args[:-1])
    require(args[args.index('--facts-sha256') + 1] == expected.facts)
    mounts = [m for m in app.get('Mounts', []) if m.get('Destination') == '/run/control/facts.json']
    require(len(mounts) == 1)
    facts = Path(mounts[0]['Source'])
    require(sha(facts) == expected.facts)
    return {'app': expected.app, 'container_id': app['Id'], 'image': app['Image'],
            'facts_sha256': expected.facts, 'release': json.loads(facts.read_bytes())['release']}


class Frames:
    """Bounded binary records; the only permitted output sections are explicit."""
    def __init__(self, target, name):
        require(name in {'database.dump', 'filestore.tar.gz', 'owner-marker', 'manifest.json'})
        self.target, self.digest, self.count = target, hashlib.sha256(), 0
        target.write(json.dumps({'section': name}).encode() + b'\n')

    def write(self, block):
        require(self.count + len(block) <= MAX_BYTES)
        if block:
            self.target.write(struct.pack('!I', len(block)))
            self.target.write(block)
            self.digest.update(block)
            self.count += len(block)
        return len(block)

    def flush(self):
        self.target.flush()

    def finish(self):
        self.target.write(struct.pack('!I', 0))
        self.target.flush()
        return {'bytes': self.count, 'sha256': self.digest.hexdigest()}


class CheckedFile:
    def __init__(self, stream):
        self.stream, self.digest = stream, hashlib.sha1()

    def read(self, size=-1):
        block = self.stream.read(size)
        self.digest.update(block)
        return block


def psql_query(process, query):
    process.stdin.write(query.encode() + b'\n')
    process.stdin.flush()
    with selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ)
        require(bool(selector.select(timeout=60)))
    line = process.stdout.readline()
    require(line and len(line) <= 16 * 1024 * 1024)
    return line.strip()


def collect(expected, output):
    require(socket.gethostname() == HOST)
    require(re.fullmatch(r'jakh-demo-r[0-9]+-live', expected.app))
    require(re.fullmatch(r'sha256:[0-9a-f]{64}', expected.image))
    require(re.fullmatch(r'[0-9a-f]{64}', expected.facts))
    cfg = json.loads(CONFIG.read_bytes())
    require(cfg['hostname'] == 'demo.jakh.net' and cfg['database'] == DATABASE)
    control = {str(p): sha(p) for p in (CONFIG, Path('/var/lib/jakh-demo-reset/golden.json'))}
    original = identity(cfg, expected)
    db = inspect(cfg['db_container'])
    db_env = dict(s.split('=', 1) for s in db['Config']['Env'])
    user = db_env['POSTGRES_USER']
    volume = json.loads(command('docker', 'volume', 'inspect', cfg['data_volume']))
    require(len(volume) == 1)
    data = Path(volume[0]['Mountpoint'])
    marker = (data / '.owner-enrolled').read_bytes()
    require(marker.strip() == DATABASE.encode())
    sql = subprocess.Popen(['docker', 'exec', '-i', cfg['db_container'], 'psql', '-X', '-qAt',
        '-v', 'ON_ERROR_STOP=1', '-U', user, '-d', DATABASE],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    files, dump = [], None
    try:
        snapshot = psql_query(sql, 'BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY; SELECT pg_export_snapshot();').decode()
        require(re.fullmatch(r'[0-9A-Fa-f]+-[0-9A-Fa-f]+-[0-9]+', snapshot))
        inventory = json.loads(psql_query(sql, "SELECT json_build_object('modules',"
            "(SELECT json_object_agg(name,latest_version) FROM ir_module_module WHERE state='installed'),"
            "'pending',(SELECT coalesce(json_agg(name),'[]'::json) FROM ir_module_module WHERE state IN ('to install','to upgrade','to remove')),"
            "'files',(SELECT coalesce(json_agg(json_build_array(store_fname,checksum,file_size)),'[]'::json) FROM "
            "(SELECT DISTINCT store_fname,checksum,file_size FROM ir_attachment WHERE store_fname IS NOT NULL) f));"))
        require(not inventory['pending'] and len(inventory['files']) <= 20000)
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        needed = len(inventory['files']) + 128
        require(hard == resource.RLIM_INFINITY or needed <= hard)
        if soft < needed:
            resource.setrlimit(resource.RLIMIT_NOFILE, (needed, hard))
        seen = set()
        for relative, checksum, size in inventory['files']:
            require(isinstance(relative, str) and FILE.fullmatch(relative))
            require(relative[:2] == relative[3:5])
            require(relative not in seen)
            seen.add(relative)
            require(checksum in (None, relative.rsplit('/', 1)[-1]))
            path = data / 'filestore' / DATABASE / relative
            require(path.resolve(strict=True) == path)
            stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb')
            info = os.fstat(stream.fileno())
            require(size is None or info.st_size == size)
            files.append((relative, stream, info.st_size))
        output.write(MAGIC)
        section = Frames(output, 'database.dump')
        dump = subprocess.Popen(['docker', 'exec', '-e', 'PGOPTIONS=-c statement_timeout=240000',
            cfg['db_container'], 'pg_dump', '-U', user, '-Fc', '--no-owner', '--no-acl',
            '--lock-wait-timeout=5s', '--snapshot=' + snapshot, DATABASE],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        deadline, first = time.monotonic() + 300, True
        with selectors.DefaultSelector() as selector:
            selector.register(dump.stdout, selectors.EVENT_READ)
            while True:
                require(time.monotonic() < deadline and bool(selector.select(timeout=30)))
                block = os.read(dump.stdout.fileno(), 1024 * 1024)
                if not block:
                    break
                if first:
                    require(block.startswith(b'PGDMP'))
                    first = False
                section.write(block)
        require(not first and dump.wait(timeout=30) == 0)
        database = section.finish()
        sql.stdin.write(b'ROLLBACK;\n')
        sql.stdin.close()
        require(sql.wait(timeout=30) == 0)
        section = Frames(output, 'filestore.tar.gz')
        hashes = {}
        with gzip.GzipFile(fileobj=section, mode='wb', compresslevel=1, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode='w|') as archive:
                for relative, stream, size in files:
                    member = tarfile.TarInfo(DATABASE + '/' + relative)
                    member.size, member.mode = size, 0o600
                    checked = CheckedFile(stream)
                    archive.addfile(member, checked)
                    require(checked.digest.hexdigest() == relative.rsplit('/', 1)[-1])
                    hashes[relative] = {'bytes': size, 'sha1': checked.digest.hexdigest()}
        filestore = section.finish()
        section = Frames(output, 'owner-marker')
        section.write(marker)
        owner_marker = section.finish()
        require(identity(cfg, expected) == original)
        require(all(sha(Path(path)) == digest for path, digest in control.items()))
        manifest = {'schema': 1, 'kind': 'authorized-isolated-live-demo-copy',
            'captured_utc': datetime.now(timezone.utc).isoformat(), 'source': original,
            'database': DATABASE, 'module_inventory': inventory['modules'],
            'snapshot_consistent': True, 'snapshot_transaction_read_only': True,
            'attachment_descriptors_pinned_before_dump': True, 'source_controls_unchanged': True,
            'host_regular_files_written': False, 'services_stopped_or_reconfigured': False,
            'files': {'database.dump': database, 'filestore.tar.gz': filestore, 'owner-marker': owner_marker},
            'attachment_inventory': hashes, 'control_fingerprints': control}
        section = Frames(output, 'manifest.json')
        section.write(json.dumps(manifest, sort_keys=True).encode())
        section.finish()
    finally:
        for _, stream, _ in files:
            stream.close()
        if dump and dump.poll() is None:
            dump.terminate()
        if sql.poll() is None:
            sql.stdin.close()
            try:
                sql.wait(timeout=10)
            except subprocess.TimeoutExpired:
                sql.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', required=True)
    parser.add_argument('--image', required=True)
    parser.add_argument('--facts', required=True)
    args = parser.parse_args()
    try:
        collect(args, sys.stdout.buffer)
    except Exception as error:
        print('READONLY_COPY_REFUSED ' + type(error).__name__, file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
