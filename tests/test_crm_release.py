"""JAKH CRM at ops.jakh.net in place of the ops ERP: the gateway entry and the release tool's fixed parts."""
import ast
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


crm = load('jakh_crm_release', ROOT / 'deploy/release/crm_release.py')
gateway = load('jakh_gateway_config_for_crm_test', ROOT / 'deploy/release/gateway_config.py')
COMMITTED = (ROOT / 'gateway/nginx.conf').read_text()
RECORDS = gateway.host_records('demo')


class CrmGatewayEntry(unittest.TestCase):
    def setUp(self):
        self.without, self.wanted = crm.gateway_plan(gateway)

    def test_without_is_exactly_what_retire_export_leaves(self):
        others = [record for record in RECORDS if record['name'] != 'ops']
        if any(record['name'] == 'ops' for record in RECORDS):
            self.assertEqual(self.without, gateway.render(gateway.reviewed(RECORDS, ROOT), others))
        self.assertNotIn('app-ops:', self.without)
        self.assertNotIn('server_name ops.jakh.net;', self.without)

    def test_the_crm_takes_ops_jakh_net_and_the_enquiry_listener(self):
        self.assertEqual(self.wanted.count('server_name ops.jakh.net;'), 1)
        self.assertEqual(self.wanted.count('server_name my.jakh.net;'), 1)
        self.assertEqual(self.wanted.count('listen 8081 default_server;'), 1)
        self.assertNotIn('app-ops:', self.wanted)
        entry = crm.region()
        self.assertIn('server crm-ops:8090 resolve;', entry)
        self.assertIn('add_header X-JAKH-Enquiries crm always;', entry)
        self.assertIn('allow 172.30.42.20;\n        deny all;', entry)
        for hidden in ('location ^~ /jakh-intake/ {\n            return 404;', 'location = /healthz {\n            return 404;'):
            self.assertIn(hidden, entry)
        self.assertIn('add_header Strict-Transport-Security "max-age=31536000" always;', entry)
        self.assertEqual(entry.count('{'), entry.count('}'))
        portal = entry[entry.index('server_name my.jakh.net;'):]
        self.assertIn('location ^~ /api/ {\n            return 404;', portal[:portal.index('# JAKH CRM receives')], 'the staff API is refused on the portal address')

    def test_only_attachment_uploads_and_inbound_mail_get_larger_bodies(self):
        entry = crm.region()
        staff = entry[entry.index('server_name ops.jakh.net;'):entry.index('server_name my.jakh.net;')]
        portal = entry[entry.index('server_name my.jakh.net;'):entry.index('# JAKH CRM receives')]
        for block in (staff, portal):
            self.assertIn('client_max_body_size 1m;', block, 'everything else keeps the 1 MB limit')
            self.assertEqual(block.count('client_max_body_size 24m;'), 1)
        self.assertIn('location ~ ^/api/tickets/[0-9]+/reply$ {\n            client_max_body_size 24m;', staff)
        self.assertIn('location ~ ^/portal/support(/[0-9]+)?$ {\n            client_max_body_size 24m;', portal)
        self.assertIn('location = /jakh-inbound/brevo {\n            client_max_body_size 4m;', staff)
        self.assertIn('location ^~ /jakh-inbound/ {\n            return 404;', portal, 'inbound mail only on the staff address')

    def test_jakh_net_and_its_aliases_are_untouched(self):
        self.assertEqual(crm.without_crm(self.wanted), self.without)
        self.assertEqual(crm.without_crm(gateway.strip(self.wanted)), crm.without_crm(gateway.strip(COMMITTED)), "jakh.net's own part is unchanged")
        self.assertIn('server_name demo.jakh.net;', self.wanted)
        self.assertEqual(self.wanted.count('server_name jakh.net;'), COMMITTED.count('server_name jakh.net;'))

    def test_the_generator_keeps_the_crm_entry_when_it_regenerates(self):
        others = [record for record in RECORDS if record['name'] != 'ops']
        self.assertEqual(gateway.render(self.wanted, others), self.wanted)
        self.assertLess(self.wanted.index(crm.REGION_START), self.wanted.index(gateway.BEGIN))

    def test_placing_the_entry_is_idempotent_and_replaces_an_older_one(self):
        entry = crm.region()
        self.assertEqual(crm.with_crm(self.wanted, entry), self.wanted)
        older = entry.replace('keepalive 8;', 'keepalive 4;')
        self.assertEqual(crm.with_crm(crm.with_crm(self.without, older), entry), self.wanted)

    def test_after_the_ops_record_is_removed_the_same_files_result(self):
        """The second commit: deploy/tenants without ops.json and gateway/nginx.conf = the routed file."""
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            shutil.copytree(ROOT / 'deploy/tenants', root / 'deploy/tenants')
            (root / 'deploy/tenants/ops.json').unlink(missing_ok=True)
            (root / 'gateway').mkdir()
            (root / 'gateway/nginx.conf').write_text(self.wanted)
            shutil.copy(ROOT / 'gateway' / crm.REGION_FILE, root / 'gateway' / crm.REGION_FILE)
            shutil.copy(ROOT / 'gateway' / gateway.CUSTOMER_BASE, root / 'gateway' / gateway.CUSTOMER_BASE)
            without, wanted = crm.gateway_plan(gateway, root, root / 'deploy/tenants')
            self.assertEqual((without, wanted), (self.without, self.wanted))

    def test_no_other_system_may_receive_the_website_enquiries(self):
        with tempfile.TemporaryDirectory() as folder:
            tenants = Path(folder)
            shutil.copytree(ROOT / 'deploy/tenants', tenants, dirs_exist_ok=True)
            demo = json.loads((tenants / 'demo.json').read_text())
            demo['website_enquiries'] = True
            (tenants / 'demo.json').write_text(json.dumps(demo))
            ops = tenants / 'ops.json'
            if ops.exists():
                record = json.loads(ops.read_text())
                record['website_enquiries'] = False
                ops.write_text(json.dumps(record))
            with self.assertRaises((crm.Stop, ValueError)):
                crm.gateway_plan(gateway, ROOT, tenants)


class CrmReleaseTool(unittest.TestCase):
    def test_enquiry_export_matches_move_enquiries(self):
        tree = ast.parse((ROOT / 'deploy/release/move_enquiries.py').read_text())
        fields = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                      and any(getattr(target, 'id', '') == 'FIELDS' for target in node.targets))
        self.assertEqual(crm.ENQUIRY_FIELDS, fields)

    def test_from_the_public_demo_only_real_enquiries_are_imported(self):
        rows = [{'submission_id': 'copied-from-ops', 'received_at': '2026-10-01 09:00:00'},
                {'submission_id': 'typed-by-a-demo-visitor', 'received_at': '2026-10-20 12:00:00'},
                {'submission_id': 'arrived-after-retire', 'received_at': '2026-10-24 08:00:00'}]
        keep, left_out = crm.real_demo_rows(rows, '2026-10-24 07:59:00', {'copied-from-ops'})
        self.assertEqual([row['submission_id'] for row in keep], ['copied-from-ops', 'arrived-after-retire'])
        self.assertEqual(left_out, 1)

    def test_the_import_starts_from_when_retire_export_moved_the_enquiries(self):
        with tempfile.TemporaryDirectory() as home:
            folder = Path(home) / '.jakh-tenants' / 'ops'
            folder.mkdir(parents=True)
            (folder / 'retire-intent.receipt.json').write_text(json.dumps({'at': '2026-10-24T08:00:30.5+00:00'}))
            with mock.patch.object(crm, 'operator_home', lambda: Path(home)):
                self.assertEqual(crm.retire_started(), '2026-10-24 07:59:30', 'a minute of margin, in the ERP format')

    def test_the_image_is_named_after_its_runtime_files_only(self):
        first = crm.image_tag()
        self.assertRegex(first, r'^jakh-crm:[0-9a-f]{12}$')
        self.assertEqual(crm.image_tag(), first)
        dockerfile = (ROOT / 'crm/Dockerfile').read_text()
        self.assertIn('FROM node:24.22.0-bookworm-slim', dockerfile)
        self.assertIn('USER node', dockerfile)
        self.assertNotIn('npm install', dockerfile)

    def test_the_container_is_hardened_and_reachable_only_on_its_network(self):
        for flag in ('--read-only', '--cap-drop', 'no-new-privileges', '--pids-limit', '--memory'):
            self.assertIn(flag, crm.HARDENING)
        self.assertNotIn('--publish', crm.HARDENING)
        self.assertTrue(crm.CRM_IP.startswith('10.79.0.') and crm.GATEWAY_IP.startswith('10.79.0.'))

    def test_the_pdf_renderer_is_internal_and_separate_from_the_crm_network(self):
        import ipaddress
        crm_net, pdf_net = ipaddress.ip_network(crm.SUBNET), ipaddress.ip_network(crm.PDF_SUBNET)
        self.assertFalse(crm_net.overlaps(pdf_net))
        source = (ROOT / 'deploy/release/crm_release.py').read_text()
        self.assertIn("'docker', 'network', 'create', '--internal', '--subnet', PDF_SUBNET, PDF_NETWORK", source)
        self.assertIn("'%s:/run/control/pdf-token:ro' % crm_copy", source)
        self.assertIn('release.PDF_SECCOMP_SHA256', source)
        self.assertNotIn('--no-sandbox', source)

    def test_the_crm_drafts_tenant_records_the_validator_accepts(self):
        import shutil as sh
        import subprocess
        node = sh.which('node')
        if not node:
            self.skipTest('Node is not installed')
        records = load('jakh_tenant_records_for_crm_test', ROOT / 'deploy/release/tenant_records.py')
        script = ("import('./crm/server/lifecycle.mjs').then(m => console.log(JSON.stringify(['Sample Projects Contracting LLC', 'Al-Futtaim Engineering & Contracting Co.']"
                  ".map(name => m.tenantRecord({ name, emirate: 'dubai' }, { email: 'owner@example.com' }, m.tenantName(name))))))")
        result = subprocess.run([node, '--input-type=module', '-e', script], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        for record in json.loads(result.stdout):
            record['host'] = 'jakh-sample-vm (project jakh-sample, us-central1-a)'
            records.validate(record, record['name'])

    def test_the_backup_timer_runs_the_installed_copy(self):
        service = crm.UNITS['jakh-crm-backup.service']
        self.assertIn('ExecStart=/usr/bin/python3 /opt/jakh-crm/crm_release.py backup', service)
        self.assertIn('Persistent=true', crm.UNITS['jakh-crm-backup.timer'])

    def test_stripe_settings_are_used_only_when_both_are_valid(self):
        # Synthetic values in Stripe's formats, built here so no secret-shaped literal is in the source.
        key, signing = '_'.join(['sk', 'test', 'EXAMPLE' * 3]), '_'.join(['whsec', 'EXAMPLE' * 3])
        good = 'STRIPE_SECRET_KEY=%s\nSTRIPE_WEBHOOK_SECRET=%s\n' % (key, signing)
        self.assertEqual(set(crm.stripe_values(good)), {'STRIPE_SECRET_KEY', 'STRIPE_WEBHOOK_SECRET'})
        self.assertEqual(crm.stripe_values('STRIPE_SECRET_KEY=%s\n' % key), {})
        self.assertEqual(crm.stripe_values(good.replace('whsec_', 'pk_')), {})
        self.assertIn('stripe', crm.STAGES)

    def test_the_restore_test_is_weekly_and_never_mounts_the_live_volume(self):
        self.assertIn('ExecStart=/usr/bin/python3 /opt/jakh-crm/crm_release.py restore-test', crm.UNITS['jakh-crm-restore-test.service'])
        self.assertIn('OnCalendar=Sun ', crm.UNITS['jakh-crm-restore-test.timer'])
        self.assertEqual(set(crm.TIMERS), {name for name in crm.UNITS if name.endswith('.timer')})
        self.assertIn('restore-test', crm.STAGES)
        source = Path(crm.__file__).read_text()
        body = source[source.index('def restore_test():'):source.index('def stage_restore_test')]
        self.assertIn("'--network', 'none'", body)
        self.assertNotIn('VOLUME', body)
        self.assertNotIn("'docker', 'exec'", body)


if __name__ == '__main__':
    unittest.main()
