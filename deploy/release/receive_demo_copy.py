"""Validate a PRIVATE read-only demo stream into a brand-new private directory.

This module does not connect to a server or restore any database. Its caller owns
SSH authentication and must require a successful producer exit independently.
"""
import hashlib
import json
import os
from pathlib import Path
import struct
import tarfile

from .read_only_demo_copy import DATABASE, FILE, MAGIC, MAX_BYTES, require

SECTIONS = ('database.dump', 'filestore.tar.gz', 'owner-marker', 'manifest.json')


def exact(stream, count):
    result = bytearray()
    while len(result) < count:
        block = stream.read(count - len(result))
        if not block:
            raise ValueError('incomplete_private_copy_stream')
        result.extend(block)
    return bytes(result)


def receive(stream, destination, expected_source):
    require(not destination.exists() and not destination.is_symlink())
    require(exact(stream, len(MAGIC)) == MAGIC)
    destination.mkdir(mode=0o700)
    receipt = {}
    for name in SECTIONS:
        line = stream.readline(4096)
        require(line.endswith(b'\n') and json.loads(line) == {'section': name})
        digest, size = hashlib.sha256(), 0
        with (destination / name).open('xb') as target:
            os.chmod(target.name, 0o600)
            while count := struct.unpack('!I', exact(stream, 4))[0]:
                require(count <= 16 * 1024 * 1024 and size + count <= MAX_BYTES)
                block = exact(stream, count)
                target.write(block)
                digest.update(block)
                size += count
        receipt[name] = {'bytes': size, 'sha256': digest.hexdigest()}
    require(stream.read(1) == b'')
    manifest = json.loads((destination / 'manifest.json').read_bytes())
    require(manifest['schema'] == 1 and manifest['kind'] == 'authorized-isolated-live-demo-copy'
            and manifest['source'] == expected_source and manifest['database'] == DATABASE)
    require(all(manifest[k] is True for k in ('snapshot_consistent', 'snapshot_transaction_read_only',
        'attachment_descriptors_pinned_before_dump', 'source_controls_unchanged')))
    require(manifest['host_regular_files_written'] is False and manifest['services_stopped_or_reconfigured'] is False)
    require(manifest['files'] == {name: receipt[name] for name in SECTIONS[:-1]})
    with (destination / 'database.dump').open('rb') as database:
        require(database.read(5) == b'PGDMP')
    require((destination / 'owner-marker').read_bytes().strip() == DATABASE.encode())
    seen = {}
    with tarfile.open(destination / 'filestore.tar.gz', mode='r|gz') as archive:
        for entry in archive:
            require(entry.isfile() and entry.name.startswith(DATABASE + '/') and entry.size <= MAX_BYTES)
            relative = entry.name[len(DATABASE) + 1:]
            require(FILE.fullmatch(relative) and relative not in seen)
            digest, size = hashlib.sha1(), 0
            with archive.extractfile(entry) as source:
                for block in iter(lambda: source.read(1024 * 1024), b''):
                    size += len(block)
                    require(size <= entry.size)
                    digest.update(block)
            require(digest.hexdigest() == relative.rsplit('/', 1)[-1] and size == entry.size)
            seen[relative] = {'bytes': size, 'sha1': digest.hexdigest()}
    require(seen == manifest['attachment_inventory'])
    return {'stream_bytes_and_referenced_files_verified': True,
            'source': expected_source, 'attachments': len(seen), 'files': receipt}


def restore_referenced_files(copy_directory, data_directory):
    """Restore into a NEW ERP data_dir, retaining the archive's database prefix.

    The archive already contains ``jakh_prod/aa/checksum``. Its extraction root
    is ``data_dir/filestore``, never ``data_dir/filestore/jakh_prod``. Check the
    actual runtime paths and bytes before allowing a rehearsal to start.
    """
    copy_directory, data_directory = Path(copy_directory), Path(data_directory)
    require(not data_directory.exists() and not data_directory.is_symlink())
    manifest = json.loads((copy_directory / 'manifest.json').read_bytes())
    require(manifest['database'] == DATABASE)
    packed = copy_directory / 'filestore.tar.gz'
    require(not packed.is_symlink())
    expected = manifest['files']['filestore.tar.gz']
    require(packed.stat().st_size == expected['bytes'])
    archive_digest = hashlib.sha256()
    with packed.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            archive_digest.update(block)
    require(archive_digest.hexdigest() == expected['sha256'])
    marker = (copy_directory / 'owner-marker').read_bytes()
    require(marker.strip() == DATABASE.encode())
    data_directory.mkdir(mode=0o700)
    root = data_directory / 'filestore'
    root.mkdir(mode=0o700)
    seen = {}
    with tarfile.open(packed, mode='r|gz') as archive:
        for entry in archive:
            require(entry.isfile() and entry.name.startswith(DATABASE + '/') and entry.size <= MAX_BYTES)
            relative = entry.name[len(DATABASE) + 1:]
            require(FILE.fullmatch(relative) and relative not in seen)
            target = root / DATABASE / relative
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            digest, size = hashlib.sha1(), 0
            with archive.extractfile(entry) as source, target.open('xb') as output:
                os.chmod(target, 0o600)
                for block in iter(lambda: source.read(1024 * 1024), b''):
                    size += len(block)
                    require(size <= entry.size)
                    digest.update(block)
                    output.write(block)
            require(size == entry.size and digest.hexdigest() == relative.rsplit('/', 1)[-1])
            seen[relative] = {'bytes': size, 'sha1': digest.hexdigest()}
    require(seen == manifest['attachment_inventory'])
    owner = data_directory / '.owner-enrolled'
    owner.write_bytes(marker)
    os.chmod(owner, 0o600)
    require(not (root / DATABASE / DATABASE).exists())
    return {'runtime_file_paths_and_bytes_verified': True, 'attachments': len(seen)}
