"""host.py: preparing a customer's own server, stage by stage, with Docker simulated."""
from contextlib import redirect_stdout
import copy
import importlib.util
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_host_tool', ROOT / 'deploy/release/host.py')
host = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host)
tenant, release, records = host.tenant, host.release, host.records
DEMO = json.loads((ROOT / 'deploy/tenants/demo.json').read_text())
IMAGE = 'sha256:' + 'c' * 64
GATEWAY_ID = 'sha256:' + 'd' * 64
GATEWAY_REF = 'nginx@sha256:' + 'e' * 64
OK = SimpleNamespace(returncode=0, stdout=b'', stderr=b'')


def acme():
    """A customer system on its own server (no jakh.net there)."""
    record = copy.deepcopy(DEMO)
    record.update(name='acme', host='acme-vm (project acme-erp, me-central1-a)', purpose='Customer zero rehearsal',
                  adopted=False, hostname='acme.jakh.net', aliases=[], database='jakh_acme', owner_login='owner@acme.example',
                  db_role='jakh_acme_app', company_name='Acme Contracting Test', country='AE', currency='AED',
                  localization='l10n_ae', support_login=None, website_container=None,
                  db_container='jakh-acme-db', db_network='jakh-acme-db-net', db_subnet='10.74.0.64/28', db_ip='10.74.0.66',
                  pg_volume='jakh-acme-pg', data_volume='jakh-acme-data', app_network='jakh-private', app_alias='app-acme',
                  gateway_container='jakh-gateway', pdf_network='jakh-acme-pdf-net', pdf_subnet='10.77.0.0/24',
                  serving_config_folder='jakh-acme-serving',
                  rehearsal={'subnet': '10.75.0.0/24', 'db_ip': '10.75.0.66', 'port_subnet': '10.76.0.0/24',
                             'pdf_subnet': '10.78.0.0/24'})
    return record


def facts():
    values = {key: 'value-%s' % key for key in tenant.IMAGE_FACTS}
    values.update(release=release.RELEASE, candidate_image_id=IMAGE)
    return values


def shipment(**changes):
    data = {'schema': 1, 'release': release.RELEASE, 'image_id': IMAGE, 'image_bytes': 2_100_000_000, 'facts': facts(),
            'gateway_image': GATEWAY_REF, 'gateway_image_id': GATEWAY_ID}
    data.update(changes)
    return data


class HostTool(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='jakh-host-tool-')
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        folder = self.home / 'tenants'
        folder.mkdir()
        for record in (DEMO, acme()):
            (folder / ('%s.json' % record['name'])).write_text(json.dumps(record))
        real_load, real_load_all = records.load, records.load_all
        saved = {name: getattr(release, name) for name in ('RELEASES', 'RELEASE_ROOT', 'SOURCE')}
        self.addCleanup(lambda: [setattr(release, name, value) for name, value in saved.items()])
        self.addCleanup(release.apply_tenant, copy.deepcopy(DEMO))
        for patcher in (mock.patch.object(records, 'load', lambda name: real_load(name, folder)),
                        mock.patch.object(records, 'load_all', lambda: real_load_all(folder)),
                        mock.patch.object(host, 'HOST_ROOT', self.home / '.jakh-host'),
                        mock.patch.object(host, 'SHIP_ROOT', self.home / 'jakh-ship'),
                        mock.patch.object(host, 'GATEWAY_CONF', self.home / 'etc/jakh-gateway/nginx.conf'),
                        mock.patch.object(host.os, 'chown'), mock.patch.dict(host.os.environ, {'SUDO_UID': '1000', 'SUDO_GID': '1000'})):
            patcher.start()
            self.addCleanup(patcher.stop)
        release.RELEASES = self.home / '.jakh-releases'

    def test_survey_only_reads(self):
        host.use_host_root()
        commands = []

        def fake_run(*args, **kwargs):
            commands.append(args[:2])
            return OK
        with mock.patch.object(host, 'run', side_effect=fake_run), \
                mock.patch.multiple(release, docker_subnets=lambda: {}, user_namespaces=lambda: {}, pdf_apparmor_ready=lambda: False), \
                redirect_stdout(io.StringIO()):
            host.stage_survey(None)
        read_only = {('docker', 'ps'), ('docker', 'version'), ('docker', 'info'), ('ss', '-ltnH'), ('dpkg-query', '-W'),
                     ('systemctl', 'is-active')}
        self.assertTrue(set(commands) <= read_only, commands)
        done = release.read_receipt('survey')
        self.assertIn('cloudflared_service', done)
        self.assertIn('listening_tcp', done)

    def test_ship_export_runs_on_jakh_nets_server_and_ships_only_image_level_facts(self):
        host.select('acme')
        with self.assertRaisesRegex(release.Stop, "jakh.net's server"):
            host.stage_ship_export(None)
        host.select('demo')
        folder = release.RELEASES / release.RELEASE_FOLDER
        folder.mkdir(parents=True)
        (folder / 'launcher-facts.private.json').write_text(json.dumps({**facts(), 'database': 'jakh_prod', 'owner_uid': 2}))
        images = {GATEWAY_ID: {'RepoDigests': [GATEWAY_REF]}, IMAGE: {'Size': 2_100_000_000}}

        def fake_inspect(name):
            return {'Image': GATEWAY_ID if name == release.GATEWAY else IMAGE}
        with mock.patch.multiple(release, running=lambda name: True, inspect=fake_inspect), \
                mock.patch.object(host, 'image_inspect', images.get), redirect_stdout(io.StringIO()):
            host.stage_ship_export(None)
        shipped = json.loads(host.shipment_path().read_text())
        self.assertEqual(set(shipped['facts']), set(tenant.IMAGE_FACTS), 'no database, owner or company facts leave jakh.net')
        self.assertEqual((shipped['image_id'], shipped['gateway_image']), (IMAGE, GATEWAY_REF))
        self.assertEqual(oct(host.shipment_path().stat().st_mode & 0o777), '0o600')
        self.assertEqual(host.read_shipment(host.shipment_path()), shipped)
        host.shipment_path().unlink()
        images[GATEWAY_ID] = {'RepoDigests': []}
        with mock.patch.multiple(release, running=lambda name: True, inspect=fake_inspect), \
                mock.patch.object(host, 'image_inspect', images.get), self.assertRaisesRegex(release.Stop, 'no registry digest'):
            host.stage_ship_export(None)

    def test_a_shipment_must_be_exactly_this_release(self):
        path = self.home / 'shipment.json'
        for bad, message in ((shipment(release='jakh-maintenance-20261022-r5'), 'this checkout is for'),
                             (shipment(facts={**facts(), 'candidate_image_id': 'sha256:' + 'f' * 64}), 'do not belong'),
                             (shipment(facts={**facts(), 'database': 'jakh_prod'}), 'do not belong'),
                             (shipment(gateway_image='nginx:1.30.6-alpine'), 'exact identity'),
                             ({**shipment(), 'extra': 1}, 'Unexpected shipment')):
            path.write_text(json.dumps(bad))
            with self.subTest(message=message), self.assertRaisesRegex(release.Stop, message):
                host.read_shipment(path)
        with self.assertRaisesRegex(release.Stop, 'copy it from jakh.net first'):
            host.read_shipment(self.home / 'missing.json')

    def imported(self, present=(IMAGE, GATEWAY_REF, tenant.PG_IMAGE), gateway_id=GATEWAY_ID):
        host.select('acme')
        host.SHIP_ROOT.mkdir()
        host.shipment_path().write_text(json.dumps(shipment()))
        pulls = []

        def fake_inspect(reference):
            if reference not in present:
                return None
            return {'Id': gateway_id if reference == GATEWAY_REF else 'sha256:' + '0' * 64}
        with mock.patch.object(host, 'image_inspect', side_effect=fake_inspect), \
                mock.patch.object(host, 'run', side_effect=lambda *args, **kwargs: pulls.append(args) or OK), \
                redirect_stdout(io.StringIO()):
            host.stage_ship_import(SimpleNamespace(shipment=None))
        return pulls

    def test_ship_import_needs_the_streamed_image_and_pulls_the_rest_by_digest(self):
        with self.assertRaisesRegex(release.Stop, 'stream it from Cloud Shell'):
            self.imported(present=(GATEWAY_REF, tenant.PG_IMAGE))
        for path in host.SHIP_ROOT.iterdir():
            path.unlink()
        host.SHIP_ROOT.rmdir()
        pulls = self.imported()
        self.assertEqual([args[:3] + args[-1:] for args in pulls],
                         [('docker', 'pull', '--quiet', GATEWAY_REF), ('docker', 'pull', '--quiet', tenant.PG_IMAGE)])
        written = release.RELEASES / release.RELEASE_FOLDER / 'launcher-facts.private.json'
        self.assertEqual(json.loads(written.read_text()), facts())
        self.assertEqual(oct(written.stat().st_mode & 0o777), '0o600')
        self.assertEqual(release.read_receipt('ship-import')['gateway_image'], GATEWAY_REF)

    def test_ship_import_refuses_a_different_gateway_image_or_different_facts_already_here(self):
        with self.assertRaisesRegex(release.Stop, 'is not the expected image'):
            self.imported(gateway_id='sha256:' + '9' * 64)
        written = release.RELEASES / release.RELEASE_FOLDER / 'launcher-facts.private.json'
        written.parent.mkdir(parents=True)
        written.write_text('{"release": "something else"}\n')
        for path in host.SHIP_ROOT.iterdir():
            path.unlink()
        host.SHIP_ROOT.rmdir()
        with self.assertRaisesRegex(release.Stop, 'Different release facts'):
            self.imported()

    def test_ship_import_and_the_gateway_are_for_customer_servers_only(self):
        host.select('demo')
        for stage in (host.stage_ship_import, host.stage_pdf_sandbox, host.stage_gateway):
            with self.subTest(stage=stage.__name__), self.assertRaisesRegex(release.Stop, "jakh.net's server"):
                stage(SimpleNamespace(shipment=None))

    def test_pdf_sandbox_installs_the_reviewed_profile_only_where_apparmor_restricts(self):
        host.select('acme')
        self.assertEqual(release.SOURCE, host.SOURCE, 'the profiles come from this reviewed checkout')
        for restricted, calls in ((False, 0), (True, 1)):
            values = {'unprivileged_userns_clone': '1', 'max_user_namespaces': '63000',
                      'apparmor_restrict_unprivileged_userns': '1' if restricted else '0'}
            installs = []
            ready = iter([False, True, True, True])
            with mock.patch.multiple(release, user_namespaces=lambda: values, pdf_apparmor_ready=lambda: next(ready),
                                     stage_pdf_apparmor=installs.append), redirect_stdout(io.StringIO()):
                host.stage_pdf_sandbox(None)
            self.assertEqual(len(installs), calls)
            self.assertEqual(release.read_receipt('pdf-sandbox')['apparmor_profile_needed'], restricted)

    def gateway(self, networks=None, existing=None):
        host.select('acme')
        release.receipt('ship-import', {'gateway_image': GATEWAY_REF})
        calls = []

        def fake_run(*args, **kwargs):
            calls.append([str(arg) for arg in args])
            return OK
        with mock.patch.object(host, 'run', side_effect=fake_run), \
                mock.patch.multiple(release, exists=lambda name: False, running=lambda name: True,
                                    exists_network=lambda name: existing is not None,
                                    inspect_network=lambda name: existing or {}, docker_subnets=lambda: networks or {},
                                    gateway_conf_path=lambda: host.GATEWAY_CONF, gateway_port=lambda: host.GATEWAY_PORT), \
                redirect_stdout(io.StringIO()):
            host.stage_gateway(None)
        return calls

    def test_gateway_starts_hardened_on_its_own_network_answering_no_address(self):
        calls = self.gateway()
        self.assertEqual(calls[0], ['docker', 'network', 'create', '--driver', 'bridge', '--subnet', '10.80.0.0/24',
                                    '--gateway', '10.80.0.1', 'jakh-private'])
        started = calls[1]
        for flag in ('--read-only', '--init', 'no-new-privileges:true', 'ALL', '127.0.0.1:8911:8080', GATEWAY_REF):
            self.assertIn(flag, started)
        self.assertEqual(started[started.index('--user') + 1], '101:101')
        self.assertEqual(calls[2], ['docker', 'exec', 'jakh-gateway', 'nginx', '-t'])
        text = host.GATEWAY_CONF.read_text()
        self.assertEqual(text, (ROOT / 'gateway/customer-host.nginx.conf').read_text())
        self.assertNotIn('server_name acme', text, 'tenant.py route adds the address')
        self.assertEqual(oct(host.GATEWAY_CONF.stat().st_mode & 0o777), '0o644')
        self.assertEqual(release.read_receipt('gateway')['port'], '127.0.0.1:8911')

    def test_gateway_refuses_an_overlapping_or_unexpected_network(self):
        with self.assertRaisesRegex(release.Stop, 'overlaps an existing Docker network'):
            self.gateway(networks={'10.80.0.0/16': 'someone'})
        with self.assertRaisesRegex(release.Stop, 'not the reviewed gateway network'):
            self.gateway(existing={'Internal': False, 'IPAM': {'Config': [{'Subnet': '172.18.0.0/16'}]}})
        calls = self.gateway(existing={'Internal': False, 'IPAM': {'Config': [{'Subnet': '10.80.0.0/24'}]}})
        self.assertEqual(calls[0][:3], ['docker', 'run', '-d'], 'the reviewed network is reused')

    def test_the_customer_base_trusts_only_the_gateway_network_address(self):
        text = (ROOT / 'gateway/customer-host.nginx.conf').read_text()
        self.assertEqual([line.strip() for line in text.splitlines() if 'set_real_ip_from' in line and not line.strip().startswith('#')],
                         ['set_real_ip_from %s;' % host.PRIVATE_GATEWAY])


if __name__ == '__main__':
    unittest.main()
