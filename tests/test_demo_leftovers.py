"""The clean-up after demo releases (deploy/cleanup/demo_leftovers.py), on an invented server: nothing here is real."""
import contextlib
import datetime as dt
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('demo_leftovers', ROOT / 'deploy/cleanup/demo_leftovers.py')
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)
release = tool.release

LIVE, BEFORE, FAILED = '261230-aaaaaaa-r1', '261217-old', '261229-bbbbbbb-r1'
COMMIT, FAILED_COMMIT, NEXT_COMMIT = 'a' * 40, 'b' * 40, 'c' * 40
WENT_LIVE = dt.datetime(2026, 12, 30, 5, tzinfo=dt.timezone.utc)
NOW = WENT_LIVE + dt.timedelta(hours=26)


def flat(run):
    return run.replace('-', '_')


class Server:
    """Docker, PostgreSQL and the folders of one invented server, answering what the tool asks."""

    def __init__(self, base):
        self.base = base
        self.store = base / 'volume/filestore'
        self.sources, self.old = base / 'opt', base / 'cutover'
        self.runs, self.state = base / 'runs', base / 'reset'
        self.database = 'jakh_zero'
        self.containers, self.images, self.databases = {}, {}, {}
        old = WENT_LIVE - dt.timedelta(days=13)
        for name in ('postgres:16', 'jakh-website:r40', 'jakh-demo-old:1', 'jakh-customer:failed', 'jakh-customer:live'):
            self.image(name, old, erp=name.startswith(('jakh-customer', 'jakh-demo')))
        self.container('jakh-db', 'postgres:16', old, running=True)
        self.container('jakh-website', 'jakh-website:r40', old, running=True)
        self.container('jakh-pdf-before-init', 'jakh-website:r40', old)
        self.folder(self.old / 'attempt-10')
        self.folder(self.old / 'attempt-11')
        self.container('jakh-demo-attempt-10-live-private', 'jakh-demo-old:1', old, [self.old / 'attempt-10/facts.json'])
        self.app_before = self.container('jakh-demo-%s-live' % BEFORE, 'jakh-demo-old:1', old,
                                         [self.old / 'attempt-11/facts.json'])
        for run, commit, image in ((FAILED, FAILED_COMMIT, 'jakh-customer:failed'), (LIVE, COMMIT, 'jakh-customer:live')):
            made = WENT_LIVE - dt.timedelta(hours=1)
            self.folder(self.runs / run / 'rehearsal/golden')
            self.folder(self.sources / commit)
            for part in ('pg', 'upgrade', 'maintenance'):
                self.container('jakh-demo-release-%s-%s' % (part, run), 'postgres:16', made, [self.runs / run / 'conf'])
            self.container('jakh-demo-%s-live-private' % run, image, made, [self.runs / run / 'facts.json'])
        self.live = self.container('jakh-demo-%s-live' % LIVE, 'jakh-customer:live', WENT_LIVE,
                                   [self.runs / LIVE / 'facts.json'], running=True)
        for name in (self.database, 'jakh_before_' + flat(LIVE), 'jakh_next_' + flat(FAILED), 'jakh_before_c7_x', 'other'):
            self.databases[name] = [str(16000 + len(self.databases)), 0]
        for name in (self.database, 'jakh_release_%s_before' % flat(LIVE), 'jakh_release_%s_next' % flat(FAILED), 'unknown'):
            self.folder(self.store / name)
        self.folder(self.state / 'golden/2026-12-30T045000Z')
        (self.state / 'reset.lock').touch()
        committed = self.runs / LIVE / 'committed'
        committed.write_text(json.dumps({
            'erp': {'app': 'jakh-demo-%s-live' % LIVE}, 'golden': '2026-12-30T045000Z', 'commit': COMMIT,
            'kept_app': self.app_before, 'kept_database': 'jakh_before_' + flat(LIVE),
            'kept_filestore': str(self.store / ('jakh_release_%s_before' % flat(LIVE)))}))
        self.backup = WENT_LIVE + dt.timedelta(hours=22)
        self.age(WENT_LIVE - dt.timedelta(minutes=30))
        self.touch(committed, WENT_LIVE)

    def touch(self, path, when):
        os.utime(path, (when.timestamp(),) * 2)

    def age(self, when):
        for path in sorted(self.base.rglob('*'), reverse=True):
            self.touch(path, when)

    def folder(self, path):
        path.mkdir(parents=True)
        (path / 'file').write_text('x' * 100)

    def image(self, tag, created, erp=False):
        key = 'sha256:' + format(len(self.images) + 1, '064x')
        self.images[key] = {'Id': key, 'RepoTags': [tag], 'Size': 10 ** 9, 'Created': created.isoformat(),
                            'Config': {'Labels': {tool.VERSION_LABEL: 'customer-20261219-c1'} if erp else None}}
        return key

    def container(self, name, image, created, mounts=(), running=False):
        key = format(len(self.containers) + 1, '064x')
        image = next(i for i, value in self.images.items() if image in value['RepoTags'])
        self.containers[key] = {'Id': key, 'Name': '/' + name, 'Image': image, 'Created': created.isoformat(),
                                'State': {'Running': running}, 'Mounts': [{'Source': str(m)} for m in mounts]}
        return key

    # What the tool calls.
    def dc(self, *args, **_kwargs):
        if args[0] == 'ps':
            return '\n'.join(self.containers)
        if args[:2] == ('container', 'inspect'):
            return json.dumps([self.containers[key] for key in args[2:]])
        if args[:2] == ('image', 'ls'):
            return '\n'.join(self.images)
        if args[:2] == ('image', 'inspect'):
            return json.dumps([self.images[key] for key in args[2:]])
        if args[0] == 'rm':
            del self.containers[args[1]]
            return ''
        if args[:2] == ('image', 'rm'):
            assert '-f' not in args and '--force' not in args
            key = next(k for k, v in self.images.items() if args[2] in (k, *v['RepoTags']))
            assert not any(c['Image'] == key for c in self.containers.values()), 'image in use'
            del self.images[key]
            return ''
        raise AssertionError(args)

    def sql(self, _db, _user, _database, statement, timeout=35):
        dropped = re.fullmatch(r'DROP DATABASE (\w+);', statement)
        if dropped:
            del self.databases[dropped[1]]
            return ''
        assert statement == tool.DATABASES
        return '\n'.join('%s|%s|%s|%s' % (oid, name, 5 * 10 ** 8, sessions)
                         for name, (oid, sessions) in sorted(self.databases.items()))

    def observe(self):
        app = {'app': 'jakh-demo-%s-live' % LIVE}
        return {'database': self.database, 'volume': {'Source': str(self.store.parent)}, 'live': self.containers[self.live],
                'rc': {'db_container': 'jakh-db'}, 'administrator': 'admin', 'pointer': {'erp': app}, 'space': 10 ** 10}

    def patches(self):
        folder = self.base / self.backup.strftime('%Y-%m-%dT%H%M%SZ')
        return (mock.patch.object(tool, 'SOURCES', self.sources), mock.patch.object(tool, 'OLD_ATTEMPTS', self.old),
                mock.patch.multiple(release, ROOT=self.runs, STATE=self.state, dc=self.dc, SQL=self.sql,
                                    observe=self.observe, now=lambda: NOW, idle_sessions=lambda *_: None,
                                    backup_today=lambda _ctx: folder,
                                    session_oid=lambda _db, _user, name: self.databases.get(name, [''])[0],
                                    inspect=lambda kind, ref: self.containers[ref]))


class Leftovers(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.server = Server(Path(folder.name).resolve())
        for patch in self.server.patches():
            patch.start()
            self.addCleanup(patch.stop)

    def run_tool(self, *args, fails=False):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            if fails:
                with self.assertRaises(SystemExit):
                    tool.main(list(args))
            else:
                tool.main(list(args))
        return out.getvalue()

    def verdicts(self):
        lines = [line.split() for line in self.run_tool('leftovers').splitlines()]
        return {(line[1], line[2]): line[0] for line in lines if line[0] in ('GO', 'KEEP')}

    def going(self):
        return {name for (_kind, name), verdict in self.verdicts().items() if verdict == 'GO'}

    def test_only_earlier_attempts_go(self):
        self.assertEqual(self.going(), {
            'jakh-demo-attempt-10-live-private', 'jakh-demo-%s-live-private' % FAILED, 'jakh-demo-%s-live-private' % LIVE,
            *('jakh-demo-release-%s-%s' % (part, run) for part in ('pg', 'upgrade', 'maintenance') for run in (FAILED, LIVE)),
            'jakh_next_' + flat(FAILED), 'jakh_before_c7_x', 'jakh_release_%s_next' % flat(FAILED),
            'attempt-10', FAILED, LIVE + '/rehearsal', FAILED_COMMIT, 'jakh-customer:failed'})

    def test_the_list_changes_nothing(self):
        before = sorted(self.server.base.rglob('*')), len(self.server.containers), len(self.server.images)
        self.run_tool('leftovers')
        self.assertEqual(before, (sorted(self.server.base.rglob('*')), len(self.server.containers), len(self.server.images)))

    def test_the_approved_list_goes_and_the_live_and_rollback_copies_stay(self):
        server = self.server
        code = re.search(r'clean ([0-9a-f]{12})$', self.run_tool('leftovers').strip())[1]
        self.assertIn('CLEANED', self.run_tool('clean', code))
        self.assertEqual({c['Name'] for c in server.containers.values()}, {
            '/jakh-db', '/jakh-website', '/jakh-pdf-before-init', '/jakh-demo-%s-live' % BEFORE, '/jakh-demo-%s-live' % LIVE})
        self.assertEqual(set(server.databases), {server.database, 'jakh_before_' + flat(LIVE), 'other'})
        self.assertEqual({p.name for p in server.store.iterdir()},
                         {server.database, 'jakh_release_%s_before' % flat(LIVE), 'unknown'})
        self.assertEqual([p.name for p in server.old.iterdir()], ['attempt-11'])
        self.assertEqual([p.name for p in server.runs.iterdir()], [LIVE])
        self.assertEqual([p.name for p in server.sources.iterdir()], [COMMIT])
        self.assertTrue((server.runs / LIVE / 'committed').is_file())
        self.assertEqual({tag for image in server.images.values() for tag in image['RepoTags']},
                         {'postgres:16', 'jakh-website:r40', 'jakh-demo-old:1', 'jakh-customer:live'})
        self.assertIn('NOTHING TO REMOVE', self.run_tool('leftovers'))

    def test_a_changed_list_or_wrong_code_removes_nothing(self):
        code = re.search(r'clean ([0-9a-f]{12})$', self.run_tool('leftovers').strip())[1]
        self.server.databases['jakh_next_new'] = ['17000', 0]
        count = len(self.server.containers)
        for args in (('clean', code), ('clean',), ('clean', '0' * 12)):
            self.assertIn('HOLD The list is not the one you approved', self.run_tool(*args, fails=True))
        self.assertEqual(len(self.server.containers), count)

    def test_nothing_goes_before_a_backup_of_the_live_release(self):
        with mock.patch.object(release, 'backup_today', lambda _ctx: self.server.base / '2026-12-30T020000Z'):
            code = re.search(r'clean ([0-9a-f]{12})$', self.run_tool('leftovers').strip())[1]
            self.assertIn('HOLD No scheduled backup of the live release yet', self.run_tool('clean', code, fails=True))
        self.assertIn('jakh_before_c7_x', self.server.databases)

    def test_what_was_shipped_or_rehearsed_for_the_next_release_stays(self):
        later = WENT_LIVE + dt.timedelta(hours=1)
        self.server.image('jakh-customer:next', later, erp=True)
        for path in (self.server.sources / NEXT_COMMIT, self.server.runs / '261231-ccccccc-r1'):
            self.server.folder(path)
            self.server.touch(path, later)
        self.server.container('jakh-demo-release-pg-261231-ccccccc-r1-rehearsal', 'postgres:16', later)
        self.assertFalse({'jakh-customer:next', NEXT_COMMIT, '261231-ccccccc-r1',
                          'jakh-demo-release-pg-261231-ccccccc-r1-rehearsal'} & self.going())

    def test_a_database_in_use_and_an_image_of_a_kept_container_stay(self):
        self.server.databases['jakh_before_c7_x'][1] = 1
        self.server.container('someone-elses', 'jakh-customer:failed', WENT_LIVE)
        self.assertFalse({'jakh_before_c7_x', 'jakh-customer:failed'} & self.going())

    def test_an_incomplete_rollback_copy_stops_everything(self):
        del self.server.databases['jakh_before_' + flat(LIVE)]
        self.assertIn('HOLD The rollback copy is not complete', self.run_tool('leftovers', fails=True))

    def test_not_at_night_nor_beside_the_reset(self):
        with mock.patch.object(release, 'now', lambda: dt.datetime(2026, 12, 31, 21, tzinfo=dt.timezone.utc)):
            self.assertIn('HOLD Not between', self.run_tool('leftovers', fails=True))
        with (self.server.state / 'reset.lock').open('rb') as lock:
            tool.fcntl.flock(lock, tool.fcntl.LOCK_EX)
            self.assertIn('HOLD the nightly reset', self.run_tool('leftovers', fails=True))

    def test_only_leftover_folders_and_databases_can_be_removed(self):
        ctx = self.server.observe()
        for item in ({'kind': 'folder', 'key': str(self.server.runs)}, {'kind': 'folder', 'key': '/etc'},
                     {'kind': 'filestore', 'key': str(self.server.store)}, {'kind': 'database', 'key': '16000', 'name': 'jakh_zero'}):
            with self.assertRaises(release.Hold):
                tool.remove({'name': 'x', **item}, ctx)
        self.assertIn('jakh_zero', self.server.databases)


class Driver(unittest.TestCase):
    def test_the_release_script_sends_only_the_tool_and_removes_it_again(self):
        path = ROOT / 'deploy/release/run_demo_release.sh'
        subprocess.run(['bash', '-n', str(path)], check=True)
        text = path.read_text()
        part = text[text.index('  leftovers|clean)\n'):text.index('  start)\n')]
        self.assertIn('deploy/cleanup/demo_leftovers.py', part)
        self.assertIn('rm -rf', part)
        for name in re.findall(r'deploy/[a-z_/]+\.py', part):
            self.assertTrue((ROOT / name).is_file(), name)


if __name__ == '__main__':
    unittest.main()
