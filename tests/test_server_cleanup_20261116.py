"""Archive-first server cleanup of 16 November 2026. Synthetic server layout only."""
import argparse
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tarfile
import gzip
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/cleanup'))

import server_cleanup_20261116 as clean  # noqa: E402

OLD = 1_762_732_800  # 10 November 2026, before the small-item cutoff


def image(prefix):
    return 'sha256:' + (prefix + '0' * 64)[:64]


def container(name, running, prefix, mounts=()):
    return {'Name': '/' + name, 'State': {'Running': running}, 'Image': image(prefix),
            'Mounts': [{'Type': 'bind', 'Source': str(m)} for m in mounts], 'Path': 'x', 'Args': [],
            'Config': {'Env': ['SECRET=value']}, 'HostConfig': {}}


class ServerCleanup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name).resolve()
        self.base = base
        home = base / 'home'
        rel = home / '.jakh-releases'
        rel.mkdir(parents=True)
        self.rel = rel
        reset = base / 'reset'
        reset.mkdir()
        (reset / 'golden.json').write_text('{"golden": "golden"}')
        (reset / 'reset.lock').write_text('')
        log = base / 'log'
        (log / 'journal' / 'machine').mkdir(parents=True)
        (log / 'journal' / 'machine' / 'system@0001-0002.journal').write_text('archived journal')
        (log / 'journal' / 'machine' / 'system.journal').write_text('active journal')
        (log / 'syslog.1').write_text('yesterday\n' * 100)
        (log / 'syslog').write_text('2026-11-16T09:00:00+00:00 %s dockerd[1]: noisy\n' % clean.VM * 5)
        etc = base / 'etc'
        (etc / 'systemd').mkdir(parents=True)
        (etc / 'systemd' / 'jakh-thing.service').write_text('ExecStart=/x/.jakh-releases/referenced-tool/run.py\n')
        (etc / 'systemd' / 'linked.service').symlink_to(rel / 'linked-tool' / 'unit.service')
        backup = etc / 'backup.json'
        backup.write_text(json.dumps({'bucket': clean.BUCKET + '/'}))
        proc = base / 'proc'
        (proc / 'self').mkdir(parents=True)
        (proc / 'self' / 'mountinfo').write_text('36 35 8:1 / / rw - ext4 /dev/root rw\n'
                                                 '40 36 0:5 / %s rw - tmpfs tmpfs rw\n' % (rel / 'mounted-tool' / 'inside'))
        pid = proc / '4242'
        (pid / 'fd').mkdir(parents=True)
        (pid / 'cmdline').write_bytes(b'python3\0-\0')
        (pid / 'environ').write_bytes(b'PATH=/usr/bin\0')
        (pid / 'cwd').symlink_to('/')
        (pid / 'fd' / '3').symlink_to(rel / 'open-tool' / 'data.db')
        self.patches = [patch.multiple(clean, HOME=home, REL=rel, TOOLS=home / 'jakh-tools', RESET=reset,
                                       LOCK=reset / 'reset.lock', LOG=log, BACKUP_CONFIG=backup,
                                       CONFIG_TREES=(etc / 'systemd',), CONFIG_TOP=(reset,), ETC=base / 'no-etc',
                                       PROC=proc, WORK=None),
                        patch.object(clean.socket, 'gethostname', return_value=clean.VM),
                        patch.object(clean, 'quiet_time', return_value=False),
                        patch.object(clean, 'free_bytes', return_value=50 << 30),
                        patch.object(clean.os, 'geteuid', return_value=0)]
        for p in self.patches:
            p.start()
        self.layout()
        self.infos = self.services()
        self.images = [{'Id': image(p), 'RepoTags': ['trial:' + p]} for p in clean.IMAGES] + \
                      [{'Id': image('aaaaaaaaaaaa'), 'RepoTags': ['other:1']}]
        self.calls = []
        self.uploads = []
        self.expected_uploads = None

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    # -------------------------------------------------------------- layout
    def folder(self, name, release=None, committed=None, before=False, old=True, extra=()):
        path = self.rel / name
        path.mkdir()
        if release is not None or committed is not None:
            (path / 'state.private.json').write_text(json.dumps({'root': name, 'release': release, 'committed': committed}))
        if before:
            (path / 'before').mkdir()
            (path / 'before' / 'pg.tar').write_text('synthetic checkpoint')
        for item in extra:
            (path / item).write_text('synthetic')
        if old:
            os.utime(path, (OLD, OLD))
        return path

    def layout(self):
        self.folder(clean.LIVE_FOLDER, clean.LIVE_RELEASE, True, before=True, old=False, extra=('facts.json',))
        for name, release in clean.CHECKPOINTS:
            self.folder(name, release, True, before=True, extra=('pdf-token',))
        for name in ('login-option1-20261020-r4-final-runtime', 'maintenance-20261021-r1',
                     'access-presets-20261019-r1-runtime', 'website-20261115-r14', 'ops-update-d8700541b062'):
            self.folder(name, extra=('serving.conf',))
        for name, release in list(clean.PASSED.items())[:3]:
            self.folder(name, release, True, before=True, extra=('facts.json',))
        for name, release in list(clean.FAILED.items())[:2] + [('public-r25-live-196a08892288', None)]:
            self.folder(name, release, False if release else None)
        self.folder(clean.WHOLE[0], extra=('pdf-token',))
        for name in ('erp-review-tools-abc', 'referenced-tool', 'linked-tool', 'open-tool'):
            self.folder(name, extra=('unit.service', 'data.db'))
        mounted = self.folder('mounted-tool')
        (mounted / 'inside').mkdir()
        os.utime(mounted, (OLD, OLD))
        self.folder('erp-review-tools-today', old=False)
        (self.rel / 'old.tar.gz').write_text('old transfer')
        os.utime(self.rel / 'old.tar.gz', (OLD, OLD))
        (clean.TOOLS / 'abc').mkdir(parents=True)
        (clean.TOOLS / 'abc' / 'f').write_text('tool')

    def services(self):
        r = self.rel
        infos = []
        mounts = {'jakh-demo-r40-live': [r / clean.LIVE_FOLDER / 'facts.json', r / 'login-option1-20261020-r4-final-runtime/serving.conf'],
                  'jakh-pdf-r19': [r / 'public-r19-live-1ecde7de5a73/pdf-token'],
                  'jakh-public-gateway-1': [r / 'maintenance-20261021-r1/serving.conf'],
                  'jakh-access-presets-r1-a4-working-db': [r / 'access-presets-20261019-r1-runtime/serving.conf'],
                  'jakh-demo-r39-live': [r / 'public-r39-live-700a17a1c1d6/pdf-token']}
        for name, (running, prefix) in clean.KEEP_CONTAINERS.items():
            infos.append(container(name, running, prefix, mounts.get(name, ())))
        passed = list(clean.PASSED)
        for name, prefix in clean.REMOVE_CONTAINERS.items():
            own = []
            if name == 'jakh-demo-r23-live':
                own = [r / passed[0] / 'facts.json']
            if name in ('jakh-maintenance-r14-live', 'jakh-pdf-r14'):
                own = [r / clean.WHOLE[0] / 'pdf-token']
            infos.append(container(name, False, prefix, own))
        return infos

    # -------------------------------------------------------------- fakes
    def fake_run(self, *args, check=True, timeout=1800):
        args = [str(a) for a in args]
        self.calls.append(args)
        if args[:2] == ['docker', 'rm']:
            self.assertEqual(len(self.uploads), self.expected_uploads, 'every archive is read back before any removal')
            self.infos = [i for i in self.infos if clean.name_of(i) != args[2]]
        if args[:3] == ['docker', 'image', 'rm']:
            self.images = [i for i in self.images if args[3] not in i['RepoTags'] and i['Id'] != args[3]]
        return types.SimpleNamespace(returncode=0, stdout=b'', stderr=b'')

    def fake_upload(self, members, destination, missing_ok=False):
        self.assertTrue(destination.startswith(clean.PREFIX))
        for path, _ in members:
            self.assertTrue(path.exists() or (missing_ok and not path.exists()), path)
        self.uploads.append(Path(destination).name)
        return 'f' * 64, 1, []

    def harness(self, upload=None):
        return [patch.object(clean, 'containers', side_effect=lambda: list(self.infos)),
                patch.object(clean, 'images', side_effect=lambda: list(self.images)),
                patch.object(clean, 'run', side_effect=self.fake_run),
                patch.object(clean, 'upload_members', side_effect=upload or self.fake_upload),
                patch.object(clean, 'cloud_sha', return_value='f' * 64)]

    def plan(self):
        hs = self.harness()[:2]
        for h in hs:
            h.start()
        try:
            doc, items, _ = clean.make_plan()
        finally:
            for h in reversed(hs):
                h.stop()
        return doc, items

    def run_stage(self, sha, upload=None):
        hs = self.harness(upload)
        for h in hs:
            h.start()
        try:
            clean.stage_run(argparse.Namespace(plan=sha))
        finally:
            for h in reversed(hs):
                h.stop()

    # -------------------------------------------------------------- plan
    def test_plan_lists_exactly_the_reviewed_history_and_keeps_what_is_used(self):
        doc, items = self.plan()
        self.assertEqual([n for n, _ in doc['containers']], sorted(clean.REMOVE_CONTAINERS))
        kinds = {item['archive']: item for item in items}
        self.assertEqual(sorted(k for k, v in kinds.items() if v['kind'] == 'release'), sorted(list(clean.PASSED)[:3]))
        self.assertIn('public-r19-live-1ecde7de5a73-before', kinds)
        small = kinds['tools-drafts-transfers']['members']
        self.assertEqual(sorted(arc for _, arc in small), ['erp-review-tools-abc', 'old.tar.gz'])
        why = {Path(e['path']).name: e['why'] for e in doc['excluded']}
        self.assertTrue(why['referenced-tool'].startswith('named in '))
        self.assertTrue(why['linked-tool'].startswith('named in link '), 'symlink targets count')
        self.assertTrue(why['mounted-tool'].startswith('mount point '), 'a mount inside a candidate keeps it')
        self.assertEqual(why['open-tool'], 'used by process 4242', 'open files count')
        self.assertEqual([m for m in next(i for i in doc['items'] if i['kind'] == 'journal')['members']],
                         ['machine/system@0001-0002.journal'], 'the reviewed plan names each journal file')
        self.assertIn('syslog', [i['kind'] for i in doc['items']])
        self.assertEqual(len(doc['images']), len(clean.IMAGES))
        self.assertEqual(clean.plan_sha(doc), clean.plan_sha(self.plan()[0]), 'the plan is stable')

    def test_images_with_two_tags_or_named_in_configuration_are_kept(self):
        self.images[0]['RepoTags'] = ['a:1', 'b:2']
        (clean.CONFIG_TREES[0] / 'crm.service').write_text('Image=trial:%s\n' % clean.IMAGES[1])
        doc, _ = self.plan()
        held = {e['image']: e['why'] for e in doc['images_kept']}
        self.assertEqual(held[clean.IMAGES[0]], 'more than one tag')
        self.assertEqual(held[clean.IMAGES[1]], 'named in live configuration')
        self.assertEqual(len(doc['images']), len(clean.IMAGES) - 2)

    def test_old_ops_erp_must_be_removed_first(self):
        self.infos.append(container('jakh-ops-db', True, '0ea6700a3b4f'))
        with self.assertRaisesRegex(clean.Stop, 'old OPS ERP'):
            self.plan()

    def test_kept_service_that_differs_stops_everything(self):
        live = next(i for i in self.infos if clean.name_of(i) == 'jakh-demo-r40-live')
        live['Image'] = image('ffffffffffff')
        with self.assertRaisesRegex(clean.Stop, 'jakh-demo-r40-live'):
            self.plan()

    def test_running_history_container_stops_everything(self):
        old = next(i for i in self.infos if clean.name_of(i) == 'jakh-demo-r30-live')
        old['State']['Running'] = True
        with self.assertRaisesRegex(clean.Stop, 'jakh-demo-r30-live'):
            self.plan()

    def test_failed_run_that_claims_success_stops_everything(self):
        name = list(clean.FAILED)[0]
        (self.rel / name / 'state.private.json').write_text(json.dumps({'root': name, 'release': clean.FAILED[name],
                                                                        'committed': True}))
        with self.assertRaisesRegex(clean.Stop, name):
            self.plan()

    # -------------------------------------------------------------- run
    def test_run_archives_and_reads_back_everything_before_removing_only_the_plan(self):
        doc, items = self.plan()
        self.expected_uploads = len(items) + 1  # plus the removed containers' configuration
        self.run_stage(clean.plan_sha(doc))
        removed = [c[2] for c in self.calls if c[:2] == ['docker', 'rm']]
        self.assertEqual(sorted(removed), sorted(clean.REMOVE_CONTAINERS))
        for name in list(clean.PASSED)[:3] + [clean.WHOLE[0], 'erp-review-tools-abc', 'old.tar.gz']:
            self.assertFalse((self.rel / name).exists(), name)
        for name, _ in clean.CHECKPOINTS:
            self.assertFalse((self.rel / name / 'before').exists())
            self.assertTrue((self.rel / name / 'pdf-token').exists(), 'the folder itself stays')
        for name in ('referenced-tool', 'linked-tool', 'mounted-tool', 'open-tool', 'erp-review-tools-today',
                     clean.LIVE_FOLDER, 'website-20261115-r14', 'login-option1-20261020-r4-final-runtime',
                     'maintenance-20261021-r1'):
            self.assertTrue((self.rel / name).exists(), name)
        self.assertTrue((self.rel / clean.LIVE_FOLDER / 'before').exists())
        self.assertFalse(clean.TOOLS.exists())
        self.assertFalse((clean.LOG / 'journal/machine/system@0001-0002.journal').exists())
        self.assertTrue((clean.LOG / 'journal/machine/system.journal').exists())
        self.assertEqual((clean.LOG / 'syslog.1').stat().st_size, 0)
        receipt = json.loads((clean.WORK / 'cleanup.receipt.json').read_text())
        self.assertTrue(receipt['passed'])
        self.assertTrue(all(a['cloud_readback_verified'] for a in receipt['archives']))
        saved = json.loads((clean.WORK / 'removed-containers.private.json').read_text())
        self.assertNotIn('value', json.dumps(saved), 'environment values are not kept')
        self.assertEqual(sorted(os.listdir(clean.WORK)), ['cleanup.receipt.json', 'removed-containers.private.json'],
                         'no temporary archive is ever written beside the database')
        self.assertEqual(sum(i['removed'] for i in receipt['images']), len(clean.IMAGES))

    def test_journald_removing_its_own_file_meanwhile_is_not_a_failure(self):
        doc, items = self.plan()
        self.expected_uploads = len(items) + 1
        journal = clean.LOG / 'journal/machine/system@0001-0002.journal'

        def upload(members, destination, missing_ok=False):
            if 'journal-archived' in destination:
                journal.unlink()
            return self.fake_upload(members, destination, missing_ok)
        self.run_stage(clean.plan_sha(doc), upload)
        self.assertTrue(json.loads((clean.WORK / 'cleanup.receipt.json').read_text())['passed'])

    def test_rotated_syslog_is_left_alone(self):
        doc, items = self.plan()
        self.expected_uploads = len(items) + 1
        old = clean.LOG / 'syslog.1'

        def upload(members, destination, missing_ok=False):
            result = self.fake_upload(members, destination, missing_ok)
            if destination.split('/')[-1].startswith('syslog.1'):
                original = old.stat()
                old.write_text('a whole new day\n')
                os.utime(old, ns=(original.st_atime_ns, original.st_mtime_ns))
            return result
        with self.assertRaisesRegex(clean.Stop, 'changed while it was archived'):
            self.run_stage(clean.plan_sha(doc), upload)
        self.assertFalse([c for c in self.calls if c[:2] == ['docker', 'rm']])
        self.assertEqual(old.read_text(), 'a whole new day\n')

    def test_a_different_plan_changes_nothing(self):
        with self.assertRaisesRegex(clean.Stop, 'no longer matches'):
            self.run_stage('0' * 64)
        self.assertEqual(self.uploads, [])
        self.assertTrue((self.rel / 'erp-review-tools-abc').exists())

    def test_change_during_archiving_removes_nothing(self):
        doc, items = self.plan()
        self.expected_uploads = len(items) + 1

        def touch(members, destination, missing_ok=False):
            result = self.fake_upload(members, destination, missing_ok)
            if len(self.uploads) == 2:
                (self.rel / 'erp-review-tools-abc' / 'new-file').write_text('written meanwhile')
            return result
        with self.assertRaisesRegex(clean.Stop, 'changed'):
            self.run_stage(clean.plan_sha(doc), touch)
        self.assertFalse([c for c in self.calls if c[:2] == ['docker', 'rm']])
        self.assertTrue((self.rel / list(clean.PASSED)[0]).exists())

    def test_cloud_readback_mismatch_removes_nothing(self):
        doc, _ = self.plan()
        hs = self.harness()[:4] + [patch.object(clean, 'cloud_sha', return_value='0' * 64)]
        for h in hs:
            h.start()
        try:
            with self.assertRaisesRegex(clean.Stop, 'readback differs'):
                clean.stage_run(argparse.Namespace(plan=clean.plan_sha(doc)))
        finally:
            for h in reversed(hs):
                h.stop()
        self.assertFalse([c for c in self.calls if c[:2] == ['docker', 'rm']])

    def test_too_little_free_disk_refuses_before_any_upload(self):
        doc, _ = self.plan()
        with patch.object(clean, 'free_bytes', return_value=100 << 20):
            with self.assertRaisesRegex(clean.Stop, 'Less than 1 GB free'):
                self.run_stage(clean.plan_sha(doc))
        self.assertEqual(self.uploads, [])

    def test_quiet_hours_refuse(self):
        doc, _ = self.plan()
        with patch.object(clean, 'quiet_time', return_value=True):
            with self.assertRaisesRegex(clean.Stop, '20:00'):
                self.run_stage(clean.plan_sha(doc))
        self.assertEqual(self.uploads, [])


class QuietHours(unittest.TestCase):
    def test_windows(self):
        def at(h, m):
            return clean.quiet_time(datetime.datetime(2026, 11, 16, h, m, tzinfo=datetime.timezone.utc))
        self.assertFalse(at(10, 30))
        self.assertTrue(at(20, 0))
        self.assertTrue(at(22, 44))
        self.assertFalse(at(22, 45))
        self.assertTrue(at(2, 30))
        self.assertFalse(at(4, 0))


class Streaming(unittest.TestCase):
    """The real upload path, against a stand-in gcloud that stores objects in a folder."""
    def test_stream_upload_and_readback_match_and_write_nothing_locally(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            bucket, bin_dir, data = base / 'bucket', base / 'bin', base / 'data'
            bucket.mkdir()
            bin_dir.mkdir()
            (data / 'folder').mkdir(parents=True)
            (data / 'folder' / 'a.txt').write_text('alpha')
            (data / 'b.bin').write_bytes(os.urandom(300_000))
            fake = bin_dir / 'gcloud'  # `storage cp - DEST` stores stdin; `storage cat DEST` prints it back
            fake.write_text('#!/bin/sh\nif [ "$2" = cp ]; then cat > "%s/$(basename "$4")"; '
                            'else cat "%s/$(basename "$3")"; fi\n' % (bucket, bucket))
            fake.chmod(0o755)
            with patch.dict(os.environ, {'PATH': str(bin_dir) + os.pathsep + os.environ['PATH']}), \
                    patch.object(clean, 'WORK', None):
                members = [(data / 'folder', 'folder'), (data / 'b.bin', 'b.bin'), (data / 'gone', 'gone')]
                sha, size, skipped = clean.upload_members(members, clean.PREFIX + 'x.tar.gz', missing_ok=True)
                self.assertEqual(skipped, ['gone'])
                self.assertEqual(clean.cloud_sha(clean.PREFIX + 'x.tar.gz'), sha)
            stored = (bucket / 'x.tar.gz').read_bytes()
            self.assertEqual(hashlib.sha256(stored).hexdigest(), sha)
            self.assertEqual(len(stored), size)
            with tarfile.open(fileobj=io.BytesIO(gzip.decompress(stored))) as tar:
                self.assertEqual(sorted(tar.getnames()), ['b.bin', 'folder', 'folder/a.txt'])
                self.assertEqual(tar.extractfile('folder/a.txt').read(), b'alpha')

    def test_failed_upload_is_a_stop(self):
        with tempfile.TemporaryDirectory() as directory:
            bin_dir = Path(directory) / 'bin'
            bin_dir.mkdir()
            (bin_dir / 'gcloud').write_text('#!/bin/sh\ncat > /dev/null\nexit 1\n')
            (bin_dir / 'gcloud').chmod(0o755)
            with patch.dict(os.environ, {'PATH': str(bin_dir) + os.pathsep + os.environ['PATH']}), \
                    patch.object(clean, 'WORK', None):
                with self.assertRaisesRegex(clean.Stop, 'Upload of x.tar.gz failed'):
                    clean.upload_members([(Path(__file__), 't.py')], clean.PREFIX + 'x.tar.gz')


class Wrapper(unittest.TestCase):
    def test_wrapper_pins_this_exact_tool(self):
        tool = ROOT / 'deploy/cleanup/server_cleanup_20261116.py'
        text = (ROOT / 'deploy/cleanup/run_server_cleanup.sh').read_text()
        self.assertEqual(re.search(r'JAKH_CLEAN_SHA=([0-9a-f]{64})', text).group(1),
                         hashlib.sha256(tool.read_bytes()).hexdigest())
        for name in list(clean.PASSED) + list(clean.FAILED) + ['jakh-tools']:
            self.assertNotIn(name, text, 'the VM-side script must not name a candidate (it would count as a reference)')


if __name__ == '__main__':
    unittest.main()
