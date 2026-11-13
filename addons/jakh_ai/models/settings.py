from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..access import (DAILY_LIMIT, DEFAULTS, DESIGNATIONS, ENABLED, GEO, KEEP_DAYS, KEY_NAME, MODEL, MONTHLY_TOKENS,
                      PROVIDER, api_key, params, platform_key)
from ..lib.provider import DEFAULT_MODEL, AnthropicProvider, sdk_available

MAX_KEY_LENGTH = 400


class Company(models.Model):
    _inherit = 'res.company'

    jakh_ai_enabled = fields.Boolean(string='AI review in this company', default=True,
                                     help='When AI review is switched on in Settings, people of this company can use it.')
    jakh_ai_materiality = fields.Monetary(string='AI review materiality', currency_field='currency_id', default=50000.0,
                                          help='The AI rates cost or time impact at or above this amount as high severity. '
                                               'The fixed checks use their own thresholds.')
    jakh_ai_materiality_percent = fields.Float(string='AI review materiality (%)', default=5.0)

    def write(self, vals):
        """ai.company_switched is audited here: Settings writes the company switch when the settings
        record is created (a related field), before set_values could compare it."""
        if 'jakh_ai_enabled' not in vals:
            return super().write(vals)
        before = {company.id: company.jakh_ai_enabled for company in self}
        result = super().write(vals)
        resource = self.env['ir.model']._get('jakh.ai.review')
        for company in self:
            if company.jakh_ai_enabled != before[company.id]:
                self.env['jakh.audit.event']._append(company, 'ai.company_switched', resource, {'enabled': company.jakh_ai_enabled})
        return result


class Users(models.Model):
    _inherit = 'res.users'

    # Written only through jakh.ai.review.accept_disclosure, on the person (in View As: the lead).
    jakh_ai_consent_version = fields.Char(string='AI review disclosure accepted', readonly=True, copy=False,
                                          groups='base.group_system')
    jakh_ai_consent_at = fields.Datetime(string='AI review disclosure accepted on', readonly=True, copy=False,
                                         groups='base.group_system')


class AiSecret(models.Model):
    """The Anthropic API key entered in Settings. No access rows: nobody reads it over RPC; only
    the provider and jakh.ai.admin use it, with sudo. The platform key file wins over it."""
    _name = 'jakh.ai.secret'
    _description = 'AI review secret'

    name = fields.Selection([(KEY_NAME, 'Anthropic API key')], required=True)
    value = fields.Char(string='Value', required=True, copy=False)
    set_at = fields.Datetime(string='Saved on', readonly=True, copy=False)
    set_by = fields.Many2one('res.users', string='Saved by', readonly=True, copy=False, ondelete='set null')

    _name_unique = models.Constraint('UNIQUE(name)', 'One value per secret.')


class AiAdmin(models.AbstractModel):
    """Key handling for system administrators. The key never passes through a settings record."""
    _name = 'jakh.ai.admin'
    _description = 'AI review key administration'

    def _check_system(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only system administrators can manage the AI review key.'))

    @api.model
    def set_key(self, key):
        self._check_system()
        if platform_key()[0]:
            raise UserError(self.env._('The AI review key is managed by the platform. Change it on the server.'))
        key = (key or '').strip() if isinstance(key, str) else ''
        if not key or len(key) > MAX_KEY_LENGTH or any(ch.isspace() for ch in key):
            raise UserError(self.env._('Paste the API key as one line without spaces.'))
        Secret = self.env['jakh.ai.secret'].sudo()
        secret = Secret.search([('name', '=', KEY_NAME)], limit=1)
        values = {'value': key, 'set_at': fields.Datetime.now(), 'set_by': self.env.uid}
        if secret:
            secret.write(values)
        else:
            Secret.create({'name': KEY_NAME, **values})
        self.env['jakh.audit.event']._append(self.env.company, 'ai.key_set', self.env['ir.model']._get('jakh.ai.secret'), {})
        return self.key_status()

    @api.model
    def remove_key(self):
        self._check_system()
        secret = self.env['jakh.ai.secret'].sudo().search([('name', '=', KEY_NAME)])
        if secret:
            secret.unlink()
            self.env['jakh.audit.event']._append(self.env.company, 'ai.key_removed', self.env['ir.model']._get('jakh.ai.secret'), {})
        return self.key_status()

    @api.model
    def key_status(self):
        """Never the key or any part of it: who saved it and when, or that the platform manages it."""
        self._check_system()
        managed, key = platform_key()
        if managed:
            return {'managed': True, 'saved': bool(key), 'text': self.env._('Key managed by the platform.') if key else
                    self.env._('The platform key file is set but cannot be read.')}
        secret = self.env['jakh.ai.secret'].sudo().search([('name', '=', KEY_NAME)], limit=1)
        if not secret:
            return {'managed': False, 'saved': False, 'text': self.env._('No key saved. AI review runs its checks only.')}
        return {'managed': False, 'saved': True, 'text': self.env._(
            'Key saved on %(date)s by %(name)s.', date=fields.Datetime.to_string(secret.set_at)[:16], name=secret.set_by.name or '-')}

    @api.model
    def test_connection(self):
        """Asks the Models API for the chosen model: no business data is sent."""
        self._check_system()
        key = api_key(self.env)
        if not sdk_available():
            return {'ok': False, 'text': self.env._('The Anthropic SDK is not installed on this server: AI review runs its checks only.')}
        if not key:
            return {'ok': False, 'text': self.env._('No key saved.')}
        code = AnthropicProvider(key).test_connection(params(self.env)['model'])
        self.env['jakh.audit.event']._append(self.env.company, 'ai.connection_tested', self.env['ir.model']._get('jakh.ai.secret'),
                                             {'result': code})
        if code == 'ok':
            return {'ok': True, 'text': self.env._('Connected: the model answered.')}
        return {'ok': False, 'text': self.env._('The connection failed (%(code)s).', code=code)}


class Settings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_ai_enabled = fields.Boolean(string='AI review on every screen', config_parameter=ENABLED)
    jakh_ai_company_enabled = fields.Boolean(related='company_id.jakh_ai_enabled', readonly=False)
    jakh_ai_provider = fields.Selection([('off', 'Off (checks only)'), ('anthropic', 'Claude API (Anthropic)')],
                                        string='AI provider', config_parameter=PROVIDER, default=DEFAULTS[PROVIDER])
    jakh_ai_model = fields.Selection([(DEFAULT_MODEL, 'Claude Opus 5.5'), ('claude-sonnet-5-5', 'Claude Sonnet 5.5')],
                                     string='AI model', config_parameter=MODEL, default=DEFAULTS[MODEL])
    jakh_ai_inference_geo = fields.Selection([('global', 'Global'), ('us', 'United States only (priced higher)')],
                                             string='Where Claude runs', config_parameter=GEO, default=DEFAULTS[GEO])
    jakh_ai_daily_limit = fields.Integer(string='AI reviews per person per day', config_parameter=DAILY_LIMIT,
                                         default=DEFAULTS[DAILY_LIMIT])
    jakh_ai_monthly_tokens = fields.Integer(string='Monthly token budget per company', config_parameter=MONTHLY_TOKENS,
                                            default=DEFAULTS[MONTHLY_TOKENS])
    jakh_ai_keep_days = fields.Integer(string='Days to keep AI results', config_parameter=KEEP_DAYS, default=DEFAULTS[KEEP_DAYS])
    jakh_ai_preset_ids = fields.Many2many('jakh.access.preset', string='Designations allowed',
                                          help='Empty: every internal designation.')
    jakh_ai_currency_id = fields.Many2one(related='company_id.currency_id', string='Materiality currency')
    jakh_ai_materiality = fields.Monetary(related='company_id.jakh_ai_materiality', readonly=False,
                                          currency_field='jakh_ai_currency_id')
    jakh_ai_materiality_percent = fields.Float(related='company_id.jakh_ai_materiality_percent', readonly=False)
    jakh_ai_key_state = fields.Char(string='AI review key', compute='_compute_jakh_ai_key_state')
    jakh_ai_key_managed = fields.Boolean(string='Key managed by the platform', compute='_compute_jakh_ai_key_state')

    def _compute_jakh_ai_key_state(self):
        managed, key = platform_key()
        secret = self.env['jakh.ai.secret'].sudo().search([('name', '=', KEY_NAME)], limit=1)
        if managed:
            text = self.env._('Key managed by the platform.') if key else self.env._('The platform key file is set but cannot be read.')
        elif secret:
            text = self.env._('Key saved on %(date)s by %(name)s.', date=fields.Datetime.to_string(secret.set_at)[:16],
                              name=secret.set_by.name or '-')
        else:
            text = self.env._('No key saved. AI review runs its checks only.')
        if not sdk_available():
            text += ' ' + self.env._('The Anthropic SDK is not installed on this server.')
        for settings in self:
            settings.jakh_ai_key_state = text
            settings.jakh_ai_key_managed = managed

    @api.model
    def get_values(self):
        values = super().get_values()
        current = params(self.env)
        # Typed configuration can retain an empty string. Native Settings then
        # sends that string to selection fields during its initial onchange,
        # before an administrator can correct it. Use validated display defaults
        # without rewriting configuration, enabling AI or touching credentials.
        for name, key, choice in (
                ('jakh_ai_provider', PROVIDER, current['provider']),
                ('jakh_ai_model', MODEL, current['model']),
                ('jakh_ai_inference_geo', GEO, current['geo'])):
            allowed = dict(self._fields[name]._description_selection(self.env))
            values[name] = choice if choice in allowed else DEFAULTS[key]
        codes = current['designations']
        presets = self.env['jakh.access.preset'].sudo().search([('code', 'in', codes)]) if codes else self.env['jakh.access.preset']
        values['jakh_ai_preset_ids'] = [(6, 0, presets.ids)]
        return values

    def set_values(self):
        names = ('jakh_ai_enabled', 'jakh_ai_provider', 'jakh_ai_model', 'jakh_ai_inference_geo', 'jakh_ai_daily_limit',
                 'jakh_ai_monthly_tokens', 'jakh_ai_keep_days')
        current = params(self.env)
        before = {'jakh_ai_enabled': current['enabled'], 'jakh_ai_provider': current['provider'], 'jakh_ai_model': current['model'],
                  'jakh_ai_inference_geo': current['geo'], 'jakh_ai_daily_limit': current['daily_limit'],
                  'jakh_ai_monthly_tokens': current['monthly_tokens'], 'jakh_ai_keep_days': current['keep_days']}
        before_codes = current['designations']
        super().set_values()
        codes = sorted(self.jakh_ai_preset_ids.sudo().mapped('code'))
        self.env['ir.config_parameter'].sudo().set_str(DESIGNATIONS, ','.join(codes) or None)
        changed = sorted(name for name in names if before.get(name) != self[name])
        if sorted(before_codes) != codes:
            changed.append('jakh_ai_preset_ids')
        Audit, resource = self.env['jakh.audit.event'], self.env['ir.model']._get('jakh.ai.review')
        if 'jakh_ai_enabled' in changed:
            Audit._append(self.env.company, 'ai.switched_on' if self.jakh_ai_enabled else 'ai.switched_off', resource, {})
        # ai.company_switched: res.company.write (above), whichever way the switch is written.
        rest = [name for name in changed if name != 'jakh_ai_enabled']
        if rest:
            # The names of the changed settings only, never their values.
            Audit._append(self.env.company, 'ai.settings_changed', resource, {'settings': rest})

    def action_jakh_ai_set_key(self):
        self.env['jakh.ai.admin']._check_system()
        return {'type': 'ir.actions.client', 'tag': 'jakh_ai_set_key', 'target': 'new',
                'name': self.env._('AI review key')}

    def action_jakh_ai_remove_key(self):
        self.env['jakh.ai.admin'].remove_key()
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def action_jakh_ai_test_connection(self):
        result = self.env['jakh.ai.admin'].test_connection()
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'message': result['text'], 'type': 'success' if result['ok'] else 'warning', 'sticky': False}}
