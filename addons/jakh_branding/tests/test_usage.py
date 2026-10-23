"""The usage endpoint JAKH's CRM reads once a day: key only, counts only."""
import hashlib

from odoo import Command
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user

from ..controllers.usage import USAGE_KEY_PARAMETER

KEY = 'synthetic-usage-' + 'u' * 40


@tagged('post_install', '-at_install', 'jakh')
class TestUsage(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        cls.staff = new_test_user(cls.env, login='qa.usage.staff', password='qa.usage.staff.pass', groups='base.group_user', context=context,
                                  company_id=cls.env.company.id, company_ids=[Command.set(cls.env.company.ids)])
        cls.portal = new_test_user(cls.env, login='qa.usage.portal', password='qa.usage.portal.pass', groups='base.group_portal', context=context)

    def ask(self, key=KEY):
        return self.url_open('/jakh/usage', headers={'Authorization': 'Bearer ' + key} if key else {})

    def test_refused_until_a_key_is_set_and_without_the_right_key(self):
        self.env['ir.config_parameter'].sudo().set_str(USAGE_KEY_PARAMETER, '')
        self.assertEqual(self.ask().status_code, 401)
        self.env['ir.config_parameter'].sudo().set_str(USAGE_KEY_PARAMETER, hashlib.sha256(KEY.encode()).hexdigest())
        for key in (None, 'wrong-' + 'x' * 40, KEY[:-1], 'short'):
            self.assertEqual(self.ask(key).status_code, 401)

    def test_counts_internal_users_only_and_says_nothing_else(self):
        self.env['ir.config_parameter'].sudo().set_str(USAGE_KEY_PARAMETER, hashlib.sha256(KEY.encode()).hexdigest())
        root = self.env.ref('base.user_root')
        expected = self.env['res.users'].search_count([('share', '=', False), ('active', '=', True), ('id', '!=', root.id)])
        response = self.ask()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get('Cache-Control'), 'no-store')
        data = response.json()
        self.assertEqual(data['internal_users'], expected)
        self.assertEqual(set(data), {'ok', 'internal_users', 'active_30_days', 'at'})
        self.assertNotIn('qa.usage', response.text)
        self.staff.active = False
        self.assertEqual(self.ask().json()['internal_users'], expected - 1, 'archived users are not counted')
