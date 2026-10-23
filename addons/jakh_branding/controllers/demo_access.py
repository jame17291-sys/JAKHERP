"""Leads' demo accounts, managed by JAKH CRM (models/demo_access.py).

POST /jakh/demo-access with "Authorization: Bearer <key>" and a JSON body of at most 8 KiB.
Only the key's SHA-256 is stored here (deploy/release/tenant.py --tenant demo demo-access-key).
404 unless this database gives demo accounts; 401 without the right key; 400, 409 or 413 with
an error code for a request it refuses. Actions:
  {"action": "grant", "email", "name", "days", "lang"?}  -> {"ok", "login", "password", "expires_at"}
  {"action": "extend", "email", "days"}                  -> {"ok", "expires_at"}
  {"action": "revoke", "email"}                          -> {"ok"}
  {"action": "status", "emails": [at most 200]}          -> {"ok", "users": [{"email", "active", "expires_at", "last_login_at"}]}
The password is only in the grant answer; nothing here logs a request body.
"""
import hashlib
import hmac
import json

from odoo import SUPERUSER_ID, http
from odoo.http import request

from ..models.demo_access import KEY_PARAMETER, DemoAccessError, demo_accounts_on

MAX_BODY = 8192
ACTIONS = {'grant': ('email', 'name', 'days', 'lang'), 'extend': ('email', 'days'), 'revoke': ('email',), 'status': ('emails',)}
REQUIRED = {'grant': ('email', 'name', 'days'), 'extend': ('email', 'days'), 'revoke': ('email',), 'status': ('emails',)}


def _json(status, payload):
    return request.make_json_response(payload, status=status, headers=[
        ('Cache-Control', 'no-store'), ('X-Robots-Tag', 'noindex, nofollow')])


class JakhDemoAccess(http.Controller):

    @http.route('/jakh/demo-access', type='http', auth='none', methods=['POST'], csrf=False, readonly=False, save_session=False)
    def demo_access(self, **_kwargs):
        env = request.env(user=SUPERUSER_ID)
        if not demo_accounts_on(env):
            return _json(404, {'ok': False})
        expected = (env['ir.config_parameter'].sudo().get_str(KEY_PARAMETER) or '').strip().lower()
        authorization = request.httprequest.headers.get('Authorization', '')
        presented = authorization[7:] if authorization.startswith('Bearer ') else ''
        if (len(expected) != 64 or not 32 <= len(presented) <= 512
                or not hmac.compare_digest(hashlib.sha256(presented.encode()).hexdigest(), expected)):
            return _json(401, {'ok': False})
        if (request.httprequest.content_length or 0) > MAX_BODY:
            return _json(413, {'ok': False, 'error': 'too_large'})
        body = request.httprequest.get_data(cache=False)
        if len(body) > MAX_BODY:
            return _json(413, {'ok': False, 'error': 'too_large'})
        try:
            data = json.loads(body)
        except (UnicodeDecodeError, ValueError):
            return _json(400, {'ok': False, 'error': 'invalid_json'})
        action = data.get('action') if isinstance(data, dict) else None
        if action not in ACTIONS or set(data) - {'action', *ACTIONS[action]} or any(key not in data for key in REQUIRED[action]):
            return _json(400, {'ok': False, 'error': 'invalid_request'})
        arguments = {key: data[key] for key in ACTIONS[action] if key in data}
        try:
            answer = getattr(env['jakh.demo.access'], '_' + action)(**arguments)
        except DemoAccessError as error:   # raised before anything is written
            return _json(error.status, {'ok': False, 'error': error.code})
        # Finish the dependent computations here, as the superuser: the request's own
        # environment has no user (the CRM has no session), and fields computed from the
        # user's account need one.
        env.flush_all()
        return _json(200, answer)
