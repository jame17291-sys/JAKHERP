"""Seal a private directory into an authenticated encrypted ZIP; never extract automatically.

Requires cryptography (declared by the pinned native requirements). Keep the key
outside Git, the archive's cloud folder, and the email carrying its location.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import tempfile
import zipfile

HEADER = b'JAKH-RECOVERY-AES256GCM-v1\n'
CHUNK = 1024 * 1024


def exclusive(path):
    return open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb')


def crypt(source, destination, key, decrypt=False):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    with open(source, 'rb') as incoming:
        if decrypt:
            if incoming.read(len(HEADER)) != HEADER:
                raise ValueError('Unknown archive format')
            nonce = incoming.read(12)
            incoming.seek(-16, 2)
            tag = incoming.read(16)
            end = incoming.tell() - 16
            incoming.seek(len(HEADER) + 12)
            transform = Cipher(algorithms.AES(key), modes.GCM(nonce, tag)).decryptor()
        else:
            nonce = os.urandom(12)
            transform = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
            end = os.fstat(incoming.fileno()).st_size
        transform.authenticate_additional_data(HEADER)
        # An incomplete or unauthenticated output is always removed.
        created = False
        try:
            with exclusive(destination) as outgoing:
                created = True
                if not decrypt:
                    outgoing.write(HEADER + nonce)
                while incoming.tell() < end:
                    chunk = incoming.read(min(CHUNK, end - incoming.tell()))
                    if not chunk:
                        raise ValueError('Truncated archive')
                    outgoing.write(transform.update(chunk))
                outgoing.write(transform.finalize())
                if not decrypt:
                    outgoing.write(transform.tag)
                outgoing.flush()
                os.fsync(outgoing.fileno())
        except BaseException:
            if created:
                Path(destination).unlink(missing_ok=True)
            raise


def digest(path):
    value = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(CHUNK), b''):
            value.update(chunk)
    return value.hexdigest()


def seal(source, archive, key_file):
    source, archive, key_file = map(Path, (source, archive, key_file))
    source = source.resolve(strict=True)
    if not source.is_dir() or archive.exists() or key_file.exists():
        raise ValueError('Use an existing source directory and new archive/key paths')
    if archive.resolve().is_relative_to(source) or key_file.resolve().is_relative_to(source):
        raise ValueError('Archive and key must stay outside the source')
    files = []
    for path in sorted(source.rglob('*')):
        if path.is_symlink():
            raise ValueError('Source links require explicit review')
        if path.is_file():
            files.append(path)
    if not files:
        raise ValueError('Source directory is empty')
    key = os.urandom(32)
    with exclusive(key_file) as stream:
        stream.write(base64.b64encode(key) + b'\n')
    # Derived plaintext is private and temporary. Source files are never changed.
    with tempfile.TemporaryDirectory(prefix='jakh-recovery-', dir=archive.parent) as temporary:
        plain = Path(temporary) / 'recovery.zip'
        with exclusive(plain):
            pass
        manifest = []
        with zipfile.ZipFile(plain, 'w', compression=zipfile.ZIP_STORED, allowZip64=True) as book:
            for path in files:
                before = path.stat()
                checksum = digest(path)
                name = str(Path(source.name) / path.relative_to(source))
                book.write(path, name)
                after = path.stat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or digest(path) != checksum:
                    raise ValueError('A source file changed while being archived')
                manifest.append({'path': name, 'bytes': before.st_size, 'sha256': checksum})
            book.writestr('RECOVERY-MANIFEST.json', json.dumps(manifest, indent=2))
        with zipfile.ZipFile(plain) as book:
            if book.testzip() is not None:
                raise ValueError('ZIP verification failed')
        crypt(plain, archive, key)
        recovered = Path(temporary) / 'verified.zip'
        crypt(archive, recovered, key, decrypt=True)
        if digest(plain) != digest(recovered):
            raise ValueError('Encrypted archive readback differs')
    return {'files': len(files), 'source_bytes': sum(row['bytes'] for row in manifest),
            'archive_bytes': archive.stat().st_size, 'sha256': digest(archive),
            'authenticated_readback_verified': True, 'source_unchanged': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['seal', 'open'])
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--key-file', type=Path, required=True)
    args = parser.parse_args()
    if args.operation == 'seal':
        print(json.dumps(seal(args.source, args.output, args.key_file), indent=2))
    else:
        key = base64.b64decode(args.key_file.read_bytes().strip(), validate=True)
        if len(key) != 32:
            raise ValueError('Invalid recovery key')
        crypt(args.source, args.output, key, decrypt=True)
        print('Authenticated ZIP restored. Review its manifest before extracting privately.')


if __name__ == '__main__':
    main()
