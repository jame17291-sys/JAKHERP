"""Release controller safety gates, with Docker simulated (no containers are touched)."""
from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_release_controller', ROOT / 'deploy/release/release.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)
spec = importlib.util.spec_from_file_location('jakh_release_launcher_identity', ROOT / 'deploy/release/promoted_launcher.py')
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)
spec = importlib.util.spec_from_file_location('jakh_gateway_config_for_release', ROOT / 'deploy/release/gateway_config.py')
gateway_config = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gateway_config)
spec = importlib.util.spec_from_file_location('jakh_crm_release_for_release', ROOT / 'deploy/release/crm_release.py')
crm_release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(crm_release)


def r6_gateway_base():
    """The committed gateway/nginx.conf without its generated customer entries and JAKH CRM's entry,
    and with jakh.net's ERP paths served as before website-only: what r6 installed."""
    text = crm_release.without_crm(gateway_config.strip((ROOT / 'gateway/nginx.conf').read_text()))
    return gateway_config.with_erp_paths(text)


class ReleaseController(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='jakh-release-controller-')
        self.addCleanup(self.temporary.cleanup)
        patcher = mock.patch.object(release, 'RELEASE_ROOT', Path(self.temporary.name) / 'root')
        patcher.start()
        self.addCleanup(patcher.stop)
        # Tests set the runtime-installed list themselves where it matters.
        runtime = mock.patch.object(release, 'INSTALL_FROM_RUNTIME', ())
        runtime.start()
        self.addCleanup(runtime.stop)

    def live(self, image=None, running=True):
        image = image or release.PARENT_IMAGE
        return mock.patch.multiple(release, running=mock.Mock(return_value=running),
                                   inspect=mock.Mock(return_value={'Image': image}), exists=mock.Mock(return_value=False))

    def test_stages_refuse_to_run_out_of_order(self):
        for stage in (release.stage_backup, release.stage_rehearse, release.stage_cutover, release.stage_rollback):
            with self.subTest(stage=stage.__name__), self.live(), self.assertRaises(release.Stop):
                stage(None)

    def test_build_refuses_when_live_is_not_the_observed_image(self):
        with self.live(image='sha256:' + 'f' * 64), self.assertRaises(release.Stop) as stopped:
            release.stage_build(None)
        self.assertIn('parent image', str(stopped.exception))

    def test_cutover_requires_a_passed_rehearsal(self):
        release.receipt('build', {'candidate_image_id': 'sha256:' + 'b' * 64})
        release.receipt('rehearse', {'passed': False})
        with self.live(), self.assertRaises(release.Stop) as stopped:
            release.stage_cutover(None)
        self.assertIn('Rehearsal did not pass', str(stopped.exception))

    def test_accepting_a_rehearsal_tolerates_only_known_limitations_and_framework_tables(self):
        good = {'login': True, 'pdf_through_service': True, 'reviewed_gap': False,
                'business_counts_changed': {'orm_signaling_registry': [10, 19]}}
        known = mock.patch.dict(release.KNOWN_LIMITATIONS, {'reviewed_gap': 'Reviewed and accepted'})
        known.start()
        self.addCleanup(known.stop)
        release.receipt('rehearse', {'passed': False, 'results': good})
        with mock.patch.object(release, 'clean_rehearsal'), mock.patch.object(release, 'exists', return_value=False):
            release.stage_accept_rehearsal(None)
        self.assertTrue(release.read_receipt('rehearse')['passed'])
        for bad in ({**good, 'login': False}, {**good, 'pdf_through_service': False},
                    {**good, 'business_counts_changed': {'account_move': [30, 31]}}):
            release.receipt('rehearse', {'passed': False, 'results': bad})
            with self.subTest(bad=bad), mock.patch.object(release, 'clean_rehearsal'), \
                    mock.patch.object(release, 'exists', return_value=False), self.assertRaises(release.Stop):
                release.stage_accept_rehearsal(None)

    def test_accepting_a_rehearsal_reports_whether_its_kept_stack_is_gone(self):
        # r9: the failed rehearsal's receipt said false; accepting it removes the stack and measures again.
        release.receipt('rehearse', {'passed': False, 'disposable_stack_removed': False, 'results': {'login': True}})
        with mock.patch.object(release, 'clean_rehearsal') as clean, mock.patch.object(release, 'exists', return_value=False):
            release.stage_accept_rehearsal(None)
        clean.assert_called_once()
        self.assertIs(release.read_receipt('rehearse')['disposable_stack_removed'], True)
        left = release.REHEARSAL + '-db'
        with mock.patch.object(release, 'clean_rehearsal'), \
                mock.patch.object(release, 'exists', side_effect=lambda name: name == left):
            release.stage_accept_rehearsal(None)
        self.assertIs(release.read_receipt('rehearse')['disposable_stack_removed'], False)

    def test_pdf_checks_block_since_r5(self):
        self.assertEqual(release.KNOWN_LIMITATIONS, {})

    def test_pdf_service_runs_with_the_reviewed_restrictions_token_and_seccomp(self):
        calls = []

        def fake_run(*args, check=True, **kwargs):
            calls.append([str(arg) for arg in args])
            return SimpleNamespace(returncode=0, stdout=b'{"ok": true, "browser": true}', stderr=b'')

        release.RELEASE_ROOT.mkdir(parents=True)
        with mock.patch.multiple(release, run=fake_run, user_namespaces=mock.Mock(return_value={'max_user_namespaces': '1000'}),
                                 pdf_seccomp=mock.Mock(return_value=Path('/reviewed/chromium-seccomp.json'))), \
                mock.patch.object(release.os, 'chown'):
            self.assertTrue(release.start_pdf('jakh-pdf-test', 'sha256:' + 'b' * 64, 'jakh-pdf-test-net'))
        command = calls[0]
        for flag in ('--read-only', '--cap-drop', 'no-new-privileges', 'seccomp=/reviewed/chromium-seccomp.json',
                     '--memory', '--pids-limit', 'jakh-pdf-test-net', 'pdf', release.PDF_SERVICE):
            self.assertIn(flag, command)
        # docker-init reaps what Chromium leaves behind (15 November 2026: 161 zombies hit --pids-limit).
        self.assertEqual(command[command.index('--name') + 2], '--init')
        self.assertEqual(command[command.index('--init') + 1:command.index('--init') + 1 + len(release.PDF_HARDENING)],
                         release.PDF_HARDENING, 'every hardening flag is kept')
        self.assertNotIn('--no-sandbox', ' '.join(command))
        self.assertIn('%s:%s/pdf-token:ro' % (release.RELEASE_ROOT / 'pdf-token', release.CONTROL), command)
        token = release.RELEASE_ROOT / 'pdf-token'
        self.assertGreaterEqual(len(token.read_text()), 32)
        self.assertEqual(oct(token.stat().st_mode & 0o777), '0o400')

    def test_pdf_service_refuses_hosts_without_user_namespaces_and_changed_seccomp(self):
        with mock.patch.object(release, 'user_namespaces', return_value={'unprivileged_userns_clone': '0', 'max_user_namespaces': '1000'}), \
                self.assertRaises(release.Stop):
            release.start_pdf('jakh-pdf-test', 'sha256:' + 'b' * 64, 'net')
        self.assertFalse(release.user_namespaces_allowed({'max_user_namespaces': '1000', 'apparmor_restrict_unprivileged_userns': '1'}))
        with tempfile.TemporaryDirectory() as folder:
            profile = Path(folder) / 'deploy/pdf/chromium-seccomp.json'
            profile.parent.mkdir(parents=True)
            profile.write_text('{"defaultAction": "SCMP_ACT_ALLOW"}')
            with mock.patch.object(release, 'SOURCE', Path(folder)), self.assertRaises(release.Stop):
                release.pdf_seccomp()
        self.assertEqual(release.file_sha(ROOT / 'deploy/pdf/chromium-seccomp.json'), release.PDF_SECCOMP_SHA256)

    RESTRICTED = {'unprivileged_userns_clone': None, 'max_user_namespaces': '1000', 'apparmor_restrict_unprivileged_userns': '1'}

    def test_ubuntu_restricted_host_needs_the_reviewed_apparmor_profile(self):
        calls = []

        def fake_run(*args, check=True, **kwargs):
            calls.append([str(arg) for arg in args])
            return SimpleNamespace(returncode=0, stdout=b'{"ok": true, "browser": true}', stderr=b'')

        release.RELEASE_ROOT.mkdir(parents=True)
        common = dict(run=fake_run, user_namespaces=mock.Mock(return_value=self.RESTRICTED),
                      pdf_seccomp=mock.Mock(return_value=Path('/reviewed/chromium-seccomp.json')))
        with mock.patch.multiple(release, pdf_apparmor_ready=mock.Mock(return_value=False), **common), \
                mock.patch.object(release.os, 'chown'), self.assertRaisesRegex(release.Stop, 'pdf-apparmor'):
            release.start_pdf('jakh-pdf-test', 'sha256:' + 'b' * 64, 'net')
        self.assertEqual(calls, [], 'no container starts without the profile')
        with mock.patch.multiple(release, pdf_apparmor_ready=mock.Mock(return_value=True), **common), \
                mock.patch.object(release.os, 'chown'):
            self.assertTrue(release.start_pdf('jakh-pdf-test', 'sha256:' + 'b' * 64, 'net'))
        self.assertIn('apparmor=jakh-pdf', calls[0])
        self.assertIn('--cap-drop', calls[0])
        self.assertTrue(release.user_namespaces_allowed(self.RESTRICTED, apparmor_profile=True))
        self.assertFalse(release.user_namespaces_allowed(dict(self.RESTRICTED, max_user_namespaces='0'), apparmor_profile=True))

    def test_apparmor_profile_is_reviewed_and_only_adds_user_namespaces(self):
        profile = (ROOT / 'deploy/pdf/apparmor-jakh-pdf.txt').read_text()
        self.assertEqual(release.file_sha(ROOT / 'deploy/pdf/apparmor-jakh-pdf.txt'), release.PDF_APPARMOR_SHA256)
        self.assertIn('profile jakh-pdf ', profile)
        self.assertIn('  userns,', profile)
        for denied in ('deny mount,', 'deny @{PROC}/kcore rwklx,', 'deny /sys/kernel/security/** rwklx,'):
            self.assertIn(denied, profile)
        with tempfile.TemporaryDirectory() as folder:
            changed = Path(folder) / 'deploy/pdf/apparmor-jakh-pdf.txt'
            changed.parent.mkdir(parents=True)
            changed.write_text(profile.replace('  deny mount,\n', ''))
            with mock.patch.object(release, 'SOURCE', Path(folder)), self.assertRaises(release.Stop):
                release.pdf_apparmor_source()

    def test_pdf_apparmor_stage_installs_and_loads_only_the_reviewed_profile(self):
        folder = Path(self.temporary.name)
        apparmor_dir, profiles = folder / 'apparmor.d', folder / 'profiles'
        apparmor_dir.mkdir()
        calls = []

        def fake_run(*args, check=True, **kwargs):
            calls.append([str(arg) for arg in args])
            if '--replace' in calls[-1]:
                profiles.write_text('docker-default (enforce)\njakh-pdf (enforce)\n')
            return SimpleNamespace(returncode=0, stdout=b'', stderr=b'')

        patches = dict(run=fake_run, SOURCE=ROOT, APPARMOR_DIR=apparmor_dir, APPARMOR_PROFILES=profiles,
                       user_namespaces=mock.Mock(return_value=self.RESTRICTED))
        with mock.patch.multiple(release, **patches), mock.patch.object(release.shutil, 'which', return_value='/sbin/apparmor_parser'), \
                mock.patch.object(release.os, 'chown'), redirect_stdout(io.StringIO()):
            release.stage_pdf_apparmor(None)
        installed = apparmor_dir / 'jakh-pdf'
        self.assertEqual(release.file_sha(installed), release.PDF_APPARMOR_SHA256)
        self.assertEqual(oct(installed.stat().st_mode & 0o777), '0o644')
        self.assertIn('--skip-kernel-load', calls[0])
        self.assertEqual(calls[1][1:], ['--replace', '--write-cache', str(installed)])
        receipt = json.loads((release.RELEASE_ROOT / 'pdf-apparmor.receipt.json').read_text())
        self.assertEqual((receipt['profile'], receipt['sha256']), ('jakh-pdf', release.PDF_APPARMOR_SHA256))
        # A different profile under the same name is never overwritten.
        installed.write_text('profile jakh-pdf {}\n')
        calls.clear()
        with mock.patch.multiple(release, **patches), mock.patch.object(release.shutil, 'which', return_value='/sbin/apparmor_parser'), \
                self.assertRaisesRegex(release.Stop, 'different'):
            release.stage_pdf_apparmor(None)
        self.assertEqual(calls, [])
        # Hosts without the AppArmor restriction do not need it.
        patches['user_namespaces'] = mock.Mock(return_value={'max_user_namespaces': '1000'})
        with mock.patch.multiple(release, **patches), self.assertRaisesRegex(release.Stop, 'not needed'):
            release.stage_pdf_apparmor(None)

    def test_pdf_network_refuses_a_subnet_in_use(self):
        create = mock.Mock()
        with mock.patch.multiple(release, exists_network=mock.Mock(return_value=False),
                                 docker_subnets=mock.Mock(return_value={release.PDF_SUBNET: 'someone-else'}),
                                 run=create), self.assertRaises(release.Stop):
            release.pdf_network(release.PDF_NET, release.PDF_SUBNET)
        create.assert_not_called()

    def test_the_new_erp_gets_the_service_address_and_token(self):
        calls = []
        facts = Path(self.temporary.name) / 'facts.json'
        facts.write_text(json.dumps({'db_ip': '10.64.0.66'}))
        release.RELEASE_ROOT.mkdir(parents=True)
        with mock.patch.object(release, 'run', side_effect=lambda *args, **kwargs: calls.append([str(a) for a in args])), \
                mock.patch.object(release.os, 'chown'):
            release.run_app('app', 'img', 'net', 'vol', facts, Path('/launcher.py'), extra_networks=['pdf-net'], aliases=[None], pdf=True)
        create = calls[0]
        self.assertIn('JAKH_PDF_SERVICE_URL=http://pdf:%d/render' % release.PDF_PORT, create)
        self.assertIn('JAKH_PDF_SERVICE_TOKEN_FILE=%s/pdf-token' % release.CONTROL, create)
        self.assertIn(['docker', 'network', 'connect', 'pdf-net', 'app'], calls)

    # ---------------------------------------------------------------- r6: workers, gateway, parent PDF

    def cutover_steps(self, gateway=True):
        release.receipt('build', {'candidate_image_id': 'sha256:' + 'b' * 64})
        release.receipt('rehearse', {'passed': True})
        if gateway:
            release.receipt('gateway', {'sha256': release.GATEWAY_SHA256})
        (release.RELEASE_ROOT / 'launcher-facts.private.json').write_text(json.dumps({'db_ip': '10.64.0.66'}))

        def inspect(name):
            address = '10.64.0.66' if name == release.LIVE_DB else '10.64.0.67'
            return {'Image': release.PARENT_IMAGE, 'NetworkSettings': {'Networks': {release.DB_NET: {'IPAddress': address}}}}
        steps = mock.Mock()
        steps.backup_into.return_value = {'dump_sha256': 'e' * 64, 'counts': {}}
        steps.checks.return_value = ({'login': True}, {})
        steps.pdf_check.return_value = True
        steps.evented_port_status.return_value = 101
        steps.websocket_status.return_value = 101
        steps.wait_http.return_value = True
        # r7 to r15 do not change the gateway: the live file must be this checkout's reviewed one.
        source = Path(self.temporary.name) / 'cutover-source'
        (source / 'gateway').mkdir(parents=True, exist_ok=True)
        (source / 'gateway/nginx.conf').write_text('# reviewed gateway\n')
        self.live_gateway = Path(self.temporary.name) / 'live-gateway.conf'
        self.live_gateway.write_text('# reviewed gateway\n')
        patches = dict(SOURCE=source, gateway_conf_path=lambda: self.live_gateway,
                       running=lambda name: name in (release.LIVE_APP, release.PARENT_PDF_APP), exists=lambda name: False,
                       inspect=inspect, gateway_port=lambda: 8810, db_env=lambda: 'odoo', pdf_network=steps.pdf_network,
                       stop_app=steps.stop_app, backup_into=steps.backup_into, upgrade=steps.upgrade, start_pdf=steps.start_pdf,
                       run_app=steps.run_app, wait_http=steps.wait_http, checks=steps.checks, pdf_check=steps.pdf_check,
                       evented_port_status=steps.evented_port_status, websocket_status=steps.websocket_status, run=steps.run,
                       restart_check=lambda name: (True, ''))
        return steps, patches

    def test_build_checks_the_same_start_script_the_launcher_requires(self):
        self.assertEqual(release.ENTRY_SHA256, release.sha(launcher.ENTRY_TEXT))
        self.assertEqual(release.ENTRY_SCRIPT, '/opt/jakh-runtime/' + launcher.ENTRY_SCRIPT)

    def test_cutover_needs_the_gateway_stage_before_a_multi_process_erp(self):
        self.assertIn(release.WORKERS, launcher.WORKER_CHOICES)
        self.assertGreater(release.WORKERS, 0)
        steps, patches = self.cutover_steps(gateway=False)
        with mock.patch.multiple(release, **{**patches, 'GATEWAY_CHANGES': True}), self.assertRaises(release.Stop) as stopped:
            release.stage_cutover(None)
        self.assertIn('gateway', str(stopped.exception))
        steps.stop_app.assert_not_called()

    def test_a_second_cutover_after_a_rollback_stops_nothing_while_the_first_backup_is_there(self):
        """r10, 25 October 2026: rolled back after a passed cut-over. Cutting over again would have
        stopped the live ERP and then failed creating final-backup, which already existed."""
        steps, patches = self.cutover_steps(gateway=False)
        (release.RELEASE_ROOT / 'final-backup').mkdir()
        with mock.patch.multiple(release, **patches), self.assertRaisesRegex(release.Stop, 'earlier cut-over'):
            release.stage_cutover(None)
        steps.stop_app.assert_not_called()
        steps.run.assert_not_called()
        steps.backup_into.assert_not_called()

    def test_a_release_that_keeps_the_gateway_needs_the_live_file_to_be_the_reviewed_one(self):
        self.assertFalse(release.GATEWAY_CHANGES, 'r15 keeps the gateway')
        steps, patches = self.cutover_steps(gateway=False)
        self.live_gateway.write_text('# changed by hand\n')
        with mock.patch.multiple(release, **patches), self.assertRaisesRegex(release.Stop, "not this checkout's reviewed"):
            release.stage_cutover(None)
        steps.stop_app.assert_not_called()
        with mock.patch.multiple(release, **patches), self.assertRaisesRegex(release.Stop, 'does not change the gateway'):
            release.stage_gateway(None)

    def test_the_erp_is_checked_at_its_own_address_and_the_website_at_jakh_net(self):
        spec = importlib.util.spec_from_file_location('jakh_gateway_for_release_hosts', ROOT / 'deploy/release/gateway_config.py')
        gateway = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gateway)
        self.assertEqual('https://' + release.WEBSITE_ONLY['jakh.net'], gateway.WEBSITE_ONLY_TARGET)
        seen = {}
        with mock.patch.object(sys, 'argv', ['release.py', 'restart-check', '--tenant', 'demo']), \
                mock.patch.object(release.os, 'geteuid', return_value=0), mock.patch.dict(release.os.environ, {'SUDO_USER': 'op'}), \
                mock.patch.object(release, 'select_tenant', lambda name: None), \
                mock.patch.dict(release.STAGES, {'restart-check': lambda args: seen.update(erp=release.HOSTNAME, website=release.WEBSITE_HOST)}), \
                mock.patch.multiple(release, HOSTNAME='jakh.net', WEBSITE_HOST='x'):
            release.main()
        self.assertEqual(seen, {'erp': 'demo.jakh.net', 'website': 'jakh.net'})

    def test_cutover_stops_the_parent_pdf_service_after_the_old_erp_and_starts_workers(self):
        steps, patches = self.cutover_steps()
        with mock.patch.multiple(release, **patches), redirect_stdout(io.StringIO()):
            release.stage_cutover(None)
        names = [(call[0], call[1]) for call in steps.mock_calls]
        old_stop = names.index(('stop_app', (release.LIVE_APP,)))
        parent_stop = names.index(('run', ('docker', 'stop', '--time', '15', release.PARENT_PDF_APP)))
        self.assertLess(old_stop, parent_stop)
        self.assertIn(('run', ('docker', 'update', '--restart', 'no', release.PARENT_PDF_APP)), names)
        self.assertLess(parent_stop, [name for name, _ in names].index('start_pdf'))
        self.assertEqual(steps.run_app.call_args.kwargs['workers'], release.WORKERS)
        done = release.read_receipt('cutover')
        self.assertTrue(done['results']['websocket_evented_port'] and done['results']['websocket_through_gateway'])
        self.assertTrue(done['parent_pdf_kept_stopped'])

    def test_rollback_starts_the_parent_pdf_service_before_the_old_erp(self):
        release.receipt('cutover-intent', {'old_app': release.LIVE_APP})
        final = release.RELEASE_ROOT / 'final-backup'
        final.mkdir()
        (final / 'jakh_prod.dump').write_bytes(b'dump')
        steps = mock.Mock()
        with mock.patch.multiple(release, exists=lambda name: True, db_env=lambda: 'odoo', run=steps.run,
                                 restore_into=steps.restore_into, start_and_check=steps.start_and_check,
                                 gateway_port=lambda: 8810, running=lambda name: True), redirect_stdout(io.StringIO()):
            release.stage_rollback(None)
        names = [(call[0], call[1]) for call in steps.mock_calls]
        removed = names.index(('run', ('docker', 'rm', '-f', release.PDF_APP)))
        parent = names.index(('run', ('docker', 'start', release.PARENT_PDF_APP)))
        self.assertLess(removed, parent)
        self.assertLess(parent, names.index(('start_and_check', (release.LIVE_APP, 8810))))

    def gateway_fixture(self):
        folder = Path(self.temporary.name)
        source = folder / 'source'
        (source / 'gateway').mkdir(parents=True)
        (source / 'gateway/nginx.conf').write_text(r6_gateway_base())
        live = folder / 'live-nginx.conf'
        old = b'# reviewed parent gateway configuration\n'
        live.write_bytes(old)
        release.RELEASE_ROOT.mkdir(parents=True, exist_ok=True)
        good = {'erp_login': True, 'cookies_secure_samesite': True, 'hsts_erp': True, 'website': True,
                'hsts_website': True, 'database_manager_hidden': True, 'websocket_upgrade': True}
        # A release that changes the gateway (r6); r7 leaves it to tenant.py and crm_release.py.
        patches = dict(SOURCE=source, GATEWAY_PARENT_SHA256=release.sha(old), gateway_conf_path=lambda: live,
                       gateway_port=lambda: 8810, GATEWAY_CHANGES=True)
        return live, old, good, patches

    def test_gateway_stage_installs_the_reviewed_config_in_place_and_keeps_the_previous(self):
        # The committed file is r6's reviewed configuration plus any generated customer entries.
        self.assertEqual(release.sha(r6_gateway_base().encode()), release.GATEWAY_SHA256)
        live, old, good, patches = self.gateway_fixture()
        inode = live.stat().st_ino
        with mock.patch.multiple(release, reload_gateway=lambda: True, gateway_checks=lambda port: dict(good), **patches), \
                redirect_stdout(io.StringIO()):
            release.stage_gateway(None)
        self.assertEqual(release.file_sha(live), release.GATEWAY_SHA256)
        self.assertEqual(live.stat().st_ino, inode, 'written in place for the single-file bind mount')
        previous = release.RELEASE_ROOT / 'previous-nginx.conf'
        self.assertEqual(previous.read_bytes(), old)
        self.assertEqual(oct(previous.stat().st_mode & 0o777), '0o600')
        self.assertEqual(release.read_receipt('gateway')['results'], good)
        with mock.patch.multiple(release, reload_gateway=lambda: True, http_status=lambda port, path: (200, ''),
                                 running=lambda name: False, **patches), redirect_stdout(io.StringIO()):
            release.stage_gateway_rollback(None)
        self.assertEqual(live.read_bytes(), old)

    def test_gateway_stage_puts_the_previous_config_back_on_any_failure(self):
        live, old, good, patches = self.gateway_fixture()
        reloads = iter([False, True])
        with mock.patch.multiple(release, reload_gateway=lambda: next(reloads), **patches), \
                self.assertRaisesRegex(release.Stop, 'nginx -t refused'):
            release.stage_gateway(None)
        self.assertEqual(live.read_bytes(), old)
        with mock.patch.multiple(release, reload_gateway=lambda: True,
                                 gateway_checks=lambda port: {**good, 'cookies_secure_samesite': False}, **patches), \
                self.assertRaisesRegex(release.Stop, 'cookies_secure_samesite'):
            release.stage_gateway(None)
        self.assertEqual(live.read_bytes(), old)
        live.write_bytes(b'# someone else changed the gateway\n')
        with mock.patch.multiple(release, reload_gateway=lambda: True, **patches), \
                self.assertRaisesRegex(release.Stop, 'not the reviewed parent'):
            release.stage_gateway(None)
        self.assertEqual(live.read_bytes(), b'# someone else changed the gateway\n')

    def test_gateway_checks_need_secure_samesite_cookies_hsts_hidden_database_pages_and_websocket(self):
        hsts = ('Strict-Transport-Security', 'max-age=31536000')
        cookie = ('Set-Cookie', 'session_id=x; Expires=Fri, 22 Oct 2027 19:52:37 GMT; HttpOnly; Path=/; Secure; SameSite=Lax')
        pages = {'/web/login': (200, [hsts, cookie], '<div class="jakh-login-shell">'), '/en/': (200, [hsts], '')}
        hosts = {}

        def full(port, path, headers=None):
            hosts[path] = (headers or {}).get('Host', release.HOSTNAME)
            return pages[path]
        patches = dict(http_full=full, http_status=lambda port, path: (404, ''), websocket_status=lambda port: 101)
        with mock.patch.multiple(release, **patches):
            self.assertTrue(all(release.gateway_checks(8810).values()))
        self.assertEqual(hosts['/en/'], release.WEBSITE_HOST, 'the website is checked at jakh.net')
        pages['/web/login'] = (200, [hsts, ('Set-Cookie', 'session_id=x; HttpOnly; Path=/')], '<div class="jakh-login-shell">')
        with mock.patch.multiple(release, **patches):
            self.assertFalse(release.gateway_checks(8810)['cookies_secure_samesite'])

    def test_websocket_check_sends_a_browser_upgrade_and_reads_the_status(self):
        import socket
        import threading
        server = socket.socket()
        server.bind(('127.0.0.1', 0))
        server.listen(1)
        seen = []

        def answer():
            connection, _ = server.accept()
            seen.append(connection.recv(4096).decode())
            connection.sendall(b'HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n\r\n')
            connection.close()
        thread = threading.Thread(target=answer)
        thread.start()
        self.assertEqual(release.websocket_status(server.getsockname()[1]), 101)
        thread.join()
        server.close()
        for header in ('GET /websocket HTTP/1.1', 'Host: jakh.net', 'Upgrade: websocket', 'Origin: https://jakh.net',
                       'Sec-WebSocket-Version: 13'):
            self.assertIn(header, seen[0])
        scripts = []
        with mock.patch.object(release, 'run', side_effect=lambda *args, **kwargs: scripts.append(kwargs['input'].decode())
                               or SimpleNamespace(stdout=b'STATUS 101\n')):
            self.assertEqual(release.evented_port_status('app'), 101)
        compile(scripts[0], 'evented-port-check', 'exec')
        self.assertIn('8072', scripts[0])

    def test_websocket_checks_wait_for_the_evented_process_to_come_up(self):
        answers = iter([None, 500, None, 101])
        with mock.patch.object(release.time, 'sleep') as slept:
            self.assertTrue(release.websocket_accepted(lambda: next(answers)))
        self.assertEqual(slept.call_count, 3)
        with mock.patch.object(release.time, 'sleep') as slept:
            self.assertFalse(release.websocket_accepted(lambda: 500, attempts=4))
        self.assertEqual(slept.call_count, 3)

    def test_earlier_rehearsal_networks_on_the_fixed_subnets_are_removed_only_when_empty(self):
        removed = []
        taken = {release.REHEARSAL_SUBNET: 'jakh-maint-r5-rehearsal-net', release.REHEARSAL_PORT_SUBNET: 'jakh-maint-r5-rehearsal-port'}
        with mock.patch.multiple(release, docker_subnets=lambda: dict(taken), inspect_network=lambda name: {'Containers': {}},
                                 run=lambda *args, **kwargs: removed.append(args)):
            release.free_rehearsal_subnets()
        self.assertEqual(removed, [('docker', 'network', 'rm', 'jakh-maint-r5-rehearsal-net'),
                                   ('docker', 'network', 'rm', 'jakh-maint-r5-rehearsal-port')])
        for subnets, attached in (({release.REHEARSAL_PDF_SUBNET: 'jakh-public-network'}, {}),
                                  ({release.REHEARSAL_SUBNET: 'jakh-maint-r5-rehearsal-net'}, {'abc': {}})):
            removed.clear()
            with self.subTest(subnets=subnets), mock.patch.multiple(
                    release, docker_subnets=lambda: subnets, inspect_network=lambda name: {'Containers': attached},
                    run=lambda *args, **kwargs: removed.append(args)), self.assertRaises(release.Stop):
                release.free_rehearsal_subnets()
            self.assertEqual(removed, [])

    def test_a_passed_rehearsal_removes_its_disposable_stack_and_a_failed_one_keeps_it(self):
        release.receipt('build', {'candidate_image_id': 'sha256:' + 'b' * 64})
        release.receipt('backup', {'counts': {'account_move': 3}})
        (release.RELEASE_ROOT / 'launcher-facts.private.json').write_text(json.dumps({'db_ip': '10.64.0.66'}))
        for passed in (True, False):
            steps = mock.Mock()
            steps.table_counts.return_value = {'account_move': 3}
            steps.checks.return_value = ({'login': passed}, {})
            steps.evented_port_status.return_value = 101
            patches = dict(db_env=lambda: 'odoo', exists=lambda name: False, clean_rehearsal=steps.clean_rehearsal,
                           free_rehearsal_subnets=steps.free_rehearsal_subnets, run=steps.run, make_db=steps.make_db,
                           restore_into=steps.restore_into, table_counts=steps.table_counts, upgrade=steps.upgrade,
                           write_private_facts=steps.write_private_facts, pdf_network=steps.pdf_network,
                           start_pdf=lambda *args: True, run_app=steps.run_app, wait_http=lambda port: True,
                           checks=steps.checks, pdf_refuses_without_token=lambda name: True, pdf_check=lambda name: True,
                           evented_port_status=steps.evented_port_status, restart_check=lambda name, network=None: (True, ''))
            with self.subTest(passed=passed), mock.patch.multiple(release, **patches), redirect_stdout(io.StringIO()):
                if passed:
                    release.stage_rehearse(None)
                else:
                    with self.assertRaises(release.Stop):
                        release.stage_rehearse(None)
                self.assertEqual(steps.clean_rehearsal.call_count, 2 if passed else 1)
                steps.free_rehearsal_subnets.assert_called_once()
                self.assertEqual(steps.run_app.call_args.kwargs['workers'], release.WORKERS)
                self.assertTrue(release.read_receipt('rehearse')['results']['websocket_evented_port'])
                self.assertTrue(release.read_receipt('rehearse')['results']['restarts_cleanly'])

    def live_container(self):
        return {'Image': release.PARENT_IMAGE,
                'Config': {'Entrypoint': ['/usr/local/bin/python'],
                           'Cmd': ['-B', '/run/control/promoted_launcher.py', 'serve', '--facts', '/run/control/facts.json',
                                   '--facts-sha256', 'a' * 64, '--config', '/run/control/clone.conf', '--cron-threads', '1']},
                'HostConfig': {'ExtraHosts': ['db:10.64.0.66']},
                'Mounts': [{'Type': 'bind', 'Source': '/srv/release/serving.conf', 'Destination': '/run/control/clone.conf'},
                           {'Type': 'volume', 'Name': release.DATA_VOLUME, 'Destination': '/var/lib/jakh-odoo'}]}

    def test_restart_check_runs_the_containers_own_guard_read_only_without_serving(self):
        calls = []

        def fake_run(*args, **kwargs):
            calls.append([str(arg) for arg in args])
            return SimpleNamespace(returncode=2, stdout=b'', stderr=b'PROMOTION_START_REFUSED Existing ordinary owner/company membership differs\n')
        with mock.patch.multiple(release, inspect=lambda name: self.live_container(), run=fake_run):
            self.assertEqual(release.restart_check(release.LIVE_APP), (False, 'Existing ordinary owner/company membership differs'))
        command = calls[0]
        self.assertEqual(command[:4], ['docker', 'run', '--rm', '--network'])
        self.assertIn('check', command)
        self.assertNotIn('serve', command)
        self.assertIn('--read-only', command)
        self.assertIn('/srv/release/serving.conf:/run/control/clone.conf:ro', command)
        self.assertIn('%s:/var/lib/jakh-odoo:ro' % release.DATA_VOLUME, command)
        self.assertIn('db:10.64.0.66', command)
        self.assertNotIn('-p', command)
        with mock.patch.multiple(release, inspect=lambda name: self.live_container(),
                                 run=lambda *a, **k: SimpleNamespace(returncode=0, stdout=b'JAKH_PROMOTION_START_GUARD {}\n', stderr=b'')):
            self.assertEqual(release.restart_check(release.LIVE_APP), (True, ''))

    def test_restart_check_stage_reads_only_and_names_the_refusal(self):
        checked = []
        with mock.patch.multiple(release, running=lambda name: name == release.NEW_APP,
                                 restart_check=lambda name: checked.append(name) or (True, '')), redirect_stdout(io.StringIO()) as out:
            release.stage_restart_check(None)
        self.assertEqual(checked, [release.NEW_APP])
        self.assertIn('"restarts_cleanly": true', out.getvalue())
        with mock.patch.multiple(release, running=lambda name: name == release.LIVE_APP,
                                 restart_check=lambda name: (False, 'Existing ordinary owner/company membership differs')), \
                redirect_stdout(io.StringIO()), self.assertRaisesRegex(release.Stop, 'membership differs'):
            release.stage_restart_check(None)

    def test_backup_refuses_to_stop_an_erp_that_would_not_start_again(self):
        release.receipt('build', {'candidate_image_id': 'sha256:' + 'b' * 64})
        steps = mock.Mock()
        with self.live(), mock.patch.multiple(release, gateway_port=lambda: 8810, stop_app=steps.stop_app,
                                              restart_check=lambda name: (False, 'Existing ordinary owner/company membership differs')), \
                self.assertRaisesRegex(release.Stop, 'NOT stopped'):
            release.stage_backup(None)
        steps.stop_app.assert_not_called()

    def test_mail_stage_needs_the_cutover_and_a_plausible_key_before_changing_anything(self):
        with self.live(), self.assertRaises(release.Stop):
            release.stage_mail(None)
        release.receipt('cutover', {'results': {}})
        release.receipt('build', {'website_image_id': 'sha256:' + 'c' * 64})
        with self.live(), mock.patch('getpass.getpass', return_value='too-short'), \
                mock.patch.object(release, 'compose') as compose, self.assertRaises(release.Stop) as stopped:
            release.stage_mail(None)
        self.assertIn('nothing was changed', str(stopped.exception))
        compose.assert_not_called()
        self.assertFalse((release.RELEASE_ROOT / 'web').exists())

    def test_expected_delta_matches_the_launcher_file_count(self):
        delta = json.loads((ROOT / 'deploy/release/expected-delta.json').read_text())
        vendor_files = sum(tree['files'] for tree in delta.get('vendor_tree', {}).values())
        self.assertEqual(len(delta['changed']) + len(delta['new']) + vendor_files, launcher.EXPECTED_FILE_COUNT)
        self.assertEqual((delta['release'], launcher.EXPECTED_RELEASE), (release.RELEASE, release.RELEASE))
        self.assertEqual(set(delta.get('vendor_tree', {})), set(delta.get('vendor_new', [])))
        release.check_plan(delta)

    def test_release_identity_agrees_with_the_launcher(self):
        self.assertEqual(release.MODULE_VERSIONS, launcher.EXPECTED_MODULE_VERSIONS)
        self.assertEqual((release.RELEASE_DIR, release.PARENT_IMAGE), (launcher.RELEASE_DIR, launcher.EXPECTED_PARENT_IMAGE))
        self.assertLessEqual(set(release.NEW_MODULES), launcher.REQUIRED_MODULES)
        self.assertNotEqual(release.LIVE_APP, release.NEW_APP)
        self.assertEqual(release.RELEASE, 'jakh-' + release.RELEASE_FOLDER)

    def test_launcher_requires_exactly_its_parent_chain_after_older_history(self):
        chain = [{'release': name, 'manifest_sha256': digest} for name, _, digest in launcher.PARENTS]
        self.assertTrue(launcher.parent_chain([{'release': 'older'}] + chain))
        for bad in (chain[1:], chain[::-1], chain[:-1] + [{**chain[-1], 'manifest_sha256': '0' * 64}], {'a': 1}):
            with self.subTest(bad=bad):
                self.assertFalse(launcher.parent_chain(bad))

    def test_launcher_required_modules_can_include_jakh_resources(self):
        spec = importlib.util.spec_from_file_location('jakh_release_launcher_facts', ROOT / 'tests/test_release_launcher.py')
        reviewed = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reviewed)
        base = frozenset(reviewed.FACTS['required_modules'][:8])
        facts = {**json.loads(json.dumps(reviewed.FACTS)), 'required_modules': sorted(base) + ['jakh_resources']}
        with mock.patch.object(launcher, 'REQUIRED_MODULES', base), self.assertRaises(launcher.Hold):
            launcher.validate_facts(facts)
        with mock.patch.object(launcher, 'REQUIRED_MODULES', base | {'jakh_resources'}):
            self.assertEqual(launcher.validate_facts(facts)['required_modules'][-1], 'jakh_resources')

    def test_new_modules_are_installed_with_i_in_the_same_run_as_the_upgrade(self):
        with mock.patch.object(release, 'NEW_MODULES', ()):
            self.assertEqual(release.module_args(), ['-u', ','.join(release.MODULES)])
        with mock.patch.multiple(release, NEW_MODULES=('hr', 'jakh_resources'), MODULES=('jakh_core', 'jakh_branding')):
            self.assertEqual(release.module_args(), ['-i', 'hr,jakh_resources', '--without-demo=True', '-u', 'jakh_core,jakh_branding'])
            done = SimpleNamespace(returncode=0, stdout=b'INFO loaded', stderr=b'')
            with mock.patch.object(release, 'run', return_value=done) as run:
                release.upgrade('sha256:' + 'b' * 64, 'net', 'volume', Path(self.temporary.name) / 'upgrade.log', '10.65.0.66')
            command = list(run.call_args.args)
            self.assertEqual(command[command.index('-i'):command.index('--stop-after-init')],
                             ['-i', 'hr,jakh_resources', '--without-demo=True', '-u', 'jakh_core,jakh_branding'])

    def test_modules_already_in_the_runtime_are_installed_and_checked_too(self):
        with mock.patch.multiple(release, NEW_MODULES=('hr',), MODULES=('jakh_core',), INSTALL_FROM_RUNTIME=('l10n_ae',)):
            self.assertEqual(release.module_args(), ['-i', 'hr,l10n_ae', '--without-demo=True', '-u', 'jakh_core'])
            self.assertEqual(release.module_paths({'vendor_new': ['hr']})[-1], '/opt/jakh-runtime/vendor/jakh_erp/addons/l10n_ae')
            with mock.patch.multiple(release, http_status=mock.Mock(return_value=(200, '')), psql=mock.Mock(return_value=''),
                                     module_versions=mock.Mock(return_value={}), table_counts=mock.Mock(return_value={}),
                                     module_states=mock.Mock(return_value={'hr': 'installed', 'l10n_ae': 'uninstalled'})):
                self.assertIs(release.checks(8069, 'db', 'user', {})[0]['new_modules_installed'], False)
        with mock.patch.multiple(release, NEW_MODULES=('hr',), INSTALL_FROM_RUNTIME=('hr',)), self.assertRaises(release.Stop):
            release.check_plan({'new': [], 'vendor_new': ['hr']})

    def test_checks_confirm_the_new_modules_are_installed(self):
        with mock.patch.object(release, 'psql', return_value='hr|installed\njakh_resources|to install') as psql:
            self.assertEqual(release.module_states('db', 'jakh_prod', ('hr', 'jakh_resources')),
                             {'hr': 'installed', 'jakh_resources': 'to install'})
        self.assertIn("in ('hr', 'jakh_resources')", psql.call_args.args[2])
        with self.assertRaises(release.Stop):
            release.module_states('db', 'jakh_prod', ("hr'; drop table x; --",))
        for states, expected in (({'hr': 'installed', 'jakh_resources': 'installed'}, True),
                                 ({'hr': 'installed', 'jakh_resources': 'to install'}, False), ({'hr': 'installed'}, False)):
            with self.subTest(states=states), mock.patch.multiple(
                    release, NEW_MODULES=('hr', 'jakh_resources'), http_status=mock.Mock(return_value=(200, '')),
                    psql=mock.Mock(return_value=''), module_versions=mock.Mock(return_value={}),
                    table_counts=mock.Mock(return_value={}), module_states=mock.Mock(return_value=states)):
                results, _ = release.checks(8069, 'db', 'user', {})
                self.assertIs(results['new_modules_installed'], expected)
        with mock.patch.multiple(release, NEW_MODULES=(), http_status=mock.Mock(return_value=(200, '')), psql=mock.Mock(return_value=''),
                                 module_versions=mock.Mock(return_value={}), table_counts=mock.Mock(return_value={})):
            self.assertNotIn('new_modules_installed', release.checks(8069, 'db', 'user', {})[0])

    def test_plan_requires_consistent_install_lists_and_guarded_versions(self):
        delta = {'new': ['addons/jakh_resources/__manifest__.py', 'addons/jakh_resources/models/x.py'], 'vendor_new': ['hr', 'resource_x']}
        versions = {**release.MODULE_VERSIONS, 'jakh_resources': '20.0.1.0.0'}
        with mock.patch.multiple(release, NEW_MODULES=('hr', 'jakh_resources'), MODULE_VERSIONS=versions, MODULES=('jakh_branding',)):
            release.check_plan(delta)
            self.assertEqual(release.module_paths(delta), ['/opt/jakh-runtime/addons/jakh_branding',
                                                           '/opt/jakh-runtime/vendor/jakh_erp/addons/hr',
                                                           '/opt/jakh-runtime/addons/jakh_resources'])
        for change, reason in (({'NEW_MODULES': ('hr',), 'MODULE_VERSIONS': versions}, 'must be installed'),
                               ({'NEW_MODULES': ('hr', 'fleet', 'jakh_resources'), 'MODULE_VERSIONS': versions}, 'fleet'),
                               ({'NEW_MODULES': ('hr', 'jakh_resources'),
                                 'MODULE_VERSIONS': {k: v for k, v in versions.items() if k != 'jakh_resources'}}, 'MODULE_VERSIONS'),
                               ({'NEW_MODULES': ('hr', 'jakh_resources', 'jakh_branding'), 'MODULE_VERSIONS': versions}, 'both')):
            with self.subTest(change=change), mock.patch.multiple(release, **{'MODULES': ('jakh_branding',), **change}), \
                    self.assertRaises(release.Stop) as stopped:
                release.check_plan(delta)
            self.assertIn(reason, str(stopped.exception))

    def test_rehearsal_review_lets_only_install_created_tables_and_reviewed_ones_change(self):
        results = {'login': True, 'business_counts_changed': {'hr_employee': [None, 1], 'resource_resource': [3, 4]}}
        with mock.patch.object(release, 'NEW_MODULES', ()):
            self.assertEqual(release.review_rehearsal(results)[1], results['business_counts_changed'])
        with mock.patch.object(release, 'NEW_MODULES', ('hr',)):
            self.assertEqual(release.review_rehearsal(results), ([], {'resource_resource': [3, 4]}))
            with mock.patch.object(release, 'INSTALL_MAY_CHANGE', ('resource_resource',)):
                self.assertEqual(release.review_rehearsal(results), ([], {}))
            self.assertEqual(release.review_rehearsal({**results, 'new_modules_installed': False})[0], ['new_modules_installed'])

    def test_rehearsal_review_lets_an_upgrade_add_an_empty_table(self):
        # r9's first rehearsal (25 October 2026): jakh_core's new Excel dialog table, [None, 0], was flagged.
        empty = {'login': True, 'business_counts_changed': {'jakh_excel_transfer': [None, 0]}}
        filled = {'login': True, 'business_counts_changed': {'jakh_new_table': [None, 2], 'jakh_wbs': [5, 5 + 1]}}
        with mock.patch.object(release, 'NEW_MODULES', ()):
            self.assertEqual(release.review_rehearsal(empty), ([], {}))
            self.assertEqual(release.review_rehearsal(filled)[1], filled['business_counts_changed'])

    def test_vendor_new_needs_the_shipped_reviewed_upstream_tree(self):
        base = Path(self.temporary.name)
        source, upstream = base / 'source', base / 'upstream'
        source.mkdir()
        (source / 'vendor.lock.json').write_text(json.dumps({'odoo': {'archiveRoot': 'odoo-20', 'sha256': 'a' * 64}}))
        tree = {'hr': {'files': 3, 'sha256': 'c' * 64}}
        delta = {'vendor_new': ['hr'], 'vendor_tree': tree}
        with mock.patch.multiple(release, SOURCE=source, UPSTREAM=upstream):
            self.assertEqual(release.upstream_args({'vendor_new': []}), ([], []))
            with self.assertRaises(release.Stop):
                release.upstream_args(delta)
            (upstream / 'odoo-20/odoo/addons').mkdir(parents=True)
            for archive, shipped_tree in (('b' * 64, tree), ('a' * 64, {'hr': {'files': 3, 'sha256': 'd' * 64}})):
                (upstream / 'upstream-receipt.json').write_text(json.dumps({'archive': {'sha256': archive}, 'vendor_tree': shipped_tree}))
                with self.subTest(archive=archive[0]), self.assertRaises(release.Stop):
                    release.upstream_args(delta)
            (upstream / 'upstream-receipt.json').write_text(json.dumps({'archive': {'sha256': 'a' * 64}, 'vendor_tree': tree}))
            self.assertEqual(release.upstream_args(delta),
                             (['-v', '%s:/upstream:ro' % upstream], ['--upstream', '/upstream/odoo-20']))

    def test_demo_script_imports_a_read_only_copy_of_the_scripts_and_prints_one_result(self):
        sources = {'fake_seed.py': "import os\n"
                                   "def run(env, commit):\n"
                                   "    if env == 'broken':\n"
                                   "        raise ValueError('no l10n_ae')\n"
                                   "    return {'commit': commit, 'writable': os.access(__file__, os.W_OK),\n"
                                   "            'folder': os.path.dirname(__file__)}\n"}
        self.addCleanup(sys.modules.pop, 'fake_seed', None)
        for env, commit in (('demo', True), ('broken', False)):
            sys.modules.pop('fake_seed', None)
            stream = io.StringIO()
            rolled_back = mock.Mock()
            names = {'env': env if env == 'demo' else SimpleNamespace(cr=SimpleNamespace(rollback=rolled_back))}
            if env == 'broken':
                sources['fake_seed.py'] = sources['fake_seed.py'].replace("env == 'broken'", "not isinstance(env, str)")
            with redirect_stdout(stream):
                exec(release.DEMO_SCRIPT % (sources, 'fake_seed', commit, release.DEMO_MARKER), names)
            lines = stream.getvalue().splitlines()
            self.assertEqual(len(lines), 1)
            self.assertTrue(lines[0].startswith(release.DEMO_MARKER))
            result = json.loads(lines[0][len(release.DEMO_MARKER):])
            if env == 'demo':
                self.assertEqual((result['commit'], result['writable']), (True, os.geteuid() == 0))
                self.assertFalse(os.path.exists(result['folder']))
            else:
                self.assertEqual(result, {'error': 'ValueError: no l10n_ae'})
                rolled_back.assert_called_once()

    def test_demo_stage_backs_up_first_and_prints_only_the_seed_result(self):
        source = Path(self.temporary.name) / 'source'
        (source / 'scripts').mkdir(parents=True)
        (source / 'scripts/fake_seed.py').write_text('def run(env, commit):\n    return {}\n')
        with mock.patch.object(release, 'SOURCE', source), self.assertRaises(release.Stop):
            release.stage_demo(None)  # no cut-over yet
        release.receipt('cutover', {'results': {}})
        steps = mock.Mock()
        steps.out.side_effect = ['', 'abc123']
        steps.backup_into.return_value = {'dump_sha256': 'e' * 64, 'counts': {'account_move': 30}}
        steps.seed_demo.return_value = {'scenario': 'jakh-sales-demo-v3', 'company': 'JAKH Demo Contracting LLC'}
        steps.restart_check.return_value = (True, '')
        patches = dict(SOURCE=source, running=mock.Mock(return_value=True), gateway_port=mock.Mock(return_value=8080),
                       out=steps.out, stop_app=steps.stop_app, backup_into=steps.backup_into,
                       start_and_check=steps.start_and_check, seed_demo=steps.seed_demo, restart_check=steps.restart_check)
        with mock.patch.multiple(release, **patches), self.assertRaises(release.Stop) as stopped:
            release.stage_demo(None)
        self.assertIn('DEMO_SEED', str(stopped.exception))
        steps.stop_app.assert_not_called()
        stream = io.StringIO()
        with mock.patch.multiple(release, DEMO_SEED='fake_seed', **patches), redirect_stdout(stream):
            release.stage_demo(None)
        self.assertEqual(json.loads(stream.getvalue()), steps.seed_demo.return_value)
        self.assertIs(json.loads(stream.getvalue())['restarts_cleanly'], True)
        # Checked before the stop and again after the seed (the seed changed the owner's companies once).
        self.assertEqual([call[0] for call in steps.mock_calls if call[0] != 'out'],
                         ['restart_check', 'stop_app', 'backup_into', 'start_and_check', 'seed_demo', 'restart_check'])
        self.assertIs(steps.seed_demo.call_args.kwargs['commit'], True)
        done = release.read_receipt('demo')
        self.assertEqual((done['source_head'], set(done['scripts_sha256'])), ('abc123', {'fake_seed.py'}))
        with mock.patch.multiple(release, DEMO_SEED='fake_seed', **patches), self.assertRaises(release.Stop):
            release.stage_demo(None)  # once only

    def parent_demo(self, tamper=False):
        """A parent release folder with a completed demo stage and its pre-seed backup."""
        releases = Path(self.temporary.name) / 'releases'
        parent = releases / release.PARENT_FOLDER
        backup = parent / 'demo-backup-20261022T080000Z'
        backup.mkdir(parents=True, exist_ok=True)
        (backup / 'jakh_prod.dump').write_bytes(b'dump')
        (backup / 'data.tar').write_bytes(b'files')
        taken = {'directory': str(backup), 'dump_sha256': release.sha(b'dump'), 'data_sha256': release.sha(b'files'),
                 'counts': {'account_move': 30, 'ir_ui_view': 900}}
        (parent / 'demo-backup.receipt.json').write_text(json.dumps(taken))
        (parent / 'demo.receipt.json').write_text(json.dumps({'backup': str(backup)}))
        if tamper:
            (backup / 'data.tar').write_bytes(b'changed')
        return releases

    def test_restore_demo_base_keeps_a_safety_backup_and_restores_the_verified_parent_backup(self):
        release.receipt('build', {'candidate_image_id': 'sha256:' + 'b' * 64})
        steps = mock.Mock()
        steps.backup_into.return_value = {'dump_sha256': 'e' * 64, 'data_sha256': 'f' * 64, 'counts': {'account_move': 99}}
        steps.table_counts.return_value = {'account_move': 30, 'ir_ui_view': 950}
        patches = dict(RESTORE_PARENT_DEMO_BACKUP=True, restart_check=lambda name: (True, ''), gateway_port=mock.Mock(return_value=8080), db_env=mock.Mock(return_value='odoo'), stop_app=steps.stop_app,
                       backup_into=steps.backup_into, run=steps.run, restore_into=steps.restore_into,
                       table_counts=steps.table_counts, start_and_check=steps.start_and_check)
        with self.live(), mock.patch.multiple(release, RELEASES=self.parent_demo(tamper=True), **patches), \
                self.assertRaises(release.Stop) as stopped:
            release.stage_restore_demo_base(None)
        self.assertIn('changed after it was taken', str(stopped.exception))
        steps.stop_app.assert_not_called()
        with self.live(), mock.patch.multiple(release, RELEASES=self.parent_demo(), **patches), redirect_stdout(io.StringIO()):
            release.stage_restore_demo_base(None)
        self.assertEqual([call[0] for call in steps.mock_calls if call[0] in ('stop_app', 'backup_into', 'run', 'restore_into', 'start_and_check')],
                         ['stop_app', 'backup_into', 'run', 'restore_into', 'start_and_check'])
        self.assertEqual(steps.run.call_args.args[-1], release.DATABASE)
        self.assertEqual(steps.backup_into.call_args.args[0], release.RELEASE_ROOT / 'pre-restore-backup')
        self.assertTrue(steps.restore_into.call_args.kwargs['clear_files'])
        self.assertEqual(release.read_receipt('pre-restore-backup')['counts'], {'account_move': 99})
        with self.live(), mock.patch.multiple(release, RELEASES=self.parent_demo(), **patches), self.assertRaises(release.Stop):
            release.stage_restore_demo_base(None)  # once only

    def test_restore_demo_base_stops_with_the_undo_hint_when_counts_differ(self):
        release.receipt('build', {'candidate_image_id': 'sha256:' + 'b' * 64})
        steps = mock.Mock()
        steps.backup_into.return_value = {'dump_sha256': 'e' * 64, 'data_sha256': 'f' * 64, 'counts': {}}
        steps.table_counts.return_value = {'account_move': 31}
        with self.live(), mock.patch.multiple(release, RESTORE_PARENT_DEMO_BACKUP=True, restart_check=lambda name: (True, ''),
                                              RELEASES=self.parent_demo(),
                                              gateway_port=mock.Mock(return_value=8080),
                                              db_env=mock.Mock(return_value='odoo'), stop_app=steps.stop_app,
                                              backup_into=steps.backup_into, run=steps.run, restore_into=steps.restore_into,
                                              table_counts=steps.table_counts, start_and_check=steps.start_and_check), \
                self.assertRaises(release.Stop) as stopped:
            release.stage_restore_demo_base(None)
        self.assertIn('restore-demo-base-undo', str(stopped.exception))
        steps.start_and_check.assert_not_called()

    def test_backup_waits_for_the_demo_restore_when_the_release_reloads_the_demo(self):
        release.receipt('build', {'candidate_image_id': 'sha256:' + 'b' * 64})
        with self.live(), mock.patch.object(release, 'RESTORE_PARENT_DEMO_BACKUP', True), self.assertRaises(release.Stop) as stopped:
            release.stage_backup(None)
        self.assertIn('restore-demo-base', str(stopped.exception))

    def test_receipts_are_private_and_record_the_release(self):
        data = release.receipt('facts-check', {'value': 1})
        path = release.RELEASE_ROOT / 'facts-check.receipt.json'
        self.assertEqual(oct(path.stat().st_mode & 0o777), '0o600')
        self.assertEqual(json.loads(path.read_text())['release'], release.RELEASE)
        self.assertEqual(data['value'], 1)

    def test_business_tables_exclude_framework_bookkeeping_and_the_new_table(self):
        counts = {'account_move': 30, 'ir_ui_view': 900, 'mail_message': 10, 'jakh_website_enquiry': 0, 'project_project': 4}
        self.assertEqual(release.business(counts), {'account_move': 30, 'project_project': 4})

    def test_failed_commands_stop_with_a_short_reason(self):
        with self.assertRaises(release.Stop) as stopped:
            release.run('sh', '-c', 'echo boom >&2; exit 3')
        self.assertIn('boom', str(stopped.exception))


if __name__ == '__main__':
    unittest.main()
