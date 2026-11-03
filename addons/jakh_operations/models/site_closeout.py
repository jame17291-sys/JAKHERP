"""What is still on a site, for demobilisation and final closure (1 November 2026, plan M4; design 2.3 closeout row, 2.4).

A project's final account is approved and closed only once its site is cleared: nothing left in its site store or in its
"Returnable items on site", and no booking of plant or labour still allocated or in draft. jakh_resources adds the
hire-ins not closed and the transfers still open from or to the project, and jakh_workflow the demobilisation tasks of
its mobilisation plan still to do. The same list is what a mobilisation plan's "Start demobilisation" turns into
demobilisation lines.

Each item says what is left in words (quantities and statuses, never amounts) and names what it is about: its kind,
and the record, or the product and location with the quantity held. The list is read as superuser: whoever closes a
project or demobilises a site may not read every store and booking, and the words carry no money.

The site store is the project's own warehouse (stores.py): one project's only, changed or cleared only once it holds
nothing, and never the warehouse of the plant yard (jakh_resources). Its stock is what sits in its internal locations
less the items lent to any project ("Returnable items on site", which are counted as the project's returnable items
only on that project) and less the plant yard. Nothing is scrapped from a site store: what is used up or wasted there
is issued to its WBS line on a material request, so the project carries its cost (stock is charged to a project only
when issued); lent items lost or damaged are written off as such (jakh_resources).
"""
from datetime import UTC
from zoneinfo import ZoneInfo

from odoo import models
from odoo.exceptions import UserError

# The kinds of what is still on a site, in the order the closure refusal lists them.
SITE_KINDS = ('stock', 'returnable', 'booking', 'hire', 'transfer', 'task')
# The closure refusal names this many and counts the rest.
LISTED = 8


def quantity_words(quantity):
    """A quantity without trailing zeros: 40, 2.5."""
    return '%g' % round(quantity, 6)


def site_summary(env, items):
    """The words of ``items`` for a refusal: the first few, and how many more."""
    labels = [item['label'] for item in items]
    text = '; '.join(labels[:LISTED])
    if len(labels) > LISTED:
        text = env._('%(items)s; and %(count)s more', items=text, count=len(labels) - LISTED)
    return text


class Project(models.Model):
    _inherit = 'project.project'

    def _jakh_site_locations(self):
        """(store locations, returnable locations) of the project: its site store's internal locations, less every
        location for items lent to a project, which sit beside its stock (critique 33); and its own returnable items'
        location, wherever it is."""
        self.ensure_one()
        project = self.sudo()
        Location = self.env['stock.location'].sudo()
        returnable = store = Location
        if project.jakh_returnable_location_id:
            returnable = Location.search([('id', 'child_of', project.jakh_returnable_location_id.id)])
        if project.jakh_warehouse_id:
            store = Location.search([('id', 'child_of', project.jakh_warehouse_id.view_location_id.id), ('usage', '=', 'internal')])
            # Items lent to another project whose store an older project shares are that project's, not this store's.
            lent = store.filtered('jakh_returnable_project_id')
            if lent:
                store -= Location.search([('id', 'child_of', lent.ids)])
        return store - returnable, returnable

    def _jakh_open_on_site(self):
        """What is still on the project's site, as a list of items (see the module docstring), read as superuser."""
        self.ensure_one()
        _ = self.env._
        items = []
        store, returnable = self._jakh_site_locations()
        quants = self.env['stock.quant'].sudo().search([('location_id', 'in', (store | returnable).ids), ('quantity', '>', 0)],
                                                       order='product_id, id')
        held = {}
        for quant in quants:
            kind = 'returnable' if quant.location_id in returnable else 'stock'
            held[kind, quant.product_id] = held.get((kind, quant.product_id), 0.0) + quant.quantity
        # The store's own stock first, then the items lent to the project, each by product.
        for (kind, product), quantity in sorted(held.items(), key=lambda pair: (SITE_KINDS.index(pair[0][0]), pair[0][1].display_name)):
            if product.uom_id.is_zero(quantity):
                continue
            words = {'quantity': quantity_words(quantity), 'unit': product.uom_id.name, 'product': product.display_name}
            label = (_('Returnable items on site: %(quantity)s %(unit)s of %(product)s', **words) if kind == 'returnable'
                     else _('Site store: %(quantity)s %(unit)s of %(product)s', **words))
            items.append({'kind': kind, 'label': label, 'record': False, 'product': product, 'quantity': quantity,
                          'location': (returnable if kind == 'returnable' else store)[:1]})
        Booking = self.env['jakh.resource.assignment'].sudo()
        states = dict(Booking._fields['state']._description_selection(self.env))
        zone = ZoneInfo(self.sudo().company_id.tz or 'Asia/Dubai')
        for booking in Booking.search([('project_id', '=', self.id), ('state', 'in', ('draft', 'approved'))], order='start_at, id'):
            label = _('Booking %(booking)s of %(resource)s: %(state)s, ending %(end)s', booking=booking.name,
                      resource=booking.resource_id.display_name, state=states[booking.state],
                      end=booking.end_at.replace(tzinfo=UTC).astimezone(zone).strftime('%Y-%m-%d %H:%M'))
            items.append({'kind': 'booking', 'label': label, 'record': booking, 'product': False, 'quantity': 0.0, 'location': False})
        return items


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _action_scrap(self):
        """Nothing is scrapped from a project's site store or its returnable items (plan M4). Stock bought for a project
        is charged to it only when issued, so native scrap would take it away at the company's cost and the project's
        CVR would never show it: what is used up or wasted is issued to its WBS line on a material request instead."""
        moves = self.sudo()
        sites = self.env['project.project'].sudo().with_context(active_test=False).search(
            [('jakh_warehouse_id', 'in', moves.location_id.warehouse_id.ids)]) if moves.location_id.warehouse_id else self.env['project.project']
        for move in moves:
            location = move.location_id
            if location.jakh_returnable_project_id:
                raise UserError(self.env._('%(location)s holds items lent to %(project)s: those lost or damaged are written off as such '
                                           '(Lost or damaged items), not scrapped.', location=location.display_name,
                                           project=location.jakh_returnable_project_id.display_name))
            project = sites.filtered(lambda site: site.jakh_warehouse_id == location.warehouse_id)[:1]
            if project:
                raise UserError(self.env._('%(location)s is the site store of %(project)s: issue what was used up or wasted there to its '
                                           'WBS line on a material request, so the project carries its cost, or move it to the yard or '
                                           'another store. Nothing is scrapped from a site store.', location=location.display_name,
                                           project=project.display_name))
        return super()._action_scrap()
