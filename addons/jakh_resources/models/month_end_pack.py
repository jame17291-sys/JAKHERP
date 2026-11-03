"""Plant charges in the month-end project pack (plan R3, 1 November 2026).

The pack (jakh_operations month_end.py) lists the internal hire charges of the month: plant bookings,
returnable items on site and tools assigned, each with its quantity, amount and Finance's decision when
the pack is prepared. Its total is what Finance accepted, the part in the project's actual cost: charges
waiting for Finance or rejected are listed and not totalled. Read with the reader's own access; the
pack's roles all read amounts.
"""
from odoo import models

from odoo.addons.jakh_operations.models.month_end import _choices, _labels

KEYS = ('equipment_id', 'product_id', 'kind', 'period_start', 'period_end', 'basis', 'quantity', 'standby_quantity', 'amount', 'state')


class CostSnapshot(models.Model):
    _inherit = 'jakh.cost.snapshot'

    def _jakh_pack_sections(self):
        sections = super()._jakh_pack_sections()
        Charge = self.env['jakh.resource.charge']
        if not Charge.has_access('read'):
            return sections + [self._jakh_left_out(Charge._name)]
        start = self.period.replace(day=1)
        charges = Charge.search([('project_id', '=', self.project_id.id), ('period_start', '>=', start),
                                 ('period_start', '<=', self.period)], order='period_start, id')
        labels = _labels(self.env, Charge._name, KEYS)
        choices = {key: _choices(self.env, Charge._name, key) for key in ('kind', 'basis', 'state')}
        rows = [{'equipment_id': (charge.equipment_id or charge.resource_id).display_name or '',
                 'product_id': charge.product_id.display_name or '',
                 **{key: choices[key].get(charge[key], '') for key in choices},
                 'period_start': charge.period_start, 'period_end': charge.period_end,
                 'quantity': charge.quantity, 'standby_quantity': charge.standby_quantity, 'amount': charge.amount}
                for charge in charges]
        # Only accepted charges reach the ledger as actual cost: the total is theirs.
        accepted = sum(charges.filtered(lambda charge: charge.state == 'accepted').mapped('amount'))
        kinds = {'period_start': 'date', 'period_end': 'date', 'quantity': 'number', 'standby_quantity': 'number', 'amount': 'money'}
        sections.append({
            'title': self.env._('Internal hire charges'),
            'note': self.env._("Charges of the month for plant booked to the project and items lent to it, with Finance's decision "
                               'when the pack was prepared. The total is what Finance accepted, which is in the actual cost; '
                               'charges waiting for Finance or rejected are not totalled. Plant hired in from suppliers is billed '
                               'by them, not charged here.'),
            'columns': [(key, labels[key], kinds.get(key, 'text')) for key in KEYS],
            'rows': rows,
            'total': {**dict.fromkeys(KEYS, False), 'equipment_id': self.env._('Accepted by Finance'), 'amount': accepted} if rows else None,
        })
        return sections
