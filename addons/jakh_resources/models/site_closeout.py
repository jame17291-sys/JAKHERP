"""What plant still holds a site, for demobilisation and final closure (1 November 2026, plan M4; design 2.3, 2.4).

jakh_operations lists what is left in the site store and in its returnable items, and the bookings not ended. Here:
- hire-ins of the project not closed or cancelled: they are off-hired, collected and closed (their bills in). The
  bookings of their units end at the off-hire, so they are listed with their hire-in, not on their own;
- transfers from or to the project still in draft, waiting for consent, approved or in transit: they are received or
  cancelled.

The plant yard is company stock on no project: a site store is never the yard's warehouse, the yard is never chosen
inside a project's site store, and the yard is never counted as a site store's stock.
"""
from odoo import api, models
from odoo.exceptions import ValidationError

# Hire-ins and transfers that still hold a site.
OPEN_HIRES = ('draft', 'on_hire', 'off_hire_requested', 'collected')
OPEN_TRANSFERS = ('draft', 'submitted', 'approved', 'in_transit')


def yard_store(yard, stores):
    """The one of ``stores`` (warehouses) that holds the plant yard ``yard``, if any."""
    return stores.filtered(lambda store: yard.sudo().warehouse_id == store)[:1] if yard else stores.browse()


class Project(models.Model):
    _inherit = 'project.project'

    @api.constrains('jakh_warehouse_id')
    def _check_store_not_yard(self):
        for project in self.filtered('jakh_warehouse_id'):
            yard = project.sudo().jakh_warehouse_id.company_id.jakh_plant_yard_location_id
            if yard_store(yard, project.sudo().jakh_warehouse_id):
                raise ValidationError(self.env._('%s holds the plant yard: a project\'s site store is a warehouse of its own.',
                                                 project.jakh_warehouse_id.display_name))

    def _jakh_site_locations(self):
        store, returnable = super()._jakh_site_locations()
        # The plant yard is never a site store's stock, even where an older store holds it.
        yard = self.sudo().jakh_warehouse_id.company_id.jakh_plant_yard_location_id
        if yard and store:
            store -= self.env['stock.location'].sudo().search([('id', 'child_of', yard.id)])
        return store, returnable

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


class ResCompany(models.Model):
    _inherit = 'res.company'

    @api.constrains('jakh_plant_yard_location_id')
    def _check_plant_yard_store(self):
        for company in self.filtered('jakh_plant_yard_location_id'):
            projects = self.env['project.project'].sudo().with_context(active_test=False).search([('jakh_warehouse_id', '!=', False)])
            store = yard_store(company.jakh_plant_yard_location_id, projects.jakh_warehouse_id)
            if store:
                raise ValidationError(self.env._('%(yard)s is in %(store)s, the site store of %(project)s: choose a plant yard outside '
                                                 'every project\'s site store.', yard=company.jakh_plant_yard_location_id.display_name,
                                                 store=store.display_name,
                                                 project=projects.filtered(lambda project: project.jakh_warehouse_id == store)[:1].display_name))
