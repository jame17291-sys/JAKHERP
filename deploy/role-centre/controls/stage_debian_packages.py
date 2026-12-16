#!/usr/bin/env python3
"""Stage checksum-locked Debian packages. No package is unpacked or installed.

Keep the two reviewed lock files next to this script. Use --offline with a
flat --cache of .deb files, or repeat on an already populated output tree.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import urllib.error
import urllib.request
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
LOCKS = {
    "runtime": ("debian-live.lock.json", 22,
                "bc2782bf27160bface8d8438128b757f0d0d27494c81bb1d43de21c1d21495ed"),
    "builder": ("debian-builder.lock.json", 1,
                "bb540fe897da029cb60118355db911d485dbdd1839976d5c9d2a36e2c150e7f4"),
}


def required(condition, message):
    if not condition:
        raise ValueError(message)


def read_lock(stage, arch):
    filename, count, sha256 = LOCKS[stage]
    raw = (HERE / filename).read_bytes()
    required(hashlib.sha256(raw).hexdigest() == sha256, f"Lock checksum differs: {filename}")
    lock = json.loads(raw)
    items = lock["packages"][arch]
    required(len(items) == count, f"Unexpected package count in {filename}")
    for name, item in items.items():
        required(item["architecture"] in (arch, "all") and item["name"] == name,
                 f"Wrong package identity for {name}")
        required(Path(item["filename"]).name == item["filename"]
                 and item["filename"].endswith(".deb")
                 and item["url"].startswith("https://snapshot.debian.org/archive/")
                 and item["url"].endswith("/" + item["filename"]), f"Invalid location for {name}")
    return items


def inspect_bytes(stream, item, destination=None):
    digest = hashlib.sha256()
    size = 0
    while True:
        chunk = stream.read(1024 * 1024)
        if not chunk:
            break
        size += len(chunk)
        required(size <= item["bytes"], f"Oversized package: {item['filename']}")
        digest.update(chunk)
        if destination is not None:
            destination.write(chunk)
    required(size == item["bytes"] and digest.hexdigest() == item["sha256"],
             f"Package size or SHA-256 differs: {item['filename']}")


def local_stream(path):
    required(stat.S_ISREG(path.lstat().st_mode), f"Expected a regular file: {path}")
    return path.open("rb")


class DebianRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        required(target.scheme == "https" and target.netloc == "snapshot.debian.org",
                 "Redirect outside the Debian snapshot archive")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def stage_file(folder, item, cache, offline):
    name = item["filename"]
    final = folder / name
    if final.is_symlink() or final.exists():
        with local_stream(final) as src:
            inspect_bytes(src, item)
        return "already_present"
    stored = cache / name if cache else None
    if stored and (stored.is_symlink() or stored.exists()):
        stream = local_stream(stored)
        source = "cache"
    else:
        required(not offline, f"Missing offline package: {name}")
        stream = urllib.request.build_opener(DebianRedirect).open(item["url"], timeout=120)
        source = "download"
    with stream as src:
        if source == "download":
            required(src.status == 200, f"Unexpected HTTP response for {name}")
        # Publish only bytes that passed the complete check. Never overwrite an existing entry.
        with tempfile.NamedTemporaryFile(dir=folder, prefix=".partial-") as tmp:
            inspect_bytes(src, item, tmp)
            tmp.flush()
            os.fchmod(tmp.fileno(), 0o644)
            os.link(tmp.name, final)
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--arch", required=True, choices=("amd64", "arm64"))
    parser.add_argument("--cache", type=Path, help="Flat directory of previously downloaded packages")
    parser.add_argument("--offline", action="store_true", help="Refuse all downloads")
    args = parser.parse_args()
    selected = {stage: read_lock(stage, args.arch) for stage in LOCKS}
    required(selected["runtime"]["libpq5"]["version"] == selected["builder"]["libpq-dev"]["version"],
             "PostgreSQL headers and runtime do not match")
    counts = {"cache": 0, "already_present": 0, "download": 0}
    for stage, items in selected.items():
        folder = args.output / stage / args.arch
        for part in (args.output, folder.parent, folder):
            required(not part.is_symlink(), f"Symlink in output: {part}")
        folder.mkdir(parents=True, exist_ok=True)
        names = {p["filename"] for p in items.values()}
        required(len(names) == len(items), f"Duplicate file in {stage} lock")
        required(all(path.name in names for path in folder.iterdir()),
                 f"Unexpected files in {folder}. Use a dedicated package directory.")
        for item in items.values():
            counts[stage_file(folder, item, args.cache, args.offline)] += 1
        required({p.name for p in folder.iterdir()} == names, f"Staging set differs in {folder}")
    print(json.dumps({"architecture": args.arch, "runtime": len(selected["runtime"]),
                      "builder": len(selected["builder"]), **counts}, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, urllib.error.URLError) as error:
        sys.exit(f"Debian package staging refused: {error}")
