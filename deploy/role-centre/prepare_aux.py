"""Prepare the three retained /opt trees from a full clone and checked-in inputs.

Run under CPython 3.12. The build must COPY these trees with --chown=0:0 when
staged by an unprivileged user. verify() defaults to auditing actual ownership.
"""
import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys


LOCK = Path(__file__).with_name("aux-lock.json")
LOCK_SHA256 = "9c2315be8afdd8c199f86b7613c8d85814bf4dc28a106ad5ff969a1c0492ede4"
MIGRATION = "jakh-r47-migration/"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _lock():
    data = LOCK.read_bytes()
    _check(_sha(data) == LOCK_SHA256, "Unexpected ancillary lock")
    return json.loads(data)


def _relative(name):
    path = PurePosixPath(name)
    _check(name and name == path.as_posix() and not path.is_absolute()
           and ".." not in path.parts and name != "." and "\n" not in name
           and "\r" not in name and "\0" not in name, "Invalid locked path")
    return path


def _local(repo, name):
    path = repo / _relative(name)
    _check(path.is_file() and path.resolve() == path, "Missing or linked input " + name)
    return path


def _transformer(repo, lock):
    source = _local(repo, "scripts/build_framework_fork.py")
    _check(_sha(source.read_bytes()) == lock["builder_sha256"], "Unexpected namespace transformer")
    spec = importlib.util.spec_from_file_location("_role_centre_fork", source)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module.transform_python


def _layout(name, data, rule):
    """Reproduce CPython 3.9 untokenize spacing on 38 R44/R45 source files."""
    _check(_sha(data) == rule["input_sha256"], "Unexpected continuation layout in " + name)
    result = bytearray(data)
    for offset in reversed(rule["delete_offsets"]):
        _check(result[offset:offset + 3] == b" " + bytes((92, 10)),
               "Expected one space before a line continuation in " + name)
        del result[offset]
    output = bytes(result)
    _check(_sha(output) == rule["output_sha256"] and len(output) == rule["bytes"],
           "Historical layout mismatch in " + name)
    _check(ast.dump(ast.parse(output)) == ast.dump(ast.parse(data)), "AST changed in " + name)
    return output


def _git_blob(batch, commit, name):
    batch.stdin.write((commit + ":" + name + "\n").encode())
    batch.stdin.flush()
    header = batch.stdout.readline().split()
    _check(len(header) == 3 and header[1] == b"blob",
           "Missing Git input (full history required) " + commit + ":" + name)
    size = int(header[2])
    data = batch.stdout.read(size)
    _check(len(data) == size and batch.stdout.read(1) == b"\n", "Truncated Git blob " + name)
    return data


def _metadata(path, mode):
    if os.geteuid() == 0:
        os.chown(path, 0, 0)
    path.chmod(int(mode, 8))


def verify(dest: Path, *, require_owner=True):
    """Audit paths, types, modes, owners, sizes and bytes, using the walker's row format."""
    lock = _lock()
    expected = set(lock["directories"]) | set(lock["files"])
    found = set()
    for name in lock["roots"]:
        root = dest / name
        _check(root.is_dir() and not root.is_symlink(), "Missing or linked tree " + name)
        found.add(name)
        found.update(path.relative_to(dest).as_posix() for path in root.rglob("*"))
    _check(found == expected, "Unexpected ancillary tree paths " + str(sorted(found ^ expected)[:5]))
    checksum = hashlib.sha256()
    total = 0
    for name in sorted(found):
        path = dest / name
        info = path.lstat()
        if require_owner:
            _check(info.st_uid == lock["uid"] and info.st_gid == lock["gid"], "Wrong owner " + name)
        mode = stat.S_IMODE(info.st_mode)
        if name in lock["files"]:
            wanted, size, digest = lock["files"][name][:3]
            _check(stat.S_ISREG(info.st_mode) and info.st_size == size
                   and _sha(path.read_bytes()) == digest, "Wrong file " + name)
            kind = "f"
            total += size
        else:
            _check(stat.S_ISDIR(info.st_mode), "Wrong directory " + name)
            kind, wanted, size, digest = "d", lock["directory_mode"], 0, ""
        _check(mode == int(wanted, 8), "Wrong mode " + name)
        row = ["/opt/" + name, kind, mode, lock["uid"], lock["gid"], size, digest, []]
        checksum.update(json.dumps(row, ensure_ascii=True, separators=(",", ":")).encode() + b"\n")
    _check(checksum.hexdigest() == lock["subset_sha256"], "Retained tree digest mismatch")
    return {"files": len(lock["files"]), "directories": len(lock["directories"]), "bytes": total,
            "subset_sha256": checksum.hexdigest(), "ownership_verified": require_owner}


def prepare(repo: Path, dest: Path):
    """Create exactly three new trees under dest. Existing sibling trees are left alone."""
    _check(sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 12),
           "The locked namespace transform requires CPython 3.12")
    repo = repo.resolve(strict=True)
    lock = _lock()
    transform = _transformer(repo, lock)
    dest.mkdir(exist_ok=True, parents=True)
    _check(dest.is_dir() and not dest.is_symlink(), "Expected a staging directory")
    for root in lock["roots"]:
        _check(not os.path.lexists(dest / root), "Refusing to replace " + root)
    for name in lock["directories"]:
        path = dest / _relative(name)
        path.mkdir()
        _metadata(path, lock["directory_mode"])
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1")
    command = ["git", "-C", str(repo), "cat-file", "--batch"]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env) as batch:
        for name, row in lock["files"].items():
            mode, size, digest, source, original, operation, raw_digest = row
            _relative(original)
            if source == "observed":
                data = _local(repo, lock["observed_root"] + original).read_bytes()
            else:
                data = _git_blob(batch, lock["commits"][source], original)
            _check(_sha(data) == (raw_digest or digest), "Source mismatch for " + name)
            if operation == "python":
                data = transform(data, original, lock["python_roots"])[0]
                rule = lock["layout"].get(name.removeprefix(MIGRATION))
                if rule:
                    data = _layout(name, data, rule)
            else:
                _check(operation == "copy", "Unknown source operation")
            _check(len(data) == size and _sha(data) == digest, "Output mismatch for " + name)
            path = dest / _relative(name)
            with path.open("xb") as stream:
                stream.write(data)
            _metadata(path, mode)
        batch.stdin.close()
        _check(batch.wait() == 0, "Git source read failed")
    return verify(dest, require_owner=os.geteuid() == 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("dest", type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare(args.repo, args.dest), sort_keys=True))
