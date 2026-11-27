"""Empty business views must represent actual records, not generated examples."""
from odoo import api, models


class BusinessViews(models.AbstractModel):
    _inherit = 'base'

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        arch, view = super()._get_view(view_id, view_type, **options)
        # Native sample="1" invents visible names/amounts when a query is empty.
        # This applies equally to fresh customers, filtered queues and the demo:
        # real demo fixtures live in the database and need no placeholder rows.
        for node in arch.iter():
            if node.tag in ('kanban', 'list', 'graph', 'pivot', 'cohort') and 'sample' in node.attrib:
                node.set('sample', '0')
        return arch, view
