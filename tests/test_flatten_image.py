"""The one-layer copy keeps exactly what Docker shows for the layered image.

``flatten_image.merge`` works top-down and copies tar bytes. These tests build saved images
(legacy and OCI layouts, plain and gzip layers) and compare the merge with an independent
bottom-up application of the same layers, on named cases and on randomized layer stacks.
They also run the in-container file walker on local trees and check the archive Docker loads.
"""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import random
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
import flatten_image as F  # noqa: E402

PARENT = 'sha256:' + '0' * 64


def entry(path, kind='f', data=b'', mode=None, uid=0, gid=0, link='', mtime=1_700_000_000, pax=None, device=(0, 0)):
    info = tarfile.TarInfo(path + ('/' if kind == 'd' else ''))
    info.type = {'f': tarfile.REGTYPE, 'd': tarfile.DIRTYPE, 'l': tarfile.SYMTYPE, 'h': tarfile.LNKTYPE,
                 'c': tarfile.CHRTYPE, 'p': tarfile.FIFOTYPE}[kind]
    info.mode = mode if mode is not None else (0o755 if kind == 'd' else 0o644)
    info.uid, info.gid, info.mtime, info.linkname = uid, gid, mtime, link
    info.devmajor, info.devminor = device
    info.pax_headers = dict(pax or {})
    if kind == 'f':
        info.size = len(data)
    return info, (data if kind == 'f' else None)


def layer_bytes(entries):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w', format=tarfile.PAX_FORMAT) as tar:
        for info, data in entries:
            tar.addfile(info, io.BytesIO(data) if data is not None else None)
    return out.getvalue()


def save(path, layers, *, layout='legacy', compress=(), config_extra=None, tamper=None):
    """A ``docker image save`` file with the given layers (lists of entries)."""
    raws = [layer_bytes(layer) for layer in layers]
    diff_ids = ['sha256:' + hashlib.sha256(raw).hexdigest() for raw in raws]
    blobs = [gzip.compress(raw, mtime=0) if index in compress else raw for index, raw in enumerate(raws)]
    if tamper is not None:
        middle = len(blobs[tamper]) // 2
        blobs[tamper] = blobs[tamper][:middle] + bytes([blobs[tamper][middle] ^ 1]) + blobs[tamper][middle + 1:]
    config = {'architecture': 'amd64', 'os': 'linux', 'created': '2026-11-15T00:00:00Z',
              'config': {'Entrypoint': ['python'], 'Cmd': ['-V'], 'Env': ['PATH=/usr/bin', 'LANG=C.UTF-8'],
                         'User': '101:101', 'WorkingDir': '/opt/jakh', 'ExposedPorts': {'8069/tcp': {}},
                         'Volumes': {'/var/lib/jakh-odoo': {}}, 'Labels': {'jakh.ci': 'flatten'},
                         'Healthcheck': {'Test': ['CMD', 'true']}, 'StopSignal': 'SIGINT'},
              'rootfs': {'type': 'layers', 'diff_ids': diff_ids},
              'history': [{'created_by': 'layer %d' % i} for i in range(len(layers))], **(config_extra or {})}
    config_raw = json.dumps(config).encode()
    config_hex = hashlib.sha256(config_raw).hexdigest()
    files = {}
    if layout == 'legacy':
        names = []
        for blob in blobs:
            name = hashlib.sha256(blob).hexdigest() + '/layer.tar'
            files[name], _ = blob, names.append(name)
        files[config_hex + '.json'] = config_raw
        files['manifest.json'] = json.dumps([{'Config': config_hex + '.json', 'RepoTags': None, 'Layers': names}]).encode()
    else:
        for blob in blobs:
            files['blobs/sha256/' + hashlib.sha256(blob).hexdigest()] = blob
        files['blobs/sha256/' + config_hex] = config_raw
        manifest = json.dumps({'schemaVersion': 2, 'config': {'digest': 'sha256:' + config_hex},
                               'layers': [{'digest': 'sha256:' + hashlib.sha256(b).hexdigest()} for b in blobs]}).encode()
        files['blobs/sha256/' + hashlib.sha256(manifest).hexdigest()] = manifest
        # BuildKit's provenance attestation: a complete manifest in the file that is not an image.
        statement = b'{"_type":"https://in-toto.io/Statement/v0.1"}'
        files['blobs/sha256/' + hashlib.sha256(statement).hexdigest()] = statement
        attestation = json.dumps({'schemaVersion': 2, 'config': {'digest': 'sha256:' + config_hex},
                                  'layers': [{'digest': 'sha256:' + hashlib.sha256(statement).hexdigest()}]}).encode()
        files['blobs/sha256/' + hashlib.sha256(attestation).hexdigest()] = attestation
        index = json.dumps({'manifests': [
            {'digest': 'sha256:' + hashlib.sha256(manifest).hexdigest(), 'platform': {'os': 'linux', 'architecture': 'amd64'}},
            {'digest': 'sha256:' + hashlib.sha256(attestation).hexdigest(), 'platform': {'os': 'unknown', 'architecture': 'unknown'},
             'annotations': {'vnd.docker.reference.type': 'attestation-manifest'}}]}).encode()
        files['blobs/sha256/' + hashlib.sha256(index).hexdigest()] = index
        # The top-level index names that image index and a second platform whose blobs are not in the file.
        files['index.json'] = json.dumps({'manifests': [
            {'digest': 'sha256:' + hashlib.sha256(index).hexdigest()}, {'digest': 'sha256:' + 'e' * 64}]}).encode()
        files['oci-layout'] = b'{"imageLayoutVersion":"1.0.0"}'
    with tarfile.open(path, 'w') as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return config_raw


def read_layer(path):
    """{path: (kind, mode, uid, gid, content or link, pax)} of a merged layer, hard links resolved."""
    result, links = {}, {}
    with tarfile.open(path) as tar:
        seen = []
        for member in tar:
            name = F.normal(member.name)
            seen.append(name)
            if member.islnk():
                target = F.normal(member.linkname)
                assert target in seen, 'hard link before its target'
                links[name] = target
                continue
            kind = 'd' if member.isdir() else 'f' if member.isreg() else 'l' if member.issym() else 'c' if member.ischr() else 'p'
            content = tar.extractfile(member).read() if member.isreg() else member.linkname
            pax = {k: v for k, v in member.pax_headers.items() if k not in ('path', 'linkpath', 'size')}
            result[name] = (kind, member.mode, member.uid, member.gid, content, tuple(sorted(pax.items())))
        assert len(seen) == len(set(seen)), 'a path appears twice'
    for name, target in links.items():
        result[name] = result[target]
    return result


def reference(layers):
    """Independent bottom-up application of the same layers (what Docker shows)."""
    fs = {}

    def remove_below(path, including=True):
        for key in [k for k in fs if k == path and including or k.startswith(path + '/') or path == '']:
            del fs[key]
    def metadata(path):
        return any(part.startswith(F.METADATA) for part in path.split('/')) and path.rsplit('/', 1)[-1] != F.OPAQUE
    for layer in layers:
        names = {}
        layer = [(info, data) for info, data in layer if not metadata(F.normal(info.name))]
        for info, data in layer:
            path = F.normal(info.name)
            base = path.rsplit('/', 1)[-1]
            parent = path.rsplit('/', 1)[0] if '/' in path else ''
            if base == F.OPAQUE:
                remove_below(parent, including=False)
            elif base.startswith(F.WHITEOUT):
                remove_below((parent + '/' if parent else '') + base[len(F.WHITEOUT):])
        for info, data in layer:
            path = F.normal(info.name)
            if path.rsplit('/', 1)[-1].startswith(F.WHITEOUT):
                continue
            kind = 'd' if info.isdir() else 'f' if info.isreg() else 'l' if info.issym() else 'h' if info.islnk() else 'c' if info.ischr() else 'p'
            pax = tuple(sorted((k, v) for k, v in info.pax_headers.items() if k not in ('path', 'linkpath', 'size')))
            if kind == 'h':
                row = names[F.normal(info.linkname)]
            else:
                row = (kind, info.mode, info.uid, info.gid, data if kind == 'f' else info.linkname, pax)
            old = fs.get(path)
            if old is not None and not (old[0] == 'd' and kind == 'd'):
                remove_below(path)
            if kind != 'd':
                remove_below(path)
            fs[path] = row
            names[path] = row
    return fs


class Merge(unittest.TestCase):
    def merged(self, layers, **options):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            save(work / 'image.tar', layers, **options)
            result = F.merge(work / 'image.tar', work / 'layer.tar', work)
            raw = (work / 'layer.tar').read_bytes()
            self.assertEqual(result['diff_id'], 'sha256:' + hashlib.sha256(raw).hexdigest())
            self.assertEqual(result['layer_bytes'], len(raw))
            self.assertEqual(sorted(p.name for p in work.iterdir()), ['image.tar', 'layer.tar'], 'temporary layers removed')
            return read_layer(work / 'layer.tar'), result

    def test_overlay_rules(self):
        base = [entry('etc', 'd'), entry('etc/keep', data=b'keep'), entry('etc/gone', data=b'x'),
                entry('opt', 'd'), entry('opt/dir', 'd'), entry('opt/dir/old', data=b'old'),
                entry('opt/opaque', 'd'), entry('opt/opaque/old', data=b'1'), entry('opt/dir2file', 'd'),
                entry('opt/dir2file/child', data=b'c'), entry('opt/file2dir', data=b'f'), entry('opt/sym', 'd'),
                entry('opt/sym/inner', data=b'i'), entry('opt/src', data=b'one'), entry('opt/link', 'h', link='opt/src'),
                entry('opt/same', data=b's'), entry('opt/samelink', 'h', link='opt/same'), entry('opt/aufs', 'd'),
                entry('dev', 'd'), entry('dev/null', 'c', device=(1, 3), mode=0o666), entry('opt/fifo', 'p')]
        upper = [entry('etc', 'd', mode=0o750), entry('etc/.wh.gone'), entry('opt', 'd'), entry('opt/opaque', 'd'),
                 entry('opt/opaque/.wh..wh..opq'), entry('opt/opaque/new', data=b'2'), entry('opt/dir2file', data=b'now a file'),
                 entry('opt/file2dir', 'd'), entry('opt/file2dir/x', data=b'x'), entry('opt/sym', 'l', link='/etc'),
                 entry('opt/src', data=b'two', mode=0o4755, uid=101, gid=101),
                 entry('opt/.wh..wh.plnk', 'd'), entry('opt/.wh..wh.plnk/123.456', data=b'aufs')]
        top = [entry('opt', 'd', mode=0o700, uid=101), entry('opt/dir', 'd', mode=0o711), entry('opt/dir/new', data=b'new'),
               entry('opt/.wh.aufs')]
        result, counts = self.merged([base, upper, top])
        self.assertEqual(result, reference([base, upper, top]))
        self.assertNotIn('etc/gone', result)
        self.assertEqual(result['etc'][1], 0o750, 'the highest directory entry gives the metadata')
        self.assertEqual(result['opt'][1:3], (0o700, 101))
        self.assertEqual({k for k in result if k.startswith('opt/opaque/')}, {'opt/opaque/new'})
        self.assertEqual(result['opt/dir2file'][4], b'now a file'); self.assertNotIn('opt/dir2file/child', result)
        self.assertEqual(result['opt/file2dir'][0], 'd'); self.assertIn('opt/file2dir/x', result)
        self.assertEqual(result['opt/sym'][:1], ('l',)); self.assertNotIn('opt/sym/inner', result)
        self.assertEqual(result['opt/src'][1:5], (0o4755, 101, 101, b'two'))
        self.assertEqual(result['opt/link'][4], b'one', 'a link keeps the content it had when its target changed above')
        self.assertEqual(result['opt/samelink'], result['opt/same'])
        self.assertEqual(result['dev/null'][:2], ('c', 0o666))
        self.assertFalse(any('.wh.' in k for k in result))
        self.assertNotIn('opt/aufs', result)
        self.assertEqual((counts['hardlinks_copied'], counts['hardlinks_kept'], counts['aufs_metadata']), (1, 1, 2))
        self.assertEqual((counts['whiteouts'], counts['opaque_directories']), (2, 1))

    def test_exact_header_bytes_xattrs_long_names_and_times_are_kept(self):
        long = 'opt/' + 'd' * 120 + '/عربي-' + 'f' * 90 + '.po'
        pax = {'SCHILY.xattr.security.capability': '\x01\x00\x00\x02\x00\x04', 'SCHILY.xattr.user.jakh': 'flat',
               'mtime': '1700000000.123456789', 'atime': '1700000001.5'}
        layers = [[entry('opt', 'd'), entry(long, data=b'x' * 1500, pax=pax, mtime=1700000000.123456789),
                   entry('opt/target', data=b'content', pax=pax), entry('opt/hard', 'h', link='opt/target')],
                  [entry('opt/target', data=b'replaced')]]
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            save(work / 'image.tar', layers, compress={0})
            F.merge(work / 'image.tar', work / 'layer.tar', work)
            original = layer_bytes(layers[0])
            merged = (work / 'layer.tar').read_bytes()
            with tarfile.open(fileobj=io.BytesIO(original)) as tar:
                member = tar.getmember(long)
                raw = original[member.offset:member.offset_data + F.blocks(member.size)]
            self.assertIn(raw, merged, 'the kept entry is byte-for-byte the stored one')
            with tarfile.open(work / 'layer.tar') as tar:
                copy = tar.getmember('opt/hard')
                self.assertTrue(copy.isreg())
                self.assertEqual(tar.extractfile(copy).read(), b'content')
                self.assertEqual({k: v for k, v in copy.pax_headers.items() if k != 'path'}, pax)
                self.assertEqual(tar.getmember(long).pax_headers['mtime'], '1700000000.123456789')

    def test_layouts_and_compression(self):
        layers = [[entry('a', 'd'), entry('a/b', data=b'1')], [entry('a/c', data=b'2')], [entry('a/.wh.b')]]
        expected = reference(layers)
        for options in ({'layout': 'legacy'}, {'layout': 'oci'}, {'layout': 'oci', 'compress': {0, 2}},
                        {'layout': 'legacy', 'compress': {1}}):
            with self.subTest(**{k: str(v) for k, v in options.items()}):
                self.assertEqual(self.merged(layers, **options)[0], expected)

    def test_refusals(self):
        good = [[entry('a', 'd'), entry('a/b', data=b'1')], [entry('a/c', data=b'2')]]
        cases = {
            'differs from the image configuration': dict(layers=good, tamper=1),
            'differs from the image configuration ': dict(layers=good, tamper=0, compress={0}),
            'points outside its layer': dict(layers=[good[0], [entry('a/l', 'h', link='a/b')]]),
            'twice': dict(layers=[[entry('a', 'd'), entry('a/b', data=b'1'), entry('a/b', data=b'2')]]),
            'not an exact path': dict(layers=[[entry('a/../b', data=b'1')]]),
        }
        for message, options in cases.items():
            with self.subTest(message), tempfile.TemporaryDirectory() as directory:
                work = Path(directory)
                save(work / 'image.tar', **options)
                with self.assertRaisesRegex(F.Refused, message.strip()):
                    F.merge(work / 'image.tar', work / 'layer.tar', work)
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            raw = io.BytesIO()
            with tarfile.open(fileobj=raw, mode='w', format=tarfile.PAX_FORMAT, pax_headers={'comment': 'global'}) as tar:
                info, data = entry('a', data=b'1'); tar.addfile(info, io.BytesIO(data))
            blob = raw.getvalue()
            config = json.dumps({'rootfs': {'type': 'layers', 'diff_ids': ['sha256:' + hashlib.sha256(blob).hexdigest()]}}).encode()
            with tarfile.open(work / 'image.tar', 'w') as tar:
                for name, data in (('l/layer.tar', blob), (hashlib.sha256(config).hexdigest() + '.json', config),
                                   ('manifest.json', json.dumps([{'Config': hashlib.sha256(config).hexdigest() + '.json', 'Layers': ['l/layer.tar']}]).encode())):
                    info = tarfile.TarInfo(name); info.size = len(data); tar.addfile(info, io.BytesIO(data))
            with self.assertRaisesRegex(F.Refused, 'global extended header'):
                F.merge(work / 'image.tar', work / 'layer2.tar', work)
            # A configuration that is not the one its name promises.
            with tarfile.open(work / 'image.tar') as tar:
                members = {m.name: tar.extractfile(m).read() for m in tar}
            name = [n for n in members if n.endswith('.json') and n != 'manifest.json'][0]
            members[name] = members[name].replace(b'layers', b'layers ')
            with tarfile.open(work / 'bad.tar', 'w') as tar:
                for key, data in members.items():
                    info = tarfile.TarInfo(key); info.size = len(data); tar.addfile(info, io.BytesIO(data))
            with self.assertRaisesRegex(F.Refused, 'differs from its digest'):
                F.merge(work / 'bad.tar', work / 'layer3.tar', work)

    def test_random_layer_stacks_match_bottom_up_application(self):
        names = ['a', 'b', 'c']
        paths = [p for p in ('/'.join(x) for n in (1, 2, 3) for x in __import__('itertools').product(names, repeat=n))]
        for seed in range(250):
            rng = random.Random(seed)
            layers = []
            for depth in range(rng.randint(1, 6)):
                layer, kinds = [], {}

                def add(path, kind, **extra):
                    parts = path.split('/')
                    for end in range(1, len(parts)):
                        parent = '/'.join(parts[:end])
                        if kinds.get(parent, 'd') != 'd':
                            return False
                    if path in kinds or any(k.startswith(path + '/') for k in kinds) and kind != 'd':
                        return False
                    for end in range(1, len(parts)):
                        parent = '/'.join(parts[:end])
                        if parent not in kinds:
                            kinds[parent] = 'd'
                            layer.append(entry(parent, 'd', mode=rng.choice((0o755, 0o700))))
                    kinds[path] = kind
                    layer.append(entry(path, kind, **extra))
                    return True
                for _ in range(rng.randint(1, 8)):
                    path, choice = rng.choice(paths), rng.random()
                    files = [p for p, k in kinds.items() if k == 'f']
                    if choice < 0.35:
                        add(path, 'f', data=rng.randbytes(rng.randint(0, 700)), uid=rng.choice((0, 101)), mode=rng.choice((0o644, 0o4755, 0o600)))
                    elif choice < 0.5:
                        add(path, 'd', mode=rng.choice((0o755, 0o750)), uid=rng.choice((0, 101)))
                    elif choice < 0.6:
                        add(path, 'l', link=rng.choice(paths))
                    elif choice < 0.7 and files:
                        add(path, 'h', link=rng.choice(files))
                    elif choice < 0.85 and depth:
                        parent, _, base = path.rpartition('/')
                        if add(parent + '/.wh.' + base if parent else '.wh.' + base, 'f'):
                            kinds.pop(parent + '/.wh.' + base if parent else '.wh.' + base)
                    elif depth:
                        directory = path.rsplit('/', 1)[0] if '/' in path else path
                        if kinds.get(directory, 'd') == 'd' and (directory in kinds or add(directory, 'd')):
                            layer.append(entry(directory + '/' + F.OPAQUE))
                layers.append(layer)
            with self.subTest(seed=seed):
                self.assertEqual(self.merged(layers, compress={i for i in range(len(layers)) if rng.random() < 0.3})[0],
                                 reference(layers))


class Archive(unittest.TestCase):
    def test_config_and_one_layer_archive_for_docker_load(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            parent_config = save(work / 'image.tar', [[entry('a', 'd'), entry('a/b', data=b'1')], [entry('a/c', data=b'2')]])
            merged = F.merge(work / 'image.tar', work / 'layer.tar', work)
            self.assertEqual(merged['parent_config'], parent_config)
            config = F.flat_config(parent_config, merged['diff_id'], PARENT)
            self.assertTrue(F.same_configuration(parent_config, config))
            self.assertEqual(F.flat_config(parent_config, merged['diff_id'], PARENT), config, 'deterministic')
            value = json.loads(config)
            self.assertEqual(value['rootfs'], {'type': 'layers', 'diff_ids': [merged['diff_id']]})
            self.assertEqual(len(value['history']), 1); self.assertNotIn('empty_layer', value['history'][0])
            self.assertEqual(value['history'][0]['created'], json.loads(parent_config)['created'])
            changed = json.loads(parent_config); changed['config']['User'] = '0'
            self.assertFalse(F.same_configuration(json.dumps(changed).encode(), config))
            capture = work / 'loaded.tar'
            F.load(work / 'layer.tar', config, merged['diff_id'], 'jakh-flat-base:0123456789ab', work / 'load.log',
                   command=(sys.executable, '-c', 'import shutil,sys;shutil.copyfileobj(sys.stdin.buffer,open(sys.argv[1],"wb"))', str(capture)))
            with tarfile.open(capture) as tar:
                manifest = json.loads(tar.extractfile('manifest.json').read())
                self.assertEqual(manifest, [{'Config': hashlib.sha256(config).hexdigest() + '.json', 'RepoTags': ['jakh-flat-base:0123456789ab'],
                                             'Layers': [merged['diff_id'].split(':')[1] + '/layer.tar']}])
                self.assertEqual(tar.extractfile(manifest[0]['Config']).read(), config)
                layer = tar.extractfile(manifest[0]['Layers'][0]).read()
                self.assertEqual('sha256:' + hashlib.sha256(layer).hexdigest(), merged['diff_id'])
            with self.assertRaisesRegex(F.Refused, 'docker load refused'):
                F.load(work / 'layer.tar', config, merged['diff_id'], 'x:y', work / 'load2.log', command=(sys.executable, '-c', 'raise SystemExit(1)'))


class Walker(unittest.TestCase):
    def walk(self, root, mounts=()):
        info = Path(root).parent / (Path(root).name + '.mountinfo')
        info.write_text(''.join('36 35 98:0 / %s rw - %s none rw\n' % (point, kind) for point, kind in (('/', 'overlay'), *mounts)))
        code = F.WALKER.replace("ROOT = '/'", 'ROOT = %r' % str(root)).replace("MOUNTINFO = '/proc/self/mountinfo'", 'MOUNTINFO = %r' % str(info))
        return subprocess.run([sys.executable, '-I', '-B', '-'], input=code.encode(), capture_output=True, check=True).stdout

    def tree(self, root):
        root.mkdir()
        (root / 'opt').mkdir(); (root / 'opt/file').write_bytes(b'abc'); (root / 'opt/file').chmod(0o640)
        (root / 'opt/link').symlink_to('file'); os.mkfifo(root / 'opt/fifo')
        (root / 'proc').mkdir(); (root / 'proc/1').write_text('virtual')
        (root / 'etc').mkdir(); (root / 'etc/hosts').write_text('127.0.0.1 container-a')

    def test_lists_files_and_skips_container_runtime_mounts(self):
        with tempfile.TemporaryDirectory() as directory:
            first, second = Path(directory) / 'one', Path(directory) / 'two'
            for root in (first, second):
                self.tree(root)
            (second / 'etc/hosts').write_text('127.0.0.1 container-b')
            mounts = (('/proc', 'proc'), ('/etc/hosts', 'ext4'))
            rows, times, summary = F.parse_manifest(self.walk(first, mounts))
            other, _, other_summary = F.parse_manifest(self.walk(second, mounts))
            self.assertEqual(summary['skipped'], {'/proc': 'proc', '/etc/hosts': 'ext4'})
            self.assertNotIn('/proc/1', rows); self.assertNotIn('/etc/hosts', rows)
            self.assertEqual(rows['/opt/file'][:6], ('f', 0o640, os.getuid(), os.getgid(), 3, hashlib.sha256(b'abc').hexdigest()))
            self.assertEqual(rows['/opt/link'][0::5], ('l', 'file'))
            self.assertEqual(rows['/opt/fifo'][0], 'p')
            self.assertEqual(rows['/'][0], 'd'); self.assertEqual(rows['/opt'][4], 0, 'directory sizes are not compared')
            self.assertEqual(F.compare_manifests(rows, other), [])
            self.assertEqual(F.manifest_digest(rows), F.manifest_digest(other))
            (second / 'opt/file').chmod(0o644)
            (second / 'opt/new').write_bytes(b'')
            changed, _, _ = F.parse_manifest(self.walk(second, mounts))
            self.assertEqual(F.compare_manifests(rows, changed), ['/opt/file', '/opt/new'])

    def test_incomplete_or_unreadable_lists_are_refused(self):
        with self.assertRaisesRegex(F.Refused, 'Incomplete'):
            F.parse_manifest(b'["/","d",493,0,0,0,"",[],1]\n')
        with self.assertRaisesRegex(F.Refused, 'could not be read'):
            F.parse_manifest(b'["/","d",493,0,0,0,"",[],1]\nJAKH_FLAT_MANIFEST_END {"rows":1,"errors":1,"skipped":{}}\n')

    def test_walker_container_is_read_only_offline_and_unprivileged(self):
        args = F.walker_args('sha256:' + 'a' * 64)
        for flag in ('--rm', '--read-only', '--cap-drop'):
            self.assertIn(flag, args)
        self.assertEqual(args[args.index('--network') + 1], 'none')
        self.assertEqual(args[args.index('--cap-add') + 1], 'DAC_READ_SEARCH')
        self.assertEqual(args[args.index('--entrypoint') + 1:], ['python', 'sha256:' + 'a' * 64, '-I', '-B', '-'])


class Prove(unittest.TestCase):
    def run_stub(self, parent_rows, copy_rows, *, layers=None, config=None):
        diff = 'sha256:' + 'd' * 64
        inspect = {'parent': {'RootFS': {'Layers': ['sha256:%064x' % i for i in range(465)]}, 'Config': {'User': '101:101'}, 'Os': 'linux'},
                   'copy': {'RootFS': {'Layers': layers or [diff]}, 'Config': config or {'User': '101:101'}, 'Os': 'linux'}}

        def listing(rows):
            body = ''.join(json.dumps([p, *r, 1]) + '\n' for p, r in rows.items())
            return (body + 'JAKH_FLAT_MANIFEST_END ' + json.dumps({'rows': len(rows), 'errors': 0, 'skipped': {'/proc': 'proc'}}) + '\n').encode()
        calls = []

        def run(args, input=None, timeout=900):
            calls.append(args)
            if args[:3] == ['docker', 'image', 'inspect']:
                return json.dumps([inspect['parent' if args[3] == 'P' else 'copy']]).encode()
            self.assertEqual(input, F.WALKER.encode())
            return listing(parent_rows if args[args.index('--entrypoint') + 2] == 'P' else copy_rows)
        reports = {}
        return F.prove(run, 'P', 'C', diff, report=lambda name, value: reports.setdefault(name, value)), reports, calls

    def test_identical_images_pass_and_differences_refuse(self):
        rows = {'/': ['d', 0o755, 0, 0, 0, '', []], '/opt/a': ['f', 0o644, 101, 101, 3, 'h', []]}
        evidence, reports, calls = self.run_stub(rows, rows)
        self.assertEqual((evidence['layers'], evidence['parent_layers'], evidence['paths_compared']), (1, 465, 2))
        self.assertTrue(evidence['files_identical'] and evidence['configuration_identical'])
        self.assertIn('copy-manifest', reports)
        changed = dict(rows); changed['/opt/a'] = ['f', 0o644, 101, 101, 3, 'other', []]
        with self.assertRaisesRegex(F.Refused, '1 paths differ'):
            self.run_stub(rows, changed)
        with self.assertRaisesRegex(F.Refused, 'exactly the one merged layer'):
            self.run_stub(rows, rows, layers=['sha256:' + 'd' * 64, 'sha256:' + 'e' * 64])
        with self.assertRaisesRegex(F.Refused, 'configuration differs'):
            self.run_stub(rows, rows, config={'User': '0'})


if __name__ == '__main__':
    unittest.main()
