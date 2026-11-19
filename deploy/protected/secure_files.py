"""Descriptor-relative attachment reads for an untrusted customer filestore.

No symlink traversal, including intermediate directories or root components.
Checking realpath then calling open is insufficient because it races rename.
This helper does not change ordinary ERP installations; protected-runtime hooks
must call it at the actual read site and be tested before activation.
"""
import os
from pathlib import PurePosixPath
import stat


class Refused(OSError):
    pass


def open_beneath(root, filename):
    if not hasattr(os, 'O_NOFOLLOW') or os.open not in os.supports_dir_fd:
        raise Refused('protected_file_platform_refused')
    root, filename = os.fspath(root), os.fspath(filename)
    if (not isinstance(root, str) or not isinstance(filename, str)
            or not root.startswith('/') or not filename.startswith('/')
            or '\\' in root or '\\' in filename or '\x00' in root+filename):
        raise Refused('protected_file_path_refused')
    r, f = PurePosixPath(root), PurePosixPath(filename)
    if '..' in r.parts or '..' in f.parts or not f.is_relative_to(r) or f == r:
        raise Refused('protected_file_path_refused')
    relative = f.relative_to(r)
    opened = []
    try:
        current = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
        opened.append(current)
        for part in (*r.parts[1:], *relative.parts[:-1]):
            current = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=current)
            opened.append(current)
        fd = os.open(relative.parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=current)
        opened.append(fd)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Refused('protected_file_type_refused')
        result = os.fdopen(fd, 'rb')
        opened.pop()
        return result
    except OSError:
        raise Refused('protected_file_access_refused') from None
    finally:
        for fd in reversed(opened):
            os.close(fd)
