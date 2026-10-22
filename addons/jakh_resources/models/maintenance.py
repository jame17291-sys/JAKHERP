from odoo import fields, models


class MaintenanceRequest(models.Model):
    _inherit = 'maintenance.request'

    # The business date a breakdown was reported, for activity counts (entry time is not it when
    # requests are imported or entered after the fact).
    jakh_reported_on = fields.Date(string='Reported on', default=lambda self: fields.Date.context_today(self), index=True)
