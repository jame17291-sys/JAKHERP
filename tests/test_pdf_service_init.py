"""The owner-run PDF service --init helper (deploy/release/pdf_service_init.py and its transport).

A fake Docker host turns docker run/create arguments into inspect data the way the daemon
does for the flags the PDF service uses, so the helper's guards, its settings comparison,
the swap, the restore and the idempotent second run are exercised without a VM.
"""
import contextlib
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
import pdf_service_init as helper  # noqa: E402
import release as R  # noqa: E402

HELPER = 'deploy/release/pdf_service_init.py'
SCRIPT = 'deploy/release/run_pdf_service_init.sh'
OLD_IMAGE, APP_IMAGE = 'sha256:' + '1' * 64, 'sha256:' + '7' * 64
APP = 'jakh-demo-r37-live'
APPARMOR = ['--security-opt', 'apparmor=jakh-pdf']
MUTATING = ('run', 'create', 'update', 'stop', 'rename', 'start', 'rm', 'network', 'kill')
NOON = datetime.datetime(2026, 11, 15, 12, 0, tzinfo=datetime.timezone.utc)
# publish_public_r19.py added these to release.PDF_HARDENING when it started jakh-pdf-r19.
R19_LOG_OPTS = ['--log-opt', 'max-size=10m', '--log-opt', 'max-file=3']
R19_ROTATION = {'max-size': '10m', 'max-file': '3'}
# Once committed, the transport is checked against the commit that last changed the helper.
SOURCE = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--', HELPER, SCRIPT], cwd=ROOT, text=True).strip()
if SOURCE and subprocess.run(['git', 'diff', '--quiet', SOURCE, '--', HELPER, SCRIPT, 'deploy/release/release.py'], cwd=ROOT).returncode:
    SOURCE = ''  # being edited: check the working tree until it is committed


def source_bytes(path):
    if SOURCE:
        return subprocess.check_output(['git', 'show', SOURCE + ':' + path], cwd=ROOT)
    return (ROOT / path).read_bytes()


def size(value):
    units = {'k': 1 << 10, 'm': 1 << 20, 'g': 1 << 30}
    return int(value[:-1]) * units[value[-1]] if value[-1] in units else int(value)


class FakeHost:
    """Containers, images and units, as docker inspect and systemctl show them."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.containers, self.calls, self.units = {}, [], []
        self.images = {image: {'Env': ['PATH=/usr/local/bin:/usr/bin:/bin', 'LANG=C.UTF-8'], 'Labels': None}
                       for image in (OLD_IMAGE, APP_IMAGE)}
        self.render_ok, self.zombies_after, self.next_id, self.next_ip = True, 0, 1, 2
        self.zombies_before = 37

    def run(self, *args, check=True, capture=True, input=None, timeout=1800):
        args = [str(arg) for arg in args]
        self.calls.append(args)
        code, out = self.dispatch(args)
        if check and code:
            raise R.Stop('Command failed (%s): %s' % (code, ' '.join(args[:4])))
        return SimpleNamespace(returncode=code, stdout=out.encode(), stderr=b'')

    def mutations(self):
        return [call for call in self.calls if call[0] == 'docker' and call[1] in MUTATING]

    def dispatch(self, args):
        if args[0] == 'systemctl':
            return 0, ''.join('%s loaded active running JAKH job\n' % unit for unit in self.units)
        verb = args[1]
        if verb == 'ps':
            return 0, '\n'.join(name for name, info in self.containers.items() if info['State']['Running'])
        if verb == 'inspect':
            info = self.containers.get(args[-1])
            return (0, json.dumps([info])) if info else (1, '')
        if verb == 'image':
            return 0, json.dumps([{'Id': args[-1], 'Config': self.images[args[-1]]}])
        if verb in ('run', 'create'):
            return 0, self.create(args)
        if verb == 'exec':
            return self.exec(args) if args[2] in self.containers else (1, '')
        name = args[-1]
        info = self.containers.get(name)
        if verb in ('update', 'stop', 'start', 'rm') and info is None:
            return 1, ''
        if verb == 'rename' and (args[2] not in self.containers or args[3] in self.containers):
            return 1, ''
        if verb == 'update':
            info['HostConfig']['RestartPolicy'] = {'Name': args[3], 'MaximumRetryCount': 0}
        elif verb == 'stop':
            info['State']['Running'] = False
        elif verb == 'start':
            self.start(info)
        elif verb == 'rm':
            if info['State']['Running'] and '-f' not in args:
                return 1, ''
            del self.containers[name]
        elif verb == 'rename':
            info = self.containers.pop(args[2])
            info['Name'] = '/' + args[3]
            self.containers[args[3]] = info
        return 0, ''

    def create(self, args):
        rest = args[3:] if args[2] == '-d' else args[2:]
        host = {'NetworkMode': 'default', 'RestartPolicy': {'Name': 'no', 'MaximumRetryCount': 0}, 'LogConfig': {'Type': 'json-file', 'Config': {}},
                'Binds': None, 'CapDrop': None, 'CapAdd': None, 'SecurityOpt': None, 'Tmpfs': None, 'Init': None, 'ReadonlyRootfs': False,
                'Memory': 0, 'MemorySwap': 0, 'PidsLimit': None, 'ShmSize': 67108864, 'Privileged': False, 'IpcMode': 'private',
                'CgroupnsMode': 'private', 'Runtime': 'runc', 'ConsoleSize': [0, 0], 'MaskedPaths': ['/proc/kcore'], 'ReadonlyPaths': ['/proc/bus']}
        config = {'User': '', 'Env': [], 'Entrypoint': None, 'Cmd': None, 'Labels': {}, 'Tty': False, 'OpenStdin': False}
        aliases, name, image = [], None, None
        values = iter(rest)
        for flag in values:
            if flag == '--name':
                name = next(values)
            elif flag == '--init':
                host['Init'] = True
            elif flag == '--read-only':
                host['ReadonlyRootfs'] = True
            elif flag == '--user':
                config['User'] = next(values)
            elif flag == '--tmpfs':
                path, options = next(values).split(':', 1)
                host['Tmpfs'] = {**(host['Tmpfs'] or {}), path: options}
            elif flag == '--cap-drop':
                host['CapDrop'] = (host['CapDrop'] or []) + [next(values)]
            elif flag == '--security-opt':
                value = next(values)
                if value.startswith('seccomp='):  # the docker CLI sends the profile's compacted JSON
                    value = 'seccomp=' + json.dumps(json.loads(Path(value[8:]).read_text()), separators=(',', ':'))
                host['SecurityOpt'] = (host['SecurityOpt'] or []) + [value]
            elif flag == '--memory':
                host['Memory'] = size(next(values))
                host['MemorySwap'] = 2 * host['Memory']
            elif flag == '--pids-limit':
                host['PidsLimit'] = int(next(values))
            elif flag == '--shm-size':
                host['ShmSize'] = size(next(values))
            elif flag == '--log-driver':
                host['LogConfig'] = {'Type': next(values), 'Config': dict(host['LogConfig']['Config'])}
            elif flag == '--log-opt':
                key, value = next(values).split('=', 1)
                host['LogConfig']['Config'][key] = value
            elif flag == '--restart':
                host['RestartPolicy'] = {'Name': next(values), 'MaximumRetryCount': 0}
            elif flag == '--network':
                host['NetworkMode'] = next(values)
            elif flag == '--network-alias':
                aliases.append(next(values))
            elif flag == '-e':
                config['Env'].append(next(values))
            elif flag == '-v':
                host['Binds'] = (host['Binds'] or []) + [next(values)]
            elif flag == '--entrypoint':
                config['Entrypoint'] = [next(values)]
            elif flag.startswith('-'):
                raise AssertionError('flag the fake host does not know: ' + flag)
            else:
                image, config['Cmd'] = flag, list(values)
        if name in self.containers:
            raise AssertionError('docker refuses a second container named ' + name)
        config['Env'] = self.images[image]['Env'] + config['Env']
        # Like Docker's random IDs, distinct in their first 12 characters (kept-container names use them).
        identifier = '%012x' % (0xabc000 + self.next_id) + 'f' * 52
        self.next_id += 1
        info = {'Id': identifier, 'Name': '/' + name, 'Image': image, 'State': {'Running': False}, 'HostConfig': host, 'Config': config,
                'NetworkSettings': {'Networks': {host['NetworkMode']: {'Aliases': aliases or None, 'IPAddress': '', 'IPAMConfig': None,
                                                                         'Links': None, 'DriverOpts': None}}},
                'Mounts': [{'Type': 'bind', 'Source': bind.split(':')[0], 'Destination': bind.split(':')[1], 'RW': not bind.endswith(':ro')}
                           for bind in host['Binds'] or []]}
        self.containers[name] = info
        if args[1] == 'run':
            self.start(info)
        return identifier + '\n'

    def start(self, info):
        info['State']['Running'] = True
        for endpoint in info['NetworkSettings']['Networks'].values():
            endpoint['IPAddress'] = '10.67.0.%d' % self.next_ip
            if info['Id'][:12] not in (endpoint['Aliases'] or []):  # older daemons list the short ID too
                endpoint['Aliases'] = (endpoint['Aliases'] or []) + [info['Id'][:12]]
        self.next_ip += 1

    def exec(self, args):
        info = self.containers[args[2]]
        if not info['State']['Running']:
            return 1, ''
        code = args[5] if len(args) > 5 else ''
        pdf = self.containers.get(helper.PDF)
        if code == helper.PROCESS_SCAN:
            zombies = self.zombies_before if not info['HostConfig'].get('Init') else self.zombies_after
            return 0, json.dumps({'pid1': '/sbin/docker-init' if info['HostConfig'].get('Init') else '/usr/local/bin/python',
                                  'processes': 3 + zombies, 'zombies': zombies, 'zombie_names': ['chromium'] if zombies else [], 'tasks': 4})
        if code == helper.RESOLVE:
            running = [pdf['NetworkSettings']['Networks']['jakh-pdf-net']['IPAddress']] if pdf and pdf['State']['Running'] else []
            return 0, json.dumps(running)
        if code == helper.HEALTH_VIA_APP or '/health' in code:
            return (0, '{"ok": true, "browser": true}') if pdf and pdf['State']['Running'] else (1, '')
        if code == helper.SERVICE_FILES:
            return 0, json.dumps({'pdf_service.py': 'e' * 64, 'pdf_browser.py': 'b' * 64, 'reaps_as_pid1': False})
        if code == helper.RENDER:
            if not self.render_ok:
                return 1, ''
            return 0, 'PDF_INIT_RENDER ' + json.dumps({'rounds': 3, 'en': [67000] * 3, 'ar': [95000] * 3, 'seconds': [1.5] * 6})
        if 'STATUS' in code:
            return 0, 'STATUS 403\n'
        raise AssertionError('exec the fake host does not know')

    def add(self, args, networks=None):
        self.create(args)
        info = self.containers[args[args.index('--name') + 1]]
        for network, aliases in (networks or {}).items():
            info['NetworkSettings']['Networks'][network] = {'Aliases': aliases, 'IPAddress': '10.67.0.%d' % self.next_ip,
                                                            'IPAMConfig': None, 'Links': None, 'DriverOpts': None}
            self.next_ip += 1
        return info


class PdfServiceInit(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='jakh-pdf-init-')
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.host = FakeHost(self.folder)
        releases = self.folder / '.jakh-releases'
        (releases / 'public-r19-live-0123456789ab').mkdir(parents=True)
        (releases / 'public-r37-live-0123456789ab').mkdir(parents=True)
        secret = 'synthetic-' + 'x' * 40
        self.pdf_token = releases / 'public-r19-live-0123456789ab/pdf-token'
        self.app_token = releases / 'public-r37-live-0123456789ab/pdf-token'
        for path in (self.pdf_token, self.app_token):
            path.write_text(secret)
            path.chmod(0o400)
        self.results = releases
        old = R.pdf_run_args(helper.PDF, OLD_IMAGE, 'jakh-pdf-net', str(self.pdf_token), APPARMOR, helper.SECCOMP)
        old.remove('--init')  # as R19's start_pdf made it, with publish_public_r19.py's log rotation
        at = old.index('--log-driver') + 2
        old[at:at] = R19_LOG_OPTS
        self.host.add(old)
        self.host.add(['docker', 'run', '-d', '--name', APP, '--network', 'deploy_private', '--network-alias', 'app',
                       '-v', '%s:/run/control/pdf-token:ro' % self.app_token, '--entrypoint', 'python', APP_IMAGE, '-m', 'jakh_erp'],
                      networks={'jakh-pdf-net': None})
        self.old_id = self.host.containers[helper.PDF]['Id']
        self.host.calls.clear()

    def main(self, *extra, moment=NOON):
        out = io.StringIO()
        with mock.patch.object(R, 'run', self.host.run), mock.patch.object(R, 'user_namespaces', return_value={}), \
                mock.patch.object(R, 'pdf_security', return_value=list(APPARMOR)), \
                mock.patch.object(helper, 'sign_in_answers', return_value=True), \
                mock.patch.object(helper, 'own_unit', return_value='jakh-pdf-init-20261115T120000.service'), \
                mock.patch.object(helper, 'now', return_value=moment), mock.patch.object(helper, 'RESULTS', self.results), \
                mock.patch.object(helper, 'TOKEN_UID', os.getuid()), mock.patch.object(helper.os, 'geteuid', return_value=0), \
                mock.patch.object(helper.time, 'sleep'), contextlib.redirect_stdout(out):
            code = helper.main(['--source', 'c' * 40, *extra])
        lines = [line for line in out.getvalue().splitlines() if line.startswith(helper.MARKER)]
        self.assertEqual(len(lines), 1, out.getvalue())
        return code, json.loads(lines[0][len(helper.MARKER):])

    def test_replaces_with_init_from_the_app_image_and_keeps_the_previous_container(self):
        code, result = self.main()
        self.assertEqual(code, 0, result)
        self.assertTrue(result['passed'] and result['changed'])
        kept = helper.KEPT + self.old_id[:12]
        verbs = [call[1:3] if call[1] != 'run' else ['run'] for call in self.host.mutations()]
        self.assertEqual(verbs, [['create', '--name'], ['rm', helper.PROBE], ['update', '--restart'], ['stop', '--time'],
                                 ['rename', helper.PDF], ['run']])
        run = self.host.mutations()[-1]
        self.assertEqual(run[run.index('--name') + 1:run.index('--name') + 3], [helper.PDF, '--init'])
        for flag in R.PDF_HARDENING + APPARMOR + ['%s:/run/control/pdf-token:ro' % self.pdf_token, '--network-alias', 'pdf', APP_IMAGE]:
            self.assertIn(flag, run)
        self.assertEqual(run[run.index('json-file') + 1:run.index('json-file') + 5], ['--log-opt', 'max-file=3', '--log-opt', 'max-size=10m'])
        new, previous = self.host.containers[helper.PDF], self.host.containers[kept]
        self.assertEqual((new['Image'], new['HostConfig']['Init'], new['State']['Running']), (APP_IMAGE, True, True))
        self.assertEqual(new['HostConfig']['LogConfig'], {'Type': 'json-file', 'Config': R19_ROTATION}, 'R19 log rotation is kept')
        self.assertEqual(result['log_options'], R19_ROTATION)
        self.assertEqual((previous['Id'], previous['State']['Running'], previous['HostConfig']['RestartPolicy']['Name']), (self.old_id, False, 'no'))
        self.assertNotIn(helper.PROBE, self.host.containers)
        self.assertEqual(result['previous']['zombies'], 37)
        self.assertEqual(result['checks']['after_renders']['zombies'], 0)
        self.assertEqual(result['checks']['renders']['ar'], [95000] * 3)
        self.assertEqual(result['checks']['pid1'], '/sbin/docker-init')
        self.assertNotIn('synthetic-', json.dumps(result), 'the token is never printed')
        saved = json.loads(Path(result['result_file']).read_text())
        self.assertEqual(saved['kept'], kept)
        self.assertEqual(oct(Path(result['result_file']).stat().st_mode & 0o777), '0o600')

        # A second run finds it in place and only checks: nothing is created, stopped or renamed.
        self.host.calls.clear()
        code, again = self.main()
        self.assertEqual((code, again['already_in_place'], again['changed'], again['passed']), (0, True, False, True))
        self.assertEqual(self.host.mutations(), [])

    def test_after_the_next_release_it_moves_the_init_container_to_the_new_app_image(self):
        """R39 (15 November 2026): jakh-pdf-r19 already runs with --init, on R38's image. After the
        next release only the app image differs, so a rerun replaces it again from the new app's
        image (its pdf_service.py) instead of only checking; the earlier kept container stays."""
        code, first = self.main()
        self.assertEqual((code, first['changed']), (0, True), first)
        on_init = self.host.containers[helper.PDF]
        self.assertEqual((on_init['Image'], on_init['HostConfig']['Init']), (APP_IMAGE, True))
        # The release: a new app image, the previous app stopped and kept, the same token contents.
        new_image = 'sha256:' + '9' * 64
        self.host.images[new_image] = dict(self.host.images[APP_IMAGE])
        self.host.containers[APP]['State']['Running'] = False
        token = self.folder / '.jakh-releases/public-r39-live-0123456789ab/pdf-token'
        token.parent.mkdir()
        token.write_text(self.app_token.read_text())
        token.chmod(0o400)
        self.host.add(['docker', 'run', '-d', '--name', 'jakh-demo-r39-live', '--network', 'deploy_private', '--network-alias', 'app',
                       '-v', '%s:/run/control/pdf-token:ro' % token, '--entrypoint', 'python', new_image, '-m', 'jakh_erp'],
                      networks={'jakh-pdf-net': None})
        self.host.calls.clear()
        code, plan = self.main('--plan')
        self.assertEqual((code, plan['passed'], plan['changed'], plan.get('already_in_place')), (0, True, False, None), plan)
        self.assertEqual(plan['probe'], 'identical settings except --init')
        self.assertEqual(self.host.containers[helper.PDF]['Id'], on_init['Id'], 'a plan touches nothing')
        code, result = self.main()
        self.assertEqual((code, result['passed'], result['changed'], result['app'], result['app_release']),
                         (0, True, True, 'jakh-demo-r39-live', 39), result)
        self.assertEqual(result['previous']['image'], APP_IMAGE)
        self.assertTrue(result['previous']['init'])
        new = self.host.containers[helper.PDF]
        self.assertEqual((new['Image'], new['HostConfig']['Init'], new['State']['Running']), (new_image, True, True))
        self.assertEqual(new['HostConfig']['LogConfig'], {'Type': 'json-file', 'Config': R19_ROTATION})
        self.assertEqual(result['kept'], helper.KEPT + on_init['Id'][:12])
        kept = self.host.containers[result['kept']]
        self.assertEqual((kept['Image'], kept['State']['Running'], kept['HostConfig']['RestartPolicy']['Name']), (APP_IMAGE, False, 'no'))
        self.assertIn(helper.KEPT + self.old_id[:12], self.host.containers, 'the R19 container kept by the first run stays')
        self.host.calls.clear()
        code, again = self.main()
        self.assertEqual((code, again['already_in_place'], again['changed']), (0, True, False))
        self.assertEqual(self.host.mutations(), [])

    def test_a_failed_check_puts_the_previous_container_back(self):
        for failure in ('render', 'zombies'):
            with self.subTest(failure=failure):
                self.setUp()
                self.host.render_ok = failure != 'render'
                self.host.zombies_after = 3 if failure == 'zombies' else 0
                code, result = self.main()
                self.assertEqual(code, 1, result)
                self.assertTrue(result['changed'] and result['restored'] and not result['passed'])
                pdf = self.host.containers[helper.PDF]
                self.assertEqual((pdf['Id'], pdf['State']['Running'], pdf['HostConfig']['RestartPolicy']['Name']),
                                 (self.old_id, True, 'unless-stopped'))
                self.assertEqual(sorted(self.host.containers), sorted([helper.PDF, APP]), 'the new container is removed')
                self.assertNotIn('by_hand', result)

    def test_plan_changes_nothing_but_the_stopped_probe(self):
        code, result = self.main('--plan')
        self.assertEqual((code, result['passed'], result['changed'], result['probe']), (0, True, False, 'identical settings except --init'))
        self.assertEqual([call[1] for call in self.host.mutations()], ['create', 'rm'])
        self.assertEqual(self.host.containers[helper.PDF]['Id'], self.old_id)

    def test_refuses_before_any_change(self):
        cases = {
            'another job': lambda: setattr(self.host, 'units', ['jakh-ai-checks-20261115T130000.service']),
            'nightly reset': None,
            'two live apps': lambda: self.host.add(['docker', 'run', '-d', '--name', 'jakh-demo-r38-live', '--network', 'deploy_private',
                                                    '--network-alias', 'app', '--entrypoint', 'python', APP_IMAGE]),
            'not the reviewed container': lambda: self.host.containers[helper.PDF]['HostConfig'].update(PidsLimit=None),
            'another log driver': lambda: self.host.containers[helper.PDF]['HostConfig']['LogConfig'].update(Type='local'),
            'a log option not kept': lambda: self.host.containers[helper.PDF]['HostConfig']['LogConfig']['Config'].update(tag='{{.Name}}'),
            'an odd log option value': lambda: self.host.containers[helper.PDF]['HostConfig']['LogConfig']['Config'].update({'max-size': '10m; x'}),
            'another token': lambda: (self.app_token.chmod(0o600), self.app_token.write_text('other-' + 'y' * 40), self.app_token.chmod(0o400)),
            'token readable by others': lambda: self.pdf_token.chmod(0o444),
            'not running': lambda: self.host.containers[helper.PDF]['State'].update(Running=False),
        }
        for case, change in cases.items():
            with self.subTest(case=case):
                self.setUp()
                if change:
                    change()
                code, result = self.main(moment=NOON.replace(hour=22, minute=5) if case == 'nightly reset' else NOON)
                self.assertEqual(code, 2, result)
                self.assertFalse(result['changed'])
                self.assertTrue(result['refused'])
                self.assertEqual(self.host.mutations(), [], 'refused before anything was created or stopped')
                self.assertEqual(self.host.containers[helper.PDF]['Id'], self.old_id)

    def test_a_container_without_log_rotation_is_recreated_without_it(self):
        """As release.py start_pdf alone makes it (no publish_public_r19.py --log-opt)."""
        self.host.containers[helper.PDF]['HostConfig']['LogConfig']['Config'] = {}
        code, result = self.main()
        self.assertEqual(code, 0, result)
        self.assertEqual(result['log_options'], {})
        self.assertNotIn('--log-opt', self.host.mutations()[-1])
        self.assertEqual(self.host.containers[helper.PDF]['HostConfig']['LogConfig'], {'Type': 'json-file', 'Config': {}})

    def test_the_15_november_refusal_is_now_accepted(self):
        """The first owner plan (13:46 UTC) refused jakh-pdf-r19 on HostConfig.LogConfig alone."""
        old = self.host.containers[helper.PDF]
        settings = helper.settings(old, self.host.images[OLD_IMAGE])
        without = helper.recipe(str(self.pdf_token), ['apparmor=jakh-pdf'], helper.canonical_digest(helper.SECCOMP.read_text()))
        self.assertEqual(helper.recipe_gaps(settings, without), ['HostConfig.LogConfig'])
        kept = helper.recipe(str(self.pdf_token), ['apparmor=jakh-pdf'], helper.canonical_digest(helper.SECCOMP.read_text()),
                             helper.log_rotation(settings))
        self.assertEqual(helper.recipe_gaps(settings, kept), [])
        code, result = self.main('--plan')
        self.assertEqual((code, result['passed'], result['probe']), (0, True, 'identical settings except --init'), result)

    def test_named_gaps_and_the_probe_refuse_a_change_beyond_init(self):
        self.host.containers[helper.PDF]['HostConfig']['PidsLimit'] = None
        code, result = self.main()
        self.assertIn('HostConfig.PidsLimit', result['refused'])
        self.setUp()
        # An extra setting the recipe does not name (here a label) would be lost: the probe refuses.
        self.host.containers[helper.PDF]['Config']['Labels'] = {'operator.note': 'kept by hand'}
        code, result = self.main()
        self.assertEqual(code, 2)
        self.assertIn('labels', result['refused'])
        self.assertEqual([call[1] for call in self.host.mutations()], ['create', 'rm'])

    def test_settings_ignore_daemon_defaults_and_the_inline_profile_format(self):
        old = json.loads(json.dumps(self.host.containers[helper.PDF]))
        new = json.loads(json.dumps(old))
        image = self.host.images[OLD_IMAGE]
        new['HostConfig'].update(Init=True, ConsoleSize=[24, 80], MaskedPaths=['/proc/acpi'])
        new['HostConfig']['SecurityOpt'] = [option if not option.startswith('seccomp=')
                                            else 'seccomp=' + json.dumps(json.loads(option[8:]), indent=2) for option in new['HostConfig']['SecurityOpt']]
        new['Id'] = 'f' * 64
        new['NetworkSettings']['Networks']['jakh-pdf-net']['Aliases'] = ['pdf', 'f' * 12]
        self.assertEqual(helper.differences(helper.settings(new, image), helper.settings(old, image)), [])
        new['HostConfig']['Memory'] = 2 << 30
        self.assertEqual(helper.differences(helper.settings(new, image), helper.settings(old, image)), ['host.Memory'])
        self.assertEqual(helper.security_options(['no-new-privileges:true']), ['no-new-privileges'])

    def test_recipe_covers_every_hardening_flag(self):
        recipe = helper.recipe('/private/token', ['apparmor=jakh-pdf'], 'd' * 64)
        self.assertEqual((recipe['host']['PidsLimit'], recipe['host']['Memory'], recipe['host']['ShmSize']), (256, 1 << 30, 256 << 20))
        self.assertEqual(recipe['host']['Tmpfs'], {'/tmp': 'rw,noexec,nosuid,size=256m'})
        self.assertEqual(recipe['host']['SecurityOpt'], sorted(['no-new-privileges', 'apparmor=jakh-pdf', 'seccomp=sha256:' + 'd' * 64]))
        self.assertEqual(recipe['user'], '101:101')
        self.assertEqual(R.PDF_INIT, ['--init'])

    def test_its_own_unit_is_not_another_job(self):
        self.host.units = ['jakh-pdf-init-20261115T120000.service', 'jakh-backup.service']
        with mock.patch.object(R, 'run', self.host.run):
            self.assertEqual(helper.busy_units('jakh-pdf-init-20261115T120000.service'), ['jakh-backup.service'])
        self.assertTrue(helper.in_reset_window(NOON.replace(hour=21, minute=55)))
        self.assertFalse(helper.in_reset_window(NOON.replace(hour=23, minute=0)))


class Transport(unittest.TestCase):
    def setUp(self):
        self.text = source_bytes(SCRIPT).decode()

    def test_shell_refuses_anything_but_one_full_commit_and_optional_plan(self):
        subprocess.run(['bash', '-n'], input=self.text, text=True, check=True)
        for args in ([], ['37d2e7b'], ['X' * 40], ['a' * 40, '--now'], ['a' * 40, '--plan', 'more']):
            result = subprocess.run(['bash', '-s', '--', *args], input=self.text, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 2, args)
            self.assertIn('full reviewed PDF service init commit', result.stderr)
            self.assertEqual(result.stdout, '', 'nothing fetched or shipped')

    def test_ships_exactly_the_pinned_files_and_runs_them_in_a_unit(self):
        paths = re.findall(r'^  ((?:deploy)/[^\s]+)', self.text, re.M)
        pins = {path: sha for sha, path in re.findall(r'"([a-f0-9]{64})" "\$JAKH_PDF_TOOLS/([^"]+)"', self.text)}
        self.assertEqual(sorted(paths), sorted(pins))
        self.assertEqual(set(paths), {'deploy/pdf/chromium-seccomp.json', HELPER, 'deploy/release/release.py'})
        for path, sha in pins.items():
            self.assertEqual(hashlib.sha256(source_bytes(path)).hexdigest(), sha, path)
        self.assertEqual(pins['deploy/pdf/chromium-seccomp.json'], R.PDF_SECCOMP_SHA256)
        for term in ('sha256sum --check -', 'sudo systemd-run --wait --collect --unit "$JAKH_PDF_UNIT"', 'JAKH_PDF_UNIT="jakh-pdf-init-',
                     HELPER + '" \\\n      --source', 'journalctl -u "$JAKH_PDF_UNIT"'):
            self.assertIn(term, self.text)
        self.assertRegex(self.text, r'\[ "\$\(hostname\)" = [a-z][a-z0-9-]+ \]')
        self.assertNotIn('/Users/', self.text)
        self.assertNotRegex(self.text, r'docker (run|rm|stop)|rm -rf')
        with tempfile.TemporaryDirectory() as folder:
            for path in paths:
                target = Path(folder) / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source_bytes(path))
            result = subprocess.run([sys.executable, '-B', str(Path(folder) / HELPER), '--help'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('--plan', result.stdout)


if __name__ == '__main__':
    unittest.main()
