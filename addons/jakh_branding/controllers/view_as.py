"""Switch the browser session into a demonstration user and back, audited."""
from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from odoo.http.session import logout

from ..models.view_as import PORTAL_PERSONAS

SESSION_KEY = 'jakh_view_as'
# The web client keeps the selected companies in this cookie (web/static/src/core/user.js).
COMPANIES_COOKIE = 'cids'
COOKIE_AGE = 365 * 24 * 60 * 60


def _switch(user):
    """Same session fields as a native login; the session id is rotated on save.

    The identity check belongs to the person who passed it: a persona never inherits the
    administrator's recent check, and the administrator never inherits the persona's. Nor are the
    portal home's cached card counts kept (18 November 2026): they belonged to the previous account,
    so a persona saw another's cards and missed its own.
    """
    session = request.session
    env = request.env(user=user.id)
    session.should_rotate = True
    session.pop('identity-check-last', None)
    session.pop('portal_counters', None)
    session.update({
        'login': user.login, 'uid': user.id, 'context': dict(env['res.users'].context_get()),
        'session_token': env.user._compute_session_token(session.sid),
    })


def _open_companies(value):
    """The web client opens on these companies: the account's own default company when switching in (where
    its demonstration data is, whatever company the administrator had selected), the administrator's own
    selection when coming back."""
    if value:
        request.future_response.set_cookie(COMPANIES_COOKIE, value, max_age=COOKIE_AGE, path='/', samesite='Lax')
    else:
        request.future_response.set_cookie(COMPANIES_COOKIE, '', max_age=0, path='/')


class ViewAsController(http.Controller):

    @http.route('/jakh/view_as/start', type='jsonrpc', auth='user', readonly=False)
    def start(self, code):
        env = request.env
        if not env['jakh.view.as']._allowed():
            raise AccessError(env._('View as is available to administrators on demonstration databases only.'))
        if request.session.get(SESSION_KEY):
            raise UserError(env._('Return to your own account before viewing as another designation.'))
        if code in PORTAL_PERSONAS:
            demo = env['jakh.view.as']._portal_demonstration_user(code)
            env['jakh.audit.event']._append(env.company, 'view_as.start', demo, {'portal': code})
            origin = env.user
            origin_companies = request.cookies.get(COMPANIES_COOKIE)
            _switch(demo)
            request.session[SESSION_KEY] = {'origin_uid': origin.id, 'demo_uid': demo.id, 'lead': origin.jakh_demo_lead,
                                            'preset': env['jakh.view.as']._portal_labels()[code], 'preset_id': False,
                                            'portal_code': code, 'origin_companies': origin_companies}
            _open_companies(str(demo.company_id.id))
            return {'ok': True, 'redirect': PORTAL_PERSONAS[code][1]}
        preset = env['jakh.access.preset'].sudo().search([('code', '=', code), ('available', '=', True)], limit=1)
        if not preset:
            raise UserError(env._('That designation is not available.'))
        demo = env['jakh.view.as']._demonstration_user(preset)
        env['jakh.audit.event']._append(env.company, 'view_as.start', demo, {'preset': preset.code})
        origin = env.user
        origin_companies = request.cookies.get(COMPANIES_COOKIE)
        _switch(demo)
        request.session[SESSION_KEY] = {'origin_uid': origin.id, 'demo_uid': demo.id, 'lead': origin.jakh_demo_lead,
                                        'preset': preset.name, 'preset_id': preset.id, 'origin_companies': origin_companies}
        _open_companies(str(demo.company_id.id))
        return {'ok': True}

    @http.route('/jakh/view_as/return', type='jsonrpc', auth='user', readonly=False)
    def back(self):
        return self._return()

    @http.route('/jakh/view_as/return/portal', type='http', auth='user', methods=['POST'], readonly=False)
    def back_from_portal(self, **kw):
        """The portal pages have no web client; their banner posts here."""
        result = self._return()
        return request.redirect('/odoo' if result.get('ok') else '/web/login')

    def _return(self):
        data = request.session.get(SESSION_KEY) or {}
        if not data or request.session.uid != data.get('demo_uid'):
            raise AccessError(request.env._('You are not viewing as another designation.'))
        request.session.pop(SESSION_KEY)
        origin = request.env['res.users'].sudo().browse(data['origin_uid']).exists()
        allowed = origin and origin.active and (origin.has_group('base.group_system')
                                                or (origin.jakh_demo_lead and origin._jakh_demo_valid()))
        if not allowed:
            # Never hand a session back to an account that lost administration or whose demo access ended.
            logout(request.session, keep_db=True)
            return {'ok': False, 'logged_out': True}
        demo = request.env.user
        request.env['jakh.audit.event'].with_user(origin)._append(origin.company_id, 'view_as.return', demo, {})
        _switch(origin)
        _open_companies(data.get('origin_companies'))
        return {'ok': True}
