"""Hire terms on requisition lines (1 November 2026, plan E6; owner decisions 6, 12 and 13; critique 22, 41).

A requisition line says how it acquires what it asks for: bought (the default), hired, leased for up to
12 months, or borrowed for a fee. Hire, lease and borrowing are paid for by time, so such a line carries
its hire terms: the units hired, the dates, the supplier's rate basis (hour, day, week or month), the
minimum the supplier charges per unit, whether the supplier's operator comes with it (wet hire) and who
fuels it. Its quantity then follows from them: the units times the hire period in the rate basis, at least
the minimum, counted as internal rates count (decision 6: working hours and days on the company's calendar
without its public holidays, a month as the calendar month or 26 working days where the company counts so).
The price procurement gives is the supplier's rate per unit of that basis, so the commitment approved is
the rate times the period, and the purchase order and the supplier's bills count the same units.

What a line asks for (the units, dates, operator and fuel) is the need; the rate basis and minimum are
commercial terms procurement sets with the price. A requisition raised for an approved equipment request
keeps its need as the request approved it.

A lease longer than 12 months is not hired through a project (decision 12, critique 41): it is bought
through the company route of an equipment request and charged to projects by internal hire, so a
requisition line refuses it. A hire is extended by a new requisition, never by amending this one
(critique 22): jakh_resources links the extension to its hire-in.

Cost source (critique 23): a line's commitment, the month-end exposure of its hire-in and its supplier's
bills all report the source the line says: hired in, leased or borrowed.
"""
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError
from odoo.tools.float_utils import float_round

from .resource_workflow import RATE_BASES

ACQUISITIONS = [('purchase', 'Purchase'), ('hire', 'Hire'), ('lease', 'Lease of up to 12 months'), ('borrow', 'Borrowing fee')]
# Paid for by time: these lines carry hire terms and their quantity follows from them.
TIME_BASED = ('hire', 'lease', 'borrow')
# Where their cost comes from: their commitment, receipts (month-end exposure) and bills report it.
ACQUISITION_COST_SOURCES = {'hire': 'hire_in', 'lease': 'lease', 'borrow': 'borrowed'}
HIRE_FUEL = [('company', 'The company'), ('supplier', 'The supplier'), ('na', 'Not applicable')]
# A lease longer than this is bought through the company route and charged by internal hire (decision 12).
LONG_LEASE_DAYS = 365
# The need of a hire line, which a requisition raised for an approved request keeps as approved.
HIRE_NEED_FIELDS = {'jakh_acquisition', 'hire_units', 'hire_from', 'hire_to', 'operator_included', 'fuel_by'}
# What the quantity of a hire line follows.
HIRE_QUANTITY_FIELDS = HIRE_NEED_FIELDS | {'hire_rate_basis', 'minimum_hire_quantity', 'product_id'}


def local_days(company, first, last):
    """Naive UTC moments of the start of ``first`` and the end of ``last`` in the company's time zone."""
    zone = ZoneInfo(company.tz or 'Asia/Dubai')
    start = datetime.combine(first, time.min, tzinfo=zone).astimezone(UTC).replace(tzinfo=None)
    end = datetime.combine(last + timedelta(days=1), time.min, tzinfo=zone).astimezone(UTC).replace(tzinfo=None)
    return start, end


class PurchaseRequestLine(models.Model):
    _inherit = 'jakh.purchase.request.line'

    jakh_acquisition = fields.Selection(ACQUISITIONS, string='Acquired by', required=True, default='purchase',
                                        help='Purchase, or paid for by time: hire, a lease of up to 12 months, or a borrowing fee. '
                                             'Paid for by time, the line gives its hire terms and its quantity follows from them.')
    hire_units = fields.Float(string='Units hired', digits='Product Unit', default=1,
                              help='How many units are hired, leased or borrowed: machines, or items such as props.')
    hire_from = fields.Date(string='Hired from', help='First day of the hire.')
    hire_to = fields.Date(string='Hired until', help='Last day of the hire. A hire runs longer only on a new requisition.')
    hire_rate_basis = fields.Selection(RATE_BASES, string='Rate basis',
                                       help='What the supplier\'s rate is per: hour, day, week or month. Hours and days count working '
                                            'time on the company calendar without its public holidays; a month is the calendar month, '
                                            'or 26 working days where the company counts so. The price is the rate per unit of this basis.')
    minimum_hire_quantity = fields.Float(string='Minimum per unit', digits=(16, 4),
                                         help='The least the supplier charges per unit, in the rate basis (a minimum hire of one month, say).')
    operator_included = fields.Boolean(string='With operator (wet hire)',
                                       help='The supplier\'s operator comes with the unit and is on the supplier\'s bill.')
    fuel_by = fields.Selection(HIRE_FUEL, string='Fuel by', default='company')

    def _jakh_time_based(self):
        self.ensure_one()
        return self.jakh_acquisition in TIME_BASED

    def _jakh_hire_period(self):
        """(start, end) of the hire period as naive UTC moments: the whole local days from its first to its last."""
        self.ensure_one()
        company = self.request_id.project_id.company_id or self.env.company
        return local_days(company, self.hire_from, self.hire_to)

    def _jakh_hire_planned(self):
        """The hire period in the rate basis, for one unit, counted as internal rates count (decision 6)."""
        self.ensure_one()
        start, end = self._jakh_hire_period()
        probe = self.env['jakh.resource.assignment'].sudo().new({'project_id': self.request_id.project_id.id})
        return probe._jakh_period_quantity(start, end, self.hire_rate_basis)

    def _jakh_hire_quantity(self):
        """The quantity a line paid for by time asks for: units times the period, at least the minimum per unit.
        None while its terms are incomplete."""
        self.ensure_one()
        if not (self._jakh_time_based() and self.hire_from and self.hire_to and self.hire_rate_basis and self.hire_to >= self.hire_from):
            return None
        per_unit = max(self._jakh_hire_planned(), self.minimum_hire_quantity or 0.0)
        return float_round(per_unit * (self.hire_units or 0.0), precision_digits=4)

    @api.onchange('jakh_acquisition', 'hire_units', 'hire_from', 'hire_to', 'hire_rate_basis', 'minimum_hire_quantity')
    def _onchange_hire_terms(self):
        quantity = self._jakh_hire_quantity()
        if quantity:
            self.quantity = quantity

    @api.model_create_multi
    def create(self, values_list):
        lines = super().create(values_list)
        lines._jakh_sync_hire_quantity()
        return lines

    def write(self, values):
        if not self.env.su:
            if set(values) & HIRE_NEED_FIELDS:
                # What a requisition raised for an approved request hires stays as the request approved it.
                self.request_id._jakh_refuse_need_change()
            if 'quantity' in values and any(
                    values.get('jakh_acquisition', line.jakh_acquisition) in TIME_BASED for line in self):
                raise AccessError(_('The quantity of a hire, lease or borrowing follows its units, dates and rate basis.'))
        result = super().write(values)
        if set(values) & HIRE_QUANTITY_FIELDS:
            self._jakh_sync_hire_quantity()
        return result

    def _jakh_sync_hire_quantity(self):
        """Bring the quantity of lines paid for by time in line with their terms. Their terms are checked by
        their own rights; the quantity they imply is written as superuser, past the freeze of a requisition's
        need, since it is not a choice anyone makes."""
        for line in self:
            quantity = line._jakh_hire_quantity()
            if quantity is None:
                continue
            if quantity <= 0:
                raise ValidationError(_('%s has no working time in its rate basis from its first to its last day: give other dates '
                                        'or a minimum per unit.', line.display_name))
            if float_round(quantity - line.quantity, precision_digits=4):
                line.sudo().write({'quantity': quantity})

    @api.constrains('jakh_acquisition', 'product_id', 'hire_units', 'hire_from', 'hire_to', 'hire_rate_basis', 'minimum_hire_quantity')
    def _check_hire_terms(self):
        for line in self.filtered(lambda row: row.jakh_acquisition in TIME_BASED):
            if line.product_id.type != 'service':
                raise ValidationError(_('%s is hired, leased or borrowed: ask for it as a service product, which is not received into stock.',
                                        line.display_name))
            if not (line.hire_from and line.hire_to and line.hire_rate_basis):
                raise ValidationError(_('Give the first and last day of the hire of %s and the supplier\'s rate basis.', line.display_name))
            if line.hire_to < line.hire_from or (line.hire_units or 0.0) <= 0 or (line.minimum_hire_quantity or 0.0) < 0:
                raise ValidationError(_('A hire ends on or after its first day, for a positive number of units and a minimum that is not '
                                        'negative.'))
            if line.jakh_acquisition == 'lease' and (line.hire_to - line.hire_from).days + 1 > LONG_LEASE_DAYS:
                raise ValidationError(_('A lease of more than 12 months is charged like owned plant (decision 12): it is bought through the '
                                        'company route of an equipment request, not on a project requisition.'))


class PurchaseRequestCost(models.Model):
    _inherit = 'jakh.purchase.request.cost'

    # Procurement sets the supplier's rate basis and minimum with the price, also on a requisition whose need was
    # approved on its request: they are commercial terms, not the need.
    hire_rate_basis = fields.Selection(related='line_id.hire_rate_basis', readonly=False)
    minimum_hire_quantity = fields.Float(related='line_id.minimum_hire_quantity', readonly=False)
    hire_quantity = fields.Float(related='line_id.quantity', string='Quantity')
    jakh_acquisition = fields.Selection(related='line_id.jakh_acquisition')


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    def _jakh_hire_closed(self):
        """Whether this line hires, leases or borrows for a hire-in that is closed: off hire, collected and billed.
        jakh_resources, which keeps hire-ins, answers; without it, never."""
        self.ensure_one()
        return False
