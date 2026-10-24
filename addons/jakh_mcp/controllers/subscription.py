"""The subscription state JAKH CRM reports for this system; AI connections follow it.

POST /jakh/subscription with "Authorization: Bearer <key>": the same per-system key as
GET /jakh/usage (only its SHA-256 is stored here; deploy/release/tenant.py usage-key).
Body: {"status": "active" | "inactive", "valid_until": "YYYY-MM-DD"} (valid_until is the
last day AI connections may work without a newer report, at most 400 days ahead; required
when active). Answers {"ok", "mcp": "open" | "closed", "valid_until"}; 401 without the
right key, 400 for a body it refuses. Nothing else in the ERP changes with this state.
"""
import hashlib
import hmac
import json
from datetime import timedelta

from odoo import SUPERUSER_ID, fields, http
from odoo.http import request

from odoo.addons.jakh_branding.controllers.usage import USAGE_KEY_PARAMETER

from ..access import SUBSCRIPTION_REPORTED_AT, SUBSCRIPTION_STATUS, SUBSCRIPTION_VALID_UNTIL, subscription_valid_until

MAX_BODY = 2048
MAX_AHEAD = timedelta(days=400)


def _json(status, payload):
    return request.make_json_response(payload, status=status, headers=[
        ('Cache-Control', 'no-store'), ('X-Robots-Tag', 'noindex, nofollow')])


class JakhSubscription(http.Controller):

    @http.route('/jakh/subscription', type='http', auth='none', methods=['POST'], csrf=False, save_session=False,
                max_content_length=MAX_BODY, readonly=False)
    def subscription(self, **_kwargs):
        env = request.env(user=SUPERUSER_ID)
        parameters = env['ir.config_parameter'].sudo()
        expected = (parameters.get_str(USAGE_KEY_PARAMETER) or '').strip().lower()
        authorization = request.httprequest.headers.get('Authorization', '')
        presented = authorization[7:] if authorization.startswith('Bearer ') else ''
        if (len(expected) != 64 or not 32 <= len(presented) <= 512
                or not hmac.compare_digest(hashlib.sha256(presented.encode()).hexdigest(), expected)):
            return _json(401, {'ok': False})
        try:
            data = json.loads(request.httprequest.get_data(cache=False))
        except (UnicodeDecodeError, ValueError):
            return _json(400, {'ok': False, 'error': 'invalid_json'})
        if not isinstance(data, dict) or set(data) - {'status', 'valid_until'} or data.get('status') not in ('active', 'inactive'):
            return _json(400, {'ok': False, 'error': 'invalid_request'})
        until = None
        if data.get('valid_until') is not None:
            try:
                until = fields.Date.to_date(data['valid_until']) if isinstance(data['valid_until'], str) else None
            except ValueError:
                until = None
            if not until or until > fields.Date.today() + MAX_AHEAD:
                return _json(400, {'ok': False, 'error': 'invalid_valid_until'})
        if data['status'] == 'active' and not until:
            return _json(400, {'ok': False, 'error': 'valid_until_required'})
        previous = (parameters.get_str(SUBSCRIPTION_STATUS), parameters.get_str(SUBSCRIPTION_VALID_UNTIL))
        parameters.set_str(SUBSCRIPTION_STATUS, data['status'])
        parameters.set_str(SUBSCRIPTION_VALID_UNTIL, fields.Date.to_string(until) if until else '')
        parameters.set_str(SUBSCRIPTION_REPORTED_AT, fields.Datetime.to_string(fields.Datetime.now()))
        current = (data['status'], fields.Date.to_string(until) if until else '')
        if current != previous:
            env['jakh.audit.event']._append(env.company, 'mcp.subscription', env['ir.model']._get('jakh.mcp.grant'),
                                            {'status': current[0], 'valid_until': current[1] or None})
        until = subscription_valid_until(env)
        open_ = data['status'] == 'active' and bool(until) and until >= fields.Date.today()
        return _json(200, {'ok': True, 'mcp': 'open' if open_ else 'closed',
                           'valid_until': fields.Date.to_string(until) if until else None})
