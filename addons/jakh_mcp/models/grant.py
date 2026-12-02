"""One AI connection: a person allowed an AI app to read JAKH ERP as them (and, if they
allowed that too, to prepare drafts through the reviewed Excel import).

A row starts pending with a ten-minute authorization code, becomes connected when the app
exchanges the code (PKCE), and holds only SHA-256 hashes of its current access token (one
hour) and refresh token (30 days, replaced at every use). Disconnecting ends both at once.
People see and disconnect their own connections; administrators see every connection.
Rows are written only by the OAuth endpoints below, never through the ORM by a person.
"""
from datetime import timedelta
from urllib.parse import urlsplit

from odoo import _, api, fields, models
from odoo.exceptions import AccessError

from ..access import ACCESS_PREFIX, DRAFTS_SCOPE, REFRESH_PREFIX, SCOPE, access_state, digest, new_token

CODE_LIFETIME = timedelta(minutes=10)
ACCESS_LIFETIME = timedelta(hours=1)
REFRESH_LIFETIME = timedelta(days=30)
KEEP_ENDED = timedelta(days=90)


class OAuthError(Exception):
    """An OAuth error code (RFC 6749 section 5.2); raised before anything is written."""

    def __init__(self, code, description=''):
        super().__init__(code)
        self.code = code
        self.description = description


class McpGrant(models.Model):
    _name = 'jakh.mcp.grant'
    _description = 'AI connection'
    _rec_name = 'client_name'
    _rec_names_search = ['user_id.name', 'client_name']
    _order = 'last_used_at desc, id desc'

    user_id = fields.Many2one('res.users', string='User', required=True, readonly=True, index=True, ondelete='cascade')
    client_name = fields.Char(string='AI app', required=True, readonly=True,
                              help='The name the app gave itself when it registered.')
    redirect_host = fields.Char(string='Returns to', readonly=True)
    access = fields.Selection([('read', 'Read only'), ('drafts', 'Read and prepare drafts')], string='Access',
                              required=True, readonly=True, default='read')
    state = fields.Selection([('pending', 'Waiting for the app'), ('active', 'Connected'), ('ended', 'Disconnected')],
                             required=True, readonly=True, default='pending', string='Status')
    connected_at = fields.Datetime(readonly=True)
    last_used_at = fields.Datetime(string='Last used', readonly=True)
    ended_at = fields.Datetime(string='Disconnected on', readonly=True)
    client_ref = fields.Char(readonly=True, groups='base.group_system')
    redirect_uri = fields.Char(readonly=True, groups='base.group_system')
    resource = fields.Char(readonly=True, groups='base.group_system')
    code_hash = fields.Char(readonly=True, index=True, groups='base.group_system')
    code_challenge = fields.Char(readonly=True, groups='base.group_system')
    code_expires_at = fields.Datetime(readonly=True, groups='base.group_system')
    access_hash = fields.Char(readonly=True, index=True, groups='base.group_system')
    access_expires_at = fields.Datetime(readonly=True, groups='base.group_system')
    refresh_hash = fields.Char(readonly=True, index=True, groups='base.group_system')
    refresh_expires_at = fields.Datetime(readonly=True, groups='base.group_system')

    @api.depends('user_id.name', 'client_name', 'connected_at')
    def _compute_display_name(self):
        for grant in self:
            grant.display_name = ' · '.join(filter(None, (grant.user_id.name, grant.client_name,
                                                          fields.Datetime.to_string(grant.connected_at))))

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(_('AI connections are made by signing in from the AI app.'))

    def write(self, vals):
        raise AccessError(_('AI connections cannot be edited. Disconnect it and connect again.'))

    # ------------------------------------------------------------------ OAuth steps (superuser)

    @api.model
    def _jakh_authorize(self, user, client_id, client, redirect_uri, challenge, resource, access='read'):
        """Record the person's consent; return the one-time authorization code."""
        code = new_token()
        grant = super(McpGrant, self.sudo()).create({
            'user_id': user.id, 'client_name': client['name'], 'client_ref': client_id,
            'redirect_host': urlsplit(redirect_uri).netloc or urlsplit(redirect_uri).scheme,
            'redirect_uri': redirect_uri, 'resource': resource, 'code_hash': digest(code),
            'code_challenge': challenge, 'code_expires_at': fields.Datetime.now() + CODE_LIFETIME,
            'access': 'drafts' if access == 'drafts' else 'read'})
        return grant, code

    def _jakh_tokens(self):
        """New access and refresh tokens for this connection; the previous ones stop working."""
        self.ensure_one()
        access, refresh, now = new_token(ACCESS_PREFIX), new_token(REFRESH_PREFIX), fields.Datetime.now()
        super(McpGrant, self.sudo()).write({
            'state': 'active', 'connected_at': self.sudo().connected_at or now, 'last_used_at': now,
            'code_hash': False, 'code_challenge': False, 'code_expires_at': False,
            'access_hash': digest(access), 'access_expires_at': now + ACCESS_LIFETIME,
            'refresh_hash': digest(refresh), 'refresh_expires_at': now + REFRESH_LIFETIME})
        return {'access_token': access, 'token_type': 'Bearer', 'expires_in': int(ACCESS_LIFETIME.total_seconds()),
                'refresh_token': refresh, 'scope': self._jakh_scope()}

    def _jakh_scope(self):
        self.ensure_one()
        return SCOPE + (' ' + DRAFTS_SCOPE if self.sudo().access == 'drafts' else '')

    def _jakh_can_draft(self):
        return bool(self) and self.sudo().access == 'drafts'

    def _jakh_check_user(self):
        allowed, reason = access_state(self.env, self.user_id)
        if not allowed:
            raise OAuthError('invalid_grant', reason)

    @api.model
    def _jakh_exchange_code(self, client_id, code, redirect_uri, verifier, pkce_matches):
        Grants = self.sudo()
        grant = Grants.search([('code_hash', '=', digest(code or '')), ('state', '=', 'pending')], limit=1)
        if not grant or grant.code_expires_at <= fields.Datetime.now():
            raise OAuthError('invalid_grant', 'code')
        self.env.cr.execute('SELECT id FROM jakh_mcp_grant WHERE id = %s FOR UPDATE', [grant.id])
        grant.invalidate_recordset()
        if grant.state != 'pending' or grant.client_ref != client_id or grant.redirect_uri != redirect_uri:
            raise OAuthError('invalid_grant', 'code')
        if not pkce_matches(verifier, grant.code_challenge):
            raise OAuthError('invalid_grant', 'code_verifier')
        grant._jakh_check_user()
        tokens = grant._jakh_tokens()
        self.env['jakh.audit.event'].with_user(grant.user_id)._append(
            grant.user_id.company_id, 'mcp.connected', grant, {'client': grant.client_name})
        return tokens

    @api.model
    def _jakh_refresh(self, client_id, refresh_token):
        grant = self.sudo().search([('refresh_hash', '=', digest(refresh_token or '')), ('state', '=', 'active')], limit=1)
        if not grant or grant.client_ref != client_id or grant.refresh_expires_at <= fields.Datetime.now():
            raise OAuthError('invalid_grant', 'refresh_token')
        self.env.cr.execute('SELECT id FROM jakh_mcp_grant WHERE id = %s FOR UPDATE', [grant.id])
        grant.invalidate_recordset()
        if grant.state != 'active' or grant.refresh_hash != digest(refresh_token):
            raise OAuthError('invalid_grant', 'refresh_token')
        grant._jakh_check_user()
        return grant._jakh_tokens()

    @api.model
    def _jakh_from_access_token(self, token):
        """The connected grant for a current access token, else an empty recordset."""
        if not isinstance(token, str) or not token.startswith(ACCESS_PREFIX):
            return self.browse()
        grant = self.sudo().search([('access_hash', '=', digest(token)), ('state', '=', 'active')], limit=1)
        if not grant or grant.access_expires_at <= fields.Datetime.now() or not grant.user_id.active:
            return self.browse()
        return grant

    def _jakh_touch(self):
        now = fields.Datetime.now()
        for grant in self.sudo():
            # At most one write a minute per connection: a busy assistant does not rewrite the row on every call.
            if not grant.last_used_at or grant.last_used_at < now - timedelta(minutes=1):
                super(McpGrant, grant).write({'last_used_at': now})

    def _jakh_end(self):
        now = fields.Datetime.now()
        for grant in self.sudo().filtered(lambda row: row.state != 'ended'):
            super(McpGrant, grant).write({'state': 'ended', 'ended_at': now, 'access_hash': False, 'refresh_hash': False,
                                          'code_hash': False, 'access_expires_at': False, 'refresh_expires_at': False})
            self.env['jakh.audit.event']._append(grant.user_id.company_id, 'mcp.disconnected', grant, {'client': grant.client_name})

    @api.model
    def _jakh_revoke_token(self, client_id, token):
        """RFC 7009: end the connection a token belongs to; unknown tokens are ignored."""
        hashed = digest(token or '')
        grant = self.sudo().search(['|', ('access_hash', '=', hashed), ('refresh_hash', '=', hashed)], limit=1)
        if grant and grant.client_ref == client_id:
            grant._jakh_end()

    # ------------------------------------------------------------------ people

    def action_disconnect(self):
        for grant in self:
            if grant.user_id != self.env.user and not self.env.user.has_group('base.group_system'):
                raise AccessError(_('You can disconnect only your own AI connections.'))
        self.check_access('read')
        self._jakh_end()
        return True

    @api.model
    def _cron_cleanup(self):
        now = fields.Datetime.now()
        Grants = self.sudo()
        Grants.search([('state', '=', 'pending'), ('code_expires_at', '<', now - timedelta(days=1))]).unlink()
        expired = Grants.search([('state', '=', 'active'), ('refresh_expires_at', '<', now)])
        expired._jakh_end()
        Grants.search([('state', '=', 'ended'), ('ended_at', '<', now - KEEP_ENDED)]).unlink()
