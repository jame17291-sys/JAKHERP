"""Presentation-only, access-respecting helpers for the native forms."""
from odoo import api, fields, models


class PurchaseRequestInterior(models.Model):
    _inherit = 'jakh.purchase.request'

    jakh_has_hire = fields.Boolean(string='Includes hire', compute='_compute_jakh_has_hire')

    @api.depends('line_ids.jakh_acquisition')
    def _compute_jakh_has_hire(self):
        for request in self:
            request.jakh_has_hire = any(line.jakh_acquisition != 'purchase' for line in request.line_ids)
