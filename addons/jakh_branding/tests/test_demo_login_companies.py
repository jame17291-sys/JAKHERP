"""An administrator signing in to a demonstration database starts with every company active (R44, 18 November 2026).

The owner kept seeing empty screens: the Administrator's own company holds little demonstration data, which is in the
other company. On a demonstration database an administrator's sign-in now ticks every company of theirs, the
demonstration data's company first; an ordinary user, or another database, keeps the native default.
"""
import json
import re

from odoo import Command
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user

from ..models.view_as import DEMONSTRATION_PARAMETER


@tagged('post_install', '-at_install', 'jakh')
class TestDemoLoginCompanies(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.home = cls.env.company
        cls.other = cls.env['res.company'].create({'name': 'QA second demonstration company'})
        cls.password = 'qa-login-' + 'companies-check'
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        cls.admin_user = new_test_user(cls.env, login='qa.login.admin', password=cls.password,
                                       groups='base.group_system', context=context)
        cls.plain_user = new_test_user(cls.env, login='qa.login.plain', password=cls.password,
                                       groups='base.group_user', context=context)
        for user in (cls.admin_user, cls.plain_user):
            user.write({'company_ids': [Command.set((cls.home | cls.other).ids)], 'company_id': cls.home.id})

    def sign_in(self, login):
        """Sign in through the login form and return the company cookie the response set (None if it set none)."""
        self.opener.cookies.clear()
        page = self.url_open('/web/login')
        token = re.search(r'name="csrf_token" value="([^"]+)"', page.text).group(1)
        response = self.url_open('/web/login', data={'login': login, 'password': self.password, 'csrf_token': token},
                                 allow_redirects=False)
        self.assertIn(response.status_code, (302, 303), 'Signed in')
        return response.cookies.get('cids')

    def test_an_administrator_starts_with_every_company_on_a_demonstration_database(self):
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, True)
        self.assertEqual(self.sign_in('qa.login.admin'), '%d-%d' % (self.home.id, self.other.id),
                         'Their own company first, then the others')

    def test_the_company_holding_the_demonstration_data_opens_first(self):
        # Dashboards and reports that read the current company show the demonstration figures (R44).
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, True)
        self.env['ir.config_parameter'].sudo().set_str('jakh.sales_demo.manifest', json.dumps({'company_id': self.other.id}))
        self.assertEqual(self.sign_in('qa.login.admin'), '%d-%d' % (self.other.id, self.home.id),
                         'The demonstration company first, then the administrator\'s own')

    def test_other_users_and_other_databases_keep_the_native_default(self):
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, True)
        self.assertIsNone(self.sign_in('qa.login.plain'), 'Only administrators')
        self.env['ir.config_parameter'].sudo().set_bool(DEMONSTRATION_PARAMETER, False)
        self.assertIsNone(self.sign_in('qa.login.admin'), 'Only demonstration databases')
