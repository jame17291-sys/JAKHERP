"""A one-layer copy of a Docker image: the same files and the same image configuration.

Every public JAKH ERP release since R19 was built FROM the previous live image. Live R40 has
465 layers; ``compact_overlay.py`` refuses results above 470 and hosted builds fail near 485
(the overlay mount option limit). R41 (``update_public_flat_base.py``) replaces R40's image
by the copy this module makes:

1. ``docker image save`` writes the parent image (its configuration and every layer) to a
   private file. Nothing is mounted, started or changed.
2. ``merge`` checks the configuration against its own digest and every layer against the
   configuration's ``rootfs.diff_ids``, then merges the layers from the top down by the OCI
   layer rules: a higher entry wins; ``.wh.<name>`` removes that path from the layers below;
   ``.wh..wh..opq`` hides the lower content of its directory; a file, link or device hides
   everything below its own path. Each kept entry is copied as its exact tar bytes (headers,
   PAX records such as extended attributes and sub-second times, and data), so nothing is
   re-encoded. A hard link whose target a higher layer replaced becomes an ordinary copy of
   the content it had, exactly what Docker showed for it.
3. ``load`` streams a one-layer docker-archive (``manifest.json``, the parent's configuration
   with only ``rootfs`` and ``history`` replaced, the merged layer) into ``docker load``.

``prove`` is independent of the merge. ``WALKER`` runs in a throwaway container of each image
(no network, read-only, no capabilities except reading) and lists every path Docker shows:
type, mode, owner, size, SHA-256, link target, device numbers and extended attributes. The copy
is accepted only when both lists are identical, the image configuration Docker reports
(entrypoint, command, environment, user, working directory, ports, volumes, labels, health check,
stop signal, shell ...) is identical and the copy has exactly one layer.
"""
import gzip
import hashlib
import io
import json
import os
import shutil
import subprocess
import tarfile
import threading
import time
import zlib

BLOCK = 512
CHUNK = 1 << 20
GZIP_MAGIC = b'\x1f\x8b'
ZSTD_MAGIC = b'\x28\xb5\x2f\xfd'
WHITEOUT = '.wh.'
OPAQUE = '.wh..wh..opq'
METADATA = '.wh..wh.'  # aufs bookkeeping (.wh..wh.plnk, .wh..wh.aufs): never image content
KEPT_TYPES = frozenset((tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.LNKTYPE, tarfile.SYMTYPE, tarfile.CHRTYPE,
                        tarfile.BLKTYPE, tarfile.DIRTYPE, tarfile.FIFOTYPE))
CONFIGURATION_FIELDS = ('Config', 'Architecture', 'Os', 'OsVersion', 'Variant', 'Author')
HISTORY = 'jakh flatten_image: one layer with exactly the files of %s'


class Refused(RuntimeError):
    """The copy cannot be made or proved exactly; nothing has been changed."""


def normal(name):
    """A layer member name as a path below the image root ('' is the root itself)."""
    path = name
    while path.startswith('./'):
        path = path[2:]
    path = path.strip('/')
    if path in ('', '.'):
        return ''
    if any(part in ('', '.', '..') for part in path.split('/')):
        raise Refused('Layer member is not an exact path: %r' % name)
    return path


def blocks(size):
    return (size + BLOCK - 1) // BLOCK * BLOCK


def sha256_hex(name):
    """The digest a saved blob is named by ('blobs/sha256/<hex>' or '<hex>.json')."""
    value = name.rsplit('/', 1)[-1]
    if value.endswith('.json'):
        value = value[:-5]
    if len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
        raise Refused('Saved configuration is not named by its digest: %r' % name)
    return value


def read_save(archive):
    """(configuration bytes, [layer members]) of the only image in a ``docker image save`` file."""
    members = {}
    for member in archive.getmembers():
        members[normal(member.name)] = member

    def blob(name):
        member = members.get(normal(name))
        if member is None or not member.isfile():
            raise Refused('The saved image is missing ' + name)
        return member

    def read(name, limit=64 << 20):
        member = blob(name)
        if member.size > limit:
            raise Refused('Saved metadata is unexpectedly large: ' + name)
        return archive.extractfile(member).read()

    if 'manifest.json' in members:
        manifest = json.loads(read('manifest.json'))
        if not isinstance(manifest, list) or len(manifest) != 1:
            raise Refused('Exactly one saved image expected')
        config_name, layer_names = manifest[0]['Config'], list(manifest[0]['Layers'])
    else:
        found = []

        def path(digest):
            algorithm, _, value = digest.partition(':')
            if algorithm != 'sha256':
                raise Refused('Unsupported digest ' + digest)
            return 'blobs/sha256/' + value

        def visit(descriptor, depth=0):
            name = path(descriptor['digest'])
            platform = descriptor.get('platform') or {}
            if ((descriptor.get('annotations') or {}).get('vnd.docker.reference.type') == 'attestation-manifest'
                    or platform.get('os') == 'unknown'):
                return  # BuildKit provenance, not an image
            if depth > 4 or normal(name) not in members:
                return
            body = json.loads(read(name))
            if 'manifests' in body:
                for child in body['manifests']:
                    visit(child, depth + 1)
            elif 'config' in body and 'layers' in body:
                names = [path(body['config']['digest'])] + [path(layer['digest']) for layer in body['layers']]
                if all(normal(n) in members for n in names):
                    found.append(names)
        for descriptor in json.loads(read('index.json')).get('manifests', []):
            visit(descriptor)
        if len(found) != 1:
            raise Refused('Exactly one complete saved image expected')
        config_name, layer_names = found[0][0], found[0][1:]
    config = read(config_name)
    if hashlib.sha256(config).hexdigest() != sha256_hex(config_name):
        raise Refused('Saved image configuration differs from its digest')
    return config, [blob(name) for name in layer_names]


def open_layer(archive, member, diff_id, work, index):
    """A seekable uncompressed copy of one saved layer, checked against its diff_id.

    Returns (stream, temporary path or None). Uncompressed layers are read in place."""
    raw = archive.extractfile(member)
    head = raw.read(4)
    raw.seek(0)
    digest = hashlib.sha256()
    temporary = None
    if head[:2] == GZIP_MAGIC or head == ZSTD_MAGIC:
        temporary = work / ('layer-%04d.tar' % index)
        if head[:2] == GZIP_MAGIC:
            try:
                with gzip.GzipFile(fileobj=raw) as source, temporary.open('xb') as target:
                    for chunk in iter(lambda: source.read(CHUNK), b''):
                        target.write(chunk)
            except (OSError, EOFError, zlib.error):
                temporary.unlink()
                raise Refused('Saved layer %d differs from the image configuration (unreadable)' % (index + 1))
        else:
            zstd = shutil.which('zstd')
            if not zstd:
                raise Refused('A zstd-compressed layer needs the zstd program on this host')
            compressed = work / ('layer-%04d.tar.zst' % index)
            with compressed.open('xb') as target:
                shutil.copyfileobj(raw, target, CHUNK)
            try:
                subprocess.run([zstd, '-dqf', '-o', str(temporary), str(compressed)], check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            finally:
                compressed.unlink()
        stream = temporary.open('rb')
    else:
        stream = raw
    for chunk in iter(lambda: stream.read(CHUNK), b''):
        digest.update(chunk)
    stream.seek(0)
    if 'sha256:' + digest.hexdigest() != diff_id:
        stream.close()
        if temporary is not None:
            temporary.unlink()
        raise Refused('Saved layer %d differs from the image configuration' % (index + 1))
    return stream, temporary


class Digesting:
    """Write-through file wrapper that knows the SHA-256 and size of what was written."""

    def __init__(self, stream):
        self.stream, self.hash, self.size = stream, hashlib.sha256(), 0

    def write(self, data):
        self.stream.write(data)
        self.hash.update(data)
        self.size += len(data)


class Merge:
    """Top-down merge state: what the layers above have already settled or hidden."""

    def __init__(self, out, progress=None):
        self.out, self.progress = out, progress
        self.decided = set()  # paths a higher layer already provides (its entry wins)
        self.hidden = set()   # paths a higher layer removed or replaced by a non-directory (and all below)
        self.opaque = set()   # directories whose lower content a higher layer hid ('' is the root)
        self.counts = dict.fromkeys(('entries', 'directories', 'files', 'symlinks', 'hardlinks_kept',
                                     'hardlinks_copied', 'devices_and_fifos', 'shadowed', 'whiteouts',
                                     'opaque_directories', 'root_entries', 'aufs_metadata'), 0)
        self.reported = time.monotonic()

    def covered(self, path):
        if path in self.hidden:
            return True
        if '' in self.opaque:
            return True
        parts = path.split('/')
        for end in range(1, len(parts)):
            parent = '/'.join(parts[:end])
            if parent in self.hidden or parent in self.opaque:
                return True
        return False

    def copy(self, stream, start, length):
        stream.seek(start)
        while length:
            chunk = stream.read(min(CHUNK, length))
            if not chunk:
                raise Refused('A saved layer ended early')
            self.out.write(chunk)
            length -= len(chunk)

    def raw(self, stream, member):
        """The member exactly as stored: extended headers, header, data and padding."""
        end = member.offset_data + (blocks(member.size) if member.isreg() else 0)
        self.copy(stream, member.offset, end - member.offset)

    def materialize(self, stream, link, source):
        """A hard link whose target was replaced above: an ordinary file with the content it had."""
        info = tarfile.TarInfo(link.name)
        for field in ('mode', 'uid', 'gid', 'size', 'mtime', 'uname', 'gname'):
            setattr(info, field, getattr(source, field))
        info.type = tarfile.REGTYPE
        info.pax_headers = {k: v for k, v in source.pax_headers.items() if k not in ('path', 'linkpath', 'size')}
        self.out.write(info.tobuf(tarfile.PAX_FORMAT, 'utf-8', 'surrogateescape'))
        self.copy(stream, source.offset_data, blocks(source.size))

    def layer(self, stream):
        whiteouts, opaques, replaced, here, emitted = [], [], [], {}, set()
        with tarfile.open(fileobj=stream, mode='r:') as tar:
            for member in tar:
                if self.progress and time.monotonic() - self.reported > 20:
                    self.reported = time.monotonic()
                    self.progress('operation running (merging, %d entries kept)' % self.counts['entries'])
                path = normal(member.name)
                if not path:
                    self.counts['root_entries'] += 1  # the image root belongs to the container, not a layer
                    continue
                parent, _, base = path.rpartition('/')
                if any(part.startswith(METADATA) for part in path.split('/')):
                    if base == OPAQUE and not any(part.startswith(METADATA) for part in parent.split('/')):
                        opaques.append(parent)
                    else:
                        self.counts['aufs_metadata'] += 1
                    continue
                if base.startswith(WHITEOUT):
                    name = base[len(WHITEOUT):]
                    if not name:
                        raise Refused('Empty whiteout in a saved layer')
                    whiteouts.append(parent + '/' + name if parent else name)
                    continue
                if path in here:
                    raise Refused('A saved layer lists %r twice' % path)
                if member.type not in KEPT_TYPES or member.issparse():
                    raise Refused('Unsupported layer entry type for %r' % path)
                here[path] = member
                if not member.isdir():
                    replaced.append(path)
                if path in self.decided or self.covered(path):
                    self.counts['shadowed'] += 1
                    continue
                if member.islnk():
                    direct = target = normal(member.linkname)
                    source = here.get(target)
                    for _ in range(8):
                        if source is None or not source.islnk():
                            break
                        target = normal(source.linkname)
                        source = here.get(target)
                    if source is None or not source.isreg():
                        raise Refused('Hard link %r points outside its layer' % path)
                    if direct == target and target in emitted:
                        # Its target is kept from this same layer, earlier in the output.
                        self.raw(stream, member)
                        self.counts['hardlinks_kept'] += 1
                    else:
                        self.materialize(stream, member, source)
                        self.counts['hardlinks_copied'] += 1
                else:
                    self.raw(stream, member)
                    kind = ('directories' if member.isdir() else 'files' if member.isreg()
                            else 'symlinks' if member.issym() else 'devices_and_fifos')
                    self.counts[kind] += 1
                emitted.add(path)
                self.counts['entries'] += 1
            if tar.pax_headers:
                raise Refused('A saved layer has a global extended header')
        # Removals and replacements apply to the layers below this one only.
        self.decided.update(here)
        self.hidden.update(whiteouts)
        self.hidden.update(replaced)
        self.opaque.update(opaques)
        self.counts['whiteouts'] += len(whiteouts)
        self.counts['opaque_directories'] += len(opaques)


def merge(save_path, layer_path, work, *, progress=None, free_check=None):
    """Merge the saved image's layers into ``layer_path`` (an uncompressed tar).

    Returns the parent configuration bytes, the new layer's diff_id and size, and counts."""
    with tarfile.open(save_path, 'r:') as archive:
        config_bytes, layers = read_save(archive)
        config = json.loads(config_bytes)
        rootfs = config.get('rootfs') or {}
        diff_ids = rootfs.get('diff_ids') or []
        if rootfs.get('type') != 'layers' or not layers or len(diff_ids) != len(layers):
            raise Refused('Saved image layers differ from its configuration')
        with layer_path.open('xb') as target:
            out = Digesting(target)
            state = Merge(out, progress)
            for index in reversed(range(len(layers))):
                stream, temporary = open_layer(archive, layers[index], diff_ids[index], work, index)
                try:
                    state.layer(stream)
                finally:
                    stream.close()
                    if temporary is not None:
                        temporary.unlink()
                if free_check is not None:
                    free_check('merge')
            out.write(b'\0' * (2 * BLOCK))
            target.flush()
            os.fsync(target.fileno())
    return {'parent_config': config_bytes, 'parent_layers': len(layers), 'diff_id': 'sha256:' + out.hash.hexdigest(),
            'layer_bytes': out.size, **state.counts}


def flat_config(parent_config, diff_id, parent_image):
    """The parent's configuration with only ``rootfs`` and ``history`` replaced."""
    config = json.loads(parent_config)
    history = {'created_by': HISTORY % parent_image, 'comment': 'jakh-flat-base'}
    if config.get('created'):
        history['created'] = config['created']
    config['rootfs'] = {'type': 'layers', 'diff_ids': [diff_id]}
    config['history'] = [history]
    return json.dumps(config, sort_keys=True, separators=(',', ':')).encode()


def same_configuration(parent_config, config):
    def strip(raw):
        value = json.loads(raw)
        value.pop('rootfs', None)
        value.pop('history', None)
        return value
    return strip(parent_config) == strip(config)


def write_archive(stream, config, diff_id, layer_path, tag):
    """A one-layer docker-archive (the format ``docker load`` reads) written as a stream."""
    config_name = hashlib.sha256(config).hexdigest() + '.json'
    layer_name = diff_id.split(':', 1)[1] + '/layer.tar'
    manifest = json.dumps([{'Config': config_name, 'RepoTags': [tag], 'Layers': [layer_name]}]).encode()
    with tarfile.open(fileobj=stream, mode='w|', format=tarfile.PAX_FORMAT) as archive:
        for name, data in (('manifest.json', manifest), (config_name, config)):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(data), 0o644, 0
            archive.addfile(info, io.BytesIO(data))
        info = tarfile.TarInfo(layer_name)
        info.size, info.mode, info.mtime = layer_path.stat().st_size, 0o644, 0
        with layer_path.open('rb') as layer:
            archive.addfile(info, layer)


def load(layer_path, config, diff_id, tag, log_path, *, command=('docker', 'load'), timeout=1800, progress=None):
    """Stream the one-layer archive into ``docker load`` (no second copy on disk)."""
    with log_path.open('xb') as log:
        os.chmod(log_path, 0o600)
        process = subprocess.Popen(list(command), stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT)
        deadline = threading.Timer(timeout, process.kill)
        deadline.start()
        done = threading.Event()
        started = time.monotonic()

        def heartbeat():
            while not done.wait(20):
                if progress:
                    progress('operation running (loading the one-layer image %ds)' % (time.monotonic() - started))
        threading.Thread(target=heartbeat, daemon=True).start()
        try:
            try:
                write_archive(process.stdin, config, diff_id, layer_path, tag)
                process.stdin.close()
            except BrokenPipeError:
                pass
            if process.wait() != 0:
                raise Refused('docker load refused the one-layer image; private diagnostic: ' + str(log_path))
        finally:
            done.set()
            deadline.cancel()
            if process.poll() is None:
                process.kill()
                process.wait()


def configuration(info):
    """What Docker reports as an image's configuration (everything but its layers and history)."""
    return {field: info.get(field) for field in CONFIGURATION_FIELDS}


# Runs inside a throwaway container of each image: ``python -I -B -`` with this program on stdin.
WALKER = r'''
import hashlib, json, os, stat, sys
ROOT = '/'
MOUNTINFO = '/proc/self/mountinfo'
VIRTUAL = {'proc', 'sysfs', 'devpts', 'mqueue', 'tmpfs', 'devtmpfs', 'cgroup', 'cgroup2', 'securityfs', 'debugfs',
           'tracefs', 'configfs', 'fusectl', 'pstore', 'bpf', 'hugetlbfs', 'binfmt_misc', 'autofs', 'nsfs'}
RUNTIME = {'/etc/hosts', '/etc/hostname', '/etc/resolv.conf'}  # written by Docker for each container
OVERLAY = ('trusted.overlay.', 'user.overlay.')
def unescape(text):
    return text.replace('\\040', ' ').replace('\\011', '\t').replace('\\012', '\n').replace('\\134', '\\')
skipped = {}
for line in open(MOUNTINFO, encoding='utf-8', errors='surrogateescape'):
    left, _, right = line.partition(' - ')
    point, fstype = unescape(left.split()[4]), right.split()[0]
    if point != '/' and (fstype in VIRTUAL or point in RUNTIME):
        skipped[point] = fstype
def real(path):
    return ROOT.rstrip('/') + path if path != '/' else ROOT
def attributes(full):
    if not hasattr(os, 'listxattr'):
        return []
    try:
        names = os.listxattr(full, follow_symlinks=False)
    except OSError:
        return []
    found = []
    for name in sorted(names):
        if name.startswith(OVERLAY):
            continue
        try:
            found.append([name, hashlib.sha256(os.getxattr(full, name, follow_symlinks=False)).hexdigest()])
        except OSError as error:
            found.append([name, 'error:%d' % error.errno])
    return found
out = sys.stdout
errors = 0
rows = 0
stack = ['/']
while stack:
    path = stack.pop()
    full = real(path)
    if path in skipped:
        continue
    info = os.lstat(full)
    mode = info.st_mode
    size, detail = 0, ''
    if stat.S_ISDIR(mode):
        kind = 'd'
        try:
            names = sorted(os.listdir(full), reverse=True)
        except OSError as error:
            names, detail, errors = [], 'error:%d' % error.errno, errors + 1
        stack.extend((path.rstrip('/') + '/' + name) for name in names)
    elif stat.S_ISREG(mode):
        kind, size, digest = 'f', info.st_size, hashlib.sha256()
        try:
            with open(full, 'rb') as stream:
                for chunk in iter(lambda: stream.read(1 << 20), b''):
                    digest.update(chunk)
            detail = digest.hexdigest()
        except OSError as error:
            detail, errors = 'error:%d' % error.errno, errors + 1
    elif stat.S_ISLNK(mode):
        kind, detail = 'l', os.readlink(full)
    elif stat.S_ISCHR(mode) or stat.S_ISBLK(mode):
        kind, detail = ('c' if stat.S_ISCHR(mode) else 'b'), '%d,%d' % (os.major(info.st_rdev), os.minor(info.st_rdev))
    elif stat.S_ISFIFO(mode):
        kind = 'p'
    elif stat.S_ISSOCK(mode):
        kind = 's'
    else:
        kind = '?'
    out.write(json.dumps([path, kind, stat.S_IMODE(mode), info.st_uid, info.st_gid, size, detail,
                          attributes(full), info.st_mtime_ns], ensure_ascii=True, separators=(',', ':')) + '\n')
    rows += 1
out.write('JAKH_FLAT_MANIFEST_END ' + json.dumps({'rows': rows, 'errors': errors, 'skipped': skipped}, sort_keys=True) + '\n')
out.flush()
'''


def walker_args(image):
    """A throwaway container that can read every file and change nothing."""
    return ['docker', 'run', '--rm', '-i', '--network', 'none', '--read-only', '--user', '0:0',
            '--cap-drop', 'ALL', '--cap-add', 'DAC_READ_SEARCH', '--security-opt', 'no-new-privileges',
            '--memory', '1g', '--pids-limit', '64', '--entrypoint', 'python', image, '-I', '-B', '-']


def parse_manifest(raw):
    """{path: (type, mode, uid, gid, size, content/target/device, xattrs)}, {path: mtime_ns}, summary."""
    rows, times, summary = {}, {}, None
    for line in raw.decode('utf-8', errors='surrogateescape').splitlines():
        if line.startswith('JAKH_FLAT_MANIFEST_END '):
            summary = json.loads(line.split(' ', 1)[1])
            continue
        if not line.startswith('['):
            continue
        path, kind, mode, uid, gid, size, detail, xattrs, mtime = json.loads(line)
        rows[path] = (kind, mode, uid, gid, size, detail, tuple(tuple(x) for x in xattrs))
        times[path] = mtime
    if summary is None or summary['rows'] != len(rows):
        raise Refused('Incomplete file list from an image')
    if summary['errors']:
        raise Refused('%d paths could not be read in an image' % summary['errors'])
    return rows, times, summary


def compare_manifests(parent, copy):
    """Paths whose type, mode, owner, size, content, link target, device or attributes differ."""
    return sorted(path for path in set(parent) | set(copy) if parent.get(path) != copy.get(path))


def manifest_digest(rows):
    digest = hashlib.sha256()
    for path in sorted(rows):
        digest.update(json.dumps([path, *rows[path]], ensure_ascii=True, separators=(',', ':')).encode() + b'\n')
    return digest.hexdigest()


def prove(run, parent, image, diff_id, *, report=None):
    """Docker's own view of both images must agree (``run(args, input=None, timeout=...)`` -> bytes).

    Returns the evidence; ``report(name, value)`` receives the private file lists."""
    old = json.loads(run(['docker', 'image', 'inspect', parent]))[0]
    new = json.loads(run(['docker', 'image', 'inspect', image]))[0]
    layers = (new.get('RootFS') or {}).get('Layers') or []
    if layers != [diff_id]:
        raise Refused('The copy does not have exactly the one merged layer')
    if configuration(old) != configuration(new):
        raise Refused('The copy\'s image configuration differs from the parent\'s')
    lists = {}
    for name, reference in (('parent', parent), ('copy', image)):
        lists[name] = parse_manifest(run(walker_args(reference), input=WALKER.encode(), timeout=1800))
    (parent_rows, parent_times, parent_summary), (copy_rows, copy_times, copy_summary) = lists['parent'], lists['copy']
    differences = compare_manifests(parent_rows, copy_rows)
    if report is not None:
        report('copy-manifest', copy_rows)
    if parent_summary['skipped'] != copy_summary['skipped']:
        raise Refused('The copy is mounted differently from the parent')
    if differences:
        if report is not None:
            report('differences', [[path, parent_rows.get(path), copy_rows.get(path)] for path in differences[:200]])
        raise Refused('%d paths differ between the parent and the copy' % len(differences))
    return {'parent_image': parent, 'image': image, 'layers': len(layers), 'diff_id': diff_id,
            'parent_layers': len((old.get('RootFS') or {}).get('Layers') or []),
            'configuration_identical': True, 'configuration_fields': list(CONFIGURATION_FIELDS),
            'paths_compared': len(copy_rows), 'files_identical': True,
            'file_list_sha256': manifest_digest(copy_rows),
            'regular_files': sum(1 for row in copy_rows.values() if row[0] == 'f'),
            'file_bytes': sum(row[4] for row in copy_rows.values() if row[0] == 'f'),
            'modification_times_differing': sum(1 for path in copy_times if copy_times[path] != parent_times.get(path)),
            'not_compared_container_mounts': copy_summary['skipped']}
