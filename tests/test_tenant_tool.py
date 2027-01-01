"""tenant.py: a new customer system, stage by stage, with Docker simulated (no containers are touched)."""
import contextlib
from contextlib import redirect_stdout
import copy
import hashlib
import http.server
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
spec = importlib.util.spec_from_file_location('jakh_tenant_tool', ROOT / 'deploy/release/tenant.py')
tenant = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tenant)
spec = importlib.util.spec_from_file_location('jakh_launcher_for_tenant_test', ROOT / 'deploy/release/customer_launcher.py')
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)
release, records = tenant.release, tenant.records
# jakh.net's record as a new system's neighbour; tests of its own alias (demo.jakh.net) use DEMO_RECORD.
DEMO_RECORD = json.loads((ROOT / 'deploy/tenants/demo.json').read_text())
DEMO = dict(DEMO_RECORD, aliases=[])
# jakh.net's own gateway configuration: the committed file without its generated entries.
JAKH_NET_BASE = tenant.gateway_config.strip((ROOT / 'gateway/nginx.conf').read_text())
OK = SimpleNamespace(returncode=0, stdout=b'', stderr=b'')
OLD = 'sha256:' + 'b' * 64   # the release a served system runs before a new one


def gateway_answers(port, path, **kwargs):
    """A hardened system's address: hidden paths 404, the web client's own JSON-RPC call reaches the ERP."""
    return (200 if path == '/web/webclient/version_info' else 404), ''


def atlas_record():
    record = copy.deepcopy(DEMO)
    record.update(name='atlas', purpose="JAKH's own business system", adopted=False, hostname='atlas.jakh.net', aliases=[],
                  database='jakh_atlas', owner_login='owner@jakh.example', db_role='jakh_atlas_app',
                  company_name='JAKH Business Test', country='AE', currency='AED', localization='l10n_ae',
                  support_login='support@jakh.example', db_container='jakh-atlas-db', db_network='jakh-atlas-db-net',
                  db_subnet='10.74.0.64/28', db_ip='10.74.0.66', pg_volume='jakh-atlas-pg', data_volume='jakh-atlas-data',
                  app_alias='app-atlas', pdf_network='jakh-atlas-pdf-net', pdf_subnet='10.77.0.0/24',
                  serving_config_folder='atlas-serving', website_enquiries=True,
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
        for record in (DEMO, atlas_record()):
            (self.tenants / ('%s.json' % record['name'])).write_text(json.dumps(record))
        self.releases = self.home / '.jakh-releases'
        base = self.releases / tenant.RELEASE_FOLDER
        base.mkdir(parents=True)
        (base / 'customer_launcher.py').write_text('# a copy of an earlier launcher on the host\n')
        self.image = 'sha256:' + 'c' * 64
        self.base_facts = {key: 'value-%s' % key for key in tenant.IMAGE_FACTS}
        self.base_facts.update(candidate_image_id=self.image, launcher_sha256=release.file_sha(base / 'customer_launcher.py'),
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

    def select(self, name='atlas'):
        record = tenant.select(name)
        release.OLD_RUNTIME = self.releases / record['serving_config_folder']
        return record

    def plan_patches(self, **changes):
        patches = dict(running=lambda name: True, inspect=lambda name: {'Image': self.image}, exists=lambda name: False,
                       docker_subnets=lambda: {DEMO['db_subnet']: DEMO['db_network']})
        patches.update(changes)
        return patches

    def test_release_observation_reports_running_image_independently_of_saved_state(self):
        self.select()
        tenant.ROOT.mkdir(parents=True)
        tenant.write_state({'app': 'qa-app', 'pdf': 'qa-pdf', 'image': OLD, 'release': 'r44'})
        with mock.patch.multiple(release, **self.plan_patches()), mock.patch.object(release, 'report') as report:
            tenant.stage_status(None)
        row = report.call_args.args[0]['release_observation']
        self.assertEqual((row['tenant'], row['release'], row['recorded_image_id'], row['running_image_id']),
                         ('atlas', 'r44', OLD, self.image))
        self.assertTrue(row['services_running'])
        with mock.patch.multiple(release, **self.plan_patches()), mock.patch.object(release, 'report') as report:
            tenant.stage_release_observation(None)
        exported = report.call_args.args[0]
        self.assertEqual(set(exported), set(row))
        self.assertEqual(exported['running_image_id'], self.image)

    def test_an_adopted_system_like_jakh_net_is_never_created_or_changed(self):
        self.select('demo')
        for stage in (tenant.stage_plan, tenant.stage_create, tenant.stage_init, tenant.stage_facts, tenant.stage_serve,
                      tenant.stage_restart_check, tenant.stage_release_plan, tenant.stage_release_rehearse,
                      tenant.stage_release_cutover, tenant.stage_release_rollback, tenant.stage_retire_export,
                      tenant.stage_retire_undo, tenant.stage_retire_remove, tenant.stage_discard, tenant.stage_restore,
                      tenant.stage_restore_undo):
            with self.subTest(stage=stage.__name__), self.assertRaisesRegex(release.Stop, 'adopted'):
                stage(None)

    def test_plan_needs_the_checkouts_launcher_to_belong_to_the_running_release(self):
        facts = dict(self.base_facts, release='jakh-maintenance-20261022-r5')
        (self.releases / tenant.RELEASE_FOLDER / 'launcher-facts.private.json').write_text(json.dumps(facts))
        self.select()
        with mock.patch.multiple(release, **self.plan_patches()), self.assertRaisesRegex(release.Stop, "launcher is for"):
            tenant.stage_plan(None)

    def test_plan_refuses_taken_names_and_ranges_and_records_a_free_system(self):
        self.select()
        common = dict(volume_exists=lambda name: False, network_exists=lambda name: False, memory_available_gb=lambda: 6.0)
        with mock.patch.multiple(tenant, **common), mock.patch.object(tenant, 'run', return_value=OK):
            with mock.patch.multiple(release, **self.plan_patches(exists=lambda name: name == 'jakh-atlas-db')), \
                    self.assertRaisesRegex(release.Stop, 'jakh-atlas-db already exists'):
                tenant.stage_plan(None)
            with mock.patch.multiple(release, **self.plan_patches(docker_subnets=lambda: {'10.77.0.0/24': 'someone'})), \
                    self.assertRaisesRegex(release.Stop, 'pdf_subnet 10.77.0.0/24 is already used by someone'):
                tenant.stage_plan(None)
            with mock.patch.multiple(release, **self.plan_patches()), redirect_stdout(io.StringIO()):
                tenant.stage_plan(None)
        done = release.read_receipt('plan')
        self.assertEqual((done['tenant'], done['image'], done['hostname']), ('atlas', self.image, 'atlas.jakh.net'))

    def created(self, size=None, answers=None):
        self.select()
        tenant.receipt('plan', {})
        answers = answers or (size['postgres'] if size else {})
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
                return 'jakh_atlas_app'
            if args[-1].startswith('show '):
                return answers[args[-1][len('show '):]]
            return ''
        with mock.patch.multiple(tenant, run=fake_run, out=fake_out, host_size=lambda: size), \
                mock.patch.multiple(release, exists=lambda name: False, running=lambda name: True,
                                    inspect=lambda name: {'Image': 'sha256:' + 'e' * 64}), \
                redirect_stdout(io.StringIO()):
            tenant.stage_create(None)
        return calls

    def database_command(self, calls):
        return next(call for call in calls if '--name' in call and 'jakh-atlas-db' in call)

    def test_create_starts_postgresql_with_the_servers_size_and_records_it(self):
        size = tenant.server_size.SIZES[1]
        db = self.database_command(self.created(size))
        settings = db[db.index('/deploy/db-entrypoint.sh') + 1:]
        self.assertEqual(settings, [part for name, value in size['postgres'].items() for part in ('-c', name + '=' + value)])
        self.assertEqual((db[db.index('--shm-size') + 1], db[db.index('--stop-timeout') + 1]), ('1g', '60'))
        self.assertEqual(release.read_receipt('create')['server_size'], size, 'serve reads its workers from here')

    def test_create_stops_when_postgresql_does_not_run_with_the_settings(self):
        size = tenant.server_size.SIZES[0]
        with self.assertRaisesRegex(release.Stop, 'does not run with shared_buffers = '):
            self.created(size, answers=dict(size['postgres'], shared_buffers='128MB'))
        self.assertFalse((self.home / '.jakh-tenants/atlas/create.receipt.json').exists())

    def test_beside_another_system_postgresql_starts_exactly_as_before(self):
        # jakh.net's server: its own record and atlas share it, so no row may claim the whole server.
        self.select()
        self.assertIsNone(tenant.host_size(), 'never reads the server')
        db = self.database_command(self.created())
        self.assertEqual(db[-1], '/deploy/db-entrypoint.sh', 'no settings: PostgreSQL keeps its defaults')
        self.assertNotIn('--shm-size', db)
        self.assertNotIn('--stop-timeout', db)
        self.assertIsNone(release.read_receipt('create')['server_size'])

    def test_a_server_of_its_own_follows_its_size_and_one_too_small_is_refused(self):
        self.select()
        here = [dict(atlas_record(), host='customer-vm')]

        def on(cpus, memory_gib):
            with mock.patch.multiple(tenant, on_host=lambda: here, memory_kib=lambda key: int(memory_gib * 1024 ** 2)), \
                    mock.patch.object(tenant.os, 'cpu_count', return_value=cpus):
                return tenant.host_size()
        self.assertEqual(on(4, 15.6)['name'], '4 vCPU / 16 GB')
        self.assertEqual(on(2, 7.8)['name'], '2 vCPU / 8 GB')
        with self.assertRaisesRegex(release.Stop, r'2 vCPU, 3\.8 GB memory\) is smaller than the smallest size'):
            on(2, 3.8)

    def test_the_database_start_script_hands_the_settings_to_postgresql(self):
        script = (ROOT / 'deploy/db-entrypoint.sh').read_text()
        self.assertTrue(script.endswith('\nexec /usr/local/bin/docker-entrypoint.sh postgres "$@"\n'))

    def test_create_builds_the_database_with_its_own_secrets_and_a_private_configuration(self):
        calls = self.created()
        root = self.home / '.jakh-tenants/atlas'
        self.assertIn(['docker', 'network', 'create', '--internal', '--subnet', '10.74.0.64/28', 'jakh-atlas-db-net'], calls)
        self.assertIn(['docker', 'volume', 'create', 'jakh-atlas-pg'], calls)
        self.assertIn(['docker', 'volume', 'create', 'jakh-atlas-data'], calls)
        db = next(call for call in calls if '--name' in call and 'jakh-atlas-db' in call)
        for part in ('--ip', '10.74.0.66', 'JAKH_DATABASE=jakh_atlas', 'JAKH_DB_USER=jakh_atlas_app', 'POSTGRES_USER=jakh_cluster_admin',
                     '%s:/run/secrets/db_password:ro' % (root / 'db-secrets/db'), 'sha256:' + 'e' * 64):
            self.assertIn(part, db)
        secret_values = [(root / 'secrets' / name).read_text() for name in tenant.SECRET_NAMES]
        flat = ' '.join(' '.join(call) for call in calls)
        for value in secret_values:
            self.assertGreaterEqual(len(value), 48)
            self.assertNotIn(value, flat, 'secret values never appear on a command line')
        for name in tenant.SECRET_NAMES:
            self.assertEqual(oct((root / 'secrets' / name).stat().st_mode & 0o777), '0o400')
        conf = self.releases / 'atlas-serving/serving.conf'
        text = conf.read_text()
        for line in ('db_name = jakh_atlas', 'db_user = jakh_atlas_app', 'dbfilter = ^jakh_atlas$', 'list_db = False', 'workers = 0',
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
                                       stdout=b'TENANT_RESULT {"owner_uid": 2, "company_id": 1, "chart": "ae", "support_user": true, "product_defaults": 180}\n')
            if '-i' in args:
                steps.append('install ' + args[args.index('-i') + 1])
                self.assertIn('/opt/jakh-runtime/bootstrap_addons', text)
                if args[args.index('-i') + 1] == 'base':
                    self.assertEqual(args[args.index('--load-language') + 1], 'en_US,ar_001', 'Arabic, with English the default')
                else:
                    self.assertNotIn('--load-language', args)
                return OK
            if '.owner-enrolled' in text:
                steps.append('marker')
                self.assertIn("'jakh_atlas\\n'", text)
                return OK
            raise AssertionError(text)
        modules = ['hr', 'jakh_core', 'jakh_portal', 'l10n_ae']
        def fake_sql(query, database=None):
            return 'ar_001\nen_US' if 'res_lang' in query else '0'
        with mock.patch.multiple(tenant, image_run=fake_image_run, db_sql=fake_sql,
                                 out=lambda *args, **kwargs: '/opt/jakh-runtime/bootstrap_addons'), \
                mock.patch.object(release, 'psql', self.module_rows({})), \
                redirect_stdout(io.StringIO()):
            tenant.stage_init(None)
        self.assertEqual(steps, ['install base', 'company', 'install ' + ','.join(modules), 'owner', 'marker'])
        self.assertFalse((self.home / '.jakh-tenants/atlas/owner-password').exists(), 'the owner secret copy is removed')
        done = release.read_receipt('init')
        self.assertEqual((done['modules'], done['owner_uid'], done['chart'], done['support_user']), (modules, 2, 'ae', True))
        self.assertEqual(done['languages'], ['ar_001', 'en_US'])

    def module_rows(self, states):
        """The database's answer to release.module_states: every asked module installed unless states says otherwise."""
        def psql(container, database, query, user=None):
            self.assertEqual((container, database, user), ('jakh-atlas-db', 'jakh_atlas', tenant.PG_ADMIN))
            names = re.findall(r"'([a-z0-9_]+)'", query)
            return '\n'.join('%s|%s' % (name, states.get(name, 'installed')) for name in names)
        return psql

    def test_init_checks_every_module_it_installed_not_only_the_jakh_ones(self):
        # 23 October 2026: the check read the JAKH-only module list, so hr, fleet and l10n_ae looked missing.
        self.created()

        def fake_image_run(image, *args, mounts=(), input=None, timeout=3600):
            if input and b'group_platform_owner' in input:
                return SimpleNamespace(returncode=0, stderr=b'', stdout=b'TENANT_RESULT {"owner_uid": 2, "chart": "ae", "support_user": false, "product_defaults": 180}\n')
            if input:
                return SimpleNamespace(returncode=0, stderr=b'', stdout=b'TENANT_RESULT {"company_id": 1}\n')
            return OK
        common = dict(image_run=fake_image_run, out=lambda *args, **kwargs: '/opt/jakh-runtime/bootstrap_addons',
                      db_sql=lambda query, database=None: 'ar_001\nen_US' if 'res_lang' in query else '0')
        with mock.patch.multiple(tenant, **common), mock.patch.object(release, 'psql', self.module_rows({'hr': 'uninstalled'})), \
                self.assertRaisesRegex(release.Stop, r'^Modules not installed: hr$'):
            tenant.stage_init(None)

    def test_init_refuses_a_system_without_arabic(self):
        self.created()

        def fake_image_run(image, *args, mounts=(), input=None, timeout=3600):
            return SimpleNamespace(returncode=0, stderr=b'', stdout=b'TENANT_RESULT {"company_id": 1}\n')
        with mock.patch.multiple(tenant, image_run=fake_image_run, out=lambda *args, **kwargs: '/opt/jakh-runtime/bootstrap_addons',
                                 db_sql=lambda query, database=None: 'en_US' if 'res_lang' in query else '0'), \
                self.assertRaisesRegex(release.Stop, 'English and Arabic'):
            tenant.stage_init(None)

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
        facts = json.loads((self.home / '.jakh-tenants/atlas/launcher-facts.private.json').read_text())
        self.assertEqual(set(facts), launcher.KEYS, 'exactly the facts the launcher validates')
        self.assertEqual((facts['database'], facts['db_role'], facts['db_ip'], facts['owner_login'], facts['owner_uid'],
                          facts['company_id'], facts['company_name'], facts['currency'], facts['marker_sha256']),
                         ('jakh_atlas', 'jakh_atlas_app', '10.74.0.66', 'owner@jakh.example', 2, 1, 'JAKH Business Test', 'AED', 'd' * 64))
        for key in set(tenant.IMAGE_FACTS) - {'launcher_sha256'}:
            self.assertEqual(facts[key], self.base_facts[key], key)
        self.assertEqual(facts['config_sha256'], release.file_sha(self.releases / 'atlas-serving/serving.conf'))
        # The system runs this checkout's reviewed launcher (takes the owner login), not the host's copy.
        copied = self.home / '.jakh-tenants/atlas/customer_launcher.py'
        self.assertEqual(copied.read_bytes(), (ROOT / 'deploy/release/customer_launcher.py').read_bytes())
        self.assertEqual(facts['launcher_sha256'], release.file_sha(copied))
        self.assertNotEqual(facts['launcher_sha256'], self.base_facts['launcher_sha256'])

    def test_an_owner_named_by_reference_signs_in_with_the_websites_enquiry_address_never_shown(self):
        hidden = 'owner.private@jakh-mail.example'
        reference = dict(atlas_record(), owner_login=records.WEBSITE_RECIPIENT)
        (self.tenants / 'atlas.json').write_text(json.dumps(reference))
        self.created()
        release.receipt('init', {'image': self.image})
        website = {'Config': {'Env': ['BREVO_API_KEY=' + 'x' * 40, 'ENQUIRY_RECIPIENT=' + hidden, 'SMTP_FROM=notifications@jakh.net']}}
        answers = {"name = 'user_admin'": '2', "name = 'main_company'": '1', 'select name from res_company': 'JAKH Business Test',
                   'res_currency': 'AED'}
        with mock.patch.object(release, 'inspect', return_value=website):
            self.assertEqual(tenant.owner_login(), hidden)
            with mock.patch.multiple(tenant, db_sql=lambda query, database=None: next(v for k, v in answers.items() if k in query),
                                     out=lambda *args, **kwargs: 'd' * 64), \
                    mock.patch.object(release, 'write_private_facts',
                                      side_effect=lambda path, facts: Path(path).write_text(json.dumps(facts))), \
                    redirect_stdout(io.StringIO()) as printed:
                tenant.stage_facts(None)
        facts = json.loads((self.home / '.jakh-tenants/atlas/launcher-facts.private.json').read_text())
        self.assertEqual(facts['owner_login'], hidden, 'the launcher checks the real login')
        self.assertNotIn(hidden, printed.getvalue())
        for path in (self.home / '.jakh-tenants/atlas').glob('*.receipt.json'):
            self.assertNotIn(hidden, path.read_text(), path.name)
        for env in ({'Config': {'Env': ['BREVO_API_KEY=' + 'x' * 40]}}, {'Config': {'Env': ['ENQUIRY_RECIPIENT=not an address']}}):
            with mock.patch.object(release, 'inspect', return_value=env), \
                    self.assertRaisesRegex(release.Stop, 'no usable enquiry recipient') as stopped:
                tenant.owner_login()
            self.assertNotIn('x' * 40, str(stopped.exception))

    def test_serve_starts_the_pdf_service_and_a_multi_process_erp_and_checks_login_and_restart(self):
        self.served_with(None, release.WORKERS)

    def test_serve_uses_the_workers_of_the_size_create_started_postgresql_for(self):
        for size in tenant.server_size.SIZES:
            with self.subTest(size=size['name']):
                self.served_with(size, size['workers'])
                shutil.rmtree(self.home / '.jakh-tenants')

    def served_with(self, size, workers):
        self.select()
        root = self.home / '.jakh-tenants/atlas'
        root.mkdir(parents=True)
        release.receipt('facts', {})
        release.receipt('create', {'server_size': size})
        (root / 'launcher-facts.private.json').write_text(json.dumps({'candidate_image_id': self.image, 'release': 'r7'}))
        steps = mock.Mock()
        steps.restart_check.return_value = (True, '')
        with mock.patch.multiple(release, exists=lambda name: False, pdf_network=steps.pdf_network, start_pdf=steps.start_pdf,
                                 run_app=steps.run_app, restart_check=steps.restart_check), \
                mock.patch.object(tenant, 'run', return_value=SimpleNamespace(returncode=0, stdout=b'LOGIN 200\n', stderr=b'')), \
                redirect_stdout(io.StringIO()):
            tenant.stage_serve(None)
        steps.pdf_network.assert_called_once_with('jakh-atlas-pdf-net', '10.77.0.0/24')
        self.assertEqual(steps.start_pdf.call_args.args, ('jakh-pdf-atlas', self.image, 'jakh-atlas-pdf-net'))
        args, kwargs = steps.run_app.call_args
        self.assertEqual(args[:4], ('jakh-atlas-live', self.image, 'jakh-atlas-db-net', 'jakh-atlas-data'))
        self.assertEqual((kwargs['aliases'], kwargs['workers'], kwargs['pdf']), (['app-atlas', None], workers, True))
        state = json.loads((root / 'state.json').read_text())
        self.assertEqual(state['workers'], workers, 'the next release starts with the same workers')
        self.assertEqual((state['app'], state['pdf'], state['image']), ('jakh-atlas-live', 'jakh-pdf-atlas', self.image))
        self.assertEqual(set(state), set(tenant.STATE_KEYS), 'a release reads everything it needs from state.json')
        self.assertEqual((state['facts'], state['release_folder']), (str(root / 'launcher-facts.private.json'), tenant.RELEASE_FOLDER))

    def routed(self, live_text, source_text, reloads=(True,), checks=None):
        """Run the route stage against a fake gateway file; returns the live file afterwards."""
        self.select()
        root = self.home / '.jakh-tenants/atlas'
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
                mock.patch.object(tenant.gateway_config, 'host_records', lambda name: [DEMO, atlas_record()]), \
                mock.patch.object(tenant, 'route_checks', lambda port: dict(checks or good)), \
                mock.patch.multiple(release, gateway_conf_path=lambda: live, gateway_port=lambda: 8810,
                                    reload_gateway=lambda: next(answers)), redirect_stdout(io.StringIO()):
            tenant.stage_route(None)
        return live.read_text()

    def test_route_installs_the_reviewed_entry_and_keeps_the_previous_file(self):
        base = JAKH_NET_BASE
        reviewed = tenant.gateway_config.render(base, [DEMO, atlas_record()])
        self.assertEqual(self.routed(base, reviewed), reviewed)
        self.assertEqual((self.home / '.jakh-tenants/atlas/previous-nginx.conf').read_text(), base)
        self.assertEqual(release.read_receipt('route')['hostname'], 'atlas.jakh.net')

    def test_route_refuses_an_unreviewed_checkout_or_an_unexpected_live_file_and_restores_on_failure(self):
        base = JAKH_NET_BASE
        reviewed = tenant.gateway_config.render(base, [DEMO, atlas_record()])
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
        with mock.patch.multiple(release, http_full=fake_full, http_status=gateway_answers,
                                 websocket_status=lambda port: 101), \
                mock.patch.object(tenant, 'enquiry_listener_answer', return_value=True):
            results = tenant.route_checks(8810)
        self.assertTrue(all(value is True for value in results.values()), results)
        self.assertEqual(seen, ['atlas.jakh.net', 'jakh.net'])
        self.assertIn('still_answers:jakh.net', results)
        with mock.patch.multiple(release, http_full=fake_full, http_status=gateway_answers,
                                 websocket_status=lambda port: 101), \
                mock.patch.object(tenant, 'enquiry_listener_answer', return_value='HTTP 401 from jakh.net'):
            self.assertEqual(tenant.route_checks(8810)['enquiry_listener'], 'HTTP 401 from jakh.net')

    def test_route_says_what_a_failed_check_saw(self):
        base = JAKH_NET_BASE
        reviewed = tenant.gateway_config.render(base, [DEMO, atlas_record()])
        with self.assertRaisesRegex(release.Stop, r'enquiry_listener: HTTP 401 from jakh.net\); the previous configuration is back'):
            self.routed(base, reviewed, reloads=(True, True), checks={'login': True, 'enquiry_listener': 'HTTP 401 from jakh.net'})

    @unittest.skipUnless(shutil.which('node'), 'Node is needed to run the website-side check')
    def test_the_enquiry_check_uses_the_websites_own_url_and_needs_this_systems_answer(self):
        # 23 October 2026: the first check used the gateway's ERP-network address, which the website
        # container cannot reach. It now posts to the website's ENQUIRY_INTAKE_URL, without the key.
        self.select()
        answers = []

        class Intake(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers.get('Content-Length') or 0))
                answers.append((self.path, self.headers.get('Authorization')))
                self.send_response(401)
                if self.server.system:
                    self.send_header('X-JAKH-Enquiries', self.server.system)
                self.send_header('Content-Length', '0')
                self.end_headers()

            def log_message(self, *args):
                pass
        server = http.server.HTTPServer(('127.0.0.1', 0), Intake)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = 'http://127.0.0.1:%d/jakh-intake/enquiry' % server.server_address[1]
        calls = []

        def in_website(*args, check=True, timeout=60, **kwargs):
            # docker exec <website> node -e SCRIPT, run here with the website's environment.
            calls.append(list(args))
            self.assertEqual(list(args[:5]), ['docker', 'exec', DEMO['website_container'], 'node', '-e'])
            return subprocess.run(['node', '-e', args[5]], capture_output=True, timeout=30,
                                  env={**os.environ, **({'ENQUIRY_INTAKE_URL': url} if self.url_set else {})})
        self.url_set = True
        with mock.patch.object(tenant, 'run', in_website):
            server.system = 'atlas'
            self.assertIs(tenant.enquiry_listener_answer(), True)
            server.system = None
            self.assertEqual(tenant.enquiry_listener_answer(), 'HTTP 401 from jakh.net', "jakh.net's ERP refuses it the same way")
            self.url_set = False
            self.assertEqual(tenant.enquiry_listener_answer(), 'the website has no ENQUIRY_INTAKE_URL')
            self.url_set = True
            server.shutdown()
            server.server_close()
            self.assertEqual(tenant.enquiry_listener_answer(), 'no connection from the website')
        self.assertEqual(answers, [('/jakh-intake/enquiry', None)] * 2, 'never the intake key')
        self.assertEqual(len(calls[0]), 6, 'no address is passed: the website knows its own')

    def test_route_adds_jakh_nets_alias_only_and_leaves_its_own_address_alone(self):
        # demo.jakh.net (23 October 2026): the demo ERP's extra address, beside atlas on the live server.
        (self.tenants / 'demo.json').write_text(json.dumps(DEMO_RECORD))
        live_now = tenant.gateway_config.render(JAKH_NET_BASE, [DEMO, atlas_record()])
        reviewed = tenant.gateway_config.render(JAKH_NET_BASE, [DEMO_RECORD, atlas_record()])
        self.assertNotEqual(live_now, reviewed)
        self.select('demo')
        source = self.home / 'source'
        (source / 'gateway').mkdir(parents=True)
        (source / 'gateway/nginx.conf').write_text(reviewed)
        live = self.home / 'live-nginx.conf'
        live.write_text(live_now)
        checks = {'login:demo.jakh.net': True, 'still_answers:jakh.net': True, 'still_answers:atlas.jakh.net': True}
        with mock.patch.object(tenant, 'SOURCE', source), \
                mock.patch.object(tenant.gateway_config, 'host_records', lambda name: [DEMO_RECORD, atlas_record()]), \
                mock.patch.object(tenant, 'route_checks', lambda port: dict(checks)), \
                mock.patch.object(tenant, 'others_answer', lambda port: {'still_answers:jakh.net': True}), \
                mock.patch.multiple(release, gateway_conf_path=lambda: live, gateway_port=lambda: 8810, reload_gateway=lambda: True), \
                redirect_stdout(io.StringIO()):
            tenant.stage_route(None)
            self.assertEqual(live.read_text(), reviewed)
            self.assertEqual(release.read_receipt('route')['names'], ['demo.jakh.net'])
            tenant.stage_route_rollback(None)
        self.assertEqual(live.read_text(), live_now, 'route-rollback removes only the alias')
        (self.tenants / 'demo.json').write_text(json.dumps(DEMO))
        self.select('demo')
        for stage in (tenant.stage_route, tenant.stage_route_rollback):
            with self.subTest(stage=stage.__name__), self.assertRaisesRegex(release.Stop, 'route only adds its aliases, and it has none'):
                stage(None)

    def website_only_fixture(self):
        (self.tenants / 'demo.json').write_text(json.dumps(DEMO_RECORD))
        self.select('demo')
        reviewed = tenant.gateway_config.render(JAKH_NET_BASE, [DEMO_RECORD, atlas_record()])
        before = tenant.gateway_config.with_erp_paths(reviewed)
        source = self.home / 'source'
        (source / 'gateway').mkdir(parents=True)
        (source / 'gateway/nginx.conf').write_text(reviewed)
        live = self.home / 'live-nginx.conf'
        live.write_text(before)
        patches = [mock.patch.object(tenant, 'SOURCE', source),
                   mock.patch.object(tenant.gateway_config, 'host_records', lambda name: [DEMO_RECORD, atlas_record()]),
                   mock.patch.object(tenant, 'enquiry_answer', lambda: ('401', 'crm')),
                   mock.patch.multiple(release, gateway_conf_path=lambda: live, gateway_port=lambda: 8810, reload_gateway=lambda: True)]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)
        return live, reviewed, before

    def test_website_only_swaps_jakh_nets_erp_paths_for_the_redirect_and_back(self):
        live, reviewed, before = self.website_only_fixture()
        self.assertEqual(before.count('proxy_pass http://jakh_erp_websocket;'), 1)
        self.assertEqual(reviewed.replace(tenant.gateway_config.WEBSITE_ONLY, tenant.gateway_config.R6_ERP_PATHS), before,
                         'nothing else changes')
        good = {'sign_in_to_demo': True, 'still_answers:jakh.net': True, 'enquiries_unchanged': True}
        with mock.patch.object(tenant, 'website_only_checks', lambda port, enquiries: dict(good)), redirect_stdout(io.StringIO()):
            tenant.stage_website_only(None)
            self.assertEqual(live.read_text(), reviewed)
            self.assertEqual(release.read_receipt('website-only-intent')['enquiries'], ['401', 'crm'])
            self.assertEqual(release.read_receipt('website-only')['results'], good)
            with self.assertRaisesRegex(release.Stop, 'already serves the website only'):
                tenant.stage_website_only(None)
        with mock.patch.object(release, 'http_full', lambda port, path, **kw: (200, [], '<div class="jakh-login-shell">')), \
                redirect_stdout(io.StringIO()):
            tenant.stage_website_only_rollback(None)
        self.assertEqual(live.read_text(), before)
        self.assertEqual(release.read_receipt('website-only-rollback')['results'], {'jakh_net_sign_in': True, 'website': True})
        with self.assertRaisesRegex(release.Stop, 'not the reviewed website-only one'):
            tenant.stage_website_only_rollback(None)

    def test_website_only_refuses_another_live_file_or_system_and_restores_on_a_failed_check(self):
        live, reviewed, before = self.website_only_fixture()
        bad = {'sign_in_to_demo': False, 'enquiries_unchanged': 'HTTP 401 from demo'}
        with mock.patch.object(tenant, 'website_only_checks', lambda port, enquiries: dict(bad)), \
                self.assertRaisesRegex(release.Stop, 'sign_in_to_demo: False.*the previous configuration is back in place'):
            tenant.stage_website_only(None)
        self.assertEqual(live.read_text(), before)
        reloads = iter([False, True])   # the new file is refused, the restored one accepted
        with mock.patch.object(release, 'reload_gateway', lambda: next(reloads)), \
                self.assertRaisesRegex(release.Stop, 'nginx -t refused the new configuration'):
            tenant.stage_website_only(None)
        self.assertEqual(live.read_text(), before)
        live.write_text(before + '# edited by hand\n')
        with self.assertRaisesRegex(release.Stop, 'not the reviewed one with jakh.net serving the ERP'):
            tenant.stage_website_only(None)
        live.write_text(before)
        with mock.patch.object(tenant, 'enquiry_answer', lambda: ('0', '-')), \
                self.assertRaisesRegex(release.Stop, "enquiry path does not answer as expected"):
            tenant.stage_website_only(None)
        self.assertEqual(live.read_text(), before)
        self.select('atlas')
        with self.assertRaisesRegex(release.Stop, 'website-only is for jakh.net'):
            tenant.stage_website_only(None)

    def test_website_only_checks_the_redirects_the_website_the_demo_and_the_enquiries(self):
        self.website_only_fixture()
        hsts = ('Strict-Transport-Security', 'max-age=31536000')
        target = tenant.gateway_config.WEBSITE_ONLY_TARGET
        sign_in = '/web/login?login_version=20261016-csrf2'
        answers = {('jakh.net', sign_in): (302, [hsts, ('Location', target + sign_in)], ''),
                   ('jakh.net', '/odoo'): (302, [hsts, ('Location', target + '/odoo')], ''),
                   ('jakh.net', '/web/login'): (302, [hsts, ('Location', target + '/web/login')], ''),
                   ('jakh.net', '/en/'): (200, [hsts], ''), ('jakh.net', '/ar/'): (200, [hsts], ''),
                   ('jakh.net', '/robots.txt'): (200, [], ''),
                   ('jakh.net', '/web/database/manager'): (404, [], ''), ('jakh.net', '/jakh-intake/enquiry'): (404, [], ''),
                   ('demo.jakh.net', '/web/login'): (200, [hsts], '<div class="jakh-login-shell">'),
                   ('atlas.jakh.net', '/web/login'): (200, [hsts], '<div class="jakh-login-shell">')}
        full = lambda port, path, method='GET', headers=None, data=None: answers[((headers or {})['Host'], path)]
        with mock.patch.object(release, 'http_full', full):
            results = tenant.website_only_checks(8810, ('401', 'crm'))
            self.assertTrue(all(value is True for value in results.values()), results)
            self.assertEqual(sorted(results), ['database_manager_hidden', 'enquiries_unchanged', 'erp_paths_to_demo', 'hsts',
                                               'intake_hidden', 'login:demo.jakh.net', 'sign_in_to_demo',
                                               'still_answers:atlas.jakh.net', 'still_answers:jakh.net',
                                               'website:/ar/', 'website:/en/', 'website:/robots.txt'])
            answers[('jakh.net', sign_in)] = (200, [hsts], '<div class="jakh-login-shell">')
            answers[('jakh.net', '/web/login')] = (302, [hsts, ('Location', 'https://elsewhere.example/web/login')], '')
            results = tenant.website_only_checks(8810, ('401', 'demo'))
        self.assertEqual((results['sign_in_to_demo'], results['still_answers:jakh.net'], results['enquiries_unchanged']),
                         (False, False, 'HTTP 401 from crm'))

    def test_route_replaces_a_routed_systems_entry_from_before_the_api_was_hidden(self):
        # 24 October 2026: demo.jakh.net was routed with the ERP's external API reachable.
        (self.tenants / 'demo.json').write_text(json.dumps(DEMO_RECORD))
        here = [DEMO_RECORD, atlas_record()]
        reviewed = tenant.gateway_config.render(JAKH_NET_BASE, here)
        earlier = tenant.gateway_config.before_api_hidden(reviewed, here)
        self.assertNotEqual(earlier, reviewed)
        self.select('demo')
        source = self.home / 'source'
        (source / 'gateway').mkdir(parents=True)
        (source / 'gateway/nginx.conf').write_text(reviewed)
        live = self.home / 'live-nginx.conf'
        live.write_text(earlier)
        previous = self.home / '.jakh-tenants/demo/previous-nginx.conf'
        previous.parent.mkdir(parents=True, exist_ok=True)
        previous.write_text(tenant.gateway_config.render(JAKH_NET_BASE, [DEMO, atlas_record()]))   # its first route's
        checks = {'login:demo.jakh.net': True, 'external_api_hidden:demo.jakh.net': True, 'still_answers:jakh.net': True}
        with mock.patch.object(tenant, 'SOURCE', source), \
                mock.patch.object(tenant.gateway_config, 'host_records', lambda name: here), \
                mock.patch.object(tenant, 'route_checks', lambda port: dict(checks)), \
                mock.patch.object(tenant, 'others_answer', lambda port: {'still_answers:jakh.net': True}), \
                mock.patch.multiple(release, gateway_conf_path=lambda: live, gateway_port=lambda: 8810, reload_gateway=lambda: True), \
                redirect_stdout(io.StringIO()):
            tenant.stage_route(None)
            self.assertEqual(live.read_text(), reviewed)
            self.assertEqual(previous.read_text(), earlier, 'rolling back keeps demo.jakh.net served')
            tenant.stage_route(None)   # again: nothing to change
            self.assertEqual(live.read_text(), reviewed)
            tenant.stage_route_rollback(None)
            self.assertEqual(live.read_text(), earlier)
            live.write_text(earlier.replace('server_tokens off;', 'server_tokens on;'))
            with self.assertRaisesRegex(release.Stop, 'or with its earlier entry'):
                tenant.stage_route(None)

    def test_route_checks_call_the_hidden_api_without_any_password_or_key(self):
        self.select()
        calls = []

        def fake_status(port, path, method='GET', headers=None, data=None):
            calls.append((path, method, data))
            return gateway_answers(port, path)
        with mock.patch.object(release, 'http_status', fake_status):
            self.assertEqual([tenant.rpc(8810, path) for path in tenant.EXTERNAL_API], [404] * len(tenant.EXTERNAL_API))
            self.assertEqual(tenant.rpc(8810, '/web/webclient/version_info'), 200)
        self.assertEqual({method for _path, method, _data in calls}, {'POST'})
        self.assertTrue(all(json.loads(data)['params'] == {} for _path, _method, data in calls), 'no login, password or key')

    def test_route_checks_every_alias_and_that_jakh_net_itself_still_answers(self):
        (self.tenants / 'demo.json').write_text(json.dumps(DEMO_RECORD))
        self.select('demo')
        hsts = ('Strict-Transport-Security', 'max-age=31536000')
        cookie = ('Set-Cookie', 'session_id=x; HttpOnly; Path=/; Secure; SameSite=Lax')
        seen, upgrades = [], []

        def fake_full(port, path, method='GET', headers=None, data=None):
            seen.append((headers or {}).get('Host', release.HOSTNAME))
            return 200, [hsts, cookie], '<div class="jakh-login-shell">'

        def fake_websocket(port):
            upgrades.append(release.HOSTNAME)
            return 101
        with mock.patch.multiple(release, http_full=fake_full, http_status=gateway_answers,
                                 websocket_status=fake_websocket):
            results = tenant.route_checks(8810)
        self.assertEqual(sorted(results), ['cookies_secure_samesite:demo.jakh.net', 'database_manager_hidden:demo.jakh.net',
                                           'external_api_hidden:demo.jakh.net', 'hsts:demo.jakh.net', 'login:demo.jakh.net',
                                           'still_answers:atlas.jakh.net', 'still_answers:jakh.net', 'web_client_rpc:demo.jakh.net',
                                           'websocket:demo.jakh.net'])
        self.assertTrue(all(value is True for value in results.values()), results)
        self.assertEqual(seen, ['demo.jakh.net', 'jakh.net', 'atlas.jakh.net'])
        self.assertEqual(upgrades, ['demo.jakh.net'], 'the websocket check asks for the alias')
        self.assertEqual(release.HOSTNAME, 'jakh.net', 'the record address is restored afterwards')

    def test_on_a_customer_server_plan_needs_the_shipped_image_not_jakh_nets_release(self):
        self.select()
        here = [dict(atlas_record(), host='customer-vm', website_container=None, website_enquiries=False)]
        common = dict(volume_exists=lambda name: False, network_exists=lambda name: False, memory_available_gb=lambda: 6.0,
                      on_host=lambda: here, host_size=lambda: tenant.server_size.SIZES[1])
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
        self.assertEqual(release.read_receipt('plan')['server_size'], '4 vCPU / 16 GB')

    def test_on_a_customer_server_route_uses_the_customer_base_and_checks_no_jakh_net(self):
        here = [dict(atlas_record(), host='customer-vm', website_container=None, website_enquiries=False)]
        base = (ROOT / 'gateway/customer-host.nginx.conf').read_text()
        source = self.home / 'source'
        (source / 'gateway').mkdir(parents=True)
        (source / 'gateway/customer-host.nginx.conf').write_text(base)
        self.select()
        (self.home / '.jakh-tenants/atlas').mkdir(parents=True)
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
        self.assertIn('server_name atlas.jakh.net;', live.read_text())
        with mock.patch.object(tenant, 'on_host', lambda: here):
            self.assertEqual(tenant.others_answer(8911), {})

    # ------------------------------------------------------------ a release of a served system

    def served(self, previous=None, workers=3, **target_changes):
        """atlas runs r5 (its state.json); the host holds the release this checkout belongs to."""
        self.select()
        root = self.home / '.jakh-tenants/atlas'
        root.mkdir(parents=True, exist_ok=True)
        target = dict(self.base_facts, module_versions={'jakh_core': '20.0.2.1.0'}, **target_changes)
        (self.releases / tenant.RELEASE_FOLDER / 'launcher-facts.private.json').write_text(json.dumps(target))
        facts = dict(self.base_facts, release='jakh-maintenance-20261022-r5', candidate_image_id=OLD, database='jakh_atlas',
                     db_ip='10.74.0.66', owner_login='owner@jakh.example', owner_uid=2, launcher_sha256='a' * 64)
        path = root / 'launcher-facts.private.json'
        path.write_text(json.dumps(facts))
        current = {'app': 'jakh-atlas-live', 'pdf': 'jakh-pdf-atlas', 'image': OLD, 'release': facts['release'],
                   'release_folder': 'maintenance-20261022-r5', 'facts': str(path), 'launcher': str(root / 'promoted_launcher.py'),
                   'facts_sha256': release.file_sha(path), 'workers': workers, **({'previous': previous} if previous else {})}
        tenant.write_state(current)
        return current, target

    def release_root(self):
        root = self.home / '.jakh-tenants/atlas/releases' / tenant.RELEASE_FOLDER
        root.mkdir(parents=True, exist_ok=True)
        release.RELEASE_ROOT = root
        return root

    def test_a_release_upgrades_every_installed_jakh_module_and_installs_missing_required_ones(self):
        self.select()
        rows = 'base|installed\nhr|installed\njakh_core|installed\njakh_designer|uninstalled\njakh_portal|installed\nl10n_ae|installed'
        with mock.patch.object(release, 'psql', return_value=rows):
            update, install = tenant.module_plan('jakh-atlas-db', {'required_modules': ['hr', 'jakh_core', 'jakh_designer']})
        self.assertEqual((update, install), (['jakh_core', 'jakh_portal'], ['jakh_designer']))

    def test_a_release_keeps_only_the_facts_the_customer_launcher_takes(self):
        self.select()
        earlier = dict(self.base_facts, overlay_sha256='c' * 64, base_receipt_sha256='d' * 64, source_manifest_sha256='2' * 64,
                       owner_uid=2, owner_login='owner@jakh.example')
        current = self.home / 'current-facts.json'
        current.write_text(json.dumps(earlier))
        path = self.home / 'release' / 'launcher-facts.private.json'
        path.parent.mkdir()
        target = dict(self.base_facts, candidate_image_id='sha256:' + 'f' * 64)
        with mock.patch.object(release, 'write_private_facts', side_effect=lambda where, facts: Path(where).write_text(json.dumps(facts))):
            _path, copied = tenant.release_facts({'facts': str(current)}, target, path)
        facts = json.loads(path.read_text())
        self.assertFalse({'overlay_sha256', 'base_receipt_sha256', 'source_manifest_sha256'} & set(facts))
        self.assertTrue(set(facts) <= launcher.KEYS)
        self.assertEqual((facts['candidate_image_id'], facts['owner_login']), ('sha256:' + 'f' * 64, 'owner@jakh.example'))
        self.assertEqual((copied.name, facts['launcher_sha256']), ('customer_launcher.py', release.file_sha(copied)))

    def test_release_plan_needs_a_newer_release_with_the_same_serving_layout_and_room_for_its_copies(self):
        current, _target = self.served()
        rows = 'base|installed\nhr|installed\njakh_core|installed\njakh_portal|uninstalled'
        patches = dict(running=lambda name: True, inspect=lambda name: {'Image': OLD}, exists=lambda name: False,
                       docker_subnets=lambda: {}, psql=lambda *args: rows)
        common = dict(run=mock.Mock(return_value=OK), db_sql=lambda query, database=None: '2000000000',
                      out=lambda *args, **kwargs: '1000000000\t/data')

        def plan(free=40e9, args=None):
            with mock.patch.multiple(release, **patches), mock.patch.multiple(tenant, **common), \
                    mock.patch.object(tenant.shutil, 'disk_usage', return_value=SimpleNamespace(free=free)), \
                    redirect_stdout(io.StringIO()):
                tenant.stage_release_plan(args)
        plan()
        done = release.read_receipt('release-plan')
        self.assertEqual(release.RELEASE_ROOT, self.home / '.jakh-tenants/atlas/releases' / tenant.RELEASE_FOLDER)
        self.assertEqual((done['from_release'], done['to_release'], done['to_image']),
                         ('jakh-maintenance-20261022-r5', launcher.EXPECTED_RELEASE, self.image))
        self.assertEqual((done['update'], done['install']), (['jakh_core'], ['jakh_portal']))
        selection = self.home / 'approved.json'
        selected = {'campaign': '2026-q4', 'tenant': 'atlas', 'release': launcher.EXPECTED_RELEASE,
                    'image_id': self.image, 'wave': 1}
        selection.write_text(json.dumps(selected))
        plan(args=SimpleNamespace(selected_target=selection))
        self.assertEqual(release.read_receipt('release-plan')['fleet_target'], selected)
        with self.assertRaisesRegex(release.Stop, 'Not enough free disk: 12.0 GB free, 14.0 GB needed'):
            plan(free=12e9)
        tenant.write_state(dict(current, release=launcher.EXPECTED_RELEASE))
        with self.assertRaisesRegex(release.Stop, 'already runs'):
            plan()
        self.served(addons_paths=['/opt/jakh-runtime/addons'])
        with self.assertRaisesRegex(release.Stop, 'changes addons_paths'):
            plan()

    def test_quarterly_scope_must_match_this_host_and_carry_through_the_receipts(self):
        current, target = self.served()
        selected = {'campaign': '2026-q4', 'tenant': 'atlas', 'release': target['release'],
                    'image_id': self.image, 'wave': 1}
        selection = self.home / 'selected-target.json'
        args = SimpleNamespace(selected_target=selection)
        for mismatch in ({'tenant': 'another'}, {'image_id': OLD}, {'release': 'wrong'}):
            selection.write_text(json.dumps({**selected, **mismatch}))
            with self.assertRaisesRegex(release.Stop, 'differs from this tenant or the pinned host release'):
                tenant.stage_release_plan(args)
            self.assertFalse((tenant.ROOT / 'releases').exists())
        selection.write_text(json.dumps(selected))
        root = self.release_root()
        old_receipt = {'from_facts_sha256': current['facts_sha256'], 'to_image': self.image}
        for previous, stage in (('release-plan', tenant.stage_release_rehearse),
                                ('release-rehearse', tenant.stage_release_cutover)):
            with self.subTest(stage=stage.__name__), mock.patch.object(tenant, 'run') as docker:
                release.receipt(previous, old_receipt)
                with self.assertRaisesRegex(release.Stop, 'quarterly target changed or is missing'):
                    stage(args)
                release.receipt(previous, {**old_receipt, 'fleet_target': selected})
                with self.assertRaisesRegex(release.Stop, 'quarterly target changed or is missing'):
                    stage(None)
                selection.write_text(json.dumps({**selected, 'campaign': '2027-q1'}))
                with self.assertRaisesRegex(release.Stop, 'quarterly target changed or is missing'):
                    stage(args)
                selection.write_text(json.dumps(selected))
                docker.assert_not_called()
        self.assertFalse((root / 'release-cutover-intent.receipt.json').exists())

    def test_release_rehearsal_upgrades_a_restored_copy_on_the_rehearsal_ranges_and_removes_it_when_it_passes(self):
        current, target = self.served()
        root = self.release_root()
        selection = self.home / 'approved.json'
        selected = {'campaign': '2026-q4', 'tenant': 'atlas', 'release': target['release'],
                    'image_id': self.image, 'wave': 1}
        selection.write_text(json.dumps(selected))
        release.receipt('release-plan', {'from_facts_sha256': current['facts_sha256'], 'to_image': self.image,
                                         'fleet_target': selected})
        steps = mock.Mock()
        steps.backup_into.side_effect = lambda directory, image=None: directory.mkdir() or {'counts': {'project_project': 2}}
        steps.table_counts.return_value = {'project_project': 2}
        steps.start_pdf.return_value = True
        steps.module_plan.return_value = (['jakh_core'], [])
        commands = []

        def rehearse(results):
            steps.release_checks.return_value = (dict(results, business_counts_changed={}), {})
            with mock.patch.multiple(release, exists=lambda name: False, docker_subnets=lambda: {}, backup_into=steps.backup_into,
                                     make_db=steps.make_db, restore_into=steps.restore_into, table_counts=steps.table_counts,
                                     pdf_network=steps.pdf_network, start_pdf=steps.start_pdf, run_app=steps.run_app), \
                    mock.patch.multiple(tenant, run=lambda *args, **kwargs: commands.append(list(args)) or OK, upgrade=steps.upgrade,
                                        module_plan=steps.module_plan, release_checks=steps.release_checks), \
                    redirect_stdout(io.StringIO()):
                tenant.stage_release_rehearse(SimpleNamespace(selected_target=selection))
        rehearse({'login': True, 'arabic_login_rtl': True})
        copy = root / 'rehearsal-backup'
        self.assertEqual(steps.backup_into.call_args, mock.call(copy, image=OLD))
        self.assertEqual(steps.make_db.call_args.args, ('jakh-atlas-rehearsal-db', 'jakh-atlas-rehearsal-net', '10.75.0.66',
                                                        'jakh-atlas-rehearsal-pg', tenant.PG_ADMIN))
        self.assertEqual(steps.restore_into.call_args, mock.call('jakh-atlas-rehearsal-db', 'jakh-atlas-rehearsal-data', copy,
                                                                 tenant.PG_ADMIN, image=OLD))
        self.assertEqual(steps.upgrade.call_args, mock.call(self.image, ['jakh_core'], [], 'rehearsal-upgrade.log',
                                                            network='jakh-atlas-rehearsal-net', db_ip='10.75.0.66',
                                                            data_volume='jakh-atlas-rehearsal-data'))
        facts = json.loads((root / 'rehearsal-facts.private.json').read_text())
        self.assertEqual((facts['db_ip'], facts['candidate_image_id'], facts['release'], facts['database'], facts['owner_login']),
                         ('10.75.0.66', self.image, launcher.EXPECTED_RELEASE, 'jakh_atlas', 'owner@jakh.example'))
        self.assertEqual(facts['launcher_sha256'], release.file_sha(ROOT / 'deploy/release/customer_launcher.py'))
        self.assertEqual(steps.run_app.call_args.args[:4], ('jakh-atlas-rehearsal-app', self.image, 'jakh-atlas-rehearsal-net',
                                                            'jakh-atlas-rehearsal-data'))
        self.assertIn(['docker', 'network', 'create', '--internal', '--subnet', '10.75.0.0/24', 'jakh-atlas-rehearsal-net'], commands)
        self.assertEqual(commands[-1], ['docker', 'volume', 'rm', 'jakh-atlas-rehearsal-data'], 'a passed rehearsal removes its copies')
        self.assertFalse(copy.exists())
        touched = {arg for command in commands for arg in command if arg.startswith('jakh-atlas')}
        self.assertTrue(all(name.startswith('jakh-atlas-rehearsal-') for name in touched), touched)
        self.assertTrue(release.read_receipt('release-rehearse')['passed'])
        self.assertEqual(release.read_receipt('release-rehearse')['fleet_target'], selected)
        commands.clear()
        with self.assertRaisesRegex(release.Stop, 'did not all pass; the live system was not touched'):
            rehearse({'login': True, 'arabic_login_rtl': False})
        self.assertFalse(any(command[:3] == ['docker', 'rm', '-f'] for command in commands[3:]), 'a failed rehearsal stays up')
        self.assertEqual(release.read_receipt('release-rehearse')['blocking'], ['arabic_login_rtl'])

    def test_release_checks_cover_login_arabic_versions_modules_signup_websocket_restart_and_pdf(self):
        self.select()
        facts = {'module_versions': {'jakh_core': '20.0.2.1.0'}, 'required_modules': ['hr', 'jakh_core']}

        def checks(version):
            with mock.patch.multiple(release, module_versions=lambda *args: {'jakh_core': (version, 'installed')},
                                     module_states=lambda *args: {'hr': 'installed', 'jakh_core': 'installed'},
                                     psql=lambda *args: 'b2b', websocket_accepted=lambda check: True,
                                     restart_check=lambda name, network: (True, ''), pdf_refuses_without_token=lambda name: True,
                                     table_counts=lambda *args: {'project_project': 2, 'ir_logging': 9}), \
                    mock.patch.multiple(tenant, in_app_checks=lambda name: {'login': True, 'arabic_login_rtl': True},
                                        pdf_check=lambda name: True):
                return tenant.release_checks('app', 'db', facts, {'project_project': 2, 'ir_logging': 4}, 'net')[0]
        results = checks('20.0.2.1.0')
        self.assertEqual(results.pop('business_counts_changed'), {}, 'framework tables do not count')
        self.assertEqual(set(results), {'login', 'arabic_login_rtl', 'guarded_module_versions', 'required_modules_installed',
                                        'signup_invitation_only', 'websocket_evented_port', 'restarts_cleanly',
                                        'pdf_service_requires_token', 'pdf_through_service'})
        self.assertTrue(all(results.values()), results)
        self.assertFalse(checks('20.0.2.0.2')['guarded_module_versions'])
        results = {'login': True, 'pdf_through_service': False,
                   'business_counts_changed': {'project_project': [2, 3], 'jakh_new_table': [None, 4]}}
        self.assertEqual(tenant.review(results, []), (['pdf_through_service'], {'project_project': [2, 3], 'jakh_new_table': [None, 4]}))
        self.assertEqual(tenant.review(results, ['jakh_new']), (['pdf_through_service'], {'project_project': [2, 3]}))
        for name in ('IN_APP_CHECK', 'PDF_CHECK'):
            compile(getattr(tenant, name), name, 'exec')

    def test_release_cutover_needs_a_passed_rehearsal_of_what_runs_now(self):
        current, _target = self.served()
        self.release_root()
        release.receipt('release-rehearse', {'passed': False})
        with self.assertRaisesRegex(release.Stop, 'did not pass'):
            tenant.stage_release_cutover(None)
        release.receipt('release-rehearse', {'passed': True, 'from_facts_sha256': 'f' * 64, 'to_image': self.image})
        with self.assertRaisesRegex(release.Stop, 'changed since the rehearsal'):
            tenant.stage_release_cutover(None)

    def test_a_failed_final_backup_starts_the_previous_erp_again(self):
        def failing(directory, image=None):
            raise release.Stop('pg_dump failed')
        commands = []
        with self.assertRaisesRegex(release.Stop, r'final backup failed \(pg_dump failed\); nothing was changed and jakh-atlas-live runs'):
            self.cut_over({'login': True}, backup=failing, commands=commands)
        self.assertEqual(commands[-4:], [['docker', 'update', '--restart', 'unless-stopped', 'jakh-pdf-atlas'], ['docker', 'start', 'jakh-pdf-atlas'],
                                         ['docker', 'update', '--restart', 'unless-stopped', 'jakh-atlas-live'], ['docker', 'start', 'jakh-atlas-live']])

    def cut_over(self, results, previous=None, backup=None, commands=None, selected=None, workers=3):
        current, target = self.served(previous=previous, workers=workers)
        root = self.release_root()
        release.receipt('release-rehearse', {'passed': True, 'from_facts_sha256': current['facts_sha256'], 'to_image': self.image,
                                             'update': ['jakh_core'], 'install': [],
                                             **({'fleet_target': selected} if selected else {})})
        args = None
        if selected:
            selection = self.home / 'approved.json'
            selection.write_text(json.dumps(selected))
            args = SimpleNamespace(selected_target=selection)
        (self.home / '.jakh-tenants/atlas/route.receipt.json').write_text('{}')
        older = self.home / '.jakh-tenants/atlas/releases/maintenance-20261022-r5/final-backup-20261101T000000Z'
        older.mkdir(parents=True)
        steps = mock.Mock()
        steps.restart_check.return_value = (True, '')
        steps.backup_into.side_effect = backup or (lambda directory, image=None: directory.mkdir() or {'counts': {'project_project': 2}})
        steps.release_checks.return_value = (dict(results, business_counts_changed={}), {})
        steps.module_plan.return_value = (['jakh_core'], [])
        steps.wait_http.return_value = True
        existing = {'jakh-atlas-live', 'jakh-pdf-atlas', 'jakh-atlas-old', 'jakh-pdf-atlas-old'}
        commands = [] if commands is None else commands
        with mock.patch.multiple(release, exists=lambda name: name in existing, running=lambda name: name == 'jakh-atlas-live',
                                 inspect=lambda name: {'Image': OLD}, restart_check=steps.restart_check, stop_app=steps.stop_app,
                                 backup_into=steps.backup_into, start_pdf=steps.start_pdf, run_app=steps.run_app,
                                 gateway_port=lambda: 8810, wait_http=steps.wait_http), \
                mock.patch.multiple(tenant, run=lambda *args, **kwargs: commands.append(list(args)) or OK, upgrade=steps.upgrade,
                                    module_plan=steps.module_plan, release_checks=steps.release_checks), \
                redirect_stdout(io.StringIO()):
            tenant.stage_release_cutover(args)
        return current, root, older, steps, commands

    def test_release_cutover_keeps_the_previous_containers_stopped_and_one_rollback_point(self):
        older_state = {'app': 'jakh-atlas-old', 'pdf': 'jakh-pdf-atlas-old'}
        selected = {'campaign': '2026-q4', 'tenant': 'atlas', 'release': launcher.EXPECTED_RELEASE,
                    'image_id': self.image, 'wave': 1}
        current, root, older, steps, commands = self.cut_over({'login': True}, previous=older_state, selected=selected)
        self.assertEqual(release.read_receipt('release-cutover')['fleet_target'], selected)
        app, pdf = 'jakh-atlas-' + tenant.RELEASE_FOLDER, 'jakh-pdf-atlas-' + tenant.RELEASE_FOLDER
        order = [call[0] for call in steps.mock_calls if call[0] in ('restart_check', 'stop_app', 'backup_into', 'upgrade',
                                                                      'start_pdf', 'run_app', 'release_checks')]
        self.assertEqual(order, ['restart_check', 'stop_app', 'backup_into', 'upgrade', 'start_pdf', 'run_app', 'release_checks'])
        self.assertEqual(steps.restart_check.call_args, mock.call('jakh-atlas-live', network='jakh-atlas-db-net'))
        self.assertIn(['docker', 'update', '--restart', 'no', 'jakh-atlas-live', 'jakh-pdf-atlas'], commands)
        self.assertIn(['docker', 'stop', '--time', '15', 'jakh-pdf-atlas'], commands)
        self.assertEqual(steps.upgrade.call_args, mock.call(self.image, ['jakh_core'], [], 'cutover-upgrade.log'))
        self.assertEqual(steps.start_pdf.call_args.args, (pdf, self.image, 'jakh-atlas-pdf-net'))
        args, kwargs = steps.run_app.call_args
        self.assertEqual(args[:4], (app, self.image, 'jakh-atlas-db-net', 'jakh-atlas-data'))
        self.assertEqual((kwargs['extra_networks'], kwargs['aliases']), ([DEMO['app_network'], 'jakh-atlas-pdf-net'], ['app-atlas', None]))
        facts = json.loads((root / 'launcher-facts.private.json').read_text())
        self.assertEqual((facts['db_ip'], facts['candidate_image_id'], facts['owner_uid']), ('10.74.0.66', self.image, 2))
        state = json.loads((self.home / '.jakh-tenants/atlas/state.json').read_text())
        self.assertEqual((state['app'], state['pdf'], state['image'], state['release']), (app, pdf, self.image, launcher.EXPECTED_RELEASE))
        self.assertEqual(state['previous'], {key: value for key, value in current.items() if key != 'previous'})
        self.assertEqual(set(state) - {'previous'}, set(tenant.STATE_KEYS))
        self.assertIn(['docker', 'rm', 'jakh-atlas-old'], commands)
        self.assertIn(['docker', 'rm', 'jakh-pdf-atlas-old'], commands)
        self.assertFalse(older.exists())
        final = steps.backup_into.call_args.args[0]
        self.assertTrue(final.is_dir() and final.parent == root and final.name.startswith('final-backup-'))
        done = release.read_receipt('release-cutover')
        self.assertEqual((done['rollback_point'], done['previous_kept_stopped']), (str(final), ['jakh-atlas-live', 'jakh-pdf-atlas']))
        self.assertTrue(done['results']['login_through_gateway'])

    def test_a_release_keeps_the_workers_postgresql_was_started_for(self):
        workers = tenant.server_size.SIZES[1]['workers']
        _current, _root, _older, steps, _commands = self.cut_over({'login': True}, workers=workers)
        self.assertEqual(steps.run_app.call_args.kwargs['workers'], workers)
        self.assertEqual(json.loads((self.home / '.jakh-tenants/atlas/state.json').read_text())['workers'], workers)

    def test_a_failed_cutover_changes_no_state_and_says_to_roll_back(self):
        with self.assertRaisesRegex(release.Stop, r'Checks failed after the cut-over \(pdf_through_service\): run release-rollback'):
            self.cut_over({'login': True, 'pdf_through_service': False})
        state = json.loads((self.home / '.jakh-tenants/atlas/state.json').read_text())
        self.assertEqual(state['app'], 'jakh-atlas-live')
        self.assertEqual(release.read_receipt('release-cutover-failed')['blocking'], ['pdf_through_service'])

    def test_release_rollback_restores_the_final_backup_and_starts_the_previous_containers(self):
        current, _target = self.served()
        root = self.release_root()
        final = root / 'final-backup-20261102T000000Z'
        final.mkdir()
        (final / 'jakh_prod.dump').write_bytes(b'dump')
        (final / 'data.tar').write_bytes(b'files')
        app, pdf = 'jakh-atlas-' + tenant.RELEASE_FOLDER, 'jakh-pdf-atlas-' + tenant.RELEASE_FOLDER
        release.receipt('release-cutover-intent', {'from': current, 'app': app, 'pdf': pdf, 'image': self.image,
                                                   'final_backup': str(final)})
        release.receipt('release-final-backup', {'directory': str(final), 'dump_sha256': release.sha(b'dump'),
                                                 'data_sha256': release.sha(b'files'), 'counts': {'project_project': 2}})
        for name in ('release-rehearse', 'release-cutover'):
            release.receipt(name, {})
        tenant.write_state(dict(current, app=app, pdf=pdf, image=self.image, previous=current))
        steps = mock.Mock()
        steps.table_counts.return_value = {'project_project': 2}
        commands = []

        def fake_run(*args, **kwargs):
            commands.append(list(args))
            steps.docker(*args)
            return OK
        with mock.patch.multiple(release, exists=lambda name: True, running=lambda name: False, restore_into=steps.restore_into,
                                 table_counts=steps.table_counts), \
                mock.patch.multiple(tenant, run=fake_run, login_answers=lambda name: True), redirect_stdout(io.StringIO()):
            tenant.stage_release_rollback(None)
        self.assertEqual(commands[1:4], [['docker', 'rm', '-f', app], ['docker', 'rm', '-f', pdf],
                                         ['docker', 'exec', 'jakh-atlas-db', 'dropdb', '-U', tenant.PG_ADMIN, '--if-exists', 'jakh_atlas']])
        self.assertEqual(steps.restore_into.call_args, mock.call('jakh-atlas-db', 'jakh-atlas-data', final, tenant.PG_ADMIN,
                                                                 clear_files=True, image=OLD))
        self.assertEqual(commands[-4:], [['docker', 'update', '--restart', 'unless-stopped', 'jakh-pdf-atlas'],
                                         ['docker', 'start', 'jakh-pdf-atlas'],
                                         ['docker', 'update', '--restart', 'unless-stopped', 'jakh-atlas-live'],
                                         ['docker', 'start', 'jakh-atlas-live']])
        self.assertEqual(json.loads((self.home / '.jakh-tenants/atlas/state.json').read_text()), current)
        self.assertFalse((root / 'release-rehearse.receipt.json').exists(), 'another attempt rehearses again')
        self.assertTrue((root / 'rolled-back-app.log').exists())
        (final / 'jakh_prod.dump').write_bytes(b'changed')
        with self.assertRaisesRegex(release.Stop, 'missing or changed'):
            tenant.stage_release_rollback(None)

    def test_restart_check_reads_the_running_container_from_state(self):
        self.served()
        with mock.patch.multiple(release, running=lambda name: True, restart_check=lambda name, network: (False, 'owner moved')), \
                redirect_stdout(io.StringIO()) as printed, self.assertRaisesRegex(release.Stop, 'jakh-atlas-live would refuse'):
            tenant.stage_restart_check(None)
        self.assertEqual(json.loads(printed.getvalue())['refusal'], 'owner moved')

    # ------------------------------------------------------------ retiring a system

    def gateway_files(self):
        """jakh.net's server: the committed configuration with atlas's entry, in a checkout and live."""
        reviewed = tenant.gateway_config.render(JAKH_NET_BASE, [DEMO, atlas_record()])
        source = self.home / 'source'
        (source / 'gateway').mkdir(parents=True, exist_ok=True)
        (source / 'gateway/nginx.conf').write_text(reviewed)
        live = self.home / 'live-nginx.conf'
        live.write_text(reviewed)
        return source, live, reviewed

    def retire_export(self, others=True, restored=(4, 1, 10), commands=None):
        current, _target = self.served()
        source, live, reviewed = self.gateway_files()
        running = {'jakh-atlas-live', 'jakh-pdf-atlas'}
        commands = [] if commands is None else commands

        def fake_run(*args, **kwargs):
            commands.append(list(args))
            if args[:2] == ('docker', 'stop'):
                running.discard(args[-1])
            return OK
        taken = {'stamp': '2026-11-03T025000Z', 'destination': 'gs://jakh-zero/atlas/daily/2026-11-03T025000Z/',
                 'bytes': {'jakh_prod.dump': 5000000, 'data.tar.gz': 6000}, 'dump_entries': 300}
        tested = dict(zip(('users', 'companies', 'attachments'), restored), restored=taken['stamp'], installed_modules=90)
        steps = mock.Mock()
        steps.backup.return_value, steps.verify.return_value = taken, tested
        with mock.patch.object(tenant, 'SOURCE', source), \
                mock.patch.object(tenant.gateway_config, 'host_records', lambda name: [DEMO, atlas_record()]), \
                mock.patch.multiple(tenant.backup_tool, load_config=lambda name: {'tenant': name}, backup=steps.backup, verify=steps.verify), \
                mock.patch.multiple(release, gateway_conf_path=lambda: live, gateway_port=lambda: 8810, reload_gateway=lambda: True,
                                    exists=lambda name: True, running=lambda name: name in running), \
                mock.patch.multiple(tenant, run=fake_run, address_refused=lambda port: True, db_sql=lambda query, database=None: '4|1|10',
                                    others_answer=lambda port: {'still_answers:jakh.net': others}), \
                redirect_stdout(io.StringIO()):
            tenant.stage_retire_export(None)
        return live, reviewed, commands, steps

    def test_retire_export_refuses_the_address_stops_the_erp_and_tests_the_final_backup(self):
        live, reviewed, commands, steps = self.retire_export()
        base = JAKH_NET_BASE
        self.assertEqual(live.read_text(), base, "the reviewed configuration without atlas's entry")
        self.assertEqual((self.home / '.jakh-tenants/atlas/retire-previous-nginx.conf').read_text(), reviewed)
        self.assertEqual(commands, [['docker', 'update', '--restart', 'no', 'jakh-atlas-live'], ['docker', 'stop', '--time', '45', 'jakh-atlas-live'],
                                    ['docker', 'update', '--restart', 'no', 'jakh-pdf-atlas'], ['docker', 'stop', '--time', '45', 'jakh-pdf-atlas'],
                                    ['systemctl', 'disable', '--now', 'jakh-backup@atlas.timer', 'jakh-backup-verify@atlas.timer']])
        self.assertEqual([call[0] for call in steps.mock_calls], ['backup', 'verify'])
        done = release.read_receipt('retire-export')
        self.assertEqual((done['final_backup'], done['erp_stopped']), ('gs://jakh-zero/atlas/daily/2026-11-03T025000Z/', True))
        with self.assertRaisesRegex(release.Stop, 'Already exported'):
            self.retire_export()

    def test_retire_export_keeps_the_erp_running_if_another_system_stops_answering(self):
        commands = []
        with self.assertRaisesRegex(release.Stop, r'still_answers:jakh.net.*ERP was not stopped'):
            self.retire_export(others=False, commands=commands)
        reviewed = tenant.gateway_config.render(JAKH_NET_BASE, [DEMO, atlas_record()])
        self.assertEqual((self.home / 'live-nginx.conf').read_text(), reviewed, 'the entry is back')
        self.assertEqual(commands, [], 'the ERP was not touched')

    def test_retire_export_refuses_a_final_backup_that_differs_from_the_stopped_system(self):
        with self.assertRaisesRegex(release.Stop, 'differs from the stopped system'):
            self.retire_export(restored=(4, 1, 9))
        self.assertFalse((self.home / '.jakh-tenants/atlas/retire-export.receipt.json').exists())

    def test_retire_undo_brings_back_the_erp_backups_and_the_address(self):
        live, reviewed, _commands, _steps = self.retire_export()
        commands = []
        with mock.patch.object(tenant.gateway_config, 'host_records', lambda name: [DEMO, atlas_record()]), \
                mock.patch.multiple(release, gateway_conf_path=lambda: live, gateway_port=lambda: 8810, reload_gateway=lambda: True), \
                mock.patch.multiple(tenant, run=lambda *args, **kwargs: commands.append(list(args)) or OK,
                                    login_answers=lambda name: True, route_checks=lambda port: {'login': True}), \
                redirect_stdout(io.StringIO()):
            tenant.stage_retire_undo(None)
        self.assertEqual(live.read_text(), reviewed)
        self.assertEqual(commands, [['docker', 'update', '--restart', 'unless-stopped', 'jakh-pdf-atlas'], ['docker', 'start', 'jakh-pdf-atlas'],
                                    ['docker', 'update', '--restart', 'unless-stopped', 'jakh-atlas-live'], ['docker', 'start', 'jakh-atlas-live'],
                                    ['systemctl', 'enable', '--now', 'jakh-backup@atlas.timer', 'jakh-backup-verify@atlas.timer']])
        root = self.home / '.jakh-tenants/atlas'
        self.assertFalse((root / 'retire-export.receipt.json').exists() or (root / 'retire-previous-nginx.conf').exists())

    def test_retire_remove_needs_the_typed_name_and_the_final_backup_in_the_bucket_and_keeps_only_receipts(self):
        self.retire_export()
        root = self.home / '.jakh-tenants/atlas'
        (root / 'secrets').mkdir()
        (root / 'secrets/owner').write_text('secret')
        (root / 'releases/r7').mkdir(parents=True)
        (root / 'releases/r7/release-cutover.receipt.json').write_text('{}')
        serving = self.releases / 'atlas-serving'
        serving.mkdir()
        (serving / 'serving.conf').write_text('db_password = x\n')
        backups = self.home / 'backup-etc'
        (backups / 'tenants').mkdir(parents=True)
        (backups / 'tenants/atlas.json').write_text('{}')
        (backups / 'alert-atlas.key').write_text('key')
        local = self.home / 'backup-local'
        (local / 'atlas/2026-11-03T025000Z').mkdir(parents=True)
        listing = ('   5000000  2026-11-03T02:51:00Z  gs://jakh-zero/atlas/daily/2026-11-03T025000Z/jakh_prod.dump\n'
                   '      6000  2026-11-03T02:51:00Z  gs://jakh-zero/atlas/daily/2026-11-03T025000Z/data.tar.gz\n')
        commands = []

        def remove(confirm, listed=listing):
            with mock.patch.multiple(tenant.backup_tool, CONFIG=backups / 'config.json', LOCAL=local), \
                    mock.patch.multiple(release, running=lambda name: False, exists=lambda name: False), \
                    mock.patch.multiple(tenant, run=lambda *args, **kwargs: commands.append(list(args)) or OK, out=lambda *args, **kwargs: listed,
                                        volume_exists=lambda name: False, network_exists=lambda name: False), \
                    redirect_stdout(io.StringIO()):
                tenant.stage_retire_remove(SimpleNamespace(confirm=confirm))
        with self.assertRaisesRegex(release.Stop, 'confirm with --confirm atlas'):
            remove('demo')
        with self.assertRaisesRegex(release.Stop, r'final backup \(data.tar.gz\) is not in the bucket'):
            remove('atlas', listing.splitlines()[0])
        self.assertEqual(commands, [], 'nothing is removed before both checks pass')
        remove('atlas')
        self.assertFalse(root.exists())
        for path in (serving, backups / 'tenants/atlas.json', backups / 'alert-atlas.key', local / 'atlas'):
            self.assertFalse(path.exists(), path)
        retired = next((self.home / '.jakh-tenants/retired').iterdir())
        kept = sorted(str(path.relative_to(retired)) for path in retired.rglob('*') if path.is_file())
        self.assertEqual(kept, ['releases/r7/release-cutover.receipt.json', 'retire-export.receipt.json', 'retire-intent.receipt.json',
                                'retire-remove.receipt.json'])
        removed = {command[-1] for command in commands}
        self.assertTrue({'jakh-atlas-live', 'jakh-pdf-atlas', 'jakh-atlas-db', 'jakh-atlas-pg', 'jakh-atlas-data', 'jakh-atlas-db-net',
                         'jakh-atlas-pdf-net'} <= removed)
        self.assertFalse({DEMO['app_network'], DEMO['gateway_container'], DEMO['db_container']} & removed,
                         'shared and other systems\' objects stay')

    def test_discard_removes_a_set_up_that_never_served_and_keeps_its_receipts(self):
        self.created()
        root = self.home / '.jakh-tenants/atlas'
        (root / 'init-modules.log').write_text('log')
        commands = []

        def discard(confirm, exists=lambda name: False):
            with mock.patch.multiple(release, exists=exists), \
                    mock.patch.multiple(tenant, run=lambda *args, **kwargs: commands.append(list(args)) or OK,
                                        volume_exists=lambda name: False, network_exists=lambda name: False), \
                    redirect_stdout(io.StringIO()):
                tenant.stage_discard(SimpleNamespace(confirm=confirm))
        with self.assertRaisesRegex(release.Stop, 'confirm with --confirm atlas'):
            discard('demo')
        with self.assertRaisesRegex(release.Stop, 'jakh-atlas-live exists'):
            discard('atlas', exists=lambda name: name == 'jakh-atlas-live')
        release.receipt('serve', {})
        with self.assertRaisesRegex(release.Stop, 'was served; retire it instead'):
            discard('atlas')
        (root / 'serve.receipt.json').unlink()
        self.assertEqual(commands, [], 'nothing is removed before the checks pass')
        discard('atlas')
        self.assertEqual(commands, [['docker', 'rm', '-f', 'jakh-atlas-db'], ['docker', 'volume', 'rm', 'jakh-atlas-pg'],
                                    ['docker', 'volume', 'rm', 'jakh-atlas-data'], ['docker', 'network', 'rm', 'jakh-atlas-db-net'],
                                    ['docker', 'network', 'rm', 'jakh-atlas-pdf-net']])
        self.assertFalse(root.exists() or (self.releases / 'atlas-serving').exists())
        kept = next((self.home / '.jakh-tenants/retired').iterdir())
        self.assertTrue(kept.name.startswith('atlas-discarded-'))
        self.assertEqual(sorted(path.name for path in kept.iterdir()), ['create.receipt.json', 'discard.receipt.json', 'plan.receipt.json'])
        self.assertEqual(json.loads((kept / 'discard.receipt.json').read_text())['stages_before'], ['create', 'plan'])

    def mail(self, env, erp_result, asked=None):
        """Run the mail stage on a served atlas; returns (commands, inputs, printed)."""
        self.served()
        commands, inputs = [], []

        def fake_run(*args, input=None, **kwargs):
            commands.append(list(args))
            inputs.append(input or b'')
            return SimpleNamespace(returncode=0, stderr=b'', stdout=('JAKH_MAIL_RESULT ' + json.dumps(erp_result) + '\n').encode())
        patches = [mock.patch.multiple(release, running=lambda name: True, inspect=lambda name: {'Config': {'Env': env}}),
                   mock.patch.object(tenant, 'run', fake_run)]
        if asked:
            patches += [mock.patch('builtins.input', return_value=asked[0]), mock.patch('getpass.getpass', return_value=asked[1])]
        printed = io.StringIO()
        with contextlib.ExitStack() as stack:
            for patcher in patches:
                stack.enter_context(patcher)
            stack.enter_context(redirect_stdout(printed))
            try:
                tenant.stage_mail(None)
            finally:
                self.printed = printed.getvalue()
        return commands, inputs

    def test_mail_uses_the_websites_brevo_key_without_it_ever_leaving_the_server(self):
        key = 'xkeysib-' + 'a1' * 30
        env = ['BREVO_API_KEY=' + key, 'SMTP_FROM=notifications@jakh.net', 'ENQUIRY_RECIPIENT=owner.private@jakh-mail.example']
        sent = {'brevo_key_accepted': True, 'test_email_state': 'sent', 'companies_linked': [1],
                'brevo_error': 'echo of ' + key}
        commands, inputs = self.mail(env, sent)
        self.assertEqual(commands[0][:4], ['docker', 'exec', '-i', '--user'])
        self.assertIn('jakh-atlas-live', commands[0])
        self.assertNotIn(key, ' '.join(commands[0]), 'never in a command line')
        script = inputs[0].decode()
        self.assertIn(repr(key), script, 'the key reaches the ERP with the script on standard input')
        self.assertIn("'Brevo (jakh.net)'", script)
        self.assertIn("'notifications@jakh.net'", script)
        self.assertIn('browse(2)', script, "the owner from this system's facts gets the test email")
        done = (self.home / '.jakh-tenants/atlas/mail.receipt.json').read_text()
        for text in (done, self.printed):
            self.assertNotIn(key, text)
            self.assertNotIn('owner.private@jakh-mail.example', text)
        self.assertEqual(json.loads(done)['results']['brevo_error'], 'echo of [key]')

    def test_mail_refuses_a_missing_key_and_reports_a_refused_one(self):
        with self.assertRaisesRegex(release.Stop, 'no Brevo key or sender; nothing was changed'):
            self.mail(['SMTP_FROM=notifications@jakh.net'], {})
        with self.assertRaisesRegex(release.Stop, 'Brevo did not accept the key'):
            self.mail(['BREVO_API_KEY=' + 'k' * 40, 'SMTP_FROM=notifications@jakh.net'],
                      {'brevo_key_accepted': False, 'brevo_error': 'Key not found', 'test_email_state': 'not attempted'})

    def test_mail_on_a_server_without_the_website_asks_for_the_sender_and_a_hidden_key(self):
        here = dict(atlas_record(), website_container=None, website_enquiries=False)
        (self.tenants / 'atlas.json').write_text(json.dumps(here))
        commands, inputs = self.mail([], {'brevo_key_accepted': True, 'test_email_state': 'sent'},
                                     asked=('erp@customer.example', 'h' * 40))
        self.assertIn("'Brevo (customer.example)'", inputs[0].decode())
        self.assertIn(repr('h' * 40), inputs[0].decode())

    def test_usage_key_reaches_the_erp_as_its_hash_only(self):
        self.served()
        key = 'u' * 43
        commands, inputs = [], []

        def fake_run(*args, input=None, **kwargs):
            commands.append(list(args))
            inputs.append(input or b'')
            return SimpleNamespace(returncode=0, stderr=b'', stdout=b'JAKH_USAGE_RESULT {"usage_key_sha256_prefix": "abcd1234"}\n')
        printed = io.StringIO()
        with mock.patch.multiple(release, running=lambda name: True), mock.patch.object(tenant, 'run', fake_run), \
                mock.patch('getpass.getpass', return_value=key), redirect_stdout(printed):
            tenant.stage_usage_key(None)
        script = inputs[0].decode()
        self.assertIn(repr(hashlib.sha256(key.encode()).hexdigest()), script)
        compile(script, 'usage', 'exec')
        done = (self.home / '.jakh-tenants/atlas/usage-key.receipt.json').read_text()
        for text in (script, ' '.join(commands[0]), done, printed.getvalue()):
            self.assertNotIn(key, text, 'the key itself never leaves the prompt')
        with mock.patch.multiple(release, running=lambda name: True), mock.patch('getpass.getpass', return_value='short'):
            with self.assertRaisesRegex(release.Stop, 'nothing was changed'):
                tenant.stage_usage_key(None)

    def test_demo_access_key_reaches_the_demo_erp_as_its_hash_only(self):
        (self.tenants / 'demo.json').write_text(json.dumps(DEMO_RECORD))
        self.select('demo')
        key = 'd' * 64
        commands, inputs = [], []
        answer = {'demonstration_database': True, 'release_has_demo_accounts': True, 'key_sha256_prefix': 'abcd1234',
                  'demo_accounts': True, 'outgoing_email': 'off', 'designations_prepared': 17, 'portal_personas': 2,
                  'real_accounts_with_contact_email': []}

        def fake_run(*args, input=None, **kwargs):
            commands.append(list(args))
            inputs.append(input or b'')
            return SimpleNamespace(returncode=0, stderr=b'', stdout=('JAKH_DEMO_ACCESS_RESULT ' + json.dumps(answer) + '\n').encode())
        printed = io.StringIO()
        with mock.patch.multiple(release, running=lambda name: True, run=fake_run), \
                mock.patch.object(tenant.sys, 'stdin', io.StringIO(key + '\n')), redirect_stdout(printed):
            tenant.stage_demo_access_key(None)
        script = inputs[0].decode()
        self.assertIn(repr(hashlib.sha256(key.encode()).hexdigest()), script)
        compile(script, 'demo-access', 'exec')
        self.assertEqual(commands[0][:6], ['docker', 'exec', '-i', '--user', '101:101', release.NEW_APP])
        done = (self.home / '.jakh-tenants/demo/demo-access-key.receipt.json').read_text()
        for text in (script, ' '.join(commands[0]), done, printed.getvalue()):
            self.assertNotIn(key, text, 'the key itself is only piped in')
        answer.update(demonstration_database=False)
        with mock.patch.multiple(release, running=lambda name: True, run=fake_run), \
                mock.patch.object(tenant.sys, 'stdin', io.StringIO(key)), redirect_stdout(io.StringIO()), \
                self.assertRaisesRegex(release.Stop, 'Demonstration database first'):
            tenant.stage_demo_access_key(None)
        with mock.patch.multiple(release, running=lambda name: True), mock.patch.object(tenant.sys, 'stdin', io.StringIO('short')), \
                self.assertRaisesRegex(release.Stop, 'nothing was changed'):
            tenant.stage_demo_access_key(None)
        self.select('atlas')
        with self.assertRaisesRegex(release.Stop, 'for the demo ERP'):
            tenant.stage_demo_access_key(None)

    def test_the_scripts_run_inside_the_image_compile(self):
        for name in ('COMPANY_SCRIPT', 'OWNER_SCRIPT', 'LOGIN_CHECK'):
            compile(getattr(tenant, name), name, 'exec')
        self.assertIn("owner.login == 'admin'", tenant.OWNER_SCRIPT, 'refuses an owner that is already enrolled')

    def test_init_applies_the_product_defaults_after_the_chart_and_before_the_owner(self):
        script = tenant.OWNER_SCRIPT
        order = [script.index(step) for step in ('try_loading(chart', 'apply_fresh_product_defaults(env', "owner.write({'login'", 'env.cr.commit()')]
        self.assertEqual(order, sorted(order))

    # ------------------------------------------------------------ putting a backup back

    def restore(self, stage='restore', logins=(True,), versions='jakh_core=20.0.2.1.0', counts=None, confirm='atlas', after=None, fetched=b'chosen'):
        """Run restore or restore-undo with Docker and the bucket simulated. Returns what was put into the database, in order."""
        current, _target = self.served() if stage == 'restore' else (tenant.select('atlas') and tenant.state(), None)
        tested = {'restored': '2027-01-02T025000Z', 'users': 4, 'companies': 1, 'installed_modules': 180, 'attachments': 10,
                  'filestore_entries': 9, 'lines': ['jakh_core=20.0.2.1.0']}
        live, put, answers, answer = {'running': True, 'counts': (5, 1, 180, 12)}, [], iter(logins), {}

        def fake_sql(query, database=None):
            if 'pg_database_size' in query:
                return '1000'
            return versions if 'latest_version' in query else '|'.join(map(str, live['counts']))

        def fake_backup(folder, image=None):
            folder.mkdir()
            (folder / 'jakh_prod.dump').write_bytes(b'present')
            (folder / 'data.tar').write_bytes(b'present files')
            return {'dump_sha256': release.sha(b'present'), 'data_sha256': release.sha(b'present files')}

        def fake_restore(db, volume, folder, user, clear_files=False, image=None):
            self.assertFalse(live['running'], 'the ERP is stopped while its data is replaced')
            self.assertEqual((db, volume, user, clear_files, image), ('jakh-atlas-db', 'jakh-atlas-data', tenant.PG_ADMIN, True, OLD))
            put.append((folder / 'jakh_prod.dump').read_bytes())
            live['counts'] = (after or (4, 1, 180, 10)) if put[-1] == fetched else (5, 1, 180, 12)

        def fake_fetch(folder, work):
            self.assertTrue(folder.endswith('/atlas/daily/2027-01-02T025000Z/'))
            (work / 'jakh_prod.dump').write_bytes(fetched)
            with tenant.gzip.open(work / 'data.tar.gz', 'wb') as stream:
                stream.write(b'files')

        def login(app):
            live['running'] = True
            return next(answers)
        with mock.patch.multiple(tenant, db_sql=fake_sql, data_bytes=lambda image: 1000, login_answers=login, run=lambda *args, **kwargs: OK), \
                mock.patch.object(tenant.shutil, 'disk_usage', return_value=SimpleNamespace(free=100e9)), \
                mock.patch.multiple(tenant.backup_tool, load_config=lambda name: {'bucket': 'gs://jakh-zero', 'tenant': name}, fetch=fake_fetch,
                                    verify=lambda config, stamp, query: tested), \
                mock.patch.multiple(release, exists=lambda name: True, inspect=lambda name: {'Image': current['image']},
                                    running=lambda name: live['running'], restart_check=lambda name, network: (True, ''),
                                    stop_app=lambda name: live.update(running=False), backup_into=fake_backup, restore_into=fake_restore), \
                redirect_stdout(io.StringIO()):
            try:
                tenant.STAGES[stage](SimpleNamespace(confirm=confirm, backup=None))
            except release.Stop as error:
                answer['stopped'] = str(error)
        return put, live, answer.get('stopped')

    def test_restore_puts_the_tested_backup_into_the_running_system_and_can_be_undone(self):
        put, live, stopped = self.restore()
        self.assertEqual((put, live['running'], live['counts'], stopped), ([b'chosen'], True, (4, 1, 180, 10), None))
        root = self.home / '.jakh-tenants/atlas'
        self.assertEqual(sorted(path.name for path in (root / 'restore').iterdir()), ['before'], 'the downloaded copy is removed')
        self.assertEqual(release.read_receipt('restore')['restored'], '2027-01-02T025000Z')
        put, live, stopped = self.restore('restore-undo')
        self.assertEqual((put, live['counts'], stopped), ([b'present'], (5, 1, 180, 12), None))
        self.assertFalse((root / 'restore.receipt.json').exists(), 'undone once')

    def test_a_restore_that_fails_puts_the_state_from_before_back(self):
        for name, options, reason in (('login', {'logins': (False, True)}, 'did not answer its login page'),
                                      ('counts', {'after': (1, 1, 180, 0)}, 'The restored system holds')):
            with self.subTest(name):
                put, live, stopped = self.restore(**options)
                self.assertEqual((put, live['running'], live['counts']), ([b'chosen', b'present'], True, (5, 1, 180, 12)))
                self.assertIn(reason, stopped)
                self.assertIn('The state from before is back', stopped)
                self.assertFalse((self.home / '.jakh-tenants/atlas/restore.receipt.json').exists())

    def test_restore_needs_the_typed_name_and_a_backup_of_the_release_that_runs(self):
        for options, reason in (({'confirm': None}, r'add --confirm atlas'), ({'versions': 'jakh_core=20.0.2.2.0'}, 'of another release')):
            put, live, stopped = self.restore(**options)
            self.assertEqual((put, live['running']), ([], True), 'nothing was touched')
            self.assertIn(reason, stopped)


if __name__ == '__main__':
    unittest.main()
