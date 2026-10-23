"""Customer system records: one reviewed file of names per JAKH ERP stack, validated strictly."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_tenant_records_test', ROOT / 'deploy/release/tenant_records.py')
records = importlib.util.module_from_spec(spec)
spec.loader.exec_module(records)
spec = importlib.util.spec_from_file_location('jakh_release_for_tenants', ROOT / 'deploy/release/release.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)

DEMO = json.loads((ROOT / 'deploy/tenants/demo.json').read_text())


def second(**changes):
    """A second system on the demo host with its own names and ranges."""
    record = copy.deepcopy(DEMO)
    record.update(name='atlas', purpose='JAKH own business', hostname='atlas.jakh.net', aliases=[], database='jakh_atlas',
                  owner_login='owner@jakh.net', db_container='jakh-atlas-db', db_network='jakh-atlas-db-net',
                  data_volume='jakh-atlas-data', pg_volume='jakh-atlas-pg', db_subnet='10.74.0.64/28', db_ip='10.74.0.66',
                  app_alias='app-atlas', pdf_network='jakh-atlas-pdf-net',
                  serving_config_folder='atlas-runtime', pdf_subnet='10.77.0.0/24',
                  rehearsal={'subnet': '10.75.0.0/24', 'db_ip': '10.75.0.66', 'port_subnet': '10.76.0.0/24',
                             'pdf_subnet': '10.78.0.0/24'})
    record.update(changes)
    return record


class TenantRecords(unittest.TestCase):
    def test_every_committed_record_is_valid_and_hosts_do_not_collide(self):
        loaded = records.load_all()
        self.assertIn('demo', [record['name'] for record in loaded])
        self.assertEqual(records.load('demo'), DEMO)

    def test_the_demo_record_is_exactly_what_the_release_tool_uses_today(self):
        # A fresh copy: its built-in defaults, whatever another test applied to the shared one.
        fresh_spec = importlib.util.spec_from_file_location('jakh_release_defaults', ROOT / 'deploy/release/release.py')
        fresh = importlib.util.module_from_spec(fresh_spec)
        fresh_spec.loader.exec_module(fresh)
        expected = {'HOSTNAME': 'hostname', 'DATABASE': 'database', 'OWNER_LOGIN': 'owner_login', 'LIVE_DB': 'db_container',
                    'DB_NET': 'db_network', 'DATA_VOLUME': 'data_volume', 'PRIVATE_NET': 'app_network', 'APP_ALIAS': 'app_alias',
                    'GATEWAY': 'gateway_container', 'WEBSITE': 'website_container', 'PDF_NET': 'pdf_network',
                    'PDF_SUBNET': 'pdf_subnet'}
        for constant, key in expected.items():
            self.assertEqual(getattr(fresh, constant), DEMO[key], constant)
        self.assertEqual(fresh.OLD_RUNTIME.name, DEMO['serving_config_folder'])
        self.assertEqual(fresh.TENANT, 'demo')
        self.assertEqual((fresh.REHEARSAL_SUBNET, fresh.REHEARSAL_DB_IP, fresh.REHEARSAL_PORT_SUBNET,
                          fresh.REHEARSAL_PDF_SUBNET),
                         tuple(DEMO['rehearsal'][key] for key in ('subnet', 'db_ip', 'port_subnet', 'pdf_subnet')))

    def test_selecting_a_tenant_applies_its_names_and_refuses_another_tenants_release(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for record in (DEMO, second()):
            (Path(folder.name) / ('%s.json' % record['name'])).write_text(json.dumps(record))
        real = records.TENANTS
        self.addCleanup(release.apply_tenant, copy.deepcopy(DEMO))  # equal to the defaults (test above)

        def fake_records():
            module = mock.Mock(wraps=records)
            module.RecordError = records.RecordError
            module.load_all = lambda: records.load_all(folder.name)
            module.load = lambda name: records.load(name, folder.name)
            return module
        with mock.patch.object(release, 'tenant_records', fake_records), \
                self.assertRaisesRegex(release.Stop, "belongs to tenant 'demo', not 'atlas'"):
            release.select_tenant('atlas')
        with mock.patch.object(release, 'tenant_records', fake_records), mock.patch.object(release, 'TENANT', 'atlas'):
            release.select_tenant('atlas')
        self.assertEqual((release.HOSTNAME, release.DATABASE, release.LIVE_DB, release.OWNER_LOGIN, release.APP_ALIAS),
                         ('atlas.jakh.net', 'jakh_atlas', 'jakh-atlas-db', 'owner@jakh.net', 'app-atlas'))
        self.assertEqual(release.OLD_RUNTIME.name, 'atlas-runtime')
        self.assertIn('Host: atlas.jakh.net', release.websocket_request())
        self.assertIn('Origin: https://atlas.jakh.net', release.websocket_request())
        with mock.patch.object(release, 'tenant_records', fake_records), \
                self.assertRaisesRegex(release.Stop, 'No tenant record'):
            release.select_tenant('absent')
        self.assertEqual(records.TENANTS, real)

    def test_the_release_tool_will_not_run_without_naming_the_customer_system(self):
        import subprocess
        import sys
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'deploy/release/release.py'), 'facts'],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 2)
        self.assertIn('--tenant', result.stderr)

    def test_a_record_needs_exact_fields_and_valid_names(self):
        records.validate(copy.deepcopy(DEMO))
        for change in ({'extra': 1}, {'name': 'Demo'}, {'hostname': 'jakh..net'}, {'database': 'jakh-prod'},
                       {'owner_login': 'two words'}, {'db_container': '-bad'}, {'website_container': 'x y'},
                       {'pdf_subnet': '10.67.0.1/24'}, {'pdf_subnet': '8.8.8.0/24'},
                       {'rehearsal': {**DEMO['rehearsal'], 'db_ip': '10.66.0.5'}},
                       {'rehearsal': {**DEMO['rehearsal'], 'pdf_subnet': '10.67.0.0/25'}}, {'schema': 2},
                       {'db_ip': '10.64.0.80'}, {'adopted': 'yes'}, {'country': 'UAE'}, {'localization': 'l10n-ae'}):
            record = {**copy.deepcopy(DEMO), **change}
            with self.subTest(change=change), self.assertRaises(records.RecordError):
                records.validate(record)
        missing = copy.deepcopy(DEMO)
        del missing['owner_login']
        with self.assertRaises(records.RecordError):
            records.validate(missing)
        self.assertIsNone(records.validate({**copy.deepcopy(DEMO), 'website_container': None})['website_container'],
                          'a customer VM may have no marketing website')
        # A new (not adopted) system must say who owns it and what it is set up as.
        new = {**copy.deepcopy(DEMO), 'adopted': False, 'owner_login': 'owner@customer.example', 'db_role': 'cust_app',
               'company_name': 'Customer LLC', 'country': 'AE', 'currency': 'AED', 'support_login': 'support@jakh.example'}
        records.validate(copy.deepcopy(new))
        for change in ({'owner_login': 'admin'}, {'db_role': None}, {'db_role': 'postgres'}, {'company_name': None},
                       {'company_name': 'Line\nbreak'}, {'country': None}, {'currency': None}, {'support_login': 'support'}):
            with self.subTest(new_system=change), self.assertRaises(records.RecordError):
                records.validate({**copy.deepcopy(new), **change})

    def test_jakh_crm_names_and_addresses_are_never_a_customer_systems(self):
        for change in ({'name': 'crm'}, {'name': 'my'}, {'name': 'reply'}, {'hostname': 'my.jakh.net'},
                       {'aliases': ['crm.jakh.net']}, {'aliases': ['reply.jakh.net']}):
            with self.subTest(change=change), self.assertRaises(records.RecordError):
                records.validate({**copy.deepcopy(DEMO), **change})

    def test_systems_on_one_host_share_only_the_gateway_website_and_its_network(self):
        records.check_host([copy.deepcopy(DEMO), second()])
        for change in ({'db_container': DEMO['db_container']}, {'data_volume': DEMO['data_volume']},
                       {'pg_volume': DEMO['pg_volume']}, {'db_subnet': '10.64.0.64/28', 'db_ip': '10.64.0.70'},
                       {'app_alias': 'app'}, {'hostname': 'jakh.net'}, {'pdf_network': 'jakh-pdf-net'},
                       {'serving_config_folder': DEMO['serving_config_folder']}, {'pdf_subnet': '10.67.0.0/24'},
                       {'rehearsal': {'subnet': '10.65.0.0/24', 'db_ip': '10.65.0.70', 'port_subnet': '10.76.0.0/24',
                                      'pdf_subnet': '10.78.0.0/24'}}):
            with self.subTest(change=change), self.assertRaises(records.RecordError):
                records.check_host([copy.deepcopy(DEMO), second(**change)])
        records.check_host([copy.deepcopy(DEMO), second(host='another-vm', db_container=DEMO['db_container'],
                                                         pdf_subnet=DEMO['pdf_subnet'])])

    def test_a_new_systems_owner_may_be_the_websites_private_enquiry_address_by_reference_only(self):
        new = dict(second(), adopted=False, db_role='jakh_atlas_app', company_name='JAKH Test', country='AE', currency='AED')
        records.validate(dict(new, owner_login=records.WEBSITE_RECIPIENT))
        with self.assertRaisesRegex(records.RecordError, 'owner email'):
            records.validate(dict(new, owner_login=records.WEBSITE_RECIPIENT, website_container=None))
        with self.assertRaisesRegex(records.RecordError, 'owner email'):
            records.validate(dict(new, owner_login='website:other'))

    def test_one_new_system_on_a_host_with_the_website_receives_its_enquiries(self):
        new = dict(second(), adopted=False, db_role='jakh_atlas_app', company_name='JAKH Test', country='AE', currency='AED')
        receiver = records.validate(dict(new, website_enquiries=True))
        for change in ({'website_enquiries': 'yes'}, {'website_container': None}):
            with self.subTest(change=change), self.assertRaises(records.RecordError):
                records.validate({**receiver, **change})
        with self.assertRaisesRegex(records.RecordError, 'Only a new system'):
            records.validate(dict(copy.deepcopy(DEMO), website_enquiries=True))
        records.check_host([copy.deepcopy(DEMO), receiver])
        other = dict(receiver, name='crm', hostname='crm.jakh.net', db_container='jakh-crm-db', db_network='jakh-crm-db-net',
                     data_volume='jakh-crm-data', pg_volume='jakh-crm-pg', app_alias='app-crm', pdf_network='jakh-crm-pdf-net',
                     serving_config_folder='crm-runtime', db_subnet='10.84.0.64/28', db_ip='10.84.0.66', pdf_subnet='10.87.0.0/24',
                     rehearsal={'subnet': '10.85.0.0/24', 'db_ip': '10.85.0.66', 'port_subnet': '10.86.0.0/24', 'pdf_subnet': '10.88.0.0/24'})
        records.check_host([copy.deepcopy(DEMO), receiver, dict(other, website_enquiries=False)])
        with self.assertRaisesRegex(records.RecordError, 'Only one system'):
            records.check_host([copy.deepcopy(DEMO), receiver, other])

    def test_aliases_are_extra_addresses_unique_on_their_host(self):
        self.assertEqual(records.validate(copy.deepcopy(DEMO))['aliases'], ['demo.jakh.net'])
        for aliases in ('demo.jakh.net', ['demo..jakh.net'], ['demo.jakh.net', 'demo.jakh.net'], ['jakh.net'], [7]):
            with self.subTest(aliases=aliases), self.assertRaisesRegex(records.RecordError, 'Invalid aliases'):
                records.validate(dict(copy.deepcopy(DEMO), aliases=aliases))
        for change in ({'aliases': ['demo.jakh.net']}, {'hostname': 'demo.jakh.net'}):
            with self.subTest(change=change), self.assertRaisesRegex(records.RecordError, 'hostname'):
                records.check_host([copy.deepcopy(DEMO), second(**change)])
        records.check_host([copy.deepcopy(DEMO), second(aliases=['erp.customer.example'])])

    def test_the_file_name_must_match_and_names_cannot_escape_the_folder(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        (Path(folder.name) / 'other.json').write_text(json.dumps(DEMO))
        with self.assertRaisesRegex(records.RecordError, 'file name'):
            records.load('other', folder.name)
        for name in ('../demo', 'demo.json', 'D', ''):
            with self.subTest(name=name), self.assertRaises(records.RecordError):
                records.load(name, folder.name)


if __name__ == '__main__':
    unittest.main()
