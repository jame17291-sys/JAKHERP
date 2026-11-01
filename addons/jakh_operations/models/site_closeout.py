"""What is still on a site, for demobilisation and final closure (1 November 2026, plan M4; design 2.3 closeout row, 2.4).

A project's final account is approved and closed only once its site is cleared: nothing left in its site store or in its
"Returnable items on site", and no booking of plant or labour still allocated or in draft. jakh_resources adds the
hire-ins not closed and the transfers still open from or to the project, and jakh_workflow the demobilisation tasks of
its mobilisation plan still to do. The same list is what a mobilisation plan's "Start demobilisation" turns into
demobilisation lines.

Each item says what is left in words (quantities and statuses, never amounts) and names what it is about: its kind,
and the record, or the product and location with the quantity held. The list is read as superuser: whoever closes a
project or demobilises a site may not read every store and booking, and the words carry no money.
"""
from datetime import UTC
from zoneinfo import ZoneInfo

from odoo import models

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
        """(store locations, returnable locations) of the project: its site store's internal locations, less those for
        returnable items, which sit beside its stock (critique 33)."""
        self.ensure_one()
        project = self.sudo()
        Location = self.env['stock.location'].sudo()
        returnable = store = Location
        if project.jakh_returnable_location_id:
            returnable = Location.search([('id', 'child_of', project.jakh_returnable_location_id.id)])
        if project.jakh_warehouse_id:
            store = Location.search([('id', 'child_of', project.jakh_warehouse_id.view_location_id.id), ('usage', '=', 'internal')])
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
