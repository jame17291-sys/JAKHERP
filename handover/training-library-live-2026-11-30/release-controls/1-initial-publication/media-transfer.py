"""Transfer fixed-size archive batches and validate every member before serving it."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / 'media-manifest.json'
BUDGET = 1550 * 1024**2


def rows_by_part(manifest):
    parts = [[]]
    used = 0
    for row in manifest['files']:
        expected = row['bytes'] + 1024
        if used + expected > BUDGET:
            parts.append([])
            used = 0
        parts[-1].append(row)
        used += expected
    return parts


def pack(part, archive):
    index = json.loads((HERE.parent / 'full-library-review/inventory.json').read_text())
    sources = {entry['id']: Path(entry['served']) for entry in index}
    with tarfile.open(archive, 'x') as tar:
        for row in part:
            slug, name = row['path'].split('/')
            source = sources[slug] / name
            assert source.is_file() and source.stat().st_size == row['bytes']
            tar.add(source, arcname=row['path'], recursive=False)
    print(archive, archive.stat().st_size, flush=True)


def ingest(part, destination):
    expected = {row['path']: row for row in part}
    if not destination.is_dir() or destination.is_symlink():
        raise ValueError('The dedicated volume is missing')
    with tarfile.open(fileobj=sys.stdin.buffer, mode='r|*') as tar:
        for member in tar:
            row = expected.pop(member.name, None)
            if not row or not member.isfile() or member.size != row['bytes']:
                raise ValueError(f'Invalid release member {member.name}')
            slug, name = member.name.split('/')
            parent = destination / slug
            parent.mkdir(exist_ok=True, mode=0o755)
            assert not parent.is_symlink()
            path = parent / name
            with tar.extractfile(member) as incoming:
                with tempfile.NamedTemporaryFile(dir=parent, prefix='.training-', delete=False) as saved:
                    temp = Path(saved.name)
                    try:
                        digest = hashlib.sha256()
                        for data in iter(lambda: incoming.read(2**20), b''):
                            saved.write(data)
                            digest.update(data)
                        assert digest.hexdigest() == row['sha256'] and saved.tell() == row['bytes'], member.name
                        saved.flush()
                        os.fchmod(saved.fileno(), 0o644)
                        temp.replace(path)
                    finally:
                        temp.unlink(missing_ok=True)
    assert not expected, list(expected)[:5]
    print('Archive part verified', len(part), 'files', flush=True)


def main():
    args = argparse.ArgumentParser()
    args.add_argument('command', choices=('list', 'pack', 'ingest'))
    args.add_argument('part', type=int, nargs='?')
    args.add_argument('path', type=Path, nargs='?')
    values = args.parse_args()
    manifest = json.loads(MANIFEST.read_text())
    parts = rows_by_part(manifest)
    if values.command == 'list':
        print(json.dumps([{'part': i, 'files': len(p), 'bytes': sum(r['bytes'] for r in p)}
                          for i, p in enumerate(parts, 1)], indent=2))
    else:
        assert 1 <= values.part <= len(parts) and values.path
        (pack if values.command == 'pack' else ingest)(parts[values.part - 1], values.path)


if __name__ == '__main__':
    main()
