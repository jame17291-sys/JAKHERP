"""One search box for the whole ERP: find a document by its number or name.

Each document type is searched on the fields its model names itself by (so purchase orders
also match their vendor reference, partners their reference, and so on) with the user's own
rights: types the
user cannot read are skipped, and record rules decide which rows come back. Nothing is
created or changed.
"""
from odoo import api, models
from odoo.exceptions import AccessError

ARABIC_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789')

# (model, prefix, icon). Labels are translated in _jakh_search_types. Order is result order.
SEARCH_TYPES = (
    ('project.project', 'prj', 'assignment'), ('jakh.project.contract', 'ctr', 'contract'),
    ('jakh.estimate', 'est', 'calculate'), ('crm.lead', 'opp', 'handshake'), ('sale.order', 'so', 'sell'),
    ('jakh.purchase.request', 'req', 'list_alt'), ('purchase.order', 'po', 'shopping_cart'),
    ('jakh.payment.certificate', 'cert', 'receipt_long'), ('jakh.project.variation', 'var', 'swap_horiz'),
    ('jakh.subcontract.service.entry', 'ses', 'group'), ('jakh.subcontract.payment.certificate', 'scert', 'receipt_long'),
    ('jakh.material.request', 'mr', 'inventory_2'), ('jakh.site.receipt', 'rcv', 'local_shipping'),
    ('stock.picking', 'trf', 'swap_vert'), ('account.move', 'inv', 'account_balance'),
    ('jakh.bank.guarantee', 'bg', 'verified'), ('jakh.project.final.account', 'fa', 'gavel'),
    ('jakh.site.diary', 'diary', 'book'), ('jakh.assurance.case', 'qa', 'checklist'), ('jakh.document', 'doc', 'description'),
    ('maintenance.equipment', 'eq', 'build'), ('fleet.vehicle', 'veh', 'directions_car'),
    ('hr.employee', 'emp', 'badge'), ('res.partner', 'ct', 'contact_page'),
)


# Types without a name of their own: the fields their number or name is found in.
SEARCH_FIELDS = {'jakh.site.diary': ['project_id.name']}


class GlobalSearch(models.AbstractModel):
    _name = 'jakh.global.search'
    _description = 'JAKH global search'

    def _jakh_search_types(self):
        _ = self.env._
        labels = {
            'project.project': _('Project'), 'jakh.project.contract': _('Contract'), 'jakh.estimate': _('Estimate'),
            'crm.lead': _('Opportunity'), 'sale.order': _('Quotation / sales order'), 'jakh.purchase.request': _('Requisition'),
            'purchase.order': _('Purchase order'), 'jakh.payment.certificate': _('Payment certificate'),
            'jakh.project.variation': _('Variation'), 'jakh.subcontract.service.entry': _('Subcontract service entry'),
            'jakh.subcontract.payment.certificate': _('Supplier certificate'), 'jakh.material.request': _('Material request'),
            'jakh.site.receipt': _('Site receipt'), 'stock.picking': _('Stock transfer'), 'account.move': _('Invoice / bill / entry'),
            'jakh.bank.guarantee': _('Guarantee or bond'), 'jakh.project.final.account': _('Final account'),
            'jakh.site.diary': _('Site diary'), 'jakh.assurance.case': _('Quality / HSE action'), 'jakh.document': _('Document'),
            'maintenance.equipment': _('Equipment'), 'fleet.vehicle': _('Vehicle'), 'hr.employee': _('Employee'),
            'res.partner': _('Contact'),
        }
        return [(model, prefix, icon, labels[model]) for model, prefix, icon in SEARCH_TYPES if model in self.env]

    @api.model
    def jakh_search(self, query, limit=5):
        """Records matching ``query``, grouped by type. ``prefix:text`` searches one type only."""
        query = (query or '').strip().translate(ARABIC_DIGITS)
        types = self._jakh_search_types()
        head, sep, rest = query.partition(':')
        if sep and head.strip().lower() in {prefix for _model, prefix, _icon, _label in types}:
            types = [entry for entry in types if entry[1] == head.strip().lower()]
            query = rest.strip()
        if len(query) < 2:
            return []
        limit = max(1, min(int(limit or 5), 20))
        results = []
        for model, prefix, icon, label in types:
            Model = self.env[model]
            if not Model.has_access('read'):
                continue
            names = SEARCH_FIELDS.get(model) or list(Model._rec_names_search or ([Model._rec_name] if Model._rec_name in Model._fields else []))
            if not names:
                continue
            domain = ['|'] * (len(names) - 1) + [(name, 'ilike', query) for name in names]
            try:
                found = Model.search_fetch(domain, ['display_name'], limit=limit)
            except AccessError:
                continue
            results.extend({'model': model, 'id': record.id, 'name': record.display_name, 'type': label, 'prefix': prefix, 'icon': icon}
                           for record in found)
        return results
