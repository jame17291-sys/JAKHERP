from odoo import api, fields, models

from ..access import (DISABLED_PARAMETER, DRAFTS_DISABLED_PARAMETER, SUBSCRIPTION_REPORTED_AT, SUBSCRIPTION_STATUS,
                      subscription_valid_until)
from odoo.addons.jakh_branding.models.demo_access import demo_accounts_on


def _mcp_address(env):
    return (env['ir.config_parameter'].sudo().get_str('web.base.url') or '').rstrip('/') + '/jakh/mcp'


class Users(models.Model):
    _inherit = 'res.users'

    jakh_mcp_grant_ids = fields.One2many('jakh.mcp.grant', 'user_id', string='AI connections', readonly=True,
                                         domain=[('state', '=', 'active')])
    jakh_mcp_address = fields.Char(string='AI connection address', compute='_compute_jakh_mcp_address')

    def _compute_jakh_mcp_address(self):
        address = _mcp_address(self.env)
        for user in self:
            user.jakh_mcp_address = address


class Settings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_mcp_allowed = fields.Boolean(
        string='AI connections (MCP)',
        help='People can connect AI apps such as Claude or ChatGPT to read JAKH ERP as themselves, read-only.')
    jakh_mcp_drafts_allowed = fields.Boolean(
        string='AI apps may prepare drafts',
        help='When the person allows it, a connected AI app may prepare drafts through the reviewed Excel import.')
    jakh_mcp_state = fields.Char(string='AI connection status', compute='_compute_jakh_mcp_state')
    jakh_mcp_address = fields.Char(string='AI connection address', compute='_compute_jakh_mcp_state')

    @api.model
    def get_values(self):
        values = super().get_values()
        parameters = self.env['ir.config_parameter'].sudo()
        values['jakh_mcp_allowed'] = not parameters.get_bool(DISABLED_PARAMETER)
        values['jakh_mcp_drafts_allowed'] = not parameters.get_bool(DRAFTS_DISABLED_PARAMETER)
        return values

    def set_values(self):
        super().set_values()
        parameters = self.env['ir.config_parameter'].sudo()
        if parameters.get_bool(DISABLED_PARAMETER) != (not self.jakh_mcp_allowed):
            parameters.set_bool(DISABLED_PARAMETER, not self.jakh_mcp_allowed)
            self.env['jakh.audit.event']._append(self.env.company, 'mcp.switched_on' if self.jakh_mcp_allowed else 'mcp.switched_off',
                                                 self.env['ir.model']._get('jakh.mcp.grant'), {})
        if parameters.get_bool(DRAFTS_DISABLED_PARAMETER) != (not self.jakh_mcp_drafts_allowed):
            parameters.set_bool(DRAFTS_DISABLED_PARAMETER, not self.jakh_mcp_drafts_allowed)
            self.env['jakh.audit.event']._append(
                self.env.company, 'mcp.drafts_switched_on' if self.jakh_mcp_drafts_allowed else 'mcp.drafts_switched_off',
                self.env['ir.model']._get('jakh.mcp.grant'), {})

    @api.depends('jakh_mcp_allowed')
    def _compute_jakh_mcp_state(self):
        parameters = self.env['ir.config_parameter'].sudo()
        until = subscription_valid_until(self.env)
        reported = parameters.get_str(SUBSCRIPTION_REPORTED_AT)
        if demo_accounts_on(self.env):
            state = self.env._('Demonstration database: leads with valid demo access can connect.')
        elif parameters.get_str(SUBSCRIPTION_STATUS) == 'active' and until and until >= fields.Date.today():
            state = self.env._('Subscription active until %(date)s (reported by JAKH CRM on %(reported)s).',
                               date=fields.Date.to_string(until), reported=(reported or '')[:16])
        else:
            state = self.env._('No active subscription reported by JAKH CRM: AI connections are closed.')
        for settings in self:
            settings.jakh_mcp_state = state
            settings.jakh_mcp_address = _mcp_address(self.env)
