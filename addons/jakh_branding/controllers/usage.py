"""Subscription usage for JAKH's own CRM: how many people can sign in to this system.

The CRM asks once a day with a per-system key; only the key's SHA-256 is stored here
(set with deploy/release/tenant.py usage-key). The answer is two counts and a time,
never names or addresses."""
import hashlib
import hmac
from datetime import timedelta

from odoo import SUPERUSER_ID, fields, http
from odoo.http import request

USAGE_KEY_PARAMETER = 'jakh.usage_key_sha256'


def _json(status, payload):
    return request.make_json_response(payload, status=status, headers=[
        ('Cache-Control', 'no-store'), ('X-Robots-Tag', 'noindex, nofollow')])


class JakhUsage(http.Controller):

    @http.route('/jakh/usage', type='http', auth='none', methods=['GET'], csrf=False, readonly=True, save_session=False)
    def usage(self, **_kwargs):
        env = request.env(user=SUPERUSER_ID)
        expected = (env['ir.config_parameter'].sudo().get_str(USAGE_KEY_PARAMETER) or '').strip().lower()
        authorization = request.httprequest.headers.get('Authorization', '')
        presented = authorization[7:] if authorization.startswith('Bearer ') else ''
        if len(expected) != 64 or not 32 <= len(presented) <= 512:
            return _json(401, {'ok': False})
        if not hmac.compare_digest(hashlib.sha256(presented.encode()).hexdigest(), expected):
            return _json(401, {'ok': False})
        # Internal (non-portal) accounts that can sign in; the hidden system account is not a user.
        root = env.ref('base.user_root', raise_if_not_found=False)
        domain = [('share', '=', False), ('active', '=', True)] + ([('id', '!=', root.id)] if root else [])
        Users = env['res.users'].with_context(active_test=True)
        since = fields.Datetime.now() - timedelta(days=30)
        recent = Users.search(domain).filtered(lambda user: user.login_date and user.login_date >= since)
        return _json(200, {'ok': True, 'internal_users': Users.search_count(domain), 'active_30_days': len(recent),
                           'at': fields.Datetime.now().strftime('%Y-%m-%dT%H:%M:%SZ')})
