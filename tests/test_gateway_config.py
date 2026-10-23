"""Gateway entries generated for customer systems on a host; jakh.net's server never changes."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_gateway_config', ROOT / 'deploy/release/gateway_config.py')
gateway = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gateway)
DEMO = json.loads((ROOT / 'deploy/tenants/demo.json').read_text())
BASE = (ROOT / 'gateway/nginx.conf').read_text()


def ops():
    record = copy.deepcopy(DEMO)
    record.update(name='ops', adopted=False, hostname='ops.jakh.net', app_alias='app-ops', purpose="JAKH's own business system",
                  owner_login='owner@jakh.example', db_role='jakh_ops_app', company_name='JAKH Business Test',
                  country='AE', currency='AED')
    return record


class GatewayConfig(unittest.TestCase):
    def test_the_committed_gateway_configuration_is_current_for_its_host(self):
        self.assertEqual(gateway.render(BASE, gateway.host_records('demo')), BASE)
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'deploy/release/gateway_config.py'), '--host-of', 'demo', '--check'],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_no_new_system_means_the_base_file_byte_for_byte(self):
        self.assertEqual(gateway.render(BASE, [DEMO]), BASE)

    def test_a_new_system_gets_its_own_hardened_server_and_jakh_net_is_unchanged(self):
        text = gateway.render(BASE, [DEMO, ops()])
        self.assertTrue(text.startswith(BASE[:-2]), "jakh.net's configuration is kept as it is")
        region = text[text.index(gateway.BEGIN):text.index(gateway.END)]
        for line in ('server_name ops.jakh.net;', 'server app-ops:8069 resolve;', 'server app-ops:8072 resolve;',
                     'server app-ops:8069 resolve backup;', 'proxy_cookie_flags ~ secure samesite=lax;',
                     'add_header Strict-Transport-Security "max-age=31536000" always;', 'location ^~ /web/database/ {',
                     'location ^~ /jakh-intake/ {', 'proxy_pass http://jakh_erp_ops_websocket;', 'proxy_pass http://jakh_erp_ops;',
                     "add_header X-Robots-Tag 'noindex, nofollow' always;", 'map $uri $jakh_tenant_cache {'):
            self.assertIn(line, region)
        self.assertNotIn('marketing-routes', region, 'customer systems never serve the JAKH website')
        self.assertEqual(text.count('server_name jakh.net;'), 1)
        self.assertTrue(text.endswith(gateway.END + '}\n'))
        self.assertEqual(text.count('{'), text.count('}'))

    def test_regenerating_replaces_the_region_and_removing_the_system_restores_the_base(self):
        once = gateway.render(BASE, [DEMO, ops()])
        self.assertEqual(gateway.render(once, [DEMO, ops()]), once)
        self.assertEqual(gateway.render(once, [DEMO]), BASE)
        second = copy.deepcopy(ops())
        second.update(name='acme', hostname='acme.jakh.net', app_alias='app-acme')
        both = gateway.render(once, [DEMO, ops(), second])
        self.assertLess(both.index('server_name acme.jakh.net;'), both.index('server_name ops.jakh.net;'), 'sorted by name')
        with self.assertRaises(ValueError):
            gateway.strip(BASE + gateway.END)

    def test_systems_on_another_host_are_not_added(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        elsewhere = ops()
        elsewhere.update(host='customer-vm', name='acme', hostname='acme.jakh.net', app_alias='app-acme')
        for record in (DEMO, elsewhere):
            (Path(folder.name) / ('%s.json' % record['name'])).write_text(json.dumps(record))
        self.assertEqual([record['name'] for record in gateway.host_records('demo', folder.name)], ['demo'])
        self.assertEqual([record['name'] for record in gateway.host_records('acme', folder.name)], ['acme'])

    def test_each_server_has_its_reviewed_configuration(self):
        self.assertEqual(gateway.reviewed([DEMO]), BASE, "jakh.net's server: the committed file")
        with self.assertRaisesRegex(ValueError, 'not current'):
            gateway.reviewed([DEMO, ops()])
        customer = (ROOT / 'gateway' / gateway.CUSTOMER_BASE).read_text()
        self.assertEqual(gateway.reviewed([]), customer, 'a customer server before any system')
        acme = ops()
        acme.update(host='customer-vm', name='acme', hostname='acme.jakh.net', app_alias='app-acme')
        text = gateway.reviewed([acme])
        self.assertEqual(text, gateway.render(customer, [acme]))
        self.assertIn('server_name acme.jakh.net;', text)
        self.assertNotIn('jakh.net;\n', text.replace('acme.jakh.net;', ''), 'no jakh.net server on a customer server')
        self.assertIn('set_real_ip_from 10.80.0.1;', customer, 'only the gateway network address (host.py PRIVATE_GATEWAY)')
        self.assertIn('listen 8080 default_server;', customer)
        self.assertIn('return 444;', customer)


if __name__ == '__main__':
    unittest.main()
