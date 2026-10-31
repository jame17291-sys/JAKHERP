"""Switch the browser session into a demonstration user and back, audited."""
from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from odoo.http.session import logout

from ..models.view_as import PORTAL_PERSONAS

SESSION_KEY = 'jakh_view_as'


def _switch(user):
    """Same session fields as a native login; the session id is rotated on save.

    The identity check belongs to the person who passed it: a persona never inherits the
    administrator's recent check, and the administrator never inherits the persona's.
    """
    session = request.session
    env = request.env(user=user.id)
    session.should_rotate = True
    session.pop('identity-check-last', None)
    session.update({
        'login': user.login, 'uid': user.id, 'context': dict(env['res.users'].context_get()),
        'session_token': env.user._compute_session_token(session.sid),
    })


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
            _switch(demo)
            request.session[SESSION_KEY] = {'origin_uid': origin.id, 'demo_uid': demo.id, 'lead': origin.jakh_demo_lead,
                                            'preset': env['jakh.view.as']._portal_labels()[code], 'preset_id': False,
                                            'portal_code': code}
            return {'ok': True, 'redirect': PORTAL_PERSONAS[code][1]}
        preset = env['jakh.access.preset'].sudo().search([('code', '=', code), ('available', '=', True)], limit=1)
        if not preset:
            raise UserError(env._('That designation is not available.'))
        demo = env['jakh.view.as']._demonstration_user(preset)
        env['jakh.audit.event']._append(env.company, 'view_as.start', demo, {'preset': preset.code})
        origin = env.user
        _switch(demo)
        request.session[SESSION_KEY] = {'origin_uid': origin.id, 'demo_uid': demo.id, 'lead': origin.jakh_demo_lead,
                                        'preset': preset.name, 'preset_id': preset.id}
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
        return {'ok': True}
