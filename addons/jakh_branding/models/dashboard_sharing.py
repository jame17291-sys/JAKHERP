"""Public dashboard links (31 October 2026). Odoo lets every internal user publish a frozen copy of
a dashboard to a link anyone can open without signing in. JAKH dashboards hold project costs and
margins, so only dashboard administrators may publish them; the standard rule that let each user
share is switched off in data/dashboard_sharing.xml and earlier links by other users are closed."""
from odoo import api, models
from odoo.exceptions import AccessError

MANAGER = 'spreadsheet_dashboard.group_dashboard_manager'


class SpreadsheetDashboardShare(models.Model):
    _inherit = 'spreadsheet.dashboard.share'

    @api.model
    def action_get_share_url(self, vals):
        if not self.env.user.has_group(MANAGER):
            raise AccessError(self.env._('Only dashboard administrators can publish a dashboard to a public link.'))
        return super().action_get_share_url(vals)

    @api.model
    def _jakh_close_unmanaged_links(self):
        links = self.sudo().search([('active', '=', True)])
        links.filtered(lambda link: not link.create_uid.has_group(MANAGER)).write({'active': False})
