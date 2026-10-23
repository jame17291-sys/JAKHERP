"""Excel export for every internal user, switchable in Settings.

Export follows the same record rules and field permissions as the screen it
comes from. It is on by default once per database; an administrator who turns
it off in Settings keeps that choice through later upgrades.
"""
from odoo import api, fields, models

APPLIED_PARAMETER = 'jakh_core.export_for_everyone_applied'


class Groups(models.Model):
    _inherit = 'res.groups'

    def _get_light_group_xmlids(self):
        # Granted to every internal user, like multi-currency: export alone must
        # not raise a light user (for example time off only) to the regular tier.
        return (*super()._get_light_group_xmlids(), 'base.group_allow_export')

    @api.model
    def _jakh_default_export_for_everyone(self):
        parameters = self.env['ir.config_parameter'].sudo()
        if parameters.get_bool(APPLIED_PARAMETER):
            return
        self.env.ref('base.group_user')._apply_group(self.env.ref('base.group_allow_export'))
        parameters.set_bool(APPLIED_PARAMETER, True)


class Settings(models.TransientModel):
    _inherit = 'res.config.settings'

    group_jakh_export_for_everyone = fields.Boolean(
        string='Excel export for every user', implied_group='base.group_allow_export', group='base.group_user',
        help='Every internal user can export the records and columns they can already see to Excel or CSV. '
             'Each export is recorded in Business Audit.')
