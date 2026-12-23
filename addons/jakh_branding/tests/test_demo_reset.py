"""The nightly reset keeps every account: exported before the golden copy returns, applied after."""
import json

from odoo.exceptions import AccessDenied, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import SQL

from ..models.demo_access import DEMO_ACCOUNTS_PARAMETER, email_digest
from ..models.view_as import DEMONSTRATION_PARAMETER

EMAIL = 'qa.reset.lead@example.com'


@tagged('post_install', '-at_install', 'jakh')
class TestDemoReset(TransactionCase):
    def setUp(self):
        super().setUp()
        parameters = self.env['ir.config_parameter'].sudo()
        parameters.set_bool(DEMONSTRATION_PARAMETER, True)
        parameters.set_bool(DEMO_ACCOUNTS_PARAMETER, True)
        self.Reset = self.env['jakh.demo.reset']

    def sign_in(self, login, password):
        credential = {'login': login, 'password': password, 'type': 'password'}
        return self.env['res.users'].authenticate(credential, {'interactive': False})['uid']

    def password_hash(self, user):
        self.env.flush_all()
        self.env.cr.execute(SQL('SELECT password FROM res_users WHERE id = %s', user.id))
        return self.env.cr.fetchone()[0]

    def lead(self):
        return self.env['res.users'].sudo().with_context(active_test=False).search(
            [('jakh_demo_lead', '=', True), ('jakh_demo_email_sha256', '=', email_digest(EMAIL))])

    def test_accounts_survive_the_golden_copy(self):
        granted = self.env['jakh.demo.access']._grant(EMAIL, 'Qa Reset Lead', 3)
        lead = self.lead()
        staff = new_test_user(self.env, login='qa.reset.staff', password='qa.reset.staff.first', groups='base.group_user')
        staff.password = 'qa.reset.staff.changed-after-golden'
        self.env['ir.config_parameter'].sudo().set_str('jakh.usage_key_sha256', 'a' * 64)
        expected = {'staff_hash': self.password_hash(staff), 'expires': lead.jakh_demo_expires_at, 'groups': lead.group_ids}
        state = json.loads(json.dumps(self.Reset._export_state()))   # as the tool stores it
        self.assertEqual(state['database'], self.env.cr.dbname)
        self.assertNotIn('base.user_root', [entry['login'] for entry in state['users']])
        self.assertIn(lead.login, [entry['login'] for entry in state['users']])
        # What the golden copy looks like: the lead does not exist yet, the staff password is the old one.
        lead.sudo().unlink()
        staff.password = 'qa.reset.staff.first'
        staff.active = False
        self.env['ir.config_parameter'].sudo().set_str('jakh.usage_key_sha256', '')
        result = self.Reset._apply_state(state)
        self.assertEqual((result['created'], result['unmatched']), (1, []))
        lead = self.lead()
        self.assertEqual(len(lead), 1, 'the lead is back')
        self.assertEqual((lead.jakh_demo_expires_at, lead.group_ids), (expected['expires'], expected['groups']))
        self.assertEqual(self.sign_in(EMAIL, granted['password']), lead.id, "the lead's password still works")
        self.assertTrue(staff.active)
        self.assertEqual(self.password_hash(staff), expected['staff_hash'])
        self.assertEqual(self.sign_in('qa.reset.staff', 'qa.reset.staff.changed-after-golden'), staff.id)
        with self.assertRaises(AccessDenied):
            self.sign_in('qa.reset.staff', 'qa.reset.staff.first')
        self.assertEqual(self.env['ir.config_parameter'].sudo().get_str('jakh.usage_key_sha256'), 'a' * 64)
        again = self.Reset._apply_state(state)
        self.assertEqual((again['created'], again['unmatched']), (0, []), 'applying twice changes nothing more')
        self.assertEqual(len(self.lead()), 1)

    def test_optional_user_timezone_preserves_required_employee_timezone(self):
        if 'hr.employee' not in self.env:
            self.skipTest('Requires HR user synchronization')
        staff = new_test_user(self.env, login='qa.reset.timezone', groups='base.group_user', tz='Asia/Dubai')
        employee = self.env['hr.employee'].create({
            'name': 'Reset timezone fixture', 'user_id': staff.id, 'tz': 'Asia/Dubai',
        })
        state = self.Reset._export_state()
        entry = next(row for row in state['users'] if row['login'] == staff.login)
        entry['tz'] = False
        self.assertEqual(self.Reset._apply_state(state)['unmatched'], [])
        self.assertFalse(staff.tz)
        self.assertEqual(employee.resource_id.tz, 'Asia/Dubai')
        entry['tz'] = 'Europe/Paris'
        self.assertEqual(self.Reset._apply_state(state)['unmatched'], [])
        self.assertEqual(staff.tz, 'Europe/Paris')
        self.assertEqual(employee.resource_id.tz, 'Europe/Paris')

    def test_an_export_from_another_database_is_refused(self):
        state = self.Reset._export_state()
        for wrong in ({**state, 'database': 'another'}, {**state, 'schema': 2}, None):
            with self.assertRaises(UserError):
                self.Reset._apply_state(wrong)

    def test_not_callable_over_rpc(self):
        self.assertTrue(all(name.startswith('_') for name in ('_export_state', '_apply_state')))
        self.assertFalse(hasattr(self.Reset, 'export_state') or hasattr(self.Reset, 'apply_state'))
