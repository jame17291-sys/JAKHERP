"""View as: on a demonstration database, an administrator switches into a
demonstration user for one designation and back.

Demonstration users are ordinary internal accounts created and updated only
through the reviewed Manage Employee Access path (same permissions, record
rules and audit as real staff). They have no password, so nobody can sign in
as them directly. The switch itself lives in controllers/view_as.py.
"""
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError

DEMONSTRATION_PARAMETER = 'jakh_branding.demonstration_database'
LOGIN_PREFIX = 'view-as.'


class Users(models.Model):
    _inherit = 'res.users'

    jakh_view_as_demo = fields.Boolean(string='View-as demonstration user', readonly=True, copy=False)


class Settings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_demonstration_database = fields.Boolean(
        string='Demonstration database', config_parameter=DEMONSTRATION_PARAMETER,
        help='Allows administrators to use View as: switch into a demonstration user for a designation. '
             'Leave off for databases with real customer data.')


class ViewAs(models.AbstractModel):
    _name = 'jakh.view.as'
    _description = 'View as a designation on a demonstration database'

    @api.model
    def _allowed(self):
        return (self.env.user.has_group('base.group_system')
                and self.env['ir.config_parameter'].sudo().get_bool(DEMONSTRATION_PARAMETER))

    @api.model
    def get_options(self):
        if not self._allowed():
            return {'enabled': False, 'presets': []}
        presets = self.env['jakh.access.preset'].search([('available', '=', True)])
        return {'enabled': True, 'presets': [{'code': preset.code, 'name': preset.name} for preset in presets]}

    @api.model
    def _demonstration_user(self, preset):
        """The demonstration user for a preset, created or refreshed through the access review."""
        if not self._allowed():
            raise AccessError(self.env._('View as is available to administrators on demonstration databases only.'))
        login = LOGIN_PREFIX + preset.code
        user = self.env['res.users'].with_context(active_test=False).search([('login', '=', login)], limit=1)
        if user and not user.jakh_view_as_demo:
            raise UserError(self.env._('The login %s belongs to a real account; View as will not use it.', login))
        if (user.active and user.jakh_access_preset_id == preset
                and user.jakh_access_preset_version == preset.version):
            return user
        if user and not user.active:
            user.active = True
        setup = self.env['jakh.access.setup'].create({
            'target_user_id': user.id or False,
            'name': self.env._('Demo · %s', preset.name), 'login': login, 'email': False,
            'designation': preset.name, 'preset_id': preset.id, 'lang': self.env.user.lang or 'en_US',
            'project_scope': 'company', 'project_ids': [Command.clear()],
            'company_ids': [Command.set(self.env.user.company_ids.ids)], 'company_id': self.env.company.id,
            'extra_group_ids': [Command.clear()],
            'reason': self.env._('View as demonstration user for %s', preset.name)})
        setup.action_preview()
        setup.action_apply()
        user = setup.target_user_id
        user.jakh_view_as_demo = True
        return user
