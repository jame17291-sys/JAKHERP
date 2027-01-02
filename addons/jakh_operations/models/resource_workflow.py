"""Company-scoped labour/plant capacity through verified actual posting.

Internal rates and commitments (31 October 2026, plan E2; owner decisions 2, 4 and 6; critique 15,
17 and 24). Allocating a booking freezes its rate terms (basis, rate, standby rate, minimum quantity)
and its planned quantity: the booked period in the basis' unit, times its share of the unit. A plant
booking then records a commitment of planned quantity x rate on its WBS line, after the company's
budget check (block, warn or off, as for purchase orders). Cancelling it records the negative change,
and so do closing it early (server flows only) and completing it below its commitment; facts are
appended, never edited. A rate card changed later never touches an allocated booking.

Day count (decision 6): hourly rates count working hours, day and week rates working days on the
company's working calendar without its public holidays (the UAE official holidays the company loads),
and a month rate the calendar month, each day of it the booking touches counting whole (decision 7: a
unit on a month rate is charged every day it is on site), or 26 working days where the company counts so.
The calendar, the month convention and the time zone are frozen with the rate terms, so a company that
changes its working week or its month convention later does not re-price bookings already allocated;
public holidays loaded later on that calendar still count.

Only Finance (Directors included) sets internal rates and changes a booking's actual cost, with a
reason (decision 4); project managers read them, and the plant team sees quantities only (decision 2).
jakh_resources takes the rate from approved internal rate cards; without one, the plant register
entry's hourly rate. A booking's actual cost carries its commitment's cost source, so committed and
incurred net by source (hired in, borrowed or internal hire). From plan E3, jakh_resources charges plant
bookings month by month (internal hire charges); completing one then charges what is left, and nobody
types the actual cost of a hired-in or borrowed unit, whose supplier's bill is its cost.

Transfers between sites (plan E5, critique 15 and 40): a transfer ends the releasing project's booking at
dispatch and allocates the receiving project's booking at arrival, for whoever runs it (the plant team
included, decision 3). Those server flows check their caller's role themselves and pass ``SERVER_BOOKING``
in the context, which only Python code can carry; the budget check of the receiving booking ran when the
transfer was approved, so arrival allocates without it (``_jakh_allocate(check_budget=False)``).
"""
import math
from datetime import UTC, timedelta
from zoneinfo import ZoneInfo

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.float_utils import float_round

from odoo.addons.jakh_core.workflow import local_moment
from .procurement import FINANCIAL, form_action, lock_records, require_role
from .execution_controls import _has_server_defaults

RATE_KEEPER = 'jakh_core.group_finance'
RATE_BASES = [('hour', 'Per hour'), ('day', 'Per day'), ('week', 'Per week'), ('month', 'Per month')]
# Where a booking's commitment comes from, by who owns the unit. Leases are charged like owned plant by
# internal hire (decision 12); hired-in and borrowed units start at a zero rate, so they commit only an
# agreed rate Finance gives them.
OWNERSHIP_COST_SOURCES = {'owned': 'internal_hire', 'leased': 'internal_hire', 'hired_in': 'hire_in', 'borrowed': 'borrowed'}
FINANCE_COST_FIELDS = {'actual_cost', 'actual_cost_reason'}
MONTH_COUNTS = [('calendar', 'The calendar month'), ('26_days', '26 working days')]

# Who owns a unit or crew (31 October 2026, plan E1). Hired-in and borrowed units start at a zero
# internal rate: the supplier's bill (or the lender's terms) is their cost, so an internal hire
# charge on top would count it twice. Zero is only a default: the rate is finance data, so a change
# of ownership never clears it behind the back of people who keep rates (decision 2).
OWNERSHIP = [
    ('owned', 'Company-owned'), ('leased', 'Leased'), ('hired_in', 'Hired in'), ('borrowed', 'Borrowed'),
    ('client_free_issue', 'Client free issue'), ('subcontractor', "Subcontractor's"),
]
ZERO_RATE_OWNERSHIP = ('hired_in', 'borrowed')
# Server flows that book units for their caller (transfers between sites, plan E5) put this object in the
# context under '_jakh_server_booking': it skips only the role check of creating and changing bookings.
# A Python object, so no client request can carry it.
SERVER_BOOKING = object()


class SiteResource(models.Model):
    _name = 'jakh.site.resource'
    _description = 'Site labour or plant resource'
    _inherit = ['mail.thread']
    _check_company_auto = True

    name = fields.Char(required=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    kind = fields.Selection([('labour', 'Labour crew'), ('plant', 'Plant / equipment')], required=True, default='plant')
    source_reference = fields.Char(required=True)
    active = fields.Boolean(default=True)
    ownership = fields.Selection(OWNERSHIP, string='Ownership', required=True, default='owned', tracking=True,
                                 help='Who owns this unit or crew. Hired-in and borrowed units start at a zero internal '
                                      'rate, because the supplier\'s bill is their cost.')
    owner_partner_id = fields.Many2one('res.partner', string='Owner', check_company=True, tracking=True,
                                       help='The supplier, lessor, lender, client or subcontractor that owns a unit the company does not own.')
    assignment_ids = fields.One2many('jakh.resource.assignment', 'resource_id', string='Bookings')
    cost_journal_id = fields.Many2one('account.journal', check_company=True, groups=FINANCIAL, domain="[('type','=','general')]")
    expense_account_id = fields.Many2one('account.account', check_company=True, groups=FINANCIAL)
    clearing_account_id = fields.Many2one('account.account', check_company=True, groups=FINANCIAL)
    currency_id = fields.Many2one(related='company_id.currency_id')
    hourly_rate = fields.Monetary(string='Internal hourly rate', groups=FINANCIAL, tracking=True,
                                  help='Cost of one working hour charged to projects when no approved internal rate card applies, '
                                       'and for labour crews. Frozen on each booking when it is allocated. Only Finance sets it.')
    jakh_rate_editable = fields.Boolean(string='Can set the internal rate', compute='_compute_jakh_rate_editable')

    _source_once = models.Constraint('UNIQUE(company_id,source_reference)', 'A site resource reference must be unique within its legal entity.')

    @api.depends_context('uid')
    def _compute_jakh_rate_editable(self):
        editable = self.env.user.has_group(RATE_KEEPER)
        for row in self:
            row.jakh_rate_editable = editable

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su and not self.env.user.has_group(RATE_KEEPER) and any(values.get('hourly_rate') for values in values_list):
            raise AccessError(_('Only Finance sets internal rates; project managers read them.'))
        return super().create(values_list)

    @api.constrains('ownership', 'owner_partner_id')
    def _check_owner(self):
        if self.filtered(lambda row: row.ownership != 'owned' and not row.owner_partner_id):
            raise ValidationError(_('Name the owner of a unit or crew the company does not own.'))

    @api.onchange('ownership')
    def _onchange_ownership_rate(self):
        # Proposed on the form to Finance, who keeps rates; they save it, or set a rate on purpose.
        if self.ownership in ZERO_RATE_OWNERSHIP and self.env.user.has_group(RATE_KEEPER):
            self.hourly_rate = 0
        if self.ownership == 'owned':
            self.owner_partner_id = False

    def _jakh_cost_accounts(self):
        """(journal, cost account, clearing account) for this resource's actual costs: its own finance
        settings. jakh_resources fills the accounts left empty from the machine's category."""
        self.ensure_one()
        resource = self.sudo()
        return resource.cost_journal_id, resource.expense_account_id, resource.clearing_account_id

    def _jakh_cost_type(self):
        """The budget cost type of this resource's actual costs. jakh_resources reads the machine's category."""
        self.ensure_one()
        return 'equipment' if self.kind == 'plant' else 'labour'

    def write(self, values):
        if set(values) & {'company_id', 'kind', 'source_reference'} and self.env['jakh.resource.assignment'].search_count([('resource_id', 'in', self.ids)]):
            raise UserError(_('A resource used by project allocations cannot change its legal entity, type or identity.'))
        if ('hourly_rate' in values and not self.env.su and not self.env.user.has_group(RATE_KEEPER)
                and any(row.sudo().hourly_rate != float(values['hourly_rate'] or 0) for row in self)):
            raise AccessError(_('Only Finance sets internal rates; project managers read them.'))
        if values.get('ownership') in ZERO_RATE_OWNERSHIP and 'hourly_rate' not in values:
            # A unit that becomes hired in or borrowed while it still has an internal rate would be
            # charged twice. The rate is finance data the plant team neither sees nor writes, so it is
            # never cleared for them: the change is refused, and Finance, who keeps rates, clears the rate
            # in the same change (tracked in the chatter). Moving between hired in and borrowed, or
            # re-sending the same ownership, keeps a rate finance set on purpose.
            rated = self.sudo().filtered(lambda row: row.ownership not in ZERO_RATE_OWNERSHIP and row.hourly_rate)
            if rated:
                raise UserError(_('%(resource)s has an internal hourly rate. A hired-in or borrowed unit is costed through '
                                  'its supplier\'s bill, so its rate is cleared in the same change: ask Finance to make it.',
                                  resource=rated[0].display_name))
        return super().write(values)


class ResourceAssignment(models.Model):
    _name = 'jakh.resource.assignment'
    _description = 'Controlled site resource allocation'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'start_at, id'

    name = fields.Char(required=True)
    resource_id = fields.Many2one('jakh.site.resource', required=True, check_company=True, ondelete='restrict')
    project_id = fields.Many2one('project.project', required=True, ondelete='restrict')
    wbs_id = fields.Many2one('jakh.wbs', string='WBS', required=True, check_company=True, ondelete='restrict')
    company_id = fields.Many2one(related='project_id.company_id', store=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    start_at = fields.Datetime(required=True)
    end_at = fields.Datetime(required=True)
    capacity_percent = fields.Float(required=True, default=100)
    site_reference = fields.Char(required=True)
    actual_hours = fields.Float(default=0)
    actual_cost = fields.Monetary(default=0, groups=FINANCIAL, tracking=True,
                                  help='Set when the actual cost is prepared: the frozen rate times the actual hours (hourly rates) '
                                       'or the booked period (day, week and month rates), at least the minimum quantity. '
                                       'Only Finance changes it, with a reason.')
    completion_reference = fields.Char()
    state = fields.Selection([('draft', 'Draft'), ('approved', 'Allocated'), ('completed', 'Actuals prepared'), ('cancelled', 'Cancelled')], default='draft', required=True, readonly=True, tracking=True, string='Status')
    approved_by = fields.Many2one('res.users', readonly=True)
    actual_feed_id = fields.Many2one('jakh.project.actual.feed', readonly=True, copy=False, check_company=True, groups=FINANCIAL)
    # Frozen when the booking is allocated (plan E2). Quantities are for everyone who reads bookings;
    # amounts for people with financial data only (decision 2).
    rate_basis = fields.Selection(RATE_BASES, string='Rate basis', readonly=True, copy=False,
                                  help='Frozen when the booking is allocated. Hour: working hours. Day and week: working days on the '
                                       'company calendar, without public holidays. Month: the calendar month, or 26 working days '
                                       'where the company counts so.')
    unit_rate = fields.Monetary(string='Rate', readonly=True, copy=False, groups=FINANCIAL, aggregator=False,
                                help='Frozen when the booking is allocated, from the internal rate in force on its first day. '
                                     'A rate changed later does not change it.')
    standby_rate = fields.Monetary(string='Standby rate', readonly=True, copy=False, groups=FINANCIAL, aggregator=False,
                                   help='Frozen when the booking is allocated: charged for standby the client or the job causes.')
    minimum_quantity = fields.Float(string='Minimum quantity', readonly=True, copy=False, digits=(16, 2), aggregator=False,
                                    help='Frozen when the booking is allocated: at least this quantity of the rate basis is charged.')
    planned_quantity = fields.Float(string='Planned quantity', readonly=True, copy=False, digits=(16, 4), aggregator=False,
                                    help='Frozen when the booking is allocated: the booked period in the rate basis\' unit, '
                                         'times the share of the unit booked.')
    # The day count is frozen with the rate (decision 6): a company that changes its working calendar or
    # its month convention later does not re-price bookings already allocated.
    rate_calendar_id = fields.Many2one('resource.calendar', string='Working calendar', readonly=True, copy=False, ondelete='restrict',
                                       help='Frozen when the booking is allocated: the company\'s working calendar, on which day and week '
                                            'rates count working days. Public holidays loaded later on it still count.')
    rate_month_count = fields.Selection(MONTH_COUNTS, string='Month rates count', readonly=True, copy=False,
                                        help='Frozen when the booking is allocated: whether a month rate covers the calendar month or '
                                             '26 working days.')
    rate_tz = fields.Char(string='Day count time zone', readonly=True, copy=False)
    committed_cost = fields.Monetary(string='Committed', compute='_compute_committed_cost', groups=FINANCIAL,
                                     help='The commitment this booking holds on its WBS line: planned quantity times the rate, '
                                          'less what cancelling, closing early or completing for less released.')
    actual_cost_override = fields.Boolean(string='Actual cost set by Finance', readonly=True, copy=False, groups=FINANCIAL)
    actual_cost_reason = fields.Text(string='Reason for the actual cost', readonly=True, copy=False, groups=FINANCIAL, tracking=True)
    _server_fields = {'state', 'approved_by', 'actual_feed_id', 'rate_basis', 'unit_rate', 'standby_rate', 'minimum_quantity',
                      'planned_quantity', 'actual_cost_override', 'rate_calendar_id', 'rate_month_count', 'rate_tz'}
    # What still changes on an allocated booking: its completion evidence (Finance's cost aside). jakh_resources adds
    # its operator (plan E7), which it checks again when it changes.
    _jakh_allocated_fields = {'actual_hours', 'completion_reference'}

    def _jakh_server_booking(self):
        return self.env.context.get('_jakh_server_booking') is SERVER_BOOKING

    @api.model_create_multi
    def create(self, values_list):
        if not self._jakh_server_booking():
            require_role(self.env, ['group_manager', 'group_project_manager'])
        if (_has_server_defaults(self.env, self._server_fields | FINANCE_COST_FIELDS)
                or any(set(values) & self._server_fields for values in values_list)):
            raise AccessError(_('Resource-allocation workflow values are assigned by server actions.'))
        if any(values.get(name) for values in values_list for name in FINANCE_COST_FIELDS):
            raise AccessError(_('The actual cost of a booking is set when its actuals are prepared.'))
        records = super().create(values_list)
        records.project_id._jakh_assert_open()
        return records

    def write(self, values):
        self.project_id._jakh_assert_open()
        if not self._jakh_server_booking():
            require_role(self.env, ['group_manager', 'group_project_manager'])
        if set(values) & self._server_fields:
            raise AccessError(_('Use the controlled allocation actions.'))
        if self.filtered(lambda row: row.state in ('completed', 'cancelled')):
            raise UserError(_('Completed or cancelled allocations are immutable.'))
        if self.filtered(lambda row: row.state == 'approved') and set(values) - self._jakh_allocated_fields - FINANCE_COST_FIELDS:
            raise UserError(_('Cancel and replace an approved allocation before changing its resource, timing or scope.'))
        if set(values) & FINANCE_COST_FIELDS and not self.env.su:
            # The amount and its reason go together: a reason alone would make the current amount Finance's.
            self._jakh_check_cost_change(values['actual_cost'] if 'actual_cost' in values else None, values.get('actual_cost_reason'))
            result = super().write({**values, 'actual_cost_override': True})
            self._jakh_audit_cost_change()
            return result
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Only draft resource allocations can be deleted.'))
        return super().unlink()

    @api.constrains('resource_id', 'project_id', 'wbs_id', 'start_at', 'end_at', 'capacity_percent', 'actual_hours', 'actual_cost')
    def _check_assignment(self):
        for row in self:
            if row.wbs_id.project_id != row.project_id or row.resource_id.company_id != row.company_id:
                raise ValidationError(_('A site resource allocation must use the same legal entity, project and WBS.'))
            if (not all(math.isfinite(value) for value in (row.capacity_percent, row.actual_hours, row.actual_cost))
                    or row.start_at >= row.end_at or not 0 < row.capacity_percent <= 100 or row.actual_hours < 0 or row.actual_cost < 0):
                raise ValidationError(_('Use a valid allocation period, capacity between zero and 100, and non-negative actuals.'))

    def _compute_committed_cost(self):
        totals = dict(self.env['jakh.project.control.entry'].sudo()._read_group(
            [('source_model', '=', self._name), ('source_id', 'in', self.ids), ('entry_type', '=', 'commitment')],
            ['source_id'], ['amount:sum'])) if self.ids else {}
        for row in self:
            row.committed_cost = totals.get(row.id, 0.0)

    def _transition(self, **values):
        self.check_access('write')
        result = super().write(values)
        for row in self:
            self.env['jakh.audit.event']._append(row.company_id, 'resource_allocation.' + row.state, row, {'resource': row.resource_id.id})
        return result

    # Rates, quantities and commitments (plan E2).

    def _jakh_rate_terms(self, day):
        """The rate terms frozen on allocation, as field values: here the plant register entry's hourly
        rate. jakh_resources first looks for an approved internal rate card in force on ``day``."""
        self.ensure_one()
        return {'rate_basis': 'hour', 'unit_rate': self.resource_id.sudo().hourly_rate, 'standby_rate': 0.0, 'minimum_quantity': 0.0}

    def _jakh_calendar(self):
        """The working calendar and the time zone in which the booking's days are counted: those frozen
        at allocation, or the company's for a booking allocated before they were frozen."""
        self.ensure_one()
        booking = self.sudo()
        company = self.company_id or self.env.company
        if booking.rate_month_count:
            return booking.rate_calendar_id, ZoneInfo(booking.rate_tz or company.tz or 'Asia/Dubai')
        return company.resource_calendar_id.sudo(), ZoneInfo(company.tz or 'Asia/Dubai')

    def _jakh_month_26_days(self):
        """Whether a month rate counts 26 working days: as frozen at allocation, else the company's setting."""
        self.ensure_one()
        booking = self.sudo()
        if booking.rate_month_count:
            return booking.rate_month_count == '26_days'
        return (self.company_id or self.env.company).jakh_plant_month_26_days

    def _jakh_period_quantity(self, start_at, end_at, basis):
        """The quantity of a period in a rate basis' unit, for the whole unit (decision 6). Hours and
        days are working time on the booking's working calendar, without its public holidays; a week is
        the calendar's working days in a week; a month is the calendar month, or 26 working days."""
        self.ensure_one()
        calendar, zone = self._jakh_calendar()
        start = start_at.replace(tzinfo=UTC).astimezone(zone)
        end = end_at.replace(tzinfo=UTC).astimezone(zone)
        if end <= start:
            return 0.0
        if basis == 'month' and not self._jakh_month_26_days():
            # A month rate covers the calendar month: each local day the booking touches counts whole,
            # as a share of its own month, so a booking over every working day of a month is one month
            # whatever the hours of its first and last day. An end at midnight does not touch that day.
            months, day, last = 0.0, start.date(), (end - timedelta(microseconds=1)).date()
            while day <= last:
                month_end = day + relativedelta(day=31)
                stop = min(last, month_end)
                months += ((stop - day).days + 1) / month_end.day
                day = stop + timedelta(days=1)
            return float_round(months, precision_digits=4)
        if calendar:
            # Native calendar-wide queries have no resource to scope global
            # holidays. Keep absences of other companies out even under sudo.
            company = self.company_id or self.env.company
            work = calendar.get_work_duration_data(
                start, end, compute_leaves=True,
                domain=[('count_as', '=', 'absence'), ('company_id', 'in', [False, company.id])])
            hours, days, week = work['hours'], work['days'], calendar.days_per_week or 6
        else:
            hours = (end - start).total_seconds() / 3600
            days, week = hours / 24, 7
        quantity = {'hour': hours, 'day': days, 'week': days / week, 'month': days / 26}[basis]
        return float_round(quantity, precision_digits=4)

    def _jakh_allocation_terms(self):
        """Rate terms and planned quantity to freeze when this booking is allocated. The rate is the one
        in force on the booking's first day, in the company's time zone."""
        self.ensure_one()
        terms = self._jakh_rate_terms(self.start_at.replace(tzinfo=UTC).astimezone(self._jakh_calendar()[1]).date())
        quantity = self._jakh_period_quantity(self.start_at, self.end_at, terms['rate_basis'])
        terms['planned_quantity'] = float_round(quantity * self.capacity_percent / 100, precision_digits=4)
        # The day count that priced the planned quantity is frozen with it.
        calendar, zone = self._jakh_calendar()
        terms.update(rate_calendar_id=calendar.id, rate_tz=zone.key,
                     rate_month_count='26_days' if self._jakh_month_26_days() else 'calendar')
        return terms

    def _jakh_rated_cost(self, quantity):
        """``quantity`` of the rate basis at the frozen rate, at least the minimum quantity."""
        self.ensure_one()
        booking = self.sudo()
        return self.company_id.currency_id.round(max(quantity, booking.minimum_quantity) * booking.unit_rate)

    def _jakh_actual_quantity(self):
        """What completion charges: the actual hours for an hourly rate, otherwise the booked period."""
        self.ensure_one()
        return self.actual_hours if self.rate_basis in (False, 'hour') else self.planned_quantity

    def _jakh_actual_rated_cost(self):
        self.ensure_one()
        if not self.rate_basis:
            # Allocated before rates were frozen and not taken over at upgrade: the hourly rate as before.
            return self.company_id.currency_id.round(self.actual_hours * self.resource_id.sudo().hourly_rate)
        return self._jakh_rated_cost(self._jakh_actual_quantity())

    def _jakh_charged_by_period(self):
        """Whether this booking is charged by period rather than by one feed at completion. jakh_resources
        charges plant by period (plan E3); labour crews are costed through timesheets."""
        self.ensure_one()
        return False

    def _jakh_complete_by_charges(self):
        """Complete a booking charged by period: jakh_resources."""
        raise UserError(_('Complete an approved allocation with actual hours, cost and source evidence.'))

    def _jakh_commits(self):
        """Plant bookings commit their internal hire. Labour crews are costed through timesheets and
        their own feeds, so their bookings commit nothing."""
        self.ensure_one()
        return self.resource_id.kind == 'plant'

    def _jakh_cost_source(self):
        self.ensure_one()
        return OWNERSHIP_COST_SOURCES.get(self.resource_id.ownership, 'other')

    def _jakh_commit(self, target, quantity, check_budget=False, notes=False):
        """Bring this booking's commitment on its WBS line to ``target`` by appending the change, as
        direct purchase-order lines do. A release nets against the booking's first commitment, in its
        cost type, cost source and machine."""
        self.ensure_one()
        if not self._jakh_commits():
            return
        Entry = self.env['jakh.project.control.entry']
        facts = Entry.sudo().search([('source_model', '=', self._name), ('source_id', '=', self.id),
                                     ('entry_type', '=', 'commitment')], order='id')
        currency = self.company_id.currency_id
        delta = currency.round(target - sum(facts.mapped('amount')))
        if currency.is_zero(delta):
            return
        if delta > 0 and check_budget:
            # The plant team reads bookings but no amounts (decision 2), so a warning on the booking has none.
            self.wbs_id._jakh_check_budget(delta, self.display_name, self,
                                           _('Revise the budget, shorten the booking or book a smaller share of the unit.'),
                                           note_amounts=False)
        reverses = facts[:1].source_key if delta < 0 and facts else None
        Entry._record(
            name=self.name, company=self.company_id, project=self.project_id, wbs=self.wbs_id, entry_type='commitment',
            amount=delta, source_model=self._name, source_id=self.id,
            source_key='%s:%s:commitment:%d' % (self._name, self.id, len(facts)),
            entry_date=fields.Date.context_today(self), quantity=quantity - sum(facts.mapped('quantity')),
            cost_type=None if reverses else self.resource_id._jakh_cost_type(),
            cost_source=None if reverses else self._jakh_cost_source(), reverses=reverses, notes=notes,
        )

    def _jakh_release_unused(self, cost, quantity):
        """Release the part of the commitment above ``cost``; a booking that cost more keeps its commitment."""
        self.ensure_one()
        committed = sum(self.env['jakh.project.control.entry'].sudo().search([
            ('source_model', '=', self._name), ('source_id', '=', self.id), ('entry_type', '=', 'commitment')]).mapped('amount'))
        if cost < committed:
            self._jakh_commit(cost, quantity)

    def _jakh_check_cost_change(self, amount, reason):
        """Finance changes an allocated booking's actual cost, giving the amount (``None``: not given)
        and the reason together."""
        if not self.env.user.has_group(RATE_KEEPER):
            raise AccessError(_('Only Finance changes the actual cost of a booking; it follows the rate frozen at allocation.'))
        if self.filtered(lambda row: row.resource_id.ownership in ZERO_RATE_OWNERSHIP):
            # Critique 25 of the plant plan: the supplier's or lender's bill is their cost, so an amount
            # typed here would count it twice.
            raise UserError(_('A hired-in or borrowed unit is costed through its supplier\'s bill, not by typing its actual cost.'))
        if self.filtered(lambda row: row.state != 'approved'):
            raise UserError(_('Change the actual cost of an allocated booking before its actual cost is prepared.'))
        if amount is None:
            raise UserError(_('Give the actual cost of the booking together with the reason for it.'))
        if not (reason or '').strip():
            raise UserError(_('Give the reason for changing the actual cost of the booking.'))
        if not math.isfinite(amount or 0.0) or (amount or 0.0) < 0:
            raise ValidationError(_('The actual cost of a booking cannot be negative.'))

    def _jakh_audit_cost_change(self):
        for row in self.sudo():
            self.env['jakh.audit.event']._append(row.company_id, 'resource_allocation.actual_cost_set', row, {
                'amount': row.actual_cost, 'reason': row.actual_cost_reason})

    def _jakh_override_actual_cost(self, amount, reason):
        """Finance sets the actual cost of an allocated booking, with a reason. Finance reads bookings
        but does not edit them, so only these values are written, as superuser after the checks; the
        audit event and the chatter name the real user."""
        self.ensure_one()
        self.check_access('read')
        self.project_id._jakh_assert_open()
        lock_records(self, budget=True)
        self._jakh_check_cost_change(amount, reason)
        super(ResourceAssignment, self.sudo()).write({'actual_cost': amount, 'actual_cost_reason': reason.strip(), 'actual_cost_override': True})
        self._jakh_audit_cost_change()
        return True

    def _jakh_close_at(self, moment, reason):
        """End an allocated booking early, at ``moment``, and release the commitment of the time it no
        longer holds. For server flows only (transfers, off-hire and breakdowns, in later slices), which
        check their caller's role first: the change runs as superuser and is audited for the real user."""
        for row in self:
            lock_records(row, budget=True)
            if row.state != 'approved' or not row.start_at < moment < row.end_at:
                raise UserError(_('Only an allocated booking can end early, at a moment within its period.'))
            if not (reason or '').strip():
                raise UserError(_('Give the reason for ending the booking early.'))
            booking = row.sudo()
            quantity = float_round(row._jakh_period_quantity(row.start_at, moment, booking.rate_basis or 'hour')
                                   * row.capacity_percent / 100, precision_digits=4)
            super(ResourceAssignment, booking).write({'end_at': moment, 'planned_quantity': quantity})
            self.env['jakh.audit.event']._append(row.company_id, 'resource_allocation.closed_early', row, {
                'end_at': fields.Datetime.to_string(moment), 'reason': reason})
            booking.message_post(body=_('Ended early on %(moment)s: %(reason)s', moment=local_moment(booking.company_id, moment), reason=reason))
            # The booking keeps at least its minimum, in quantity as in amount.
            booking._jakh_release_unused(booking._jakh_rated_cost(quantity), max(quantity, booking.minimum_quantity))
        return True

    def action_jakh_change_actual_cost(self):
        """Open the dialog in which Finance sets the actual cost, with a reason."""
        self.ensure_one()
        require_role(self.env, ['group_finance'])
        self.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.resource.cost.override', 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new', 'name': _('Change actual cost'),
                'context': {'jakh_assignment_id': self.id}}

    def _jakh_capacity_holdings(self, exclude=None):
        """(start, end, share) of everything else that holds this booking's resource over its period: the
        allocated bookings of its legal entity, less ``exclude``. jakh_resources adds the machines that
        approved transfers between sites hold for their receiving project (plan E5)."""
        self.ensure_one()
        domain = [('resource_id', '=', self.resource_id.id), ('company_id', '=', self.company_id.id),
                  ('state', 'in', ['approved', 'completed']), ('start_at', '<', self.end_at), ('end_at', '>', self.start_at)]
        excluded = (exclude or self.browse()).ids + ([self.id] if isinstance(self.id, int) else [])
        if excluded:
            domain.append(('id', 'not in', excluded))
        return [(other.start_at, other.end_at, other.capacity_percent) for other in self.sudo().search(domain)]

    def _jakh_over_capacity(self, exclude=None):
        """Whether this booking (saved or not) would take its resource beyond its capacity, counted across
        every project of its legal entity; ``exclude`` are bookings that will no longer hold it (a booking a
        transfer ends at dispatch). Only the answer is disclosed: foreign project details do not leave this
        private server check."""
        self.ensure_one()
        holdings = self._jakh_capacity_holdings(exclude)
        points = {self.start_at, self.end_at}
        for start, end, _share in holdings:
            points.update((max(self.start_at, start), min(self.end_at, end)))
        for point in sorted(points)[:-1]:
            total = self.capacity_percent + sum(share for start, end, share in holdings if start <= point < end)
            if total > 100 + 0.000001:
                return True
        return False

    def _jakh_allocate(self, check_budget=True):
        """Allocate draft bookings: capacity across the legal entity, the rate frozen, then the commitment
        after the budget check (``check_budget``: a transfer checked it when it was approved, critique 40).
        Callers check the role of who allocates."""
        for row in self:
            row.project_id._jakh_assert_open(); lock_records(row); lock_records(row.resource_id, budget=True)
            if row.state == 'approved':
                continue
            if row.state != 'draft' or row.wbs_id.state != 'released' or not row.resource_id.active:
                raise UserError(_('Allocate a draft assignment against a released WBS and available resource.'))
            if row._jakh_over_capacity():
                raise UserError(_('This resource is already allocated beyond its available capacity for the requested period.'))
            # The rate in force is frozen with the booking; its commitment waits for the budget check.
            terms = row._jakh_allocation_terms()
            lock_records(row.wbs_id, budget=True)
            row._transition(state='approved', approved_by=self.env.user.id, **terms)
            row._jakh_commit(row._jakh_rated_cost(row.planned_quantity), max(row.planned_quantity, row.minimum_quantity),
                             check_budget=check_budget)
        return True

    def action_approve(self):
        require_role(self.env, ['group_manager', 'group_project_manager'])
        return self._jakh_allocate()

    def action_prepare_actual(self):
        require_role(self.env, ['group_manager', 'group_project_manager'])
        self.ensure_one(); self.project_id._jakh_assert_open(); lock_records(self)
        if self.actual_feed_id:
            return form_action(self.actual_feed_id)
        if self._jakh_charged_by_period():
            # Plant is charged by period (jakh_resources: internal hire charges); completing charges what is left.
            return self._jakh_complete_by_charges()
        if self.state != 'approved' or self.actual_hours <= 0 or not self.completion_reference:
            raise UserError(_('Complete an approved allocation with actual hours, cost and source evidence.'))
        resource = self.resource_id
        booking = self.sudo()
        # The frozen rate prices the booking, unless Finance set its actual cost with a reason.
        actual_cost = booking.actual_cost if booking.actual_cost_override else self._jakh_actual_rated_cost()
        journal, expense_account, clearing_account = resource._jakh_cost_accounts()
        feed = self.env['jakh.project.actual.feed'].create({
            'name': self.name, 'source_system': 'plant' if resource.kind == 'plant' else 'verified',
            'actual_type': resource.kind, 'cost_type': resource._jakh_cost_type(), 'external_id': 'allocation:%s' % self.id,
            'source_reference': self.completion_reference, 'project_id': self.project_id.id, 'wbs_id': self.wbs_id.id,
            'contract_line_id': self.contract_line_id.id, 'location_id': self.location_id.id,
            'discipline_id': self.discipline_id.id,
            'work_date': fields.Date.to_date(self.end_at), 'resource_reference': resource.source_reference,
            'quantity': self.actual_hours, 'unit_label': 'hours', 'amount': actual_cost,
            'journal_id': journal.id, 'expense_account_id': expense_account.id, 'offset_account_id': clearing_account.id,
        })
        feed.action_submit()
        self._transition(state='completed', actual_feed_id=feed.id, actual_cost=actual_cost)
        # What the booking did not use is no longer committed; the feed carries its actual cost.
        self._jakh_release_unused(actual_cost, max(self._jakh_actual_quantity(), self.minimum_quantity))
        return form_action(feed)

    def action_cancel(self):
        require_role(self.env, ['group_manager', 'group_project_manager'])
        for row in self:
            row.project_id._jakh_assert_open(); lock_records(row); lock_records(row.resource_id, budget=True)
            if row.state not in ('draft', 'approved'):
                raise UserError(_('Only uncompleted allocations can be cancelled.'))
            row._transition(state='cancelled')
            row._jakh_commit(0.0, 0.0)
        return True


class ResourceCostOverride(models.TransientModel):
    _name = 'jakh.resource.cost.override'
    _description = 'Change the actual cost of a booking'

    assignment_id = fields.Many2one('jakh.resource.assignment', string='Booking', required=True, readonly=True, ondelete='cascade')
    currency_id = fields.Many2one(related='assignment_id.currency_id')
    actual_cost = fields.Monetary(string='Actual cost', required=True)
    reason = fields.Text(string='Reason', required=True, help='Why the actual cost differs from the frozen rate, for the audit trail.')

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        booking = self.env['jakh.resource.assignment'].browse(self.env.context.get('jakh_assignment_id')).exists()
        if booking:
            booking.check_access('read')
            values.update(assignment_id=booking.id, actual_cost=booking.actual_cost)
        return values

    def action_apply(self):
        self.ensure_one()
        self.assignment_id._jakh_override_actual_cost(self.actual_cost, self.reason)
        return {'type': 'ir.actions.act_window_close'}


class ResCompany(models.Model):
    _inherit = 'res.company'

    jakh_plant_month_26_days = fields.Boolean(
        string='Month rates count 26 working days',
        help='Off: a monthly internal rate covers the calendar month. On: a month is 26 working days on the company\'s '
             'working calendar, without its public holidays.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_plant_month_26_days = fields.Boolean(related='company_id.jakh_plant_month_26_days', readonly=False)
