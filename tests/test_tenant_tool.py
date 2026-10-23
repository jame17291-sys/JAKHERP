"""tenant.py: a new customer system, stage by stage, with Docker simulated (no containers are touched)."""
from contextlib import redirect_stdout
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_tenant_tool', ROOT / 'deploy/release/tenant.py')
tenant = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tenant)
spec = importlib.util.spec_from_file_location('jakh_launcher_for_tenant_test', ROOT / 'deploy/release/promoted_launcher.py')
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)
release, records = tenant.release, tenant.records
DEMO = json.loads((ROOT / 'deploy/tenants/demo.json').read_text())
OK = SimpleNamespace(returncode=0, stdout=b'', stderr=b'')


def ops_record():
    record = copy.deepcopy(DEMO)
    record.update(name='ops', purpose="JAKH's own business system", adopted=False, hostname='ops.jakh.net',
                  database='jakh_ops', owner_login='owner@jakh.example', db_role='jakh_ops_app',
                  company_name='JAKH Business Test', country='AE', currency='AED', localization='l10n_ae',
                  support_login='support@jakh.example', db_container='jakh-ops-db', db_network='jakh-ops-db-net',
                  db_subnet='10.74.0.64/28', db_ip='10.74.0.66', pg_volume='jakh-ops-pg', data_volume='jakh-ops-data',
                  app_alias='app-ops', pdf_network='jakh-ops-pdf-net', pdf_subnet='10.77.0.0/24',
                  serving_config_folder='ops-serving',
                  rehearsal={'subnet': '10.75.0.0/24', 'db_ip': '10.75.0.66', 'port_subnet': '10.76.0.0/24',
                             'pdf_subnet': '10.78.0.0/24'})
    return record


class TenantTool(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='jakh-tenant-tool-')
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.tenants = self.home / 'tenants'
        self.tenants.mkdir()
        for record in (DEMO, ops_record()):
            (self.tenants / ('%s.json' % record['name'])).write_text(json.dumps(record))
        self.releases = self.home / '.jakh-releases'
        base = self.releases / release.RELEASE_FOLDER
        base.mkdir(parents=True)
        (base / 'promoted_launcher.py').write_text('# the host copy (expects login admin)\n')
        self.image = 'sha256:' + 'c' * 64
        self.base_facts = {key: 'value-%s' % key for key in tenant.IMAGE_FACTS}
        self.base_facts.update(candidate_image_id=self.image, launcher_sha256=release.file_sha(base / 'promoted_launcher.py'),
                               release=launcher.EXPECTED_RELEASE,
                               addons_paths=['/opt/jakh-runtime/vendor/jakh_erp/addons', '/opt/jakh-runtime/addons'],
                               data_destination='/var/lib/jakh-odoo', required_modules=['jakh_core', 'jakh_portal', 'hr'],
                               database='jakh_prod', company_id=1)
        (base / 'launcher-facts.private.json').write_text(json.dumps(self.base_facts))
        real_load, real_load_all = records.load, records.load_all
        saved = {name: getattr(release, name) for name in ('RELEASES', 'RELEASE_ROOT', 'SOURCE')}
        self.addCleanup(lambda: [setattr(release, name, value) for name, value in saved.items()])
        self.addCleanup(release.apply_tenant, copy.deepcopy(DEMO))
        for patcher in (mock.patch.object(records, 'load', lambda name: real_load(name, self.tenants)),
                        mock.patch.object(records, 'load_all', lambda: real_load_all(self.tenants)),
                        mock.patch.object(tenant, 'TENANTS_ROOT', self.home / '.jakh-tenants'),
                        mock.patch.object(tenant.os, 'chown'), mock.patch.object(release.os, 'chown')):
            patcher.start()
            self.addCleanup(patcher.stop)
        release.RELEASES = self.releases

    def select(self, name='ops'):
        record = tenant.select(name)
        release.OLD_RUNTIME = self.releases / record['serving_config_folder']
        return record

    def plan_patches(self, **changes):
        patches = dict(running=lambda name: True, inspect=lambda name: {'Image': self.image}, exists=lambda name: False,
                       docker_subnets=lambda: {DEMO['db_subnet']: DEMO['db_network']})
        patches.update(changes)
        return patches

    def test_an_adopted_system_like_jakh_net_is_never_created_or_changed(self):
        self.select('demo')
        for stage in (tenant.stage_plan, tenant.stage_create, tenant.stage_init, tenant.stage_facts, tenant.stage_serve):
            with self.subTest(stage=stage.__name__), self.assertRaisesRegex(release.Stop, 'adopted'):
                stage(None)

    def test_plan_needs_the_checkouts_launcher_to_belong_to_the_running_release(self):
        facts = dict(self.base_facts, release='jakh-maintenance-20261022-r5')
        (self.releases / release.RELEASE_FOLDER / 'launcher-facts.private.json').write_text(json.dumps(facts))
        self.select()
        with mock.patch.multiple(release, **self.plan_patches()), self.assertRaisesRegex(release.Stop, "launcher is for"):
            tenant.stage_plan(None)

    def test_plan_refuses_taken_names_and_ranges_and_records_a_free_system(self):
        self.select()
        common = dict(volume_exists=lambda name: False, network_exists=lambda name: False, memory_available_gb=lambda: 6.0)
        with mock.patch.multiple(tenant, **common), mock.patch.object(tenant, 'run', return_value=OK):
            with mock.patch.multiple(release, **self.plan_patches(exists=lambda name: name == 'jakh-ops-db')), \
                    self.assertRaisesRegex(release.Stop, 'jakh-ops-db already exists'):
                tenant.stage_plan(None)
            with mock.patch.multiple(release, **self.plan_patches(docker_subnets=lambda: {'10.77.0.0/24': 'someone'})), \
                    self.assertRaisesRegex(release.Stop, 'pdf_subnet 10.77.0.0/24 is already used by someone'):
                tenant.stage_plan(None)
            with mock.patch.multiple(release, **self.plan_patches()), redirect_stdout(io.StringIO()):
                tenant.stage_plan(None)
        done = release.read_receipt('plan')
        self.assertEqual((done['tenant'], done['image'], done['hostname']), ('ops', self.image, 'ops.jakh.net'))

    def created(self):
        self.select()
        tenant.receipt('plan', {})
        calls = []

        def fake_run(*args, **kwargs):
            calls.append([str(arg) for arg in args])
            return OK

        def fake_out(*args, **kwargs):
            text = ' '.join(str(arg) for arg in args)
            if 'id' in args and '-u' in args:
                return '999'
            if 'id' in args and '-g' in args:
                return '999'
            if 'rolsuper' in text:
                return 'f|f|f'
            if 'datdba' in text:
                return 'jakh_ops_app'
            return ''
        with mock.patch.multiple(tenant, run=fake_run, out=fake_out), \
                mock.patch.multiple(release, exists=lambda name: False, running=lambda name: True,
                                    inspect=lambda name: {'Image': 'sha256:' + 'e' * 64}), \
                redirect_stdout(io.StringIO()):
            tenant.stage_create(None)
        return calls

    def test_create_builds_the_database_with_its_own_secrets_and_a_private_configuration(self):
        calls = self.created()
        root = self.home / '.jakh-tenants/ops'
        self.assertIn(['docker', 'network', 'create', '--internal', '--subnet', '10.74.0.64/28', 'jakh-ops-db-net'], calls)
        self.assertIn(['docker', 'volume', 'create', 'jakh-ops-pg'], calls)
        self.assertIn(['docker', 'volume', 'create', 'jakh-ops-data'], calls)
        db = next(call for call in calls if '--name' in call and 'jakh-ops-db' in call)
        for part in ('--ip', '10.74.0.66', 'JAKH_DATABASE=jakh_ops', 'JAKH_DB_USER=jakh_ops_app', 'POSTGRES_USER=jakh_cluster_admin',
                     '%s:/run/secrets/db_password:ro' % (root / 'db-secrets/db'), 'sha256:' + 'e' * 64):
            self.assertIn(part, db)
        secret_values = [(root / 'secrets' / name).read_text() for name in tenant.SECRET_NAMES]
        flat = ' '.join(' '.join(call) for call in calls)
        for value in secret_values:
            self.assertGreaterEqual(len(value), 48)
            self.assertNotIn(value, flat, 'secret values never appear on a command line')
        for name in tenant.SECRET_NAMES:
            self.assertEqual(oct((root / 'secrets' / name).stat().st_mode & 0o777), '0o400')
        conf = self.releases / 'ops-serving/serving.conf'
        text = conf.read_text()
        for line in ('db_name = jakh_ops', 'db_user = jakh_ops_app', 'dbfilter = ^jakh_ops$', 'list_db = False', 'workers = 0',
                     'db_host = db', 'data_dir = /var/lib/jakh-odoo'):
            self.assertIn(line, text)
        self.assertEqual(oct(conf.stat().st_mode & 0o777), '0o400')
        options = launcher.configparser.ConfigParser(interpolation=None)
        options.read_string(text)
        self.assertEqual([v.strip() for v in options['options']['addons_path'].split(',')], self.base_facts['addons_paths'])
        receipt_text = (root / 'create.receipt.json').read_text()
        for value in secret_values:
            self.assertNotIn(value, receipt_text)
        self.assertTrue(any(call[-1] == 'chown 101:101 /data && chmod 700 /data' for call in calls),
                        'the data volume belongs to the application user')

    def test_postgresql_is_jakh_nets_exact_image_or_else_the_pinned_one(self):
        self.select()
        with mock.patch.multiple(release, running=lambda name: name == DEMO['db_container'],
                                 inspect=lambda name: {'Image': 'sha256:' + 'f' * 64}):
            self.assertEqual(tenant.pg_image(), 'sha256:' + 'f' * 64)
        with mock.patch.object(release, 'running', lambda name: False):
            self.assertEqual(tenant.pg_image(), tenant.PG_IMAGE)

    def test_init_refuses_a_database_that_is_not_empty(self):
        self.created()
        with mock.patch.object(tenant, 'db_sql', return_value='12'), self.assertRaisesRegex(release.Stop, 'not empty'):
            tenant.stage_init(None)

    def test_init_installs_base_then_company_then_modules_then_owner_then_marker(self):
        self.created()
        steps = []

        def fake_image_run(image, *args, mounts=(), input=None, timeout=3600):
            text = ' '.join(args)
            if input and b'main_company' in input and b'try_loading' not in input:
                steps.append('company')
                self.assertIn('JAKH_COUNTRY=AE', ' '.join(mounts))
                return SimpleNamespace(returncode=0, stderr=b'', stdout=b'TENANT_RESULT {"company_id": 1, "country": "AE", "currency": "AED"}\n')
            if input and b'group_platform_owner' in input:
                steps.append('owner')
                self.assertIn('/run/control/owner-password:ro', ' '.join(mounts))
                self.assertIn('JAKH_SUPPORT_LOGIN=support@jakh.example', ' '.join(mounts))
                self.assertIn('JAKH_CHART=ae', ' '.join(mounts))
                return SimpleNamespace(returncode=0, stderr=b'',
                                       stdout=b'TENANT_RESULT {"owner_uid": 2, "company_id": 1, "chart": "ae", "support_user": true}\n')
            if '-i' in args:
                steps.append('install ' + args[args.index('-i') + 1])
                self.assertIn('/opt/jakh-runtime/bootstrap_addons', text)
                return OK
            if '.owner-enrolled' in text:
                steps.append('marker')
                self.assertIn("'jakh_ops\\n'", text)
                return OK
            raise AssertionError(text)
        modules = ['hr', 'jakh_core', 'jakh_portal', 'l10n_ae']
        with mock.patch.multiple(tenant, image_run=fake_image_run, db_sql=lambda query, database=None: '0',
                                 out=lambda *args, **kwargs: '/opt/jakh-runtime/bootstrap_addons'), \
                mock.patch.object(release, 'module_versions', return_value={m: ('1', 'installed') for m in modules}), \
                redirect_stdout(io.StringIO()):
            tenant.stage_init(None)
        self.assertEqual(steps, ['install base', 'company', 'install ' + ','.join(modules), 'owner', 'marker'])
        self.assertFalse((self.home / '.jakh-tenants/ops/owner-password').exists(), 'the owner secret copy is removed')
        done = release.read_receipt('init')
        self.assertEqual((done['modules'], done['owner_uid'], done['chart'], done['support_user']), (modules, 2, 'ae', True))

    def test_facts_are_the_releases_image_facts_plus_this_systems_own(self):
        self.created()
        release.receipt('init', {'image': self.image})
        answers = {"name = 'user_admin'": '2', "name = 'main_company'": '1', 'select name from res_company': 'JAKH Business Test',
                   'res_currency': 'AED'}

        def fake_sql(query, database=None):
            return next(value for key, value in answers.items() if key in query)
        with mock.patch.multiple(tenant, db_sql=fake_sql, out=lambda *args, **kwargs: 'd' * 64), \
                mock.patch.object(release, 'write_private_facts',
                                  side_effect=lambda path, facts: Path(path).write_text(json.dumps(facts))), \
                redirect_stdout(io.StringIO()):
            tenant.stage_facts(None)
        facts = json.loads((self.home / '.jakh-tenants/ops/launcher-facts.private.json').read_text())
        self.assertEqual(set(facts), launcher.KEYS, 'exactly the facts the launcher validates')
        self.assertEqual((facts['database'], facts['db_role'], facts['db_ip'], facts['owner_login'], facts['owner_uid'],
                          facts['company_id'], facts['company_name'], facts['currency'], facts['marker_sha256']),
                         ('jakh_ops', 'jakh_ops_app', '10.74.0.66', 'owner@jakh.example', 2, 1, 'JAKH Business Test', 'AED', 'd' * 64))
        for key in set(tenant.IMAGE_FACTS) - {'launcher_sha256'}:
            self.assertEqual(facts[key], self.base_facts[key], key)
        self.assertEqual(facts['config_sha256'], release.file_sha(self.releases / 'ops-serving/serving.conf'))
        # The system runs this checkout's reviewed launcher (takes the owner login), not the host's copy.
        copied = self.home / '.jakh-tenants/ops/promoted_launcher.py'
        self.assertEqual(copied.read_bytes(), (ROOT / 'deploy/release/promoted_launcher.py').read_bytes())
        self.assertEqual(facts['launcher_sha256'], release.file_sha(copied))
        self.assertNotEqual(facts['launcher_sha256'], self.base_facts['launcher_sha256'])

    def test_serve_starts_the_pdf_service_and_a_multi_process_erp_and_checks_login_and_restart(self):
        self.select()
        root = self.home / '.jakh-tenants/ops'
        root.mkdir(parents=True)
        release.receipt('facts', {})
        (root / 'launcher-facts.private.json').write_text(json.dumps({'candidate_image_id': self.image, 'release': 'r7'}))
        steps = mock.Mock()
        steps.restart_check.return_value = (True, '')
        with mock.patch.multiple(release, exists=lambda name: False, pdf_network=steps.pdf_network, start_pdf=steps.start_pdf,
                                 run_app=steps.run_app, restart_check=steps.restart_check), \
                mock.patch.object(tenant, 'run', return_value=SimpleNamespace(returncode=0, stdout=b'LOGIN 200\n', stderr=b'')), \
                redirect_stdout(io.StringIO()):
            tenant.stage_serve(None)
        steps.pdf_network.assert_called_once_with('jakh-ops-pdf-net', '10.77.0.0/24')
        self.assertEqual(steps.start_pdf.call_args.args, ('jakh-pdf-ops', self.image, 'jakh-ops-pdf-net'))
        args, kwargs = steps.run_app.call_args
        self.assertEqual(args[:4], ('jakh-ops-live', self.image, 'jakh-ops-db-net', 'jakh-ops-data'))
        self.assertEqual((kwargs['aliases'], kwargs['workers'], kwargs['pdf']), (['app-ops', None], release.WORKERS, True))
        state = json.loads((root / 'state.json').read_text())
        self.assertEqual((state['app'], state['pdf'], state['image']), ('jakh-ops-live', 'jakh-pdf-ops', self.image))

    def routed(self, live_text, source_text, reloads=(True,), checks=None):
        """Run the route stage against a fake gateway file; returns the live file afterwards."""
        self.select()
        root = self.home / '.jakh-tenants/ops'
        root.mkdir(parents=True, exist_ok=True)
        release.receipt('serve', {})
        source = self.home / 'source'
        (source / 'gateway').mkdir(parents=True, exist_ok=True)
        (source / 'gateway/nginx.conf').write_text(source_text)
        live = self.home / 'live-nginx.conf'
        live.write_text(live_text)
        answers = iter(reloads)
        good = {'login': True, 'cookies_secure_samesite': True, 'hsts': True, 'database_manager_hidden': True,
                'websocket': True, 'still_answers:jakh.net': True}
        with mock.patch.object(tenant, 'SOURCE', source), \
                mock.patch.object(tenant.gateway_config, 'host_records', lambda name: [DEMO, ops_record()]), \
                mock.patch.object(tenant, 'route_checks', lambda port: dict(checks or good)), \
                mock.patch.multiple(release, gateway_conf_path=lambda: live, gateway_port=lambda: 8810,
                                    reload_gateway=lambda: next(answers)), redirect_stdout(io.StringIO()):
            tenant.stage_route(None)
        return live.read_text()

    def test_route_installs_the_reviewed_entry_and_keeps_the_previous_file(self):
        base = (ROOT / 'gateway/nginx.conf').read_text()
        reviewed = tenant.gateway_config.render(base, [DEMO, ops_record()])
        self.assertEqual(self.routed(base, reviewed), reviewed)
        self.assertEqual((self.home / '.jakh-tenants/ops/previous-nginx.conf').read_text(), base)
        self.assertEqual(release.read_receipt('route')['hostname'], 'ops.jakh.net')

    def test_route_refuses_an_unreviewed_checkout_or_an_unexpected_live_file_and_restores_on_failure(self):
        base = (ROOT / 'gateway/nginx.conf').read_text()
        reviewed = tenant.gateway_config.render(base, [DEMO, ops_record()])
        with self.assertRaisesRegex(release.Stop, "does not hold this system's reviewed entry"):
            self.routed(base, base)
        with self.assertRaisesRegex(release.Stop, 'not the reviewed one without this system'):
            self.routed(base.replace('server_tokens off;', 'server_tokens on;'), reviewed)
        with self.assertRaisesRegex(release.Stop, 'nginx -t refused'):
            self.routed(base, reviewed, reloads=(False, True))
        self.assertEqual((self.home / 'live-nginx.conf').read_text(), base)
        with self.assertRaisesRegex(release.Stop, 'hsts'):
            self.routed(base, reviewed, reloads=(True, True), checks={'login': True, 'hsts': False})
        self.assertEqual((self.home / 'live-nginx.conf').read_text(), base)

    def test_route_checks_the_new_address_and_that_every_other_system_still_answers(self):
        self.select()
        hsts = ('Strict-Transport-Security', 'max-age=31536000')
        cookie = ('Set-Cookie', 'session_id=x; HttpOnly; Path=/; Secure; SameSite=Lax')
        seen = []

        def fake_full(port, path, method='GET', headers=None, data=None):
            seen.append((headers or {}).get('Host', release.HOSTNAME))
            return 200, [hsts, cookie], '<div class="jakh-login-shell">'
        with mock.patch.multiple(release, http_full=fake_full, http_status=lambda port, path, **kw: (404, ''),
                                 websocket_status=lambda port: 101):
            results = tenant.route_checks(8810)
        self.assertTrue(all(results.values()), results)
        self.assertEqual(seen, ['ops.jakh.net', 'jakh.net'])
        self.assertIn('still_answers:jakh.net', results)

    def test_on_a_customer_server_plan_needs_the_shipped_image_not_jakh_nets_release(self):
        self.select()
        here = [dict(ops_record(), host='customer-vm')]
        common = dict(volume_exists=lambda name: False, network_exists=lambda name: False, memory_available_gb=lambda: 6.0,
                      on_host=lambda: here)
        images = []

        def fake_run(*args, **kwargs):
            images.append(args[-1])
            return SimpleNamespace(returncode=1 if args[-1] == self.image else 0, stdout=b'', stderr=b'')
        patches = self.plan_patches(running=lambda name: name == 'jakh-public-gateway-1')
        with mock.patch.multiple(tenant, **common), mock.patch.object(tenant, 'run', side_effect=fake_run), \
                mock.patch.multiple(release, **patches), self.assertRaisesRegex(release.Stop, 'host.py ship-import'):
            tenant.stage_plan(None)
        self.assertEqual(images, [self.image])
        with mock.patch.multiple(tenant, **common), mock.patch.object(tenant, 'run', return_value=OK), \
                mock.patch.multiple(release, **patches), redirect_stdout(io.StringIO()):
            tenant.stage_plan(None)
        self.assertEqual(release.read_receipt('plan')['image'], self.image)

    def test_on_a_customer_server_route_uses_the_customer_base_and_checks_no_jakh_net(self):
        here = [dict(ops_record(), host='customer-vm')]
        base = (ROOT / 'gateway/customer-host.nginx.conf').read_text()
        source = self.home / 'source'
        (source / 'gateway').mkdir(parents=True)
        (source / 'gateway/customer-host.nginx.conf').write_text(base)
        self.select()
        (self.home / '.jakh-tenants/ops').mkdir(parents=True)
        release.receipt('serve', {})
        live = self.home / 'live-nginx.conf'
        live.write_text(base)
        good = {'login': True, 'cookies_secure_samesite': True, 'hsts': True, 'database_manager_hidden': True, 'websocket': True}
        with mock.patch.object(tenant, 'SOURCE', source), mock.patch.object(tenant, 'on_host', lambda: here), \
                mock.patch.object(tenant.gateway_config, 'host_records', lambda name: here), \
                mock.patch.object(tenant, 'route_checks', lambda port: dict(good)), \
                mock.patch.multiple(release, gateway_conf_path=lambda: live, gateway_port=lambda: 8911,
                                    reload_gateway=lambda: True), redirect_stdout(io.StringIO()):
            tenant.stage_route(None)
        self.assertEqual(live.read_text(), tenant.gateway_config.render(base, here))
        self.assertIn('server_name ops.jakh.net;', live.read_text())
        with mock.patch.object(tenant, 'on_host', lambda: here):
            self.assertEqual(tenant.others_answer(8911), {})

    def test_the_scripts_run_inside_the_image_compile(self):
        for name in ('COMPANY_SCRIPT', 'OWNER_SCRIPT', 'LOGIN_CHECK'):
            compile(getattr(tenant, name), name, 'exec')
        self.assertIn("owner.login == 'admin'", tenant.OWNER_SCRIPT, 'refuses an owner that is already enrolled')


if __name__ == '__main__':
    unittest.main()
