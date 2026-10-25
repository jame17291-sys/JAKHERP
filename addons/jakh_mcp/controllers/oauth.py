"""OAuth 2.1 for AI apps, as the MCP authorization specification asks.

Discovery: protected resource metadata (RFC 9728) and authorization server metadata
(RFC 8414). Apps register themselves (RFC 7591, signed client IDs, nothing stored), send
the person to the consent page, which needs a normal JAKH ERP sign-in, and exchange the
code with PKCE (S256 only). Tokens are bound to this system's /jakh/mcp address. Every
answer is no-store; nothing here logs a request body or a token.

Scopes: jakh.read always; jakh.drafts (prepare drafts through the reviewed Excel import) only
when the app asks for it, the system allows it and the person leaves it ticked on the consent page.
"""
import base64
import binascii
import json
from urllib.parse import unquote, urlencode, urlsplit

from odoo import SUPERUSER_ID, fields, http
from odoo.http import request

from ..access import (AUTH_METHODS, DRAFTS_DISABLED_PARAMETER, DRAFTS_SCOPE, MAX_NAME_LENGTH, MAX_REDIRECTS, SCOPES,
                      access_state, client_secret,
                      mcp_url, pkce_matches, public_base, read_client, redirect_matches, refusal,
                      sign_client, valid_redirect)
from ..models.grant import OAuthError

MAX_FORM = 16384
NO_STORE = [('Cache-Control', 'no-store'), ('Pragma', 'no-cache'), ('X-Robots-Tag', 'noindex, nofollow')]


def _json(payload, status=200, headers=()):
    return request.make_json_response(payload, status=status, headers=NO_STORE + list(headers))


def _error(code, description='', status=400):
    payload = {'error': code}
    if description:
        payload['error_description'] = description
    return _json(payload, status=status)


def _sudo_env():
    return request.env(user=SUPERUSER_ID)


def _drafts_offered(env, params):
    """The app asked to prepare drafts and this system allows AI apps to."""
    return (DRAFTS_SCOPE in (params.get('scope') or '').split()
            and not env['ir.config_parameter'].sudo().get_bool(DRAFTS_DISABLED_PARAMETER))


def _resource_ok(resource):
    return not resource or resource.rstrip('/') == mcp_url(request.httprequest)


def _client_from_request(env, form):
    """(client_id, client) for the token and revocation endpoints, or raise invalid_client."""
    client_id, secret = form.get('client_id'), form.get('client_secret')
    authorization = request.httprequest.headers.get('Authorization', '')
    if authorization.startswith('Basic '):
        try:
            name, _colon, password = base64.b64decode(authorization[6:], validate=True).decode().partition(':')
        except (binascii.Error, UnicodeDecodeError) as error:
            raise OAuthError('invalid_client') from error
        if client_id and client_id != unquote(name):
            raise OAuthError('invalid_client')
        client_id, secret = unquote(name), unquote(password)
    client = read_client(env, client_id)
    if not client:
        raise OAuthError('invalid_client')
    if client['auth_method'] != 'none' and secret != client_secret(env, client_id):
        raise OAuthError('invalid_client')
    return client_id, client


class JakhMcpOAuth(http.Controller):

    # ------------------------------------------------------------------ discovery

    @http.route(['/.well-known/oauth-protected-resource', '/.well-known/oauth-protected-resource/jakh/mcp'],
                type='http', auth='none', methods=['GET'], csrf=False, save_session=False, cors='*', readonly=True)
    def protected_resource(self, **_kwargs):
        base = public_base(request.httprequest)
        return _json({'resource': base + '/jakh/mcp', 'authorization_servers': [base], 'scopes_supported': list(SCOPES),
                      'bearer_methods_supported': ['header'], 'resource_name': 'JAKH ERP',
                      'resource_documentation': 'https://jakh.net/en/'})

    @http.route(['/.well-known/oauth-authorization-server'], type='http', auth='none', methods=['GET'],
                csrf=False, save_session=False, cors='*', readonly=True)
    def authorization_server(self, **_kwargs):
        base = public_base(request.httprequest)
        return _json({
            'issuer': base, 'authorization_endpoint': base + '/jakh/oauth/authorize',
            'token_endpoint': base + '/jakh/oauth/token', 'registration_endpoint': base + '/jakh/oauth/register',
            'revocation_endpoint': base + '/jakh/oauth/revoke', 'scopes_supported': list(SCOPES),
            'response_types_supported': ['code'], 'response_modes_supported': ['query'],
            'grant_types_supported': ['authorization_code', 'refresh_token'],
            'code_challenge_methods_supported': ['S256'],
            'token_endpoint_auth_methods_supported': list(AUTH_METHODS),
            'revocation_endpoint_auth_methods_supported': list(AUTH_METHODS),
            'authorization_response_iss_parameter_supported': True})

    # ------------------------------------------------------------------ registration

    @http.route('/jakh/oauth/register', type='http', auth='none', methods=['POST'], csrf=False, save_session=False,
                cors='*', max_content_length=MAX_FORM, readonly=False)
    def register(self, **_kwargs):
        try:
            data = json.loads(request.httprequest.get_data(cache=False) or b'null')
        except (UnicodeDecodeError, ValueError):
            return _error('invalid_client_metadata', 'The body must be JSON.')
        if not isinstance(data, dict):
            return _error('invalid_client_metadata', 'The body must be a JSON object.')
        uris = data.get('redirect_uris')
        if (not isinstance(uris, list) or not 1 <= len(uris) <= MAX_REDIRECTS or len(set(uris)) != len(uris)
                or not all(valid_redirect(uri) for uri in uris)):
            return _error('invalid_redirect_uri', 'Use 1 to 5 https, loopback http or private-use redirect addresses.')
        name = data.get('client_name') or urlsplit(uris[0]).hostname or urlsplit(uris[0]).scheme
        if not isinstance(name, str) or not name.strip():
            return _error('invalid_client_metadata', 'client_name must be text.')
        name = ' '.join(name.split())[:MAX_NAME_LENGTH]
        method = data.get('token_endpoint_auth_method') or 'none'
        if method not in AUTH_METHODS:
            return _error('invalid_client_metadata', 'Supported token_endpoint_auth_method: ' + ', '.join(AUTH_METHODS))
        grant_types = data.get('grant_types') or ['authorization_code', 'refresh_token']
        response_types = data.get('response_types') or ['code']
        if (not isinstance(grant_types, list) or set(grant_types) - {'authorization_code', 'refresh_token'}
                or 'authorization_code' not in grant_types or response_types != ['code']):
            return _error('invalid_client_metadata', 'Only the authorization code flow with refresh tokens is supported.')
        env = _sudo_env()
        client_id = sign_client(env, name, uris, method)
        answer = {'client_id': client_id, 'client_id_issued_at': int(fields.Datetime.now().timestamp()), 'client_name': name,
                  'redirect_uris': uris, 'grant_types': grant_types, 'response_types': ['code'],
                  'token_endpoint_auth_method': method, 'scope': ' '.join(SCOPES)}
        if method != 'none':
            answer.update(client_secret=client_secret(env, client_id), client_secret_expires_at=0)
        return _json(answer, status=201)

    # ------------------------------------------------------------------ consent

    def _authorization_request(self, params):
        """(client, error page values): the app and its redirect must be valid before any redirect."""
        env = request.env
        client = read_client(env(user=SUPERUSER_ID), params.get('client_id'))
        redirect_uri = params.get('redirect_uri')
        if not client or not isinstance(redirect_uri, str) or not redirect_matches(client['redirect_uris'], redirect_uri):
            return None, env._('This AI app is not registered with this system, or its return address does not match. Connect again from the app.')
        if params.get('response_type') != 'code':
            return client, 'unsupported_response_type'
        if params.get('code_challenge_method') != 'S256' or not 43 <= len(params.get('code_challenge') or '') <= 128:
            return client, 'invalid_request'
        if not _resource_ok(params.get('resource')):
            return client, 'invalid_target'
        if params.get('scope') and set(params['scope'].split()) - set(SCOPES):
            return client, 'invalid_scope'
        return client, None

    def _back_to_app(self, params, **query):
        query = {key: value for key, value in dict(query, state=params.get('state'),
                                                   iss=public_base(request.httprequest)).items() if value}
        uri = params['redirect_uri']
        return request.redirect(uri + ('&' if urlsplit(uri).query else '?') + urlencode(query), code=303, local=False)

    def _page(self, **values):
        response = request.render('jakh_mcp.consent', dict(values, disable_footer=True, title=request.env._('Connect an AI app')))
        response.headers.update(dict(NO_STORE))
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Content-Security-Policy'] = "frame-ancestors 'none'"
        return response

    @http.route('/jakh/oauth/authorize', type='http', auth='user', methods=['GET'], save_session=True)
    def authorize(self, **params):
        client, problem = self._authorization_request(params)
        if client is None:
            return self._page(error=problem)
        if problem:
            return self._back_to_app(params, error=problem)
        allowed, reason = access_state(request.env, request.env.user)
        fields_ = {key: params.get(key) or '' for key in (
            'client_id', 'redirect_uri', 'state', 'code_challenge', 'code_challenge_method', 'resource', 'scope', 'response_type')}
        return self._page(client_name=client['name'], user_name=request.env.user.name, blocked=None if allowed else refusal(request.env, reason),
                          drafts_offered=_drafts_offered(request.env, params),
                          redirect_host=urlsplit(params['redirect_uri']).netloc or urlsplit(params['redirect_uri']).scheme,
                          params=fields_)

    @http.route('/jakh/oauth/authorize', type='http', auth='user', methods=['POST'], save_session=True)
    def authorize_decision(self, **params):
        client, problem = self._authorization_request(params)
        if client is None:
            return self._page(error=problem)
        if problem:
            return self._back_to_app(params, error=problem)
        allowed, reason = access_state(request.env, request.env.user)
        if params.get('decision') != 'allow' or not allowed:
            return self._back_to_app(params, error='access_denied', error_description=None if allowed else reason)
        access = 'drafts' if _drafts_offered(request.env, params) and params.get('drafts') == '1' else 'read'
        _grant, code = request.env['jakh.mcp.grant']._jakh_authorize(
            request.env.user, params['client_id'], client, params['redirect_uri'], params['code_challenge'],
            mcp_url(request.httprequest), access=access)
        return self._back_to_app(params, code=code)

    # ------------------------------------------------------------------ tokens

    @http.route('/jakh/oauth/token', type='http', auth='none', methods=['POST'], csrf=False, save_session=False,
                cors='*', max_content_length=MAX_FORM, readonly=False)
    def token(self, **_kwargs):
        env = _sudo_env()
        form = request.httprequest.form
        try:
            client_id, _client = _client_from_request(env, form)
            if not _resource_ok(form.get('resource')):
                raise OAuthError('invalid_target')
            Grants = env['jakh.mcp.grant']
            if form.get('grant_type') == 'authorization_code':
                tokens = Grants._jakh_exchange_code(client_id, form.get('code'), form.get('redirect_uri'),
                                                    form.get('code_verifier'), pkce_matches)
            elif form.get('grant_type') == 'refresh_token':
                tokens = Grants._jakh_refresh(client_id, form.get('refresh_token'))
            else:
                raise OAuthError('unsupported_grant_type')
        except OAuthError as error:
            status = 401 if error.code == 'invalid_client' else 400
            headers = [('WWW-Authenticate', 'Basic realm="jakh-mcp"')] if status == 401 else []
            payload = {'error': error.code}
            if error.code == 'invalid_grant' and error.description in ('disabled', 'not_internal', 'demo_access_required',
                                                                       'subscription_inactive'):
                payload['error_description'] = refusal(env, error.description)
            return _json(payload, status=status, headers=headers)
        return _json(tokens)

    @http.route('/jakh/oauth/revoke', type='http', auth='none', methods=['POST'], csrf=False, save_session=False,
                cors='*', max_content_length=MAX_FORM, readonly=False)
    def revoke(self, **_kwargs):
        env = _sudo_env()
        try:
            client_id, _client = _client_from_request(env, request.httprequest.form)
        except OAuthError:
            return _error('invalid_client', status=401)
        env['jakh.mcp.grant']._jakh_revoke_token(client_id, request.httprequest.form.get('token'))
        return _json({})
