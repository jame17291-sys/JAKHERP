"""Gateway entries generated for customer systems on a host; jakh.net's server never changes."""
import copy
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_gateway_config', ROOT / 'deploy/release/gateway_config.py')
gateway = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gateway)
# jakh.net's record as a new system's neighbour; tests of its own alias (demo.jakh.net) use DEMO_RECORD.
DEMO_RECORD = json.loads((ROOT / 'deploy/tenants/demo.json').read_text())
DEMO = dict(DEMO_RECORD, aliases=[])
COMMITTED = (ROOT / 'gateway/nginx.conf').read_text()
BASE = gateway.strip(COMMITTED)   # jakh.net's own configuration, without generated entries


def atlas():
    record = copy.deepcopy(DEMO)
    record.update(name='atlas', adopted=False, hostname='atlas.jakh.net', aliases=[], app_alias='app-atlas', purpose="JAKH's own business system",
                  owner_login='owner@jakh.example', db_role='jakh_atlas_app', company_name='JAKH Business Test',
                  country='AE', currency='AED')
    return record


class GatewayConfig(unittest.TestCase):
    def test_fingerprinted_asset_cookie_rule_only_applies_to_demo(self):
        demo = gateway.server_block(DEMO_RECORD)
        self.assertIn(gateway.DEMO_IMMUTABLE_BUNDLES, demo)
        self.assertNotIn('proxy_hide_header Set-Cookie;', gateway.server_block(atlas()))
        pattern = re.search(r'location ~ "([^"]+)"', gateway.DEMO_IMMUTABLE_BUNDLES)[1]
        self.assertRegex('/web/assets/a49093e/web.assets_web.min.js', pattern)
        self.assertRegex('/web/assets/aee9957/web.assets_web.rtl.min.css', pattern)
        for path in ('/web/login', '/web/assets/debug/web.assets_web.js',
                     '/web/assets/0/web.assets_web.min.js', '/web/content/a49093e/report.pdf'):
            self.assertNotRegex(path, pattern)

    def test_the_committed_gateway_configuration_is_current_for_its_host(self):
        self.assertEqual(gateway.render(COMMITTED, gateway.host_records('demo')), COMMITTED)
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'deploy/release/gateway_config.py'), '--host-of', 'demo', '--check'],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_no_new_system_means_the_base_file_byte_for_byte(self):
        self.assertEqual(gateway.render(BASE, [DEMO]), BASE)

    def test_a_new_system_gets_its_own_hardened_server_and_jakh_net_is_unchanged(self):
        text = gateway.render(BASE, [DEMO, atlas()])
        self.assertTrue(text.startswith(BASE[:-2]), "jakh.net's configuration is kept as it is")
        region = text[text.index(gateway.BEGIN):text.index(gateway.END)]
        for line in ('server_name atlas.jakh.net;', 'server app-atlas:8069 resolve;', 'server app-atlas:8072 resolve;',
                     'server app-atlas:8069 resolve backup;', 'proxy_cookie_flags ~ secure samesite=lax;',
                     'add_header Strict-Transport-Security "max-age=31536000" always;', 'location ^~ /web/database/ {',
                     'location ^~ /jakh-intake/ {', 'proxy_pass http://jakh_erp_atlas_websocket;', 'proxy_pass http://jakh_erp_atlas;',
                     "add_header X-Robots-Tag 'noindex, nofollow' always;", 'map $uri $jakh_tenant_cache {'):
            self.assertIn(line, region)
        self.assertNotIn('marketing-routes', region, 'customer systems never serve the JAKH website')
        self.assertEqual(text.count('server_name jakh.net;'), 1)
        self.assertTrue(text.endswith(gateway.END + '}\n'))
        self.assertEqual(text.count('{'), text.count('}'))

    def test_regenerating_replaces_the_region_and_removing_the_system_restores_the_base(self):
        once = gateway.render(BASE, [DEMO, atlas()])
        self.assertEqual(gateway.render(once, [DEMO, atlas()]), once)
        self.assertEqual(gateway.render(once, [DEMO]), BASE)
        second = copy.deepcopy(atlas())
        second.update(name='acme', hostname='acme.jakh.net', app_alias='app-acme')
        both = gateway.render(once, [DEMO, atlas(), second])
        self.assertLess(both.index('server_name acme.jakh.net;'), both.index('server_name atlas.jakh.net;'), 'sorted by name')
        with self.assertRaises(ValueError):
            gateway.strip(BASE + gateway.END)

    def test_the_system_receiving_the_website_enquiries_gets_a_copy_of_the_internal_listener(self):
        receiver = dict(atlas(), website_enquiries=True)
        text = gateway.render(BASE, [DEMO, receiver])
        region = text[text.index(gateway.BEGIN):text.index(gateway.END)]
        listener = region[region.index('    # atlas receives the website enquiries'):]
        base = BASE[BASE.rindex('    server {\n', 0, BASE.index(gateway.LISTENER)):]
        base = base[:base.index('\n    }\n') + len('\n    }\n')]
        self.assertIn('allow 172.30.42.20;', base, 'only the website container may use the listener')
        self.assertEqual(listener[listener.index('    server {'):],
                         base.replace('listen 8081;', 'listen 8081 default_server;').replace('server_name _;', 'server_name "";')
                         .replace('Host jakh.net;', 'Host atlas.jakh.net;').replace('proxy_pass http://jakh_erp;', 'proxy_pass http://jakh_erp_atlas;')
                         .replace("add_header Cache-Control 'no-store' always;",
                                  "add_header Cache-Control 'no-store' always;\n            add_header X-JAKH-Enquiries atlas always;"),
                         "the base listener's address rule, limits and headers; only the default, host, ERP and the "
                         "answering system's name change")
        self.assertIn(base, text, "the base listener stays, for jakh.net's ERP when no system receives them")
        self.assertEqual(text.count('default_server'), BASE.count('default_server') + 1)
        self.assertNotIn('# atlas receives', gateway.render(BASE, [DEMO, atlas()]))
        self.assertEqual(gateway.render(text, [DEMO]), BASE, 'without atlas the enquiries go back to the base listener')
        second = dict(receiver, name='acme', hostname='acme.jakh.net', app_alias='app-acme')
        with self.assertRaisesRegex(ValueError, 'Only one system'):
            gateway.render(BASE, [DEMO, receiver, second])
        customer = (ROOT / 'gateway' / gateway.CUSTOMER_BASE).read_text()
        with self.assertRaisesRegex(ValueError, 'no internal enquiry listener'):
            gateway.render(customer, [receiver])
        with self.assertRaisesRegex(ValueError, 'not the reviewed one'):
            gateway.render(BASE.replace('proxy_pass http://jakh_erp;\n        }\n        location / {\n            return 404;',
                                        'proxy_pass http://jakh_erp;\n            proxy_pass http://jakh_erp;\n        }\n'
                                        '        location / {\n            return 404;'), [DEMO, receiver])

    def test_an_alias_of_jakh_nets_erp_gets_its_own_hardened_server_and_jakh_net_is_unchanged(self):
        self.assertEqual(DEMO_RECORD['aliases'], ['demo.jakh.net'])
        text = gateway.render(BASE, [DEMO_RECORD, atlas()])
        self.assertTrue(text.startswith(BASE[:-2]), "jakh.net's own part is kept as it is")
        region = text[text.index(gateway.BEGIN):text.index(gateway.END)]
        demo = region[region.index('upstream jakh_erp_demo {'):]   # after atlas: sorted by name
        for line in ('server app:8069 resolve;', 'server app:8072 resolve;', 'server app:8069 resolve backup;',
                     'server_name demo.jakh.net;', 'add_header Strict-Transport-Security "max-age=31536000" always;',
                     'proxy_cookie_flags ~ secure samesite=lax;', 'location ^~ /web/database/ {', 'location ^~ /jakh-intake/ {',
                     'proxy_pass http://jakh_erp_demo_websocket;', 'proxy_pass http://jakh_erp_demo;'):
            self.assertIn(line, demo)
        self.assertEqual(text.count('server_name jakh.net;'), 1)
        self.assertNotIn('server_name jakh.net demo.jakh.net', text, "jakh.net's address stays in its own server")
        self.assertEqual(gateway.render(text, [DEMO, atlas()]), gateway.render(BASE, [DEMO, atlas()]), 'removing the alias removes only it')
        self.assertEqual(gateway.render(BASE, [DEMO_RECORD]).count('server {'), BASE.count('server {') + 1)
        self.assertEqual(gateway.served_names(DEMO_RECORD), ['demo.jakh.net'])
        self.assertEqual(gateway.served_names(dict(atlas(), aliases=['erp.customer.example'])), ['atlas.jakh.net', 'erp.customer.example'])
        self.assertIn('server_name atlas.jakh.net erp.customer.example;', gateway.render(BASE, [DEMO, dict(atlas(), aliases=['erp.customer.example'])]))

    def test_every_systems_address_hides_the_erps_external_api(self):
        # Inspection of 24 October 2026: demo.jakh.net's /xmlrpc and /jsonrpc answered anonymous calls with full error traces.
        here = [DEMO_RECORD, atlas()]
        text = gateway.render(BASE, here)
        region = text[text.index(gateway.BEGIN):text.index(gateway.END)]
        self.assertEqual(region.count(gateway.EXTERNAL_API_HIDDEN), 2, 'demo.jakh.net and atlas.jakh.net')
        self.assertNotIn(gateway.EXTERNAL_API_HIDDEN, BASE, "jakh.net's own server sends every ERP path to demo.jakh.net")
        self.assertEqual(gateway.before_api_hidden(text, here), text.replace(gateway.EXTERNAL_API_HIDDEN, ''))
        demo = gateway.host_records('demo')
        self.assertEqual(gateway.render(gateway.before_api_hidden(COMMITTED, demo), demo), COMMITTED)
        patterns = [re.compile(line.split('~ ', 1)[1].rsplit(' {', 1)[0])
                    for line in gateway.EXTERNAL_API_HIDDEN.splitlines() if 'location ~ ' in line]
        self.assertEqual(len(patterns), 2)

        def hidden(path):
            return any(pattern.search(path) for pattern in patterns)
        for path in ('/xmlrpc/2/common', '/xmlrpc/2/object', '/xmlrpc/common', '/jsonrpc', '/jsonrpc/',
                     '/json/2/res.partner/search_read', '/json/1/odoo/action-contacts', '/json/version', '/doc', '/doc/index.html',
                     '/doc/res.partner.json', '/doc-bearer/index.json', '/web/session/authenticate', '/web/session/authenticate/',
                     '/web/version'):
            self.assertTrue(hidden(path), path)
        for path in ('/web/login', '/odoo', '/odoo/action-contacts', '/web/dataset/call_kw/res.partner/web_search_read',
                     '/web/webclient/version_info', '/web/session/get_session_info', '/web/session/logout', '/websocket',
                     '/jakh/demo-access', '/jakh/usage', '/jakh/view_as/start', '/web/assets/1/web.assets_web.min.js',
                     '/web/image/res.partner/1/avatar_128', '/report/pdf/jakh.certificate/1', '/web/reset_password',
                     '/documents', '/jsonx', '/doctor', '/web/versions',
                     # AI connections (jakh_mcp): the MCP endpoint and its OAuth discovery and sign-in.
                     '/jakh/mcp', '/jakh/subscription', '/jakh/oauth/register', '/jakh/oauth/authorize', '/jakh/oauth/token',
                     '/.well-known/oauth-protected-resource/jakh/mcp', '/.well-known/oauth-authorization-server'):
            self.assertFalse(hidden(path), path)

    def test_jakh_net_adds_the_headers_the_website_leaves_to_it(self):
        # website/server/index.mjs no longer repeats these (they were sent twice); its pages rely on the gateway.
        jakh_net = BASE[BASE.index('        server_name jakh.net;'):]
        jakh_net = jakh_net[:jakh_net.index('\n    }\n')]
        server_level = jakh_net[:jakh_net.index('        location ')]
        for line in ('add_header Strict-Transport-Security "max-age=31536000" always;', 'add_header X-Content-Type-Options nosniff always;',
                     'add_header Referrer-Policy strict-origin-when-cross-origin always;'):
            self.assertIn(line, server_level)
        self.assertNotIn('add_header', jakh_net[jakh_net.index('        location / {'):], 'the website location inherits them')
        self.assertNotIn('Content-Security-Policy', jakh_net, 'the website sends its own, which fits its pages')

    def test_jakh_net_serves_the_website_only_and_its_erp_paths_go_to_demo_jakh_net(self):
        self.assertEqual(BASE.count(gateway.WEBSITE_ONLY), 1)
        self.assertNotIn(gateway.R6_ERP_PATHS, BASE)
        self.assertIn('return 302 https://demo.jakh.net$request_uri;', gateway.WEBSITE_ONLY)
        jakh_net = BASE[BASE.index('        server_name jakh.net;'):]
        self.assertTrue(jakh_net.startswith('        server_name jakh.net;') and gateway.WEBSITE_ONLY in jakh_net[:jakh_net.index('\n    }\n') + 7],
                        "the redirect is in jakh.net's own server")
        for kept in ('location = /api/enquiries {', 'location ^~ /web/database/ {', 'location ^~ /jakh-intake/ {',
                     'include /etc/nginx/marketing-routes.conf;'):
            self.assertIn(kept, BASE)
        before = gateway.with_erp_paths(COMMITTED)
        self.assertEqual(before.replace(gateway.R6_ERP_PATHS, gateway.WEBSITE_ONLY), COMMITTED)
        self.assertEqual(gateway.render(before, gateway.host_records('demo')), before, 'the generator keeps either form')
        with self.assertRaisesRegex(ValueError, 'not the reviewed website-only one'):
            gateway.with_erp_paths(before)

    def test_still_answers_means_the_sign_in_page_or_jakh_nets_redirect_to_the_demo(self):
        def full(status, location=None):
            return lambda port, path, headers=None: (status, [('Location', location)] if location else [], '')
        demo = gateway.WEBSITE_ONLY_TARGET + '/web/login'
        self.assertTrue(gateway.still_answers(full(200), 8810, 'atlas.jakh.net'))
        self.assertTrue(gateway.still_answers(full(200), 8810, 'jakh.net'))
        self.assertTrue(gateway.still_answers(full(302, demo), 8810, 'jakh.net'))
        self.assertFalse(gateway.still_answers(full(302, demo), 8810, 'atlas.jakh.net'), 'only jakh.net redirects')
        self.assertFalse(gateway.still_answers(full(302, 'https://elsewhere.example/web/login'), 8810, 'jakh.net'))
        self.assertFalse(gateway.still_answers(full(502), 8810, 'jakh.net'))

    def test_systems_on_another_host_are_not_added(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        elsewhere = atlas()
        elsewhere.update(host='customer-vm', name='acme', hostname='acme.jakh.net', app_alias='app-acme')
        for record in (DEMO, elsewhere):
            (Path(folder.name) / ('%s.json' % record['name'])).write_text(json.dumps(record))
        self.assertEqual([record['name'] for record in gateway.host_records('demo', folder.name)], ['demo'])
        self.assertEqual([record['name'] for record in gateway.host_records('acme', folder.name)], ['acme'])

    def test_each_server_has_its_reviewed_configuration(self):
        here = gateway.host_records('demo')
        self.assertEqual(gateway.reviewed(here), COMMITTED, "jakh.net's server: the committed file")
        extra = atlas()
        extra.update(name='acme', hostname='acme.jakh.net', app_alias='app-acme')
        with self.assertRaisesRegex(ValueError, 'not current'):
            gateway.reviewed(here + [extra])
        customer = (ROOT / 'gateway' / gateway.CUSTOMER_BASE).read_text()
        self.assertEqual(gateway.reviewed([]), customer, 'a customer server before any system')
        acme = atlas()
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
