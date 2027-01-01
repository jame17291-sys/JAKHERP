"""A readable title for JAKH records that have no name of their own."""
from odoo import api, models


class Base(models.AbstractModel):
    _inherit = 'base'

    @api.depends(lambda self: (self._rec_name,) if self._rec_name else ())
    def _compute_display_name(self):
        super()._compute_display_name()
        if self._name.startswith('jakh.') and self._rec_name not in self._fields:
            # Without this the address line shows "jakh.some.model,NewId_0x7f...".
            title = self.env['ir.model'].sudo()._get(self._name).name or self._description
            for record in self:
                stored = record._origin.id
                record.display_name = '%s %s' % (title, stored) if stored and not self._transient else title
