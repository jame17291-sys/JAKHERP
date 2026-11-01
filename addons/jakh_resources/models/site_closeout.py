"""What plant still holds a site, for demobilisation and final closure (1 November 2026, plan M4; design 2.3, 2.4).

jakh_operations lists what is left in the site store and in its returnable items, and the bookings not ended. Here:
- hire-ins of the project not closed or cancelled: they are off-hired, collected and closed (their bills in). The
  bookings of their units end at the off-hire, so they are listed with their hire-in, not on their own;
- transfers from or to the project still in draft, waiting for consent, approved or in transit: they are received or
  cancelled.
"""
from odoo import models

# Hire-ins and transfers that still hold a site.
OPEN_HIRES = ('draft', 'on_hire', 'off_hire_requested', 'collected')
OPEN_TRANSFERS = ('draft', 'submitted', 'approved', 'in_transit')


class Project(models.Model):
    _inherit = 'project.project'

    def _jakh_open_on_site(self):
        items = super()._jakh_open_on_site()
        _ = self.env._
        hires = self.env['jakh.hire.order'].sudo().search([('project_id', '=', self.id), ('state', 'in', OPEN_HIRES)], order='id')
        held = hires.with_context(active_test=False).resource_ids
        items = [item for item in items if not (item['kind'] == 'booking' and item['record'].resource_id in held)]
        hire_states = dict(hires._fields['state']._description_selection(self.env))
        for hire in hires:
            items.append({'kind': 'hire', 'record': hire, 'product': False, 'quantity': 0.0, 'location': False,
                          'label': _('Hire-in %(hire)s of %(supplier)s: %(state)s', hire=hire.name, supplier=hire.partner_id.display_name,
                                     state=hire_states[hire.state])})
        transfers = self.env['jakh.equipment.transfer'].sudo().search([
            ('state', 'in', OPEN_TRANSFERS), '|', ('from_project_id', '=', self.id), ('to_project_id', '=', self.id)], order='id')
        transfer_states = dict(transfers._fields['state']._description_selection(self.env))
        for transfer in transfers:
            items.append({'kind': 'transfer', 'record': transfer, 'product': False, 'quantity': 0.0, 'location': False,
                          'label': _('Transfer %(transfer)s: %(state)s', transfer=transfer.name, state=transfer_states[transfer.state])})
        return items
