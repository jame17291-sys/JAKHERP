"""Leads' demo accounts: given by JAKH CRM with a key, signed in with the email, ended at expiry."""
from datetime import timedelta
from email.message import EmailMessage
import hashlib
import json
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessDenied, AccessError, UserError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import JsonRpcException, new_test_user

from ..models.demo_access import (DEMO_ACCOUNTS_PARAMETER, FORMER_NAME, KEY_PARAMETER, DemoMailSession,
                                  email_digest)
from ..models.view_as import DEMONSTRATION_PARAMETER

KEY = 'synthetic-demo-access-' + 'k' * 40
EMAIL = 'qa.lead.person@example.com'


@tagged('post_install', '-at_install', 'jakh')
class TestDemoAccess(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        cls.admin_user = new_test_user(cls.env, login='qa.demo.admin', password='qa.demo.admin.pass',
                                       groups='base.group_system,jakh_core.group_manager', context=context,
                                       company_id=cls.env.company.id, company_ids=[Command.set(cls.env.company.ids)])
        cls.staff = new_test_user(cls.env, login='qa.demo.staff', password='qa.demo.staff.pass', groups='base.group_user',
                                  context=context)

    def setUp(self):
        super().setUp()
        parameters = self.env['ir.config_parameter'].sudo()
        parameters.set_bool(DEMONSTRATION_PARAMETER, True)
        parameters.set_bool(DEMO_ACCOUNTS_PARAMETER, True)
        parameters.set_str(KEY_PARAMETER, hashlib.sha256(KEY.encode()).hexdigest())

    def call(self, payload=None, key=KEY, raw=None):
        headers = {'Content-Type': 'application/json', **({'Authorization': 'Bearer ' + key} if key else {})}
        self.env.flush_all()
        response = self.url_open('/jakh/demo-access', data=raw if raw is not None else json.dumps(payload), headers=headers)
        self.env.invalidate_all()   # read what the request wrote, not this test's cache
        return response

    def grant(self, email=EMAIL, name='Qa Lead Person', days=3):
        response = self.call({'action': 'grant', 'email': email, 'name': name, 'days': days})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def lead(self, email=EMAIL):
        return self.env['res.users'].sudo().with_context(active_test=False).search(
            [('jakh_demo_lead', '=', True), ('jakh_demo_email_sha256', '=', email_digest(email))])

    def session_info(self):
        self.env.flush_all()
        return self.make_jsonrpc_request('/web/session/get_session_info')

    def sign_in(self, login, password):
        """The real password check (HttpCase.authenticate skips it)."""
        credential = {'login': login, 'password': password, 'type': 'password'}
        return self.env['res.users'].authenticate(credential, {'interactive': False})['uid']

    def test_refused_unless_demo_accounts_are_on_and_the_key_is_right(self):
        parameters = self.env['ir.config_parameter'].sudo()
        payload = {'action': 'status', 'emails': [EMAIL]}
        parameters.set_bool(DEMO_ACCOUNTS_PARAMETER, False)
        self.assertEqual(self.call(payload).status_code, 404)
        parameters.set_bool(DEMO_ACCOUNTS_PARAMETER, True)
        parameters.set_bool(DEMONSTRATION_PARAMETER, False)
        self.assertEqual(self.call(payload).status_code, 404, 'only on a demonstration database')
        parameters.set_bool(DEMONSTRATION_PARAMETER, True)
        for key in (None, 'wrong-' + 'x' * 40, KEY[:-1], 'short'):
            self.assertEqual(self.call(payload, key=key).status_code, 401)
        self.assertEqual(self.call(payload).status_code, 200)
        self.assertEqual(self.call(raw='{"action": "status", "emails": ["%s"]}' % ('x' * 9000)).status_code, 413)
        for raw, error in (('not json', 'invalid_json'), ('{"action": "delete"}', 'invalid_request'),
                           ('{"action": "revoke", "email": "a@b.co", "extra": 1}', 'invalid_request'),
                           ('{"action": "grant", "email": "a@b.co"}', 'invalid_request'),
                           ('{"action": "grant", "email": "not-an-email", "name": "A", "days": 3}', 'invalid_email'),
                           ('{"action": "grant", "email": "a@b.co", "name": "A", "days": 15}', 'invalid_days'),
                           ('{"action": "grant", "email": "a@b.co", "name": "  ", "days": 3}', 'invalid_name')):
            response = self.call(raw=raw)
            self.assertEqual((response.status_code, response.json().get('error')), (400, error), raw)
        parameters.set_str(KEY_PARAMETER, '')
        self.assertEqual(self.call(payload).status_code, 401, 'no key set: nobody gets in')

    def test_grant_gives_a_limited_account_signed_in_with_the_email(self):
        events = self.env['jakh.audit.event'].sudo().search_count([('operation', '=', 'demo_access.grant')])
        answer = self.grant(email=EMAIL.upper())
        self.assertEqual(set(answer), {'ok', 'login', 'password', 'expires_at'})
        self.assertEqual(answer['login'], EMAIL)
        user = self.lead()
        self.assertEqual(len(user), 1)
        self.assertTrue(user.login.startswith('demo.') and EMAIL not in user.login)
        self.assertEqual((user.name, user.partner_id.email, user.email), ('Qa', False, False), 'first name only, no address')
        self.assertAlmostEqual(user.jakh_demo_expires_at, fields.Datetime.now() + timedelta(days=3), delta=timedelta(minutes=5))
        self.assertTrue(user.has_group('jakh_core.group_manager'))
        for xmlid in ('base.group_system', 'base.group_erp_manager', 'jakh_core.group_platform_owner'):
            self.assertFalse(user.has_group(xmlid), xmlid)
        with self.assertRaises(AccessError, msg='only administrators can read the address hash'):
            user.with_user(self.staff).read(['jakh_demo_email_sha256'])
        self.assertEqual(self.env['jakh.audit.event'].sudo().search_count([('operation', '=', 'demo_access.grant')]), events + 1)
        self.assertEqual(self.sign_in(EMAIL.upper(), answer['password']), user.id, 'the email signs in, in any case')
        self.authenticate(EMAIL, answer['password'])
        self.assertEqual(self.session_info()['uid'], user.id)
        again = self.grant()
        self.assertEqual(self.lead(), user, 'granted again: the same account')
        self.assertNotEqual(again['password'], answer['password'])
        with self.assertRaises(AccessDenied):
            self.sign_in(EMAIL, answer['password'])
        self.assertEqual(self.sign_in(EMAIL, again['password']), user.id)

    def test_the_actions_are_not_callable_over_rpc(self):
        answer = self.grant()
        self.authenticate(EMAIL, answer['password'])
        for method in ('_grant', '_extend', '_status', 'grant', 'extend'):
            with self.assertRaises(JsonRpcException, msg=method):
                self.make_jsonrpc_request('/web/dataset/call_kw/jakh.demo.access/' + method, {
                    'model': 'jakh.demo.access', 'method': method, 'args': [], 'kwargs': {'email': EMAIL, 'days': 14}})

    def test_another_account_with_that_address_is_never_taken(self):
        new_test_user(self.env, login='qa.owner.real@example.com', groups='base.group_user')
        response = self.call({'action': 'grant', 'email': 'QA.Owner.Real@example.com', 'name': 'Someone', 'days': 3})
        self.assertEqual((response.status_code, response.json()['error']), (409, 'other_account'))
        self.assertFalse(self.lead('qa.owner.real@example.com'))

    def test_extend_status_and_revoke(self):
        answer = self.grant()
        user = self.lead()
        first = user.jakh_demo_expires_at
        answer = self.call({'action': 'extend', 'email': EMAIL, 'days': 2}).json()
        self.assertAlmostEqual(user.jakh_demo_expires_at, first + timedelta(days=2), delta=timedelta(seconds=5))
        self.assertTrue(answer['ok'])
        self.call({'action': 'extend', 'email': EMAIL, 'days': 14})
        self.assertLessEqual(user.jakh_demo_expires_at, fields.Datetime.now() + timedelta(days=14, seconds=5), 'at most 14 days ahead')
        status = self.call({'action': 'status', 'emails': [EMAIL, 'qa.unknown@example.com']}).json()
        self.assertEqual([row['email'] for row in status['users']], [EMAIL])
        self.assertTrue(status['users'][0]['active'])
        self.assertEqual(self.call({'action': 'revoke', 'email': EMAIL}).json(), {'ok': True})
        self.assertFalse(user.active)
        with self.assertRaises(AccessDenied):
            self.sign_in(EMAIL, answer['password'])
        self.assertFalse(self.call({'action': 'status', 'emails': [EMAIL]}).json()['users'][0]['active'])
        for email, error in ((EMAIL, 'not_active'), ('qa.unknown@example.com', 'not_found')):
            response = self.call({'action': 'extend', 'email': email, 'days': 3})
            self.assertEqual((response.status_code, response.json()['error']), (409, error))
        self.assertEqual(self.call({'action': 'revoke', 'email': 'qa.unknown@example.com'}).json(), {'ok': True})

    def test_access_ends_at_expiry_and_former_visitors_are_removed(self):
        answer = self.grant()
        user = self.lead()
        self.authenticate(EMAIL, answer['password'])
        self.assertEqual(self.session_info()['uid'], user.id)
        user.jakh_demo_expires_at = fields.Datetime.now() - timedelta(minutes=1)
        with self.assertRaises(JsonRpcException, msg='the open session ends at the next request'):
            self.session_info()
        with self.assertRaises(AccessDenied):
            self.sign_in(EMAIL, answer['password'])
        self.env['res.users']._cron_jakh_demo_expire()
        self.assertFalse(user.active)
        user.jakh_demo_expires_at = fields.Datetime.now() - timedelta(days=31)
        self.env['res.users']._cron_jakh_demo_expire()
        self.assertEqual((user.name, user.partner_id.name, user.jakh_demo_email_sha256), (FORMER_NAME, FORMER_NAME, False))
        self.assertFalse(self.lead())

    def test_a_lead_views_as_prepared_designations_only_and_returns_to_their_account(self):
        answer = self.grant()
        user = self.lead()
        director = self.env.ref('jakh_core.access_preset_director')
        ViewAs = self.env['jakh.view.as'].with_user(user)
        self.assertTrue(ViewAs.get_options()['enabled'])
        self.assertNotIn('director', [option['code'] for option in ViewAs.get_options()['presets']])
        with self.assertRaises(UserError, msg='a lead never prepares a demonstration user'):
            ViewAs._demonstration_user(director)
        persona = self.env['jakh.view.as'].with_user(self.admin_user)._demonstration_user(director)
        self.assertIn('director', [option['code'] for option in ViewAs.get_options()['presets']])
        self.authenticate(EMAIL, answer['password'])
        self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'director'})
        info = self.session_info()
        self.assertEqual((info['uid'], info['jakh_view_as']['lead']), (persona.id, True))
        self.make_jsonrpc_request('/jakh/view_as/return')
        self.assertEqual(self.session_info()['uid'], user.id)
        self.make_jsonrpc_request('/jakh/view_as/start', {'code': 'director'})
        self.call({'action': 'revoke', 'email': EMAIL})
        with self.assertRaises(JsonRpcException, msg='revoking also ends a session that views as a designation'):
            self.session_info()

    def test_notice_sign_in_line_and_no_outgoing_email(self):
        self.authenticate('qa.demo.staff', 'qa.demo.staff.pass')
        self.assertTrue(self.session_info()['jakh_demo_notice'])
        self.authenticate(None, None)
        page = self.url_open('/web/login')
        self.assertIn('Demo accounts are given after a qualification meeting.', page.text)
        self.assertIn('https://jakh.net/en/demo/', page.text)
        Servers = self.env['ir.mail_server']
        self.assertIsInstance(Servers._connect__(), DemoMailSession)
        message = EmailMessage()
        message['From'], message['To'], message['Subject'] = 'qa@example.com', 'someone@example.com', 'QA'
        message['Message-Id'] = '<qa-demo-access@example.com>'
        with patch('requests.request', side_effect=AssertionError('nothing may leave the demonstration database')):
            self.assertEqual(Servers.send_email(message), '<qa-demo-access@example.com>')
        self.env['ir.config_parameter'].sudo().set_bool(DEMO_ACCOUNTS_PARAMETER, False)
        self.assertNotIsInstance(Servers._connect__(), DemoMailSession)
        self.assertNotIn('qualification meeting', self.url_open('/web/login').text)
        self.authenticate('qa.demo.staff', 'qa.demo.staff.pass')
        self.assertFalse(self.session_info()['jakh_demo_notice'])
