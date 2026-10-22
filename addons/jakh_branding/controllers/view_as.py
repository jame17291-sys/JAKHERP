"""Switch the browser session into a demonstration user and back, audited."""
from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from odoo.http.session import logout

SESSION_KEY = 'jakh_view_as'


def _switch(user):
    """Same session fields as a native login; the session id is rotated on save."""
    session = request.session
    env = request.env(user=user.id)
    session.should_rotate = True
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
        preset = env['jakh.access.preset'].search([('code', '=', code), ('available', '=', True)], limit=1)
        if not preset:
            raise UserError(env._('That designation is not available.'))
        demo = env['jakh.view.as']._demonstration_user(preset)
        env['jakh.audit.event']._append(env.company, 'view_as.start', demo, {'preset': preset.code})
        origin = env.user
        _switch(demo)
        request.session[SESSION_KEY] = {'origin_uid': origin.id, 'demo_uid': demo.id, 'preset': preset.name, 'preset_id': preset.id}
        return {'ok': True}

    @http.route('/jakh/view_as/return', type='jsonrpc', auth='user', readonly=False)
    def back(self):
        data = request.session.get(SESSION_KEY) or {}
        if not data or request.session.uid != data.get('demo_uid'):
            raise AccessError(request.env._('You are not viewing as another designation.'))
        request.session.pop(SESSION_KEY)
        origin = request.env['res.users'].sudo().browse(data['origin_uid']).exists()
        if not origin or not origin.active or not origin.has_group('base.group_system'):
            # Never hand a session back to an account that lost administration.
            logout(request.session, keep_db=True)
            return {'ok': False, 'logged_out': True}
        demo = request.env.user
        request.env['jakh.audit.event'].with_user(origin)._append(origin.company_id, 'view_as.return', demo, {})
        _switch(origin)
        return {'ok': True}
