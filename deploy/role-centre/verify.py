"""Check a freshly built local image. No contacts with a deployment or its storage."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'release'))
import flatten_image as flat

# Only allocated, file-backed ELF sections matter here. Compare image hashes
# separately, including the build ID and debug data, in the full filesystem walk.
NATIVE = b"""
import hashlib, json, pathlib, struct
base = pathlib.Path('/usr/local/lib/python3.12/site-packages')
for pattern in ('_ldap.*.so', 'psycopg2/_psycopg.*.so'):
    path, = base.glob(pattern)
    raw = path.read_bytes()
    if raw[:6] != b'\\x7fELF\\x02\\x01':
        raise ValueError('Expected little-endian ELF64')
    offset, = struct.unpack_from('<Q', raw, 40)
    stride, count, index = struct.unpack_from('<HHH', raw, 58)
    rows = [struct.unpack_from('<IIQQQQIIQQ', raw, offset + i * stride) for i in range(count)]
    def data(row):
        return raw[row[4]:row[4]+row[5]]
    names = data(rows[index])
    sections = {}
    for row in rows:
        name = names[row[0]:].split(b'\\0', 1)[0].decode()
        if row[2] & 2 and row[1] != 8 and name != '.note.gnu.build-id':
            sections[name] = hashlib.sha256(data(row)).hexdigest()
    print(json.dumps([path.name, hashlib.sha256(raw).hexdigest(), sections]))
"""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def hashed(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def validate_config(hashes, reference):
    require(all(hashes.get(k) == v for k, v in reference.items()), 'Runtime configuration differs')
    defaults = {k: False for k in ('AttachStdin', 'AttachStdout', 'AttachStderr', 'OpenStdin', 'StdinOnce', 'Tty')}
    defaults.update(Hostname='', Domainname='', Image='', Volumes=None, OnBuild=None)
    for k in hashes.keys() - reference.keys():
        require(k in defaults and hashes[k] == hashed(defaults[k]), 'Unexpected Docker configuration field ' + k)


def check_tree(rows, reference):
    subset = {k: v for k, v in rows.items() if k == '/opt' or k.startswith('/opt/')}
    require(len(subset) == reference['opt_paths'] and flat.manifest_digest(subset) == reference['opt_tree'],
            'Unexpected application content, ownership, modes, attributes or links')
    return len(subset)


def native_sections(raw, rows):
    sections = {}
    for line in raw.splitlines():
        name, digest, values = json.loads(line)
        match, = [v for k, v in rows.items() if k.endswith('/' + name)]
        require(match[5] == digest and name not in sections, 'Unbound or duplicate extension')
        sections[name] = values
    return sections


def verify(image, live=None, differences=None):
    require(re.fullmatch('sha256:[0-9a-f]{64}', image), 'Use the immutable local image ID')
    reference = json.loads((HERE / 'live-reference.json').read_bytes())
    require(image != reference['image'], 'Refuse the retained live identity')
    info, = json.loads(subprocess.check_output(['docker', 'image', 'inspect', image]))
    arch = info['Architecture']
    require(info['Id'] == image and info['Os'] == 'linux' and arch in ('amd64', 'arm64')
            and len(info['RootFS']['Layers']) == 1, 'Unexpected image, architecture or layer count')
    validate_config({k: hashed(v) for k, v in info['Config'].items()}, reference['config'])
    args = flat.walker_args(image)
    args[3:3] = ['--pull', 'never', '--platform', 'linux/' + arch]
    def probe(program):
        return subprocess.check_output(args, input=program, timeout=1800)
    rows, times, summary = flat.parse_manifest(probe(flat.WALKER.encode()))
    count = check_tree(rows, reference)
    if arch == 'amd64':
        require(native_sections(probe(NATIVE), rows) == reference['native'], 'Native section mismatch')
    report = dict(image=image, architecture=arch, paths=len(rows), opt_verified=count,
                  digest=flat.manifest_digest(rows), configuration_verified=True,
                  native_amd64_verified=arch == 'amd64', skipped_mounts=summary['skipped'])
    if live:
        with gzip.open(live, 'rb') as stream:
            data = stream.read(160000001)
        require(len(data) < 160000001, 'Reference too large')
        old, old_times, old_summary = flat.parse_manifest(data)
        require(flat.manifest_digest(old) == reference['live_tree'], 'Unrecognized reference')
        delta = flat.compare_manifests(old, rows)
        report.update(differing_paths=len(delta), same_skipped_mounts=summary['skipped'] == old_summary['skipped'],
                      mtime_only=sum(old[k] == rows[k] and old_times[k] != times[k] for k in old.keys() & rows.keys()))
        if differences:
            with differences.open('x') as output:
                for name in delta:
                    if name not in old or name not in rows:
                        fields = ['added' if name in rows else 'missing']
                    else:
                        fields = [field for field, x, y in zip(
                            ('type', 'mode', 'uid', 'gid', 'size', 'content_or_target', 'xattrs'),
                            old[name], rows[name]) if x != y]
                    output.write(json.dumps([name, fields]) + '\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', required=True)
    parser.add_argument('--live', type=Path, help='Owner-supplied original .jsonl.gz walker file')
    parser.add_argument('--differences', type=Path, help='New output file listing paths and differing fields')
    args = parser.parse_args()
    if bool(args.live) != bool(args.differences):
        parser.error('Supply --live and --differences together')
    result = verify(args.image, args.live, args.differences)
    print(json.dumps(result, indent=2))
    if result.get('differing_paths'):
        sys.exit(2)  # Explicit review required. Never turn a nonempty comparison into a parity claim.
