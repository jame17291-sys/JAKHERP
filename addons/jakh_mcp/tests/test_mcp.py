"""AI connections over HTTP: discovery, registration, consent, PKCE, tools, refusals and audit.

Fresh synthetic database only. Every tool call runs as an ordinary designation user; the
test administrator only sets parameters a real system receives from JAKH CRM or Settings.
"""
import base64
from datetime import timedelta
import hashlib
import json
import secrets
from urllib.parse import parse_qs, urlsplit

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_branding.controllers.usage import USAGE_KEY_PARAMETER
from odoo.addons.jakh_branding.models.demo_access import DEMO_ACCOUNTS_PARAMETER
from odoo.addons.jakh_branding.models.view_as import DEMONSTRATION_PARAMETER

from ..access import DISABLED_PARAMETER, DRAFTS_DISABLED_PARAMETER, SUBSCRIPTION_STATUS, SUBSCRIPTION_VALID_UNTIL

USAGE_KEY = 'synthetic-usage-' + 'u' * 40
CALLBACK = 'https://claude.ai/api/mcp/auth_callback'


def challenge_for(verifier):
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()


@tagged('post_install', '-at_install', 'jakh')
class TestMcp(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.company = cls.env.company
        cls.other_company = cls.env['res.company'].create({'name': 'QA MCP Other Company'})
        cls.engineer = new_test_user(cls.env, login='qa.mcp.engineer', password='qa.mcp.engineer.pass',
                                     groups='jakh_core.group_technical', context=context,
                                     company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.manager = new_test_user(cls.env, login='qa.mcp.manager', password='qa.mcp.manager.pass',
                                    groups='jakh_core.group_manager', context=context,
                                    company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.codes = cls.env['jakh.cost.code'].create([
            {'code': 'QA-MCP-1', 'name': 'QA MCP concrete', 'company_id': cls.company.id},
            {'code': 'QA-MCP-2', 'name': 'QA MCP steel', 'company_id': cls.company.id}])
        cls.foreign = cls.env['jakh.cost.code'].create(
            {'code': 'QA-MCP-9', 'name': 'QA MCP other company', 'company_id': cls.other_company.id})

    def setUp(self):
        super().setUp()
        self.parameters = self.env['ir.config_parameter'].sudo()
        self.parameters.set_str(USAGE_KEY_PARAMETER, hashlib.sha256(USAGE_KEY.encode()).hexdigest())
        self.parameters.set_bool(DEMONSTRATION_PARAMETER, False)
        self.parameters.set_bool(DEMO_ACCOUNTS_PARAMETER, False)
        self.parameters.set_bool(DISABLED_PARAMETER, False)
        self.parameters.set_bool(DRAFTS_DISABLED_PARAMETER, False)
        self.report_subscription('active', fields.Date.to_string(fields.Date.today() + timedelta(days=30)))

    # ------------------------------------------------------------------ helpers

    def http(self, path, **kwargs):
        self.env.flush_all()
        response = self.url_open(path, **kwargs)
        self.env.invalidate_all()
        return response

    def report_subscription(self, status, valid_until=None, key=USAGE_KEY):
        body = {'status': status, **({'valid_until': valid_until} if valid_until else {})}
        return self.http('/jakh/subscription', data=json.dumps(body),
                         headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})

    def register(self, **values):
        body = {'client_name': 'QA Assistant', 'redirect_uris': [CALLBACK], 'token_endpoint_auth_method': 'none', **values}
        return self.http('/jakh/oauth/register', data=json.dumps(body), headers={'Content-Type': 'application/json'})

    def authorize_params(self, client_id, verifier, state='qa-state', scope='jakh.read'):
        return {'response_type': 'code', 'client_id': client_id, 'redirect_uri': CALLBACK, 'state': state,
                'code_challenge': challenge_for(verifier), 'code_challenge_method': 'S256',
                'resource': self.base_url() + '/jakh/mcp', 'scope': scope}

    def connect(self, user=None, password=None, scope='jakh.read', drafts=False):
        """The whole OAuth flow as Claude does it; returns (client_id, tokens). drafts: the person leaves
        "Also let it prepare drafts" ticked (only offered when the app asks for jakh.drafts)."""
        user = user or self.engineer
        client_id = self.register().json()['client_id']
        verifier = secrets.token_urlsafe(48)
        params = self.authorize_params(client_id, verifier, scope=scope)
        self.authenticate(user.login, password or 'qa.mcp.engineer.pass')
        page = self.http('/jakh/oauth/authorize', params=params)
        self.assertEqual(page.status_code, 200)
        offered = 'name="drafts"' in page.text
        self.assertIn((('السماح بالوصول' if offered else 'السماح بالقراءة فقط') if user.lang == 'ar_001'
                       else ('Allow access' if offered else 'Allow read-only access')), page.text)
        decision = self.http('/jakh/oauth/authorize', data=dict(params, decision='allow', csrf_token=self.csrf_token(),
                                                                **({'drafts': '1'} if drafts and offered else {})),
                             allow_redirects=False)
        self.assertEqual(decision.status_code, 303)
        location = urlsplit(decision.headers['Location'])
        self.assertEqual(location._replace(query='').geturl(), CALLBACK)
        query = parse_qs(location.query)
        self.assertEqual(query['state'], ['qa-state'])
        self.assertEqual(query['iss'], [self.base_url()])
        self.authenticate(None, None)
        token = self.http('/jakh/oauth/token', data={
            'grant_type': 'authorization_code', 'code': query['code'][0], 'redirect_uri': CALLBACK,
            'client_id': client_id, 'code_verifier': verifier, 'resource': self.base_url() + '/jakh/mcp'})
        self.assertEqual(token.status_code, 200, token.text)
        self.assertEqual(token.headers['Cache-Control'], 'no-store')
        return client_id, token.json(), query['code'][0], verifier

    def rpc(self, token, method, params=None, message_id=1):
        message = {'jsonrpc': '2.0', 'method': method, **({'id': message_id} if message_id is not None else {}),
                   **({'params': params} if params is not None else {})}
        return self.http('/jakh/mcp', data=json.dumps(message),
                         headers={'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream',
                                  'Authorization': 'Bearer ' + token})

    def tool(self, token, tool_name, /, **arguments):
        response = self.rpc(token, 'tools/call', {'name': tool_name, 'arguments': arguments})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()['result']
        return result, (json.loads(result['content'][0]['text']) if not result['isError'] else result['content'][0]['text'])

    # ------------------------------------------------------------------ tests

    def test_discovery_and_unauthenticated_challenge(self):
        resource = self.http('/.well-known/oauth-protected-resource/jakh/mcp').json()
        self.assertEqual(resource['resource'], self.base_url() + '/jakh/mcp')
        self.assertEqual(resource['authorization_servers'], [self.base_url()])
        server = self.http('/.well-known/oauth-authorization-server').json()
        self.assertEqual(server['issuer'], self.base_url())
        self.assertEqual(server['code_challenge_methods_supported'], ['S256'])
        self.assertEqual(server['registration_endpoint'], self.base_url() + '/jakh/oauth/register')
        for path in ('/jakh/mcp', '/jakh/oauth/token', '/jakh/oauth/register'):
            with self.subTest(preflight=path):
                preflight = self.http(path, method='OPTIONS', headers={
                    'Origin': 'https://inspector.example', 'Access-Control-Request-Method': 'POST',
                    'Access-Control-Request-Headers': 'authorization, content-type, mcp-protocol-version'})
                self.assertEqual(preflight.status_code, 204)
                self.assertEqual(preflight.headers['Access-Control-Allow-Origin'], '*')
        self.assertIn('MCP-Protocol-Version', self.http('/jakh/mcp', method='OPTIONS').headers['Access-Control-Allow-Headers'])
        response = self.http('/jakh/mcp', data='{}', headers={'Content-Type': 'application/json'})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.http('/jakh/mcp', method='GET').status_code, 401)
        self.assertIn('resource_metadata="%s/.well-known/oauth-protected-resource/jakh/mcp"' % self.base_url(),
                      response.headers['WWW-Authenticate'])
        response = self.http('/jakh/mcp', data='{}', headers={'Authorization': 'Bearer jakhmcp_at_unknown'})
        self.assertEqual(response.status_code, 401)
        self.assertIn('error="invalid_token"', response.headers['WWW-Authenticate'])

    def test_a_browser_gets_a_page_and_apps_keep_the_same_challenge(self):
        """26 October 2026: the owner opened the address in a browser and saw only {"error": "unauthorized"}.
        A browser now gets the same 401 and challenge with a page saying how to add the address to an AI app."""
        browser = {'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'}
        page = self.http('/jakh/mcp', headers={**browser, 'Accept-Language': 'en-GB,en;q=0.9'})
        self.assertEqual(page.status_code, 401)
        self.assertIn('resource_metadata="%s/.well-known/oauth-protected-resource/jakh/mcp"' % self.base_url(),
                      page.headers['WWW-Authenticate'])
        self.assertTrue(page.headers['Content-Type'].startswith('text/html'))
        self.assertEqual(page.headers['Cache-Control'], 'no-store')
        self.assertIn('<html lang="en" dir="ltr">', page.text)
        self.assertIn('This address is for AI apps', page.text)
        self.assertIn('<code>%s/jakh/mcp</code>' % self.base_url(), page.text)
        self.assertIn('Add custom connector', page.text)
        self.assertIn('sign in with your own JAKH ERP account', page.text)
        self.assertIn('href="?lang=ar_001"', page.text)
        # Arabic only once it is active; until then the page stays English and left to right.
        direction = 'rtl' if self.env['res.lang']._lang_get('ar_001') else 'ltr'
        self.assertIn('dir="%s"' % direction, self.http('/jakh/mcp', headers={**browser, 'Accept-Language': 'ar-AE,ar;q=0.9'}).text)
        self.env['res.lang']._activate_lang('ar_001')
        arabic = self.http('/jakh/mcp', headers={**browser, 'Accept-Language': 'ar-AE,ar;q=0.9,en;q=0.5'})
        self.assertEqual(arabic.status_code, 401)
        self.assertIn('<html lang="ar" dir="rtl">', arabic.text)
        self.assertIn('هذا العنوان مخصص لتطبيقات الذكاء الاصطناعي', arabic.text)
        self.assertIn('href="?lang=en_US"', arabic.text)
        self.assertIn('dir="ltr"', self.http('/jakh/mcp?lang=en_US', headers={**browser, 'Accept-Language': 'ar'}).text)
        self.parameters.set_bool(DEMONSTRATION_PARAMETER, True)
        self.parameters.set_bool(DEMO_ACCOUNTS_PARAMETER, True)
        self.assertIn('leads with valid demo access', self.http('/jakh/mcp', headers=browser).text)
        self.parameters.set_bool(DISABLED_PARAMETER, True)
        self.assertIn('switched off', self.http('/jakh/mcp', headers=browser).text)
        # Apps are unchanged: a token, a JSON or event-stream Accept, or a POST always gets the JSON challenge.
        for method, headers, error in (('GET', {'Accept': 'text/event-stream'}, 'unauthorized'),
                                       ('GET', {}, 'unauthorized'),
                                       ('GET', {**browser, 'Authorization': 'Bearer jakhmcp_at_unknown'}, 'invalid_token'),
                                       ('POST', browser, 'unauthorized')):
            with self.subTest(method=method, headers=headers):
                response = self.http('/jakh/mcp', method=method, headers=headers, **({'data': '{}'} if method == 'POST' else {}))
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json(), {'error': error})
                self.assertIn('resource_metadata=', response.headers['WWW-Authenticate'])

    def test_registration_accepts_only_safe_redirects(self):
        answer = self.register()
        self.assertEqual(answer.status_code, 201)
        self.assertTrue(answer.json()['client_id'].startswith('jakhmcp.'))
        self.assertNotIn('client_secret', answer.json())
        for uri in ('http://evil.example/callback', 'javascript:alert(1)', 'https://user:pw@claude.ai/x', 'https://claude.ai/#x'):
            with self.subTest(uri=uri):
                self.assertEqual(self.register(redirect_uris=[uri]).status_code, 400)
        loopback = self.register(redirect_uris=['http://localhost:33418/callback'])
        self.assertEqual(loopback.status_code, 201)
        confidential = self.register(token_endpoint_auth_method='client_secret_post').json()
        self.assertTrue(confidential['client_secret'])
        tampered = answer.json()['client_id'][:-2] + 'xx'
        self.authenticate(self.engineer.login, 'qa.mcp.engineer.pass')
        page = self.http('/jakh/oauth/authorize', params=self.authorize_params(tampered, secrets.token_urlsafe(48)))
        self.assertEqual(page.status_code, 200)
        self.assertIn(('غير مسجّل في هذا النظام' if self.engineer.lang == 'ar_001' else 'not registered with this system'), page.text)
        self.assertNotIn('السماح بالقراءة فقط' if self.engineer.lang == 'ar_001' else 'Allow read-only access', page.text)

    def test_full_flow_tools_respect_access_and_are_audited(self):
        client_id, tokens, code, verifier = self.connect()
        self.assertTrue(tokens['access_token'].startswith('jakhmcp_at_'))
        # The code works once.
        again = self.http('/jakh/oauth/token', data={'grant_type': 'authorization_code', 'code': code, 'redirect_uri': CALLBACK,
                                                      'client_id': client_id, 'code_verifier': verifier})
        self.assertEqual(again.json()['error'], 'invalid_grant')
        access = tokens['access_token']
        init = self.rpc(access, 'initialize', {'protocolVersion': '2025-06-18', 'capabilities': {},
                                              'clientInfo': {'name': 'qa', 'version': '1'}}).json()['result']
        self.assertEqual(init['protocolVersion'], '2025-06-18')
        self.assertIn('tools', init['capabilities'])
        self.assertEqual(self.rpc(access, 'notifications/initialized', message_id=None).status_code, 202)
        tools = {tool['name']: tool for tool in self.rpc(access, 'tools/list').json()['result']['tools']}
        self.assertTrue(all(tool['annotations']['readOnlyHint'] for tool in tools.values()))
        _result, context = self.tool(access, 'get_context')
        self.assertEqual(context['user']['id'], self.engineer.id)
        _result, described = self.tool(access, 'describe_model', model='jakh.cost.code')
        self.assertIn('code', [field['name'] for field in described['fields']])
        self.assertNotIn('message_ids', [field['name'] for field in described['fields']])
        self.assertFalse(self.tool(access, 'get_role_centre')[0]['isError'])
        _result, models = self.tool(access, 'list_models')
        self.assertIn('jakh.cost.code', [entry['model'] for entry in models['models']])
        _result, found = self.tool(access, 'search_records', model='jakh.cost.code', search='QA MCP', fields=['code', 'name'])
        self.assertEqual(sorted(row['code'] for row in found['records']), ['QA-MCP-1', 'QA-MCP-2'])   # not the other company
        self.assertEqual(found['total'], 2)
        _result, filtered = self.tool(access, 'search_records', model='jakh.cost.code',
                                      filters=[{'field': 'code', 'operator': 'in', 'value': ['QA-MCP-2', 'QA-MCP-9']}])
        self.assertEqual([row['code'] for row in filtered['records']], ['QA-MCP-2'])
        result, text = self.tool(access, 'read_records', model='jakh.cost.code', ids=[self.foreign.id])
        self.assertTrue(result['isError'] or text['records'] == [], text)
        _result, summary = self.tool(access, 'summarize_records', model='jakh.cost.code', group_by=['company_id'],
                                     search='QA MCP')
        self.assertEqual([group['count'] for group in summary['groups']], [2])
        result, text = self.tool(access, 'search_records', model='res.users')
        self.assertTrue(result['isError'])
        self.assertIn('list_models', text)
        result, text = self.tool(access, 'search_records', model='jakh.cost.code', fields=['message_ids'])
        self.assertTrue(result['isError'])
        events = self.env['jakh.audit.event'].search([('actor_id', '=', self.engineer.id), ('operation', 'like', 'mcp.')])
        operations = events.mapped('operation')
        self.assertIn('mcp.connected', operations)
        self.assertEqual(operations.count('mcp.search_records'), 4)
        search = events.filtered(lambda event: event.operation == 'mcp.search_records')[-1]
        self.assertEqual(json.loads(search.details), {'client': 'QA Assistant', 'model': 'jakh.cost.code', 'records': 2})
        self.assertNotIn('QA MCP concrete', ''.join(events.mapped('details')))
        self.assertEqual(self.rpc(access, 'resources/list').json()['error']['code'], -32601)

    def test_wrong_verifier_refresh_rotation_and_disconnect(self):
        client_id = self.register().json()['client_id']
        verifier = secrets.token_urlsafe(48)
        params = self.authorize_params(client_id, verifier)
        self.authenticate(self.engineer.login, 'qa.mcp.engineer.pass')
        decision = self.http('/jakh/oauth/authorize', data=dict(params, decision='allow', csrf_token=self.csrf_token()),
                             allow_redirects=False)
        code = parse_qs(urlsplit(decision.headers['Location']).query)['code'][0]
        wrong = self.http('/jakh/oauth/token', data={'grant_type': 'authorization_code', 'code': code, 'redirect_uri': CALLBACK,
                                                      'client_id': client_id, 'code_verifier': secrets.token_urlsafe(48)})
        self.assertEqual(wrong.json()['error'], 'invalid_grant')
        client_id, tokens, _code, _verifier = self.connect()
        refreshed = self.http('/jakh/oauth/token', data={'grant_type': 'refresh_token', 'client_id': client_id,
                                                          'refresh_token': tokens['refresh_token']}).json()
        self.assertNotEqual(refreshed['access_token'], tokens['access_token'])
        reused = self.http('/jakh/oauth/token', data={'grant_type': 'refresh_token', 'client_id': client_id,
                                                       'refresh_token': tokens['refresh_token']})
        self.assertEqual(reused.json()['error'], 'invalid_grant')
        self.assertEqual(self.rpc(tokens['access_token'], 'ping').status_code, 401)
        self.assertEqual(self.rpc(refreshed['access_token'], 'ping').status_code, 200)
        grant = self.env['jakh.mcp.grant'].with_user(self.engineer).search([('state', '=', 'active')])
        self.assertEqual(len(grant), 1)
        grant.action_disconnect()
        self.assertEqual(self.rpc(refreshed['access_token'], 'ping').status_code, 401)
        other = new_test_user(self.env, login='qa.mcp.other', groups='base.group_user', context={'no_reset_password': True})
        self.assertFalse(self.env['jakh.mcp.grant'].with_user(other).search([]))

    def test_subscription_and_switch_close_tool_calls(self):
        _client, tokens, _code, _verifier = self.connect()
        access = tokens['access_token']
        self.assertEqual(self.report_subscription('active', '2026-01-01', key='synthetic-wrong-' + 'w' * 40).status_code, 401)
        self.assertEqual(self.report_subscription('active').status_code, 400)
        closed = self.report_subscription('inactive')
        self.assertEqual(closed.json(), {'ok': True, 'mcp': 'closed', 'valid_until': None})
        result, text = self.tool(access, 'get_context')
        self.assertTrue(result['isError'])
        self.assertIn(('اشتراكًا فعّالًا في JAKH' if self.engineer.lang == 'ar_001' else 'active JAKH subscription'), text)
        self.assertEqual(self.rpc(access, 'tools/list').status_code, 200)   # the app can still show its tools
        expired = fields.Date.to_string(fields.Date.today() - timedelta(days=1))
        self.assertEqual(self.report_subscription('active', expired).json()['mcp'], 'closed')
        self.assertEqual(self.report_subscription('active', fields.Date.to_string(fields.Date.today())).json()['mcp'], 'open')
        self.assertFalse(self.tool(access, 'get_context')[0]['isError'])
        self.parameters.set_bool(DISABLED_PARAMETER, True)
        result, text = self.tool(access, 'get_context')
        self.assertIn('اتصالات الذكاء الاصطناعي متوقفة' if self.engineer.lang == 'ar_001' else 'switched off', text)
        self.assertEqual(self.parameters.get_str(SUBSCRIPTION_STATUS), 'active')
        self.assertEqual(self.parameters.get_str(SUBSCRIPTION_VALID_UNTIL), fields.Date.to_string(fields.Date.today()))

    def test_demo_database_admits_only_leads_with_valid_demo_access(self):
        self.parameters.set_bool(DEMONSTRATION_PARAMETER, True)
        self.parameters.set_bool(DEMO_ACCOUNTS_PARAMETER, True)
        self.authenticate(self.engineer.login, 'qa.mcp.engineer.pass')
        client_id = self.register().json()['client_id']
        page = self.http('/jakh/oauth/authorize', params=self.authorize_params(client_id, secrets.token_urlsafe(48)))
        self.assertIn(('وصول تجريبي ساري' if self.engineer.lang == 'ar_001' else 'valid demo access'), page.text)
        self.assertNotIn('السماح بالقراءة فقط' if self.engineer.lang == 'ar_001' else 'Allow read-only access', page.text)
        lead = new_test_user(self.env, login='qa.mcp.lead', password='qa.mcp.lead.pass', groups='jakh_core.group_technical',
                             context={'no_reset_password': True}, company_id=self.company.id,
                             company_ids=[Command.set(self.company.ids)])
        lead.sudo().write({'jakh_demo_lead': True, 'jakh_demo_expires_at': fields.Datetime.now() + timedelta(days=3)})
        _client, tokens, _code, _verifier = self.connect(lead, 'qa.mcp.lead.pass')
        self.assertFalse(self.tool(tokens['access_token'], 'get_context')[0]['isError'])
        lead.sudo().write({'jakh_demo_expires_at': fields.Datetime.now() - timedelta(minutes=1)})
        result, text = self.tool(tokens['access_token'], 'get_context')
        self.assertTrue(result['isError'])
        self.assertIn('وصول تجريبي ساري' if lead.lang == 'ar_001' else 'valid demo access', text)

    def test_personal_api_key_with_mcp_scope(self):
        self.assertIn('mcp', dict(self.env['res.users.apikeys.description']._fields['scope'].selection))
        key = self.env['res.users.apikeys'].with_user(self.engineer).sudo()._generate(
            'mcp', 'QA assistant', fields.Datetime.now() + timedelta(days=5))
        result, context = self.tool(key, 'get_context')
        self.assertFalse(result['isError'])
        self.assertEqual(context['user']['id'], self.engineer.id)
        rpc_only = self.env['res.users.apikeys'].with_user(self.engineer).sudo()._generate(
            'rpc', 'QA rpc', fields.Datetime.now() + timedelta(days=5))
        self.assertEqual(self.rpc(rpc_only, 'ping').status_code, 401)
        event = self.env['jakh.audit.event'].search([('operation', '=', 'mcp.get_context'), ('actor_id', '=', self.engineer.id)])
        self.assertEqual(json.loads(event.details)['client'], 'API key')

    def test_connection_survives_the_nightly_demo_reset(self):
        self.parameters.set_bool(DEMONSTRATION_PARAMETER, True)
        self.parameters.set_bool(DEMO_ACCOUNTS_PARAMETER, True)
        lead = new_test_user(self.env, login='qa.mcp.reset.lead', password='qa.mcp.lead.pass', groups='jakh_core.group_technical',
                             context={'no_reset_password': True}, company_id=self.company.id,
                             company_ids=[Command.set(self.company.ids)])
        lead.sudo().write({'jakh_demo_lead': True, 'jakh_demo_expires_at': fields.Datetime.now() + timedelta(days=3)})
        client_id, tokens, _code, _verifier = self.connect(lead, 'qa.mcp.lead.pass')
        Reset = self.env['jakh.demo.reset']
        state = json.loads(json.dumps(Reset._export_state()))   # as the reset tool stores it
        # What the golden copy looks like: no connection and a different registration secret.
        self.env['jakh.mcp.grant'].sudo().search([('user_id', '=', lead.id)]).unlink()
        secret = self.parameters.get_str('jakh_mcp.registration_secret')
        self.parameters.set_str('jakh_mcp.registration_secret', 'f' * 64)
        result = Reset._apply_state(state)
        self.assertEqual(result['unmatched'], [])
        self.assertEqual(self.parameters.get_str('jakh_mcp.registration_secret'), secret)
        self.assertFalse(self.tool(tokens['access_token'], 'get_context')[0]['isError'])
        refreshed = self.http('/jakh/oauth/token', data={'grant_type': 'refresh_token', 'client_id': client_id,
                                                          'refresh_token': tokens['refresh_token']})
        self.assertEqual(refreshed.status_code, 200, refreshed.text)

    # ------------------------------------------------------------------ drafts through the Excel import

    def tool_names(self, token):
        return [tool['name'] for tool in self.rpc(token, 'tools/list').json()['result']['tools']]

    def test_drafts_need_the_app_to_ask_the_person_to_allow_and_settings_to_allow(self):
        self.assertEqual(self.http('/.well-known/oauth-authorization-server').json()['scopes_supported'], ['jakh.read', 'jakh.drafts'])
        self.assertEqual(self.register().json()['scope'], 'jakh.read jakh.drafts')
        _client, read, _code, _verifier = self.connect(user=self.manager, password='qa.mcp.manager.pass')
        self.assertEqual(read['scope'], 'jakh.read')
        self.assertNotIn('preview_import', self.tool_names(read['access_token']))
        result, text = self.tool(read['access_token'], 'list_import_screens')
        self.assertTrue(result['isError'])
        self.assertIn('can only read', text)
        _client, unticked, _code, _verifier = self.connect(user=self.manager, password='qa.mcp.manager.pass',
                                                           scope='jakh.read jakh.drafts', drafts=False)
        self.assertEqual(unticked['scope'], 'jakh.read', 'the person left drafts unticked')
        _client, drafts, _code, _verifier = self.connect(user=self.manager, password='qa.mcp.manager.pass',
                                                         scope='jakh.read jakh.drafts', drafts=True)
        self.assertEqual(drafts['scope'], 'jakh.read jakh.drafts')
        self.assertEqual(self.tool_names(drafts['access_token'])[-3:], ['list_import_screens', 'preview_import', 'import_drafts'])
        init = self.rpc(drafts['access_token'], 'initialize', {'protocolVersion': '2025-06-18'}).json()['result']
        self.assertIn('prepare drafts through the Excel import', init['instructions'])
        self.assertEqual(self.env['jakh.mcp.grant'].sudo().search([('user_id', '=', self.manager.id)], order='id desc', limit=1).access,
                         'drafts')
        result, context = self.tool(drafts['access_token'], 'get_context')
        self.assertIn('prepare drafts', context['access'])
        # An administrator keeps AI apps read-only: the draft tools go away on every connection.
        self.parameters.set_bool(DRAFTS_DISABLED_PARAMETER, True)
        self.assertNotIn('import_drafts', self.tool_names(drafts['access_token']))
        result, text = self.tool(drafts['access_token'], 'list_import_screens')
        self.assertTrue(result['isError'])
        client_id = self.register().json()['client_id']
        self.authenticate(self.manager.login, 'qa.mcp.manager.pass')
        page = self.http('/jakh/oauth/authorize', params=self.authorize_params(client_id, 'v' * 50, scope='jakh.read jakh.drafts'))
        self.assertNotIn('name="drafts"', page.text)
        self.assertIn('السماح بالقراءة فقط' if self.manager.lang == 'ar_001' else 'Allow read-only access', page.text)

    def test_an_ai_app_previews_then_imports_drafts_through_the_excel_engine(self):
        _client, tokens, _code, _verifier = self.connect(user=self.manager, password='qa.mcp.manager.pass',
                                                         scope='jakh.read jakh.drafts', drafts=True)
        token = tokens['access_token']
        result, screens = self.tool(token, 'list_import_screens')
        self.assertFalse(result['isError'], screens)
        cost = next(screen for screen in screens['screens'] if screen['screen'] == 'cost_codes')
        self.assertEqual([column['column'] for column in cost['sheets'][0]['columns']][:3], ['JAKH ID', 'Code', 'Name'])
        self.assertEqual(screens['data_centre']['action'], 'jakh_core.action_data_centre')
        rows = {'Cost codes': [{'Code': 'QA-AI-1', 'Name': 'AI concrete'},
                               {'code': 'QA-AI-2', 'name': 'AI steel', 'Parent code': 'QA-AI-1', 'Colour': 'red'}]}
        result, preview = self.tool(token, 'preview_import', screen='cost_codes', rows=rows)
        self.assertFalse(result['isError'], preview)
        self.assertTrue(preview['can_import'], preview)
        sheet = 'رموز التكلفة' if self.manager.lang == 'ar_001' else 'Cost codes'
        self.assertEqual(preview['sheets'], {sheet: {'created': 2, 'updated': 0, 'unchanged': 0}})
        self.assertTrue(any('Colour' in note for note in preview['notes']), preview['notes'])
        Codes = self.env['jakh.cost.code'].with_context(active_test=False)
        self.assertFalse(Codes.search([('code', 'like', 'QA-AI-')]), 'a preview saves nothing')
        result, done = self.tool(token, 'import_drafts', preview_id=preview['preview_id'])
        self.assertFalse(result['isError'], done)
        self.assertEqual(done['sheets'], {sheet: {'created': 2, 'updated': 0, 'unchanged': 0}})
        imported = Codes.search([('code', 'like', 'QA-AI-')], order='code')
        self.assertEqual(imported.mapped('code'), ['QA-AI-1', 'QA-AI-2'])
        self.assertEqual(imported[1].parent_id, imported[0])
        self.assertEqual(imported.create_uid, self.manager, 'imported with the person\'s own rights')
        job = self.env['jakh.data.import.job'].with_user(self.manager).search([('source', '=', 'MCP')], limit=1)
        self.assertEqual(job.state, 'done')
        self.assertEqual(job.summary['jakh.cost.code']['created'], 2)
        result, text = self.tool(token, 'import_drafts', preview_id=preview['preview_id'])
        self.assertTrue(result['isError'])
        self.assertIn('already imported', text)
        events = self.env['jakh.audit.event'].sudo().search([('actor_id', '=', self.manager.id)], order='id')
        self.assertEqual([event.operation for event in events if event.operation.startswith(('mcp.', 'import.'))][-5:],
                         ['mcp.list_import_screens', 'mcp.preview_import', 'import.xlsx', 'mcp.import_drafts', 'mcp.import_drafts'])
        import_event = events.filtered(lambda event: event.operation == 'import.xlsx')
        self.assertIn('AI connection', import_event.details)
        self.assertIn('QA Assistant', import_event.details)

    def test_invalid_rows_block_the_import_and_only_drafts_change(self):
        project = self.env['project.project'].create({'name': 'QA AI Tower', 'company_id': self.company.id})
        Wbs = self.env['jakh.wbs']
        Wbs.create({'project_id': project.id, 'code': 'W1', 'name': 'Draft structure'})
        released = Wbs.create({'project_id': project.id, 'code': 'W2', 'name': 'Released finishes'})
        released.with_user(self.manager).action_release()
        _client, tokens, _code, _verifier = self.connect(user=self.manager, password='qa.mcp.manager.pass',
                                                         scope='jakh.read jakh.drafts', drafts=True)
        token = tokens['access_token']
        rows = {'WBS': [{'Project': 'QA AI Tower', 'Code': 'W1', 'Name': 'Structure'},
                        {'Project': 'QA AI Tower', 'Code': 'W2', 'Name': 'Finishes renamed'},
                        {'Project': 'QA AI Tower', 'Code': 'W3', 'Name': 'Services', 'Parent code': 'W9'}]}
        result, preview = self.tool(token, 'preview_import', screen='wbs', rows=rows)
        self.assertFalse(result['isError'], preview)
        self.assertFalse(preview['can_import'])
        self.assertIsNone(preview['preview_id'])
        self.assertEqual(len(preview['errors']), 2, preview['errors'])
        self.assertIn(('الصف 2' if self.manager.lang == 'ar_001' else 'row 2'), preview['errors'][0])
        self.assertIn(('لم يعد هذا السجل مسودة' if self.manager.lang == 'ar_001' else 'no longer a draft'), preview['errors'][0])
        self.assertIn(('الصف 3' if self.manager.lang == 'ar_001' else 'row 3'), preview['errors'][1])
        self.assertEqual(Wbs.search([('project_id', '=', project.id)], order='code').mapped('name'),
                         ['Draft structure', 'Released finishes'], 'nothing changed')
        for arguments, message in (({'preview_id': 999999}, 'No preview'),
                                   ({'preview_id': 'x'}, 'preview_id is the number')):
            result, text = self.tool(token, 'import_drafts', **arguments)
            self.assertTrue(result['isError'])
            self.assertIn(message, text)
        for arguments, message in (({'screen': 'payroll', 'rows': rows}, 'Unknown screen'),
                                   ({'screen': 'wbs', 'rows': {'Invoices': [{'Code': 'X'}]}}, 'Unknown sheet'),
                                   ({'screen': 'wbs', 'rows': {'WBS': [{'Code': {'nested': 1}}]}}, 'values are text')):
            result, text = self.tool(token, 'preview_import', **arguments)
            self.assertTrue(result['isError'])
            self.assertIn(message, text)
        # Another person's valid preview cannot be imported on this connection.
        result, preview = self.tool(token, 'preview_import', screen='wbs', rows={'WBS': rows['WBS'][:1]})
        self.assertTrue(preview['can_import'], preview)
        other = new_test_user(self.env, login='qa.mcp.manager2', password='qa.mcp.manager2.pass', groups='jakh_core.group_manager',
                              company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        _client, theirs, _code, _verifier = self.connect(user=other, password='qa.mcp.manager2.pass',
                                                         scope='jakh.read jakh.drafts', drafts=True)
        result, text = self.tool(theirs['access_token'], 'import_drafts', preview_id=preview['preview_id'])
        self.assertTrue(result['isError'])
        self.assertEqual(Wbs.search([('code', '=', 'W1')]).name, 'Draft structure')

    # ------------------------------------------------------------------ Designer drafts (Settings administrators)

    def test_a_settings_administrator_prepares_designer_drafts_and_nothing_is_published(self):
        if 'jakh.designer.design' not in self.env:
            self.skipTest('jakh_designer is not installed')
        admin = new_test_user(self.env, login='qa.mcp.admin', password='qa.mcp.admin.pass',
                              groups='base.group_system,jakh_core.group_manager',
                              company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        # Drafts allowed, but no Settings rights: no Designer tools.
        _client, manager, _code, _verifier = self.connect(user=self.manager, password='qa.mcp.manager.pass',
                                                          scope='jakh.read jakh.drafts', drafts=True)
        self.assertNotIn('save_form_draft', self.tool_names(manager['access_token']))
        result, text = self.tool(manager['access_token'], 'save_form_draft', model='jakh.wbs', layout={})
        self.assertTrue(result['isError'])
        self.assertIn('Settings administrator', text)
        # A Settings administrator on a read-only connection: none either.
        _client, read, _code, _verifier = self.connect(user=admin, password='qa.mcp.admin.pass')
        self.assertNotIn('list_designer_items', self.tool_names(read['access_token']))
        _client, tokens, _code, _verifier = self.connect(user=admin, password='qa.mcp.admin.pass',
                                                         scope='jakh.read jakh.drafts', drafts=True)
        token = tokens['access_token']
        names = self.tool_names(token)
        self.assertEqual(names[-4:], ['list_designer_items', 'describe_report_fields', 'save_form_draft', 'save_report'])
        self.assertFalse([name for name in names if 'publish' in name], 'publishing stays with a person')
        init = self.rpc(token, 'initialize', {'protocolVersion': '2025-06-18'}).json()['result']
        self.assertIn('Designer drafts', init['instructions'])
        result, items = self.tool(token, 'list_designer_items')
        self.assertFalse(result['isError'], items)
        wbs_form = next(form for form in items['forms'] if form['model'] == 'jakh.wbs')
        self.assertFalse(wbs_form['published'])
        layout = {'schema': 1, 'tabs': [{'id': 'tab_site', 'label': 'Site details', 'sections': [
            {'id': 'section_site', 'label': 'Site', 'fields': [
                {'id': 'field_crew', 'label': 'Crew size', 'type': 'integer', 'visibility': 'internal'}]}]}]}
        result, saved = self.tool(token, 'save_form_draft', model='jakh.wbs', layout=layout,
                                  **({'expected_version': wbs_form['version']} if wbs_form['design_id'] else {}))
        self.assertFalse(result['isError'], saved)
        self.assertFalse(saved['published'])
        design = self.env['jakh.designer.design'].sudo().browse(saved['design_id'])
        self.assertEqual(design.draft_layout['tabs'][0]['label'], 'Site details')
        self.assertFalse(design.published_revision_id)
        self.assertFalse(self.env['ir.model.fields'].sudo().search([('model', '=', 'jakh.wbs'), ('name', '=like', 'x_jakh_d%')]),
                         'no field exists until a person publishes')
        result, text = self.tool(token, 'save_form_draft', model='jakh.wbs', layout=layout, expected_version=saved['version'] - 1)
        self.assertTrue(result['isError'])
        self.assertIn(('عدّل مسؤول آخر هذا التصميم' if admin.lang == 'ar_001' else 'changed this design'), text)
        result, text = self.tool(token, 'save_form_draft', model='jakh.wbs', layout=layout)
        self.assertTrue(result['isError'])
        self.assertIn('expected_version', text)
        project = self.env['project.project'].create({'name': 'QA Designer Tower', 'company_id': self.company.id})
        self.env['jakh.wbs'].create({'project_id': project.id, 'code': 'QA-R1', 'name': 'Report row'})
        result, described = self.tool(token, 'describe_report_fields', model='jakh.wbs')
        self.assertIn('code', [field['name'] for field in described['fields']])
        spec = {'columns': ['code', 'name'], 'group_by': '', 'order': 'id asc',
                'filters': [{'field': 'code', 'operator': '=', 'value': 'QA-R1'}]}
        result, report = self.tool(token, 'save_report', name='QA WBS list', model='jakh.wbs', spec=spec)
        self.assertFalse(result['isError'], report)
        self.assertEqual((report['total_records'], report['preview']), (1, [{'code': 'QA-R1', 'name': 'Report row'}]))
        self.assertEqual(self.env['jakh.designer.report'].sudo().browse(report['report_id']).owner_id, admin)
        result, text = self.tool(token, 'save_report', name='QA WBS list', model='jakh.wbs', spec={'columns': ['code']})
        self.assertTrue(result['isError'])
        operations = self.env['jakh.audit.event'].sudo().search([('actor_id', '=', admin.id), ('operation', '=like', 'mcp.%')]).mapped('operation')
        for operation in ('mcp.list_designer_items', 'mcp.save_form_draft', 'mcp.describe_report_fields', 'mcp.save_report'):
            self.assertIn(operation, operations)

    def test_named_implementor_can_only_submit_the_assigned_form_for_review(self):
        if 'jakh.designer.design' not in self.env:
            self.skipTest('jakh_designer is not installed')
        owner = new_test_user(self.env, login='qa.mcp.setup.owner', groups='base.group_system,jakh_core.group_manager',
                              company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        _client, tokens, _code, _verifier = self.connect(scope='jakh.read jakh.drafts', drafts=True)
        token = tokens['access_token']
        grant = self.env['jakh.mcp.grant'].sudo()._jakh_from_access_token(token)
        scope = {'grant_id': grant.id, 'target_model': 'jakh.wbs',
                 'expires_at': fields.Datetime.now() + timedelta(hours=1)}
        Assignment = self.env['jakh.mcp.implementation']
        with self.assertRaises(AccessError):
            Assignment.with_user(self.engineer).create(scope)
        assignments = Assignment.with_user(owner)
        task = assignments.create(scope)
        stale = assignments.create(scope)
        revoked = assignments.create({**scope, 'target_model': 'project.project'})
        revoked.action_revoke()
        self.assertIn('submit_form_proposal', self.tool_names(token))
        self.assertNotIn('save_form_draft', self.tool_names(token))
        _client, other, _code, _verifier = self.connect(scope='jakh.read jakh.drafts', drafts=True)
        self.assertNotIn('submit_form_proposal', self.tool_names(other['access_token']))
        foreign_result, _details = self.tool(other['access_token'], 'list_form_assignments')
        self.assertTrue(foreign_result['isError'])
        result, current = self.tool(token, 'list_form_assignments')
        self.assertFalse(result['isError'], current)
        self.assertEqual({item['assignment_id'] for item in current['assignments']}, {task.id, stale.id})
        layout = {'schema': 1, 'tabs': [{'id': 'tab_site', 'label': 'Site details', 'sections': [
            {'id': 'section_site', 'label': 'Site', 'fields': [
                {'id': 'field_crew', 'label': 'Crew size', 'type': 'integer', 'visibility': 'internal'}]}]}]}
        result, _details = self.tool(token, 'submit_form_proposal', assignment_id=revoked.id, layout=layout)
        self.assertTrue(result['isError'])
        result, _details = self.tool(token, 'submit_form_proposal', assignment_id=task.id, layout={})
        self.assertTrue(result['isError'])
        for assignment in (task, task, stale):
            result, proposal = self.tool(token, 'submit_form_proposal', assignment_id=assignment.id, layout=layout)
            self.assertFalse(result['isError'], proposal)
            self.assertEqual(proposal['proposed_layout'], layout)
        with self.assertRaises(AccessError):
            task.with_user(self.engineer).action_stage()
        Design = self.env['jakh.designer.design'].with_user(owner)
        design = Design.search([('target_model', '=', 'jakh.wbs')], limit=1)
        self.assertEqual(design.version or 0, task.base_version)
        task.action_stage()
        task.action_stage()
        design = Design.search([('target_model', '=', 'jakh.wbs')], limit=1)
        self.assertEqual(design.draft_layout, layout)
        self.assertFalse(design.published_revision_id)
        self.assertFalse(self.env['ir.model.fields'].sudo().search_count(
            [('model', '=', 'jakh.wbs'), ('name', '=like', 'x_jakh_d%')]))
        with self.assertRaisesRegex(UserError, 'draft changed'):
            stale.action_stage()
        # Move the remaining synthetic assignment past its expiry.
        self.env.cr.execute('UPDATE jakh_mcp_implementation SET expires_at = %s WHERE id = %s',
                            [fields.Datetime.now() - timedelta(seconds=1), stale.id])
        stale.invalidate_recordset()
        self.assertNotIn('submit_form_proposal', self.tool_names(token))
        audit = self.env['jakh.audit.event'].sudo().search(
            [('resource_model', '=', Assignment._name), ('resource_id', '=', task.id)])
        actors = {row.operation: row.actor_id for row in audit}
        self.assertEqual(actors, {'mcp.implementation.assigned': owner,
                                  'mcp.implementation.submitted': self.engineer,
                                  'mcp.implementation.staged': owner})
