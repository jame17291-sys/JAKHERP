from odoo import fields, models


class MaintenanceRequest(models.Model):
    _inherit = 'maintenance.request'

    # The business date a breakdown was reported, for activity counts (entry time is not it when
    # requests are imported or entered after the fact).
    jakh_reported_on = fields.Date(string='Reported on', default=lambda self: fields.Date.context_today(self), index=True)

    def write(self, values):
        """Moving a request to Repaired closes it. Until January 2027 the machine stayed "Down for repair", and could not be
        booked, until somebody also set the small pill beside the title to Done. Moved back to an earlier stage it opens again."""
        if 'stage_id' not in values or 'state' in values:
            return super().write(values)
        repaired = self.env.ref('maintenance.stage_3', raise_if_not_found=False)
        if not repaired:
            return super().write(values)
        if values['stage_id'] == repaired.id:
            waiting = self.filtered(lambda request: request.state not in ('done', 'cancelled'))
            if waiting:
                super(MaintenanceRequest, waiting).write({**values, 'state': 'done'})
            return super(MaintenanceRequest, self - waiting).write(values) if self - waiting else True
        reopened = self.filtered(lambda request: request.state == 'done' and request.stage_id == repaired)
        if reopened:
            super(MaintenanceRequest, reopened).write({**values, 'state': 'normal'})
        return super(MaintenanceRequest, self - reopened).write(values) if self - reopened else True
