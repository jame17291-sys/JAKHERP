"""Who may use AI connections on this system, signed client registrations and tokens.

Customer systems: while the subscription JAKH CRM last reported is active and inside its
paid-through date (POST /jakh/subscription). The demonstration database (demo accounts on):
leads whose demo access is valid. An administrator can switch AI connections off in
Settings. Nothing here is callable over RPC.

Client registrations (RFC 7591) are signed, not stored: the client ID carries the app's
name, redirect addresses and authentication method, with an HMAC from a per-database
secret. They survive the demonstration database's nightly reset, which keeps that secret.
"""
import base64
import hashlib
import hmac
import json
import re
import secrets
from urllib.parse import urlsplit

from odoo import fields

from odoo.addons.jakh_branding.models.demo_access import demo_accounts_on

DISABLED_PARAMETER = 'jakh_mcp.disabled'
SUBSCRIPTION_STATUS = 'jakh_mcp.subscription_status'
SUBSCRIPTION_VALID_UNTIL = 'jakh_mcp.subscription_valid_until'
SUBSCRIPTION_REPORTED_AT = 'jakh_mcp.subscription_reported_at'
REGISTRATION_SECRET = 'jakh_mcp.registration_secret'
# Set when an administrator keeps AI apps read-only on this system (Settings).
DRAFTS_DISABLED_PARAMETER = 'jakh_mcp.drafts_disabled'

SCOPE = 'jakh.read'
# Preparing drafts through the reviewed Excel import; only when the person allowed it.
DRAFTS_SCOPE = 'jakh.drafts'
SCOPES = (SCOPE, DRAFTS_SCOPE)
CLIENT_PREFIX = 'jakhmcp.'
ACCESS_PREFIX = 'jakhmcp_at_'
REFRESH_PREFIX = 'jakhmcp_rt_'
AUTH_METHODS = ('none', 'client_secret_post', 'client_secret_basic')
MAX_REDIRECTS = 5
MAX_REDIRECT_LENGTH = 500
MAX_NAME_LENGTH = 100
LOOPBACK = frozenset({'localhost', '127.0.0.1', '::1'})
# RFC 8252 private-use scheme: reverse domain name, for desktop apps.
PRIVATE_SCHEME = re.compile(r'[a-z][a-z0-9+\-]*(\.[a-z0-9+\-]+)+')


def access_state(env, user):
    """(allowed, reason) for this user on this database; reasons are stable codes."""
    if env['ir.config_parameter'].sudo().get_bool(DISABLED_PARAMETER):
        return False, 'disabled'
    return entitlement(env, user)


def entitlement(env, user):
    """(allowed, reason) without the AI connections switch: an internal user, on the demo a lead
    with valid demo access, elsewhere an active subscription. jakh_ai's AI review uses this too,
    so its own switch does not depend on the AI connections switch."""
    parameters = env['ir.config_parameter'].sudo()
    user = user.sudo()
    if not user.active or user.share or not user.has_group('base.group_user'):
        return False, 'not_internal'
    if demo_accounts_on(env):
        if user.jakh_demo_lead and user._jakh_demo_valid():
            return True, 'demo'
        return False, 'demo_access_required'
    until = subscription_valid_until(env)
    if parameters.get_str(SUBSCRIPTION_STATUS) == 'active' and until and until >= fields.Date.today():
        return True, 'subscription'
    return False, 'subscription_inactive'


def subscription_valid_until(env):
    value = env['ir.config_parameter'].sudo().get_str(SUBSCRIPTION_VALID_UNTIL)
    try:
        return fields.Date.to_date(value) if value else None
    except ValueError:
        return None


def refusal(env, reason):
    """The sentence shown to the person (consent page) or to the AI app (tool result)."""
    return {
        'disabled': env._('AI connections are switched off for this system. An administrator can switch them on in Settings.'),
        'not_internal': env._('AI connections are for internal users of this system.'),
        'demo_access_required': env._('On the demo, AI connections are for leads with valid demo access. Ask JAKH for a demo account.'),
        'subscription_inactive': env._('AI connections need an active JAKH subscription for this system. Contact JAKH.'),
    }.get(reason, env._('AI connections are not available.'))


def public_base(httprequest):
    """https://host as the person and the AI app see it (the gateway terminates TLS)."""
    base = httprequest.host_url.rstrip('/')
    if base.startswith('http://') and httprequest.headers.get('X-Forwarded-Proto') == 'https':
        base = 'https://' + base[len('http://'):]
    return base


def mcp_url(httprequest):
    return public_base(httprequest) + '/jakh/mcp'


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def new_token(prefix=''):
    return prefix + secrets.token_urlsafe(32)


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def _unb64(text):
    return base64.urlsafe_b64decode(text + '=' * (-len(text) % 4))


def _secret(env):
    parameters = env['ir.config_parameter'].sudo()
    value = parameters.get_str(REGISTRATION_SECRET)
    if len(value or '') != 64:
        value = secrets.token_hex(32)
        parameters.set_str(REGISTRATION_SECRET, value)
    return bytes.fromhex(value)


def _mac(env, message):
    return _b64(hmac.new(_secret(env), message.encode(), hashlib.sha256).digest())


def valid_redirect(uri):
    if not isinstance(uri, str) or not uri or len(uri) > MAX_REDIRECT_LENGTH or any(c in uri for c in ' \t\r\n#\\'):
        return False
    try:
        parts = urlsplit(uri)
        parts.port  # noqa: B018 - raises on a malformed port
    except ValueError:
        return False
    if parts.username or parts.password:
        return False
    if parts.scheme == 'https':
        return bool(parts.hostname)
    if parts.scheme == 'http':
        return parts.hostname in LOOPBACK
    return bool(PRIVATE_SCHEME.fullmatch(parts.scheme)) and bool(parts.netloc or parts.path)


def redirect_matches(registered, presented):
    """Exact match; for loopback addresses any port (RFC 8252 section 7.3)."""
    if presented in registered:
        return True
    try:
        given = urlsplit(presented)
        if given.scheme != 'http' or given.hostname not in LOOPBACK:
            return False
        return any((item.scheme, item.hostname, item.path, item.query) == (given.scheme, given.hostname, given.path, given.query)
                   for item in map(urlsplit, registered))
    except ValueError:
        return False


def sign_client(env, name, redirect_uris, auth_method):
    payload = _b64(json.dumps({'n': name, 'r': redirect_uris, 'm': auth_method, 't': int(fields.Datetime.now().timestamp())},
                              separators=(',', ':'), ensure_ascii=False).encode())
    return CLIENT_PREFIX + payload + '.' + _mac(env, 'client:' + payload)


def read_client(env, client_id):
    """{'name', 'redirect_uris', 'auth_method'} for a client ID this database signed, else None."""
    if not isinstance(client_id, str) or not client_id.startswith(CLIENT_PREFIX) or len(client_id) > 8192:
        return None
    payload, _dot, mac = client_id[len(CLIENT_PREFIX):].rpartition('.')
    if not payload or not hmac.compare_digest(mac, _mac(env, 'client:' + payload)):
        return None
    try:
        data = json.loads(_unb64(payload))
    except ValueError:
        return None
    return {'name': data['n'], 'redirect_uris': data['r'], 'auth_method': data['m']}


def client_secret(env, client_id):
    return _mac(env, 'secret:' + client_id)


def pkce_matches(verifier, challenge):
    if not isinstance(verifier, str) or not re.fullmatch(r'[A-Za-z0-9\-._~]{43,128}', verifier):
        return False
    return hmac.compare_digest(_b64(hashlib.sha256(verifier.encode()).digest()), challenge or '')
