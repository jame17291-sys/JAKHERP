"""Excel export for every internal user and its Business Audit trail; fresh synthetic DB only.

Exports run over HTTP as an ordinary designation user. Only the Settings
switch is changed by the test administrator.
"""
import json

from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user

from ..models.export_access import APPLIED_PARAMETER


@tagged('post_install', '-at_install', 'jakh')
class TestJakhExport(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.export_group = cls.env.ref('base.group_allow_export')
        cls.engineer = new_test_user(cls.env, login='qa.export.engineer', groups='jakh_core.group_technical',
            context={'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True})
        cls.cost_codes = cls.env['jakh.cost.code'].create([
            {'code': 'QA-EXPORT-1', 'name': 'QA export one'}, {'code': 'QA-EXPORT-2', 'name': '=QA formula'}])

    def list_export(self, route, **params):
        payload = dict({'model': 'jakh.cost.code', 'fields': [{'name': 'code', 'label': 'Code'}, {'name': 'name', 'label': 'Name'}],
                        'ids': self.cost_codes.ids, 'domain': [], 'import_compat': False}, **params)
        return self.url_open(route, data={'data': json.dumps(payload), 'csrf_token': self.csrf_token()})

    def events(self, operation):
        return self.env['jakh.audit.event'].search([('actor_id', '=', self.engineer.id), ('operation', '=', operation)])

    def set_export(self, enabled):
        self.env['res.config.settings'].create({'group_jakh_export_for_everyone': enabled}).execute()

    def test_every_internal_user_can_export_by_default(self):
        self.assertIn(self.export_group, self.env.ref('base.group_user').all_implied_ids)
        self.assertTrue(self.engineer.has_group('base.group_allow_export'))
        self.assertTrue(self.env['res.config.settings'].create({}).group_jakh_export_for_everyone)
        self.assertTrue(self.env['ir.config_parameter'].sudo().get_bool(APPLIED_PARAMETER))

    def test_export_does_not_turn_light_users_into_regular_users(self):
        # Multiple warehouses imply regular-user access independently of
        # export. Isolate that unrelated setting in this rolled-back test.
        base = self.env.ref('base.group_user')
        warehouse = self.env.ref('stock.group_stock_multi_warehouses', raise_if_not_found=False)
        if warehouse and warehouse in base.implied_ids:
            base.write({'implied_ids': [(3, warehouse.id)]})
        light = new_test_user(self.env, login='qa.export.light', groups='base.group_user',
            context={'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True})
        self.assertTrue(light.has_group('base.group_allow_export'))
        self.assertEqual(light.role, 'light_user')
        self.assertFalse(light.has_group('base.group_user_regular'))
        self.assertEqual(self.engineer.role, 'regular_user')

    def test_list_excel_and_csv_exports_are_recorded_without_values(self):
        self.authenticate(self.engineer.login, self.engineer.login)
        response = self.list_export('/web/export/xlsx')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b'PK'))
        event = self.events('export.xlsx')
        self.assertEqual(len(event), 1)
        self.assertEqual(event.resource_model, 'ir.model')
        self.assertEqual(event.resource_id, self.env['ir.model']._get('jakh.cost.code').id)
        self.assertEqual(json.loads(event.details), {'fields': ['code', 'name'], 'model': 'jakh.cost.code',
                                                     'records': 2, 'source': 'list'})
        self.assertNotIn('QA export one', event.details)
        response = self.list_export('/web/export/csv', ids=[], domain=[('code', 'like', 'QA-EXPORT-')])
        self.assertEqual(response.status_code, 200)
        self.assertIn("'=QA formula", response.text)
        self.assertEqual(json.loads(self.events('export.csv').details)['records'], 2)

    def test_pivot_download_is_recorded(self):
        self.authenticate(self.engineer.login, self.engineer.login)
        pivot = {'title': 'Cost codes', 'model': 'jakh.cost.code', 'measure_count': 1, 'origin_count': 1,
                 'col_group_headers': [[{'title': 'Total', 'width': 1, 'height': 1}]], 'measure_headers': [],
                 'origin_headers': [], 'rows': [{'title': 'Total', 'indent': 0, 'values': [{'value': 2}]}]}
        response = self.url_open('/web/pivot/export_xlsx', data={'data': json.dumps(pivot), 'csrf_token': self.csrf_token()})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(self.events('export.xlsx').details), {'model': 'jakh.cost.code', 'rows': 1,
                                                                          'source': 'pivot', 'title': 'Cost codes'})

    def test_turning_export_off_is_enforced_and_survives_upgrade(self):
        self.set_export(False)
        self.assertFalse(self.engineer.has_group('base.group_allow_export'))
        self.env['res.groups']._jakh_default_export_for_everyone()
        self.assertFalse(self.engineer.has_group('base.group_allow_export'))
        self.authenticate(self.engineer.login, self.engineer.login)
        self.assertEqual(self.list_export('/web/export/xlsx').status_code, 403)
        self.assertEqual(self.list_export('/web/export/csv').status_code, 403)
        self.assertFalse(self.events('export.xlsx') | self.events('export.csv'))
        self.set_export(True)
        self.assertTrue(self.engineer.has_group('base.group_allow_export'))
        self.assertEqual(self.list_export('/web/export/xlsx').status_code, 200)
