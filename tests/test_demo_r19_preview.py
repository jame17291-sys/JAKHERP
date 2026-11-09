"""Private preview may retain only its own copy and must keep host ports closed."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('r19_private_preview', ROOT / 'deploy/release/demo_r19_preview.py')
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)
TOKEN = 'a' * 32


class PrivatePreview(unittest.TestCase):
    def test_evented_readiness_retries_refused_connections_then_requires_a_real_listener(self):
        base = Mock();base.command.side_effect = ['{"ready":false,"errno":111}', '{"ready":false,"errno":111}', '{"ready":true}']
        with patch.object(M.time, 'monotonic', side_effect=[0,1,2,3]), patch.object(M.time, 'sleep') as sleep, \
             patch.object(M, 'preserve_worker_diagnostic') as diagnostic:
            result = M.wait_for_evented(base, 'owned-app', TOKEN, Path('/private/root'))
        self.assertEqual(result, {'ready':True,'attempts':3,'waited_seconds':3})
        self.assertEqual(sleep.call_count, 2)
        diagnostic.assert_not_called()

    def test_evented_deadline_keeps_filtered_evidence_and_never_calls_failure_success(self):
        base = Mock();base.command.return_value = '{"ready":false,"errno":111}'
        with patch.object(M.time, 'monotonic', side_effect=[0,1]), \
             patch.object(M, 'preserve_worker_diagnostic', return_value=Path('/private/filtered.json')) as diagnostic:
            with self.assertRaisesRegex(RuntimeError, 'readiness failed'):
                M.wait_for_evented(base, 'owned-app', TOKEN, Path('/private/root'), timeout=0)
        diagnostic.assert_called_once_with(base, 'owned-app', TOKEN, Path('/private/root'))

    def test_worker_log_capture_checks_ownership_and_never_returns_raw_customer_content(self):
        base = Mock()
        base.command.return_value = json.dumps({'owner':TOKEN,'status':'running','exit_code':0,'oom_killed':False})
        with tempfile.TemporaryDirectory() as temp, patch.object(M.subprocess, 'run',
                return_value=subprocess.CompletedProcess([],0,b'ValueError: CUSTOMER_CANARY\n',b'')):
            path = M.preserve_worker_diagnostic(base, 'owned-app', TOKEN, Path(temp))
            text = path.read_text()
            self.assertNotIn('CUSTOMER_CANARY',text)
            self.assertIn('ValueError',text)
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
        base.command.return_value = json.dumps({'owner':'other'})
        with patch.object(M.subprocess,'run') as run:
            with self.assertRaisesRegex(RuntimeError,'ownership differs'):
                M.preserve_worker_diagnostic(base,'other-app',TOKEN,Path('/not-written'))
            run.assert_not_called()

    def test_explicit_subnet_rejects_docker_and_host_route_overlaps(self):
        self.assertEqual(M.validate_preview_subnet(['172.17.0.0/16', '10.79.0.0/28'],
            [{'dst': 'default'}, {'dst': '10.128.0.0/9'}, {'dst': '169.254.169.254/32'}]), M.PREVIEW_SUBNET)
        for subnets, routes in (([M.PREVIEW_SUBNET], []), (['10.81.0.0/16'], []),
                                 ([], [{'dst': '10.0.0.0/8'}]), ([], [{'dst': '10.81.19.3/32'}])):
            with self.assertRaisesRegex(RuntimeError, 'overlaps'):
                M.validate_preview_subnet(subnets, routes)

    def test_inventory_reads_all_networks_and_routes_and_refuses_incomplete_evidence(self):
        base = Mock()
        base.command.side_effect = ['a'*12, json.dumps([{'IPAM': {'Config': [{'Subnet': '172.17.0.0/16'}]}}]),
                                    json.dumps([{'dst': 'default'}])]
        self.assertEqual(M.require_preview_subnet(base), M.PREVIEW_SUBNET)
        self.assertEqual(base.command.call_args.args, ('ip', '-j', '-4', 'route', 'show', 'table', 'all'))
        base = Mock();base.command.return_value = ''
        with self.assertRaisesRegex(RuntimeError, 'inventory'):
            M.require_preview_subnet(base)

    def test_subnet_conflict_stops_before_network_creation_or_secret_files(self):
        preview = M.Preview(M.load_rehearsal());base = Mock()
        with patch.object(M, 'require_preview_subnet', side_effect=RuntimeError('overlaps')):
            with self.assertRaisesRegex(RuntimeError, 'overlaps'):
                preview.prepare(base, TOKEN, Path('/not-created'), Path('/not-created/control.json'))
        base.command.assert_not_called()

    def test_gateway_pull_uses_exact_official_manifest_without_retagging_live_images(self):
        base = Mock()
        info = json.dumps([{'Id': M.NGINX_CONFIG, 'RepoDigests': [M.NGINX_PULL], 'Architecture': 'amd64', 'Os': 'linux'}])
        base.command.side_effect = ['unrelated-image', 'pulled', info]
        M.ensure_gateway_image(base)
        self.assertEqual(base.command.call_args_list[1].args,
                         ('docker', 'pull', '--platform', 'linux/amd64', M.NGINX_PULL))
        self.assertNotIn('970364228b1e4f9', M.NGINX)
        base = Mock()
        base.command.side_effect = [M.NGINX_PULL, info]
        M.ensure_gateway_image(base)
        self.assertEqual(base.command.call_count, 2)

    def test_gateway_accepts_both_store_ids_only_through_the_same_pinned_repository_digest(self):
        for identity in (M.NGINX_CONFIG, M.NGINX_PULL.split('@')[1]):
            base = Mock()
            info = {'Id': identity, 'RepoDigests': ['nginx@' + M.NGINX_PULL.split('@')[1]],
                    'Architecture': 'amd64', 'Os': 'linux'}
            base.command.side_effect = [M.NGINX_PULL, json.dumps([info])]
            result = M.ensure_gateway_image(base)
            self.assertEqual(result['image_id'], identity)
            self.assertEqual(base.command.call_args.args, ('docker', 'image', 'inspect', M.NGINX_PULL))
        for changes in ({'Id': 'sha256:' + '0' * 64}, {'RepoDigests': []},
                        {'RepoDigests': ['nginx@sha256:' + '0' * 64]}, {'Architecture': 'arm64'}):
            base = Mock()
            base.command.side_effect = [M.NGINX_PULL, json.dumps([{**info, **changes}])]
            with self.assertRaisesRegex(RuntimeError, 'differs'):
                M.ensure_gateway_image(base)

    def test_hash_pinned_rehearsal_and_pdf_payload_compile(self):
        r = M.load_rehearsal()
        compile(r.LAUNCH, '<private-preview-launch>', 'exec')
        compile(M.PDF_CHECK, '<private-preview-pdf>', 'exec')
        with patch.object(M, 'REHEARSAL_SHA', '0' * 64):
            with self.assertRaisesRegex(RuntimeError, 'differs'):
                M.load_rehearsal()

    def test_names_and_upstream_cannot_inject_commands_or_nginx_directives(self):
        for token in ('', '../outside', TOKEN + '\n', None):
            with self.assertRaises(RuntimeError):
                M.names(token)
        for ip in ('127.0.0.1;include /other;', '8.8.8.8', '::1', 'localhost'):
            with self.assertRaises((RuntimeError, ValueError)):
                M.gateway_config(ip)
        text = M.gateway_config('172.25.0.2')
        self.assertIn('http://172.25.0.2:8069', text)
        self.assertIn('http://172.25.0.2:8072', text)
        self.assertIn('location ~* ^/web/database { return 403; }', text)
        self.assertIn('X-Forwarded-Proto https', text)

    def test_address_rejects_published_ports_or_extra_networks(self):
        base = Mock()
        state = {'HostConfig': {'PortBindings': {}}, 'NetworkSettings': {'Networks': {'own': {'IPAddress': '172.25.0.2'}}}}
        base.command.return_value = json.dumps([state])
        self.assertEqual(M.address(base, 'app', 'own'), '172.25.0.2')
        state['HostConfig']['PortBindings'] = {'8069/tcp': [{'HostPort': '8069'}]}
        base.command.return_value = json.dumps([state])
        with self.assertRaisesRegex(RuntimeError, 'publish'):
            M.address(base, 'app', 'own')
        state['HostConfig']['PortBindings'] = {}
        state['NetworkSettings']['Networks']['live-network'] = {'IPAddress': '172.26.0.2'}
        base.command.return_value = json.dumps([state])
        with self.assertRaisesRegex(RuntimeError, 'unexpected network'):
            M.address(base, 'app', 'own')

    def test_pdf_service_receives_only_its_token_not_database_secrets_or_data(self):
        r = M.load_rehearsal()
        preview = M.Preview(r)
        base = Mock()
        base.command.side_effect = ['network-id', json.dumps([{'Internal': True, 'Containers': {},
            'IPAM': {'Config': [{'Subnet': M.PREVIEW_SUBNET}]}}]), 'pdf-id']
        with tempfile.TemporaryDirectory() as temp, patch.object(M.os, 'chown'), \
             patch.object(M, 'require_preview_subnet', return_value=M.PREVIEW_SUBNET):
            work = Path(temp)
            (work / 'control').mkdir()
            control = work / 'control/control.json'
            control.write_text(json.dumps({'db_password': 'synthetic-placeholder'}))
            preview.prepare(base, TOKEN, work, control)
            self.assertTrue(json.loads(control.read_text())['private_preview'])
            self.assertEqual((work / 'control/pdf-token').stat().st_mode & 0o777, 0o400)
            args = base.command.call_args.args
            mounts = [args[i+1] for i, arg in enumerate(args) if arg == '--mount']
            self.assertEqual(mounts, ['type=bind,src=%s,dst=/run/pdf-token,readonly' % (work / 'control/pdf-token')])
            self.assertNotIn('-p', args)
            self.assertIn('apparmor=jakh-pdf', args)
            self.assertIn('--internal', base.command.call_args_list[0].args)
            self.assertIn(M.PREVIEW_SUBNET, base.command.call_args_list[0].args)

    def test_preview_only_changes_serving_network_not_copy_mounts_or_permissions(self):
        r = M.load_rehearsal()
        preview = M.Preview(r)
        preview.resources = M.names(TOKEN)
        original = r.app_args(r.IMAGE, 'own-app', TOKEN, Path('/private/copy'))
        args = preview.application_args(original)
        self.assertEqual(original[original.index('--network')+1], 'none')
        self.assertEqual(args[args.index('--network')+1], preview.resources['network'])
        self.assertEqual(args[args.index('--user')+1], '101:101')
        self.assertIn('--read-only', args)
        self.assertNotIn('-p', args)
        self.assertIn('JAKH_PDF_SERVICE_URL=http://pdf:8070/render', args)
        for i, value in enumerate(original):
            if value == '--mount':
                self.assertIn(original[i+1], args)

    def test_workers_and_proxy_are_enabled_only_for_explicit_private_serving(self):
        r = M.load_rehearsal()
        class Executed(Exception):
            pass
        for enabled in (False, True):
            config = Mock(return_value='[synthetic]')
            module = SimpleNamespace(config_text=config, write_private=Mock())
            def read(path, *args, **kwargs):
                if str(path) == '/rehearsal/control.json':
                    return json.dumps({'private_preview': enabled, 'db_password': 'synthetic', 'master_password': 'synthetic'})
                return 'jakh_prod'
            with patch.dict(sys.modules, {'runtime_config': module}), patch.object(sys, 'argv', ['launch', 'serve']), \
                 patch.object(sys, 'path', sys.path[:]), patch.object(Path, 'read_text', read), \
                 patch('os.execv', side_effect=Executed()) as execute:
                with self.assertRaises(Executed):
                    exec(r.LAUNCH, {})
            self.assertEqual(config.call_args.kwargs['workers'], 2 if enabled else 0)
            self.assertEqual(config.call_args.kwargs['proxy_mode'], enabled)
            self.assertEqual(config.call_args.kwargs['max_cron_threads'], 0)
            argv = execute.call_args.args[1]
            self.assertEqual(argv[1], '/opt/jakh-runtime/vendor/jakh-erp' if enabled else '-m')

    def test_network_cleanup_refuses_foreign_label_or_connected_containers(self):
        preview = M.Preview(M.load_rehearsal())
        preview.resources = M.names(TOKEN)
        for info in ({'Labels': {'jakh.restore-check': 'other'}, 'Containers': {}},
                     {'Labels': {'jakh.restore-check': TOKEN}, 'Containers': {'live': {}}}):
            base = Mock()
            base.command.side_effect = [preview.resources['network'], json.dumps([info])]
            with self.assertRaisesRegex(RuntimeError, 'retained'):
                preview.remove_network(base, TOKEN)
            self.assertEqual(base.command.call_count, 2)

    def test_stop_wrong_host_refuses_before_reading_or_removing_anything(self):
        r = M.load_rehearsal()
        with patch.object(M.os, 'getuid', return_value=0), patch.object(M.socket, 'gethostname', return_value='another-host'), \
             patch.object(r, 'load_base') as load:
            with self.assertRaisesRegex(RuntimeError, 'recorded VM'):
                M.stop(r, TOKEN)
            load.assert_not_called()


if __name__ == '__main__':
    unittest.main()
