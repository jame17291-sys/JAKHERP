#!/usr/bin/env python3
"""Put the Training page's lessons on the demo server's media disk. Run by run_training_media.sh.

The disk holds two folders that don't touch each other:

  jakh-lessons/lesson-NN/{video.mp4,poster.jpg,<language>.vtt}   the 68 lessons, this tool
  jakh-training/ and .checked-training-media/                    the library before January 2027

``training-media.json`` beside this file lists every file of ``jakh-lessons`` with its size and
SHA-256. ``install`` takes a package holding any of those files (all of them the first time, only
the changed subtitles later), builds the complete folder beside the live one, compares every file
with the list and only then swaps the two. ``old`` lists what the earlier library still occupies
and prints a code; ``remove-old`` removes exactly that list, and only while the lessons are
complete and the running ERP has the page that plays them.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

ROOT = Path('/srv/jakh-training-media')
NEW = 'jakh-lessons'
OLD = ('jakh-training', '.checked-training-media')
PAGE = 'jakh_branding/controllers/training_lessons.py'
NAME = re.compile(r'lesson-\d{2}/(video\.mp4|poster\.jpg|[a-z]{2}\.vtt)')


class Stop(Exception):
    """A plain reason; nothing live was changed."""


def require(ok, message):
    if not ok:
        raise Stop(message)


def sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def load_list(path):
    files = json.loads(Path(path).read_text())['files']
    require(files and all(NAME.fullmatch(name) for name in files), 'The list of files is not as expected')
    return files


def problems(folder, files):
    """What differs between a folder and the list, as short lines."""
    if not folder.is_dir():
        return ['the folder is missing']
    found = {str(p.relative_to(folder)): p for p in folder.rglob('*') if not p.is_dir()}
    out = [f'extra: {name}' for name in sorted(found.keys() - files.keys())]
    for name, (size, digest) in sorted(files.items()):
        path = found.get(name)
        if path is None:
            out.append(f'missing: {name}')
        elif path.is_symlink() or not path.is_file() or path.stat().st_size != size or sha(path) != digest:
            out.append(f'different: {name}')
    return out


def unpack(package, folder, files):
    """Only plain files that the list names, each written fresh (never through a link)."""
    with tarfile.open(package) as tar:
        for member in tar:
            if member.isdir():
                continue
            require(member.isreg() and member.name in files, f'The package holds something else: {member.name}')
            require(member.size == files[member.name][0], f'Another size: {member.name}')
            target = folder / PurePosixPath(member.name)
            target.parent.mkdir(mode=0o755, exist_ok=True)
            target.unlink(missing_ok=True)
            with tar.extractfile(member) as source, open(target, 'xb') as saved:
                shutil.copyfileobj(source, saved, 1 << 20)
                os.fchmod(saved.fileno(), 0o644)


def install(root, files, package):
    live = root / NEW
    if live.is_dir() and not problems(live, files):
        return 'Already there, every file checked.'
    for name in root.glob(f'.{NEW}.*'):  # an install that was cut off
        shutil.rmtree(name)
    with tarfile.open(package) as tar:
        size = sum(member.size for member in tar)
    free = shutil.disk_usage(root).free
    require(free > size + (100 << 20), f'The disk has {free >> 20} MB free and the package needs {(size >> 20) + 100}')
    staged = Path(tempfile.mkdtemp(prefix=f'.{NEW}.', dir=root))
    try:
        if live.is_dir():  # keep what is right already: links cost no space
            for path in live.rglob('*'):
                name = str(path.relative_to(live))
                if name in files and path.is_file() and not path.is_symlink():
                    (staged / name).parent.mkdir(mode=0o755, exist_ok=True)
                    os.link(path, staged / name)
        unpack(package, staged, files)
        wrong = problems(staged, files)
        require(not wrong, 'Not complete: ' + '; '.join(wrong[:5]))
        for path in (staged, *staged.iterdir()):
            path.chmod(0o755)
        if live.exists():
            before = root / f'.{NEW}.before'
            live.rename(before)
            try:
                staged.rename(live)
            except OSError:
                before.rename(live)
                raise
            shutil.rmtree(before)
        else:
            staged.rename(live)
    finally:
        shutil.rmtree(staged, ignore_errors=True)
    return f'Installed: {len(files)} files, every one checked.'


def old_list(root):
    """[(folder, files, bytes)] and a code that changes when anything in them does."""
    rows, digest = [], hashlib.sha256()
    for name in OLD:
        base = root / name
        if not base.exists() and not base.is_symlink():
            continue
        require(base.is_dir() and not base.is_symlink(), f'{name} is not a folder')
        count = total = 0
        for path in sorted(base.rglob('*')):
            info = path.lstat()
            digest.update(f'{path.relative_to(root)}\0{info.st_mode}\0{info.st_size}\0{info.st_mtime_ns}\n'.encode())
            if not stat.S_ISDIR(info.st_mode):
                count, total = count + 1, total + info.st_size
        rows.append((name, count, total))
    return rows, digest.hexdigest()[:12] if rows else ''


def page_is_live(run=subprocess.run):
    """The running demo ERP has the page that plays jakh-lessons."""
    names = run(['docker', 'ps', '--format', '{{.Names}}', '--filter', f'volume={ROOT}'],
                capture_output=True, text=True, timeout=30).stdout.split()
    for name in names:
        done = run(['docker', 'exec', name, 'sh', '-c', f'find / -xdev -path "*/{PAGE}*" 2>/dev/null | grep -q .'],
                   capture_output=True, text=True, timeout=120)
        if done.returncode == 0:
            return True
    return False


def remove_old(root, files, code, live=page_is_live):
    rows, now = old_list(root)
    require(rows, 'The earlier library is not on the disk any more.')
    require(code == now, 'The list changed since that code was printed: run old again')
    wrong = problems(root / NEW, files)
    require(not wrong, 'The new lessons are not complete: ' + '; '.join(wrong[:5]))
    require(live(), 'The running ERP does not have the new Training page yet: release it first')
    for name, _count, _total in rows:
        shutil.rmtree(root / name)
    return 'Removed: ' + ', '.join(f'{name} ({count} files)' for name, count, _total in rows)


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser()
    parser.add_argument('step', choices=('check', 'install', 'old', 'remove-old'))
    parser.add_argument('--list', default=str(Path(__file__).with_name('training-media.json')))
    parser.add_argument('--package')
    parser.add_argument('--code', default='')
    args = parser.parse_args(argv)
    try:
        files = load_list(args.list)
        require(os.path.ismount(root), 'The media disk is not mounted')
        if args.step == 'install':
            print(install(root, files, args.package))
        elif args.step == 'remove-old':
            print(remove_old(root, files, args.code))
        elif args.step == 'old':
            rows, code = old_list(root)
            for name, count, total in rows:
                print(f'{name}: {count} files, {total:,} bytes')
            print(f'To remove exactly these: remove-old {code}' if rows else 'Nothing left of the earlier library.')
        else:
            wrong = problems(root / NEW, files)
            print('READY: all files are there and checked' if not wrong else f'NOT READY, {len(wrong)}: ' + '; '.join(wrong[:5]))
            print(f'{shutil.disk_usage(root).free >> 20} MB free')
    except Stop as reason:
        print(f'STOP: {reason}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
