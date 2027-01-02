"""Hire-ins: plant and items hired from suppliers, on hire and off hire (1 November 2026, plan E6; owner
decisions 2, 3, 6, 12 and 13; critique 22, 23, 25, 41 and 45).

A requisition line that hires, leases for up to 12 months, or borrows for a fee (jakh_operations' hire terms)
becomes a hire-in (``jakh.hire.order``, numbered HIR-) when its purchase order is confirmed: one per order
line, with the supplier, the units, the rate basis, the supplier's rate and minimum, wet or dry and who
fuels it. A lease is a hire with the lease flag; a lease over 12 months is not hired at all: an equipment
request buys it through the company route and it is charged to projects by internal hire (decision 12,
critique 41).

On hire. When the unit arrives, the plant team (or the project's manager, or a Director) puts it on hire.
A machine type named on the hire-in (from its equipment request, or chosen then) makes each unit a machine
of the maintenance register with a plant register entry, owned by the supplier (hired in, or borrowed) at
a zero internal rate, booked to the hire's project and WBS line until the hire's last day. So it can be
entered on site diaries and located on the where-is, and it is never charged by internal hire on top of the
supplier's bill. Items hired without a machine type are followed on the hire-in only.

Off hire. The supplier's off-hire reference and the moment the hire stops (now, or earlier) are entered when
off-hire is requested: the bookings end then and are completed (the unit shows "Hired in, not booked" until it
is collected). A moment typed on the form counts only once the off-hire is requested. Collected (at or after
the off-hire), the units leave the plant and maintenance registers (archived). Closed, the hire-in is done:
its posted bills cover its days on hire, or Finance closes it with the reason they do not (a supplier who
waived days, say). Its orders are not cancelled after that.

Extensions (critique 22). A hire runs longer only on a new requisition, raised from the hire-in for the days
after its last one: procurement prices it and it is approved like any requisition. When its purchase order is
confirmed, the hire-in's last day moves to the extension's, and units on hire are booked for the extra days.
The original requisition, its order and its commitment never change.

Month-end figures (critique 23). On the first of each month a scheduled run records, for every hire-in on
hire, its days on hire up to the end of the month that ended at the supplier's rate, as received cost exposure
in the project-control ledger (a ``receipt`` fact, as goods received are): only the change since the last
run is appended, and it is never reversed when the supplier bills (bills are actual cost, shown beside it).
There is no accrual journal in this version: the ledger is not the general ledger, and the profit and loss
waits for the bill. Days count as internal rates count (decision 6: working days and hours on the company
calendar without its public holidays, a month as the calendar month or 26 working days), frozen when the order
is confirmed as a booking's are when it is allocated, so a later change of calendar or month convention does
not restate past months; the minimum per unit counts once the hire is off. Days beyond the last term are priced
at its rate; an extension's days at its own. A later day already recorded (Finance, between runs) is never gone
back on.

Bills (critique 45). Every posted supplier bill on a hire-in's order lines is checked against its days on hire:
billed beyond the off-hire reference, or beyond both the days on hire and the hire ordered before off-hire,
the hire-in is flagged ("Bills to check"), the project's manager gets a to-do and a draft bill shows the
warning before it is posted. Their rate, taxes and supplier must be the order's (jakh_operations refuses the
bill otherwise), so days are what is checked. Data quality (Z09) lists flagged hire-ins and confirmed order
lines charged to a project that the ledger reports as hired in (an equipment service, not haulage) without
a hire-in.

Reminders. A daily run gives the project's manager and the Plant & Equipment Manager (the plant team) a to-do
when a hire-in on hire is due to end within the company's reminder days, or has passed its last day, and when
a unit off hire is not collected that many days after its off-hire.

Rights (decision 3). Nobody gains rights on bookings, the plant register, maintenance equipment, requisitions
or the ledger: the server checks the caller's role (plant team, project managers, Directors; Finance closes),
writes as superuser and records the real user on the hire-in, the requisition and the audit trail. The plant
team sees quantities and dates, never rates or amounts (decision 2).

Operators (1 November 2026, plan E7). Wet hire is worked by the supplier's operator; dry hire by ours, named on the
hire-in (from its equipment request) before the units go on hire. Lifting equipment goes on hire only with an
operator holding valid licences (operators.py).
"""
import logging
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import SQL
from odoo.tools.float_utils import float_compare, float_round
from odoo.tools.misc import clean_context, format_date

from odoo.addons.jakh_core.workflow import has_server_defaults, local_moment
from odoo.addons.jakh_operations.models.hire_terms import (ACQUISITIONS, HIRE_FUEL, TIME_BASED, local_days, over_twelve_months,
                                                           unit_digits)
from odoo.addons.jakh_operations.models.procurement import FINANCIAL, form_action, lock_records, require_role
from odoo.addons.jakh_operations.models.resource_workflow import MONTH_COUNTS, RATE_BASES, SERVER_BOOKING

from .diary_plant import refuse_read_only
from .plant import BOOKING_READERS

_logger = logging.getLogger(__name__)

# Who puts units on hire, requests their off-hire, records their collection and raises extensions.
HIRE_ROLES = ['group_plant', 'group_manager', 'group_project_manager']
# Who closes a hire-in once its bills are in.
CLOSERS = ['group_manager', 'group_project_manager', 'group_finance']
# Who records the month-end exposure now, between the monthly runs.
EXPOSURE_KEEPERS = ['group_manager', 'group_finance']
# Who reads the purchase order behind a hire-in, and its requisitions.
ORDER_READERS = 'jakh_core.group_financial,jakh_core.group_procurement'
TERM_READERS = 'purchase.group_purchase_user,jakh_core.group_finance'
REQUEST_READERS = ('jakh_core.group_technical,jakh_core.group_project_manager,jakh_core.group_manager,jakh_core.group_plant,'
                   'jakh_core.group_storekeeper,jakh_core.group_finance,jakh_core.group_planner,jakh_core.group_auditor')
STATES = [('draft', 'Waiting for the unit'), ('on_hire', 'On hire'), ('off_hire_requested', 'Off-hire requested'),
          ('collected', 'Collected'), ('closed', 'Closed'), ('cancelled', 'Cancelled')]
# Hire-ins whose days on hire the month-end run records.
EXPOSED_STATES = ('on_hire', 'off_hire_requested', 'collected')
# Hire-ins whose off-hire was requested: their off-hire moment stops the hire. Before, a moment typed on the form does not.
OFF_STATES = ('off_hire_requested', 'collected', 'closed')
# Who closes a hire-in whose posted bills do not cover its days on hire, with the reason.
BILL_WAIVERS = ['group_finance']
BILL_CHECKS = [('ok', 'Matches the days on hire'), ('ahead', 'Billed beyond the days on hire'),
               ('after_off_hire', 'Billed after the off-hire reference')]
# Hired units are owned by the supplier: at a zero internal rate, never charged on top of the supplier's bill.
OWNERSHIP_BY_ACQUISITION = {'hire': 'hired_in', 'lease': 'hired_in', 'borrow': 'borrowed'}
DEFAULT_REMINDER_DAYS = 3
# Cancelling an order through its requisition, or a requisition through its order, applies the hire-in rules once. A Python
# object, so no client context can carry it.
_HIRE_CANCEL = object()


class HireOrder(models.Model):
    _name = 'jakh.hire.order'
    _description = 'Hire-in'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'id desc'
    # The plant team and Finance read hire-ins and discuss them, and get their reminders on them.
    _mail_post_access = 'read'

    name = fields.Char(string='Number', required=True, readonly=True, copy=False, default=lambda self: self.env._('New'))
    company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    project_id = fields.Many2one('project.project', string='Project', required=True, readonly=True, index=True)
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', required=True, readonly=True, check_company=True)
    partner_id = fields.Many2one('res.partner', string='Supplier', required=True, readonly=True)
    product_id = fields.Many2one('product.product', string='Hired as', required=True, readonly=True)
    purchase_line_id = fields.Many2one('purchase.order.line', string='Order line', required=True, readonly=True, index=True,
                                       ondelete='restrict', groups=ORDER_READERS, help='The purchase order line that hired the units.')
    purchase_order_id = fields.Many2one(related='purchase_line_id.order_id', string='Purchase order', groups=ORDER_READERS)
    request_id = fields.Many2one('jakh.purchase.request', string='Requisition', readonly=True, groups=ORDER_READERS)
    equipment_request_line_id = fields.Many2one('jakh.equipment.request.line', string='Request line', readonly=True,
                                                ondelete='set null', groups=REQUEST_READERS)
    equipment_request_id = fields.Many2one(related='equipment_request_line_id.request_id', string='Equipment and tool request',
                                           groups=REQUEST_READERS)
    acquisition = fields.Selection([row for row in ACQUISITIONS if row[0] in TIME_BASED], string='Acquired by', required=True,
                                   readonly=True)
    is_lease = fields.Boolean(string='Lease', compute='_compute_is_lease', store=True,
                              help='A lease of up to 12 months, hired like any hire. Longer leases are bought through the company '
                                   'route and charged by internal hire (decision 12).')
    units = fields.Float(string='Units', digits='Product Unit', readonly=True)
    equipment_category_id = fields.Many2one('maintenance.equipment.category', string='Machine type',
                                            help='The type of machine hired. Each unit becomes a machine of the plant register when it '
                                                 'is put on hire, so it can be entered on site diaries and located. Empty: items, '
                                                 'followed on the hire-in only.')
    unit_reference = fields.Char(string='Supplier\'s unit reference', help='Fleet or plate number of the unit, kept on its machine.')
    operator_included = fields.Boolean(string='With operator (wet hire)', readonly=True)
    # Dry hire: our operator works the units (plan E7). Lifting equipment goes on hire only with an operator holding
    # valid licences; the project manager may name another on each booking later.
    operator_employee_id = fields.Many2one('hr.employee', string='Our operator', check_company=True, tracking=True,
                                           help='For dry hire: who works the units, from the equipment request or named before they go '
                                                'on hire. Lifting equipment goes on hire only with an operator holding valid licences.')
    fuel_by = fields.Selection(HIRE_FUEL, string='Fuel by', readonly=True)
    rate_basis = fields.Selection(RATE_BASES, string='Rate basis', readonly=True)
    unit_rate = fields.Monetary(string='Rate', readonly=True, groups=FINANCIAL, aggregator=False,
                                help='The supplier\'s rate per unit of the rate basis, from the order line. An extension has its own.')
    minimum_quantity = fields.Float(string='Minimum per unit', readonly=True, digits=(16, 4))
    # The day count is frozen when the order is confirmed (decision 6), as a booking's is when it is allocated: a
    # company that changes its working calendar or its month convention later does not restate past months.
    rate_calendar_id = fields.Many2one('resource.calendar', string='Working calendar', readonly=True, copy=False, ondelete='restrict')
    rate_month_count = fields.Selection(MONTH_COUNTS, string='Month rates count', readonly=True, copy=False)
    rate_tz = fields.Char(string='Day count time zone', readonly=True, copy=False)
    hire_from = fields.Date(string='Hired from', compute='_compute_period', store=True,
                            help='First day of the hire ordered.')
    hire_to = fields.Date(string='Hired until', compute='_compute_period', store=True,
                          help='Last day of the hire ordered, extensions included. A hire runs longer only on a new requisition.')
    term_ids = fields.One2many('purchase.order.line', 'jakh_hire_order_id', string='Hire terms', groups=TERM_READERS,
                               help='The order line that hired the units, and those of its extensions.')
    extension_ids = fields.One2many('jakh.purchase.request', 'jakh_hire_order_id', string='Extension requisitions', groups=ORDER_READERS)
    extend_to = fields.Date(string='Extend until', copy=False,
                            help='The new last day. "Raise extension requisition" asks for the days after the current last day '
                                 'on a new requisition.')
    resource_ids = fields.One2many('jakh.site.resource', 'jakh_hire_order_id', string='Hired units', groups=BOOKING_READERS,
                                   context={'active_test': False})
    on_hire_at = fields.Datetime(string='On hire from', copy=False, tracking=True,
                                 help='When the unit arrived. Empty when putting it on hire: now.')
    on_hire_by = fields.Many2one('res.users', string='Put on hire by', readonly=True, copy=False)
    off_hire_at = fields.Datetime(string='Off hire from', copy=False, tracking=True,
                                  help='When the hire stops, as the supplier\'s off-hire reference says. Empty when requesting it: now.')
    off_hire_reference = fields.Char(string='Off-hire reference', copy=False, tracking=True,
                                     help='The supplier\'s off-hire number. Days billed after it are flagged.')
    off_hire_requested_at = fields.Datetime(string='Off-hire requested on', readonly=True, copy=False)
    off_hire_requested_by = fields.Many2one('res.users', string='Off-hire requested by', readonly=True, copy=False)
    collected_at = fields.Datetime(string='Collected on', copy=False, tracking=True,
                                   help='When the supplier took the unit away. Empty when recording it: now.')
    collected_by = fields.Many2one('res.users', string='Collection recorded by', readonly=True, copy=False)
    closed_at = fields.Datetime(string='Closed on', readonly=True, copy=False)
    closed_by = fields.Many2one('res.users', string='Closed by', readonly=True, copy=False)
    close_reason = fields.Text(string='Reason to close without full bills', copy=False, tracking=True, groups=FINANCIAL,
                               help='Finance closes a hire-in whose posted bills do not cover its days on hire (a supplier who waived '
                                    'days, say) only with this reason.')
    state = fields.Selection(STATES, string='Status', required=True, default='draft', readonly=True, tracking=True, index=True, copy=False)
    on_hire_quantity = fields.Float(string='On hire to date', compute='_compute_on_hire_quantity', digits=(16, 2),
                                    help='Units times the days (or hours, weeks, months) on hire up to today or the off-hire, in the '
                                         'rate basis, counted as internal rates count.')
    exposure_date = fields.Date(string='Received to', readonly=True, copy=False,
                                help='The last day the month-end run recorded the days on hire to.')
    received_amount = fields.Monetary(string='Received', compute='_compute_amounts', groups=FINANCIAL,
                                      help='Days on hire recorded as received cost exposure by the month-end runs.')
    billed_quantity = fields.Float(string='Billed quantity', readonly=True, copy=False, digits=(16, 2))
    billed_amount = fields.Monetary(string='Billed', readonly=True, copy=False, groups=FINANCIAL,
                                    help='Posted supplier bills on the hire-in\'s order lines.')
    unbilled_amount = fields.Monetary(string='Received, not billed', compute='_compute_amounts', groups=FINANCIAL,
                                      help='Days on hire recorded at month-end that the supplier has not billed yet.')
    bill_check = fields.Selection(BILL_CHECKS, string='Bill check', required=True, default='ok', readonly=True, copy=False, index=True)
    bill_excess = fields.Float(string='Billed beyond', readonly=True, copy=False, digits=(16, 2),
                               help='In the rate basis: billed beyond the off-hire reference, or before off-hire beyond both the days '
                                    'on hire and the hire ordered.')
    bill_note = fields.Char(string='Bill check note', readonly=True, copy=False)

    # Set by the server only: from the order line, by the actions, or by the bill check.
    _server_fields = {'name', 'company_id', 'project_id', 'wbs_id', 'partner_id', 'product_id', 'purchase_line_id', 'request_id',
                      'equipment_request_line_id', 'acquisition', 'units', 'operator_included', 'fuel_by', 'rate_basis', 'unit_rate',
                      'minimum_quantity', 'rate_calendar_id', 'rate_month_count', 'rate_tz', 'on_hire_by', 'off_hire_requested_at',
                      'off_hire_requested_by', 'collected_by', 'closed_at', 'closed_by', 'state', 'exposure_date', 'billed_quantity',
                      'billed_amount', 'bill_check', 'bill_excess', 'bill_note'}
    # What people enter, by status: the rest follows from the order and the actions.
    _jakh_editable_fields = {'draft': {'equipment_category_id', 'unit_reference', 'on_hire_at', 'extend_to', 'operator_employee_id'},
                 'on_hire': {'unit_reference', 'off_hire_at', 'off_hire_reference', 'extend_to'},
                 'off_hire_requested': {'collected_at'},
                 'collected': {'close_reason'}}

    @api.depends('acquisition')
    def _compute_is_lease(self):
        for hire in self:
            hire.is_lease = hire.acquisition == 'lease'

    @api.depends('term_ids.order_id.state', 'term_ids.jakh_request_line_id.hire_from', 'term_ids.jakh_request_line_id.hire_to')
    def _compute_period(self):
        for hire in self:
            sources = hire._jakh_terms().jakh_request_line_id
            hire.hire_from = min(sources.mapped('hire_from'), default=False)
            hire.hire_to = max(sources.mapped('hire_to'), default=False)

    @api.depends('state', 'on_hire_at', 'off_hire_at', 'units', 'hire_to')
    def _compute_on_hire_quantity(self):
        for hire in self:
            rows = hire._jakh_term_rows(fields.Datetime.now()) if hire.id and hire.on_hire_at else []
            hire.on_hire_quantity = sum(row['quantity'] for row in rows)

    def _compute_amounts(self):
        Entry = self.env['jakh.project.control.entry'].sudo()
        totals = dict(Entry._read_group([('source_model', '=', self._name), ('source_id', 'in', self.ids), ('entry_type', '=', 'receipt')],
                                        ['source_id'], ['amount:sum'])) if self.ids else {}
        for hire in self:
            hire.received_amount = totals.get(hire.id, 0.0)
            hire.unbilled_amount = hire.received_amount - hire.sudo().billed_amount

    @api.model_create_multi
    def create(self, values_list):
        # The server creates hire-ins without the caller's context defaults (clean_context).
        if not self.env.su or has_server_defaults(self.env, self._server_fields):
            raise AccessError(self.env._('Hire-ins are made when their purchase order is confirmed.'))
        for values in values_list:
            values['name'] = self.env['ir.sequence'].next_by_code('jakh.hire.order') or self.env._('New')
        return super().create(values_list)

    def write(self, values):
        if not self.env.su:
            refuse_read_only(self.env)
            # The reason to close without full bills is Finance's; the rest is entered by the plant team and project managers.
            require_role(self.env, BILL_WAIVERS if set(values) == {'close_reason'} else HIRE_ROLES)
            if set(values) & self._server_fields:
                raise AccessError(self.env._('The status, terms and figures of a hire-in are set by its actions.'))
            for hire in self:
                allowed = self._jakh_editable_fields.get(hire.state, set()) | {'message_main_attachment_id'}
                if set(values) - allowed:
                    raise UserError(self.env._('%(hire)s is %(state)s: that does not change now.', hire=hire.name,
                                               state=dict(self._fields['state']._description_selection(self.env))[hire.state]))
            if values.get('equipment_category_id'):
                category = self.env['maintenance.equipment.category'].browse(values['equipment_category_id'])
                if self.filtered(lambda hire: category.company_id and category.company_id != hire.company_id):
                    raise ValidationError(self.env._('Choose a machine type of the hire-in\'s company.'))
        return super().write(values)

    def unlink(self):
        if not self.env.su:
            raise UserError(self.env._('A hire-in is cancelled with its purchase order, never deleted.'))
        return super().unlink()

    # Days, terms and amounts.

    def _jakh_terms(self):
        """The order lines of the hire: the one that hired the units and those of its extensions, in order. Lines of
        cancelled orders are not terms any more."""
        self.ensure_one()
        lines = self.sudo().with_context(active_test=False).term_ids.filtered(lambda line: line.order_id.state != 'cancel')
        return lines.sorted(lambda line: (line.jakh_request_line_id.hire_from or fields.Date.today(), line.id))

    def _jakh_zone(self):
        self.ensure_one()
        return ZoneInfo(self.company_id.tz or 'Asia/Dubai')

    def _jakh_day_start(self, moment):
        """The start of the local day ``moment`` falls in, as a naive UTC moment."""
        zone = self._jakh_zone()
        day = moment.replace(tzinfo=UTC).astimezone(zone).date()
        return datetime.combine(day, time.min, tzinfo=zone).astimezone(UTC).replace(tzinfo=None)

    def _jakh_day_end(self, moment):
        """The end of the last local day a period ending at ``moment`` touches: a day counts whole once it is
        touched, and a period ending at a local midnight does not touch the day that starts then."""
        zone = self._jakh_zone()
        local = moment.replace(tzinfo=UTC).astimezone(zone)
        day = local.date() if local.time() != time.min else local.date() - timedelta(days=1)
        return datetime.combine(day + timedelta(days=1), time.min, tzinfo=zone).astimezone(UTC).replace(tzinfo=None)

    def _jakh_planned_end(self):
        """The end of the hire's last day, as a naive UTC moment."""
        self.ensure_one()
        return local_days(self.company_id, self.hire_to, self.hire_to)[1]

    def _jakh_local_date(self, moment):
        """The local day of ``moment`` in the company's time zone."""
        self.ensure_one()
        return moment.replace(tzinfo=UTC).astimezone(self._jakh_zone()).date()

    def _jakh_today(self):
        self.ensure_one()
        return datetime.now(self._jakh_zone()).date()

    def _jakh_off_hire(self):
        """The moment the hire stops, once its off-hire is requested. A moment typed on the form before that does
        not stop the hire: the unit is still on hire and booked."""
        self.ensure_one()
        return self.off_hire_at if self.state in OFF_STATES else False

    def _jakh_term_rows(self, until=None):
        """What each term of the hire is on hire for, up to ``until`` (a naive UTC moment; the off-hire when it
        comes first, or with no ``until``): one dict per order line with its rate basis, the units times the
        whole local days on hire in that basis (decision 6), its rate and amount. Days before the first term count
        in it, days after the last in the last; the minimum per unit counts once the hire is off within ``until``."""
        self.ensure_one()
        hire = self.sudo()
        terms = hire._jakh_terms()
        if not hire.on_hire_at or not terms:
            return []
        off_at = hire._jakh_off_hire()
        off = off_at and (until is None or off_at <= until)
        stop = off_at if off else (until or fields.Datetime.now())
        start, end = hire._jakh_day_start(hire.on_hire_at), hire._jakh_day_end(stop)
        probe = hire._jakh_day_count()
        currency = hire.company_id.currency_id
        # Counted to the decimals of the order and bill lines, which receive and bill these quantities.
        digits = unit_digits(self.env)
        rows = []
        for index, term in enumerate(terms):
            source = term.jakh_request_line_id
            own_start, own_end = local_days(hire.company_id, source.hire_from, source.hire_to)
            begin = start if index == 0 else max(start, own_start)
            finish = end if index == len(terms) - 1 else min(end, own_end)
            basis = source.hire_rate_basis or hire.rate_basis or 'day'
            per_unit = probe._jakh_period_quantity(begin, finish, basis) if finish > begin else 0.0
            quantity = float_round(per_unit * hire.units, precision_digits=digits)
            if off and quantity:
                quantity = max(quantity, float_round((source.minimum_hire_quantity or 0.0) * hire.units, precision_digits=digits))
            rows.append({'term': term, 'basis': basis, 'quantity': quantity, 'rate': term.price_unit,
                         'amount': currency.round(quantity * term.price_unit), 'ordered': term.product_qty})
        return rows

    def _jakh_day_count(self):
        """An unsaved booking that counts the hire's days as they were counted when its order was confirmed."""
        self.ensure_one()
        hire = self.sudo()
        values = {'project_id': hire.project_id.id}
        if hire.rate_month_count:
            values.update(rate_calendar_id=hire.rate_calendar_id.id, rate_tz=hire.rate_tz, rate_month_count=hire.rate_month_count)
        return self.env['jakh.resource.assignment'].sudo().new(values)

    def _jakh_unit_label(self, basis):
        _ = self.env._
        return {'hour': _('hours'), 'day': _('days'), 'week': _('weeks'), 'month': _('months')}.get(basis, basis)

    # Month-end exposure (critique 23).

    def _jakh_record_exposure(self, as_of):
        """Record the days on hire up to the end of the local day ``as_of`` as received cost exposure: the change
        since the last run is appended, never a reversal for a bill. As superuser; callers check their role."""
        Entry = self.env['jakh.project.control.entry'].sudo()
        recorded = self.browse()
        for hire in self.sudo():
            if hire.state not in EXPOSED_STATES or not hire.on_hire_at:
                continue
            if hire.exposure_date and hire.exposure_date > as_of:
                # Recorded to a later day already (Finance, before the monthly run): never gone back on.
                continue
            hire = hire.with_company(hire.company_id)
            until = local_days(hire.company_id, as_of, as_of)[1]
            if hire.on_hire_at >= until:
                continue
            lock_records(hire, budget=True)
            rows = hire._jakh_term_rows(until)
            facts = Entry.search([('source_model', '=', hire._name), ('source_id', '=', hire.id), ('entry_type', '=', 'receipt')], order='id')
            currency = hire.company_id.currency_id
            delta = currency.round(sum(row['amount'] for row in rows) - sum(facts.mapped('amount')))
            if not currency.is_zero(delta):
                source = hire.purchase_line_id.jakh_request_line_id
                Entry.with_company(hire.company_id)._record(
                    name=hire.name, company=hire.company_id, project=hire.project_id, wbs=hire.wbs_id, entry_type='receipt',
                    amount=delta, quantity=sum(row['quantity'] for row in rows) - sum(facts.mapped('quantity')),
                    source_model=hire._name, source_id=hire.id, source_key='%s:%s:exposure:%d' % (hire._name, hire.id, len(facts)),
                    entry_date=as_of, partner=hire.partner_id, contract=source.contract_line_id.contract_id,
                    contract_line=source.contract_line_id, location=source.location_id, discipline=source.discipline_id,
                    notes=self.env._('Days on hire to %s, not billed', fields.Date.to_string(as_of)))
                recorded |= hire
            if not hire.exposure_date or hire.exposure_date < as_of:
                super(HireOrder, hire).write({'exposure_date': as_of})
            hire._jakh_sync_received()
        return recorded

    @api.model
    def _cron_jakh_hire_exposure(self):
        """Monthly: the days on hire of every hire-in up to the end of the month that ended, as received cost exposure."""
        for company in self.env['res.company'].sudo().search([]):
            today = datetime.now(ZoneInfo(company.tz or 'Asia/Dubai')).date()
            as_of = today.replace(day=1) - timedelta(days=1)
            hires = self.sudo().with_company(company).search([('company_id', '=', company.id), ('state', 'in', EXPOSED_STATES)])
            for hire in hires:
                try:
                    with self.env.cr.savepoint():
                        hire._jakh_record_exposure(as_of)
                        hire._jakh_refresh_bill_check()
                except (UserError, ValidationError, AccessError) as error:
                    _logger.warning('Hire-in %s: month-end exposure not recorded: %s', hire.name, error.args[0] if error.args else error)
        return True

    def action_jakh_record_exposure(self):
        """Finance or a Director records the days on hire up to today, between the monthly runs."""
        require_role(self.env, EXPOSURE_KEEPERS)
        refuse_read_only(self.env)
        self.check_access('read')
        for hire in self:
            hire._jakh_record_exposure(hire._jakh_today())
            hire._jakh_refresh_bill_check()
        return True

    def _jakh_sync_received(self):
        """The days on hire are what each term received: its order line's received quantity follows them up to now or the
        off-hire, as service entries set a subcontract's, so bills and final closure read them."""
        now = fields.Datetime.now()
        digits = unit_digits(self.env)
        for hire in self.sudo().filtered('on_hire_at'):
            for row in hire._jakh_term_rows(now):
                term = row['term']
                if float_compare(term.qty_received_manual, row['quantity'], precision_digits=digits):
                    term.write({'qty_received_manual': row['quantity']})

    def _jakh_release_unused(self):
        """Closing a hire-in releases what each term committed beyond what it cost: its bills, or its days on hire to the
        off-hire when more. The release nets against the term's commitment, in its cost type and source."""
        Entry = self.env['jakh.project.control.entry'].sudo()
        for hire in self.sudo():
            hire = hire.with_company(hire.company_id)
            currency = hire.company_id.currency_id
            rows = {row['term'].id: row for row in hire._jakh_term_rows()}
            bills = hire._jakh_bill_lines()
            for term in hire._jakh_terms():
                source = term.jakh_request_line_id
                cost = source.request_id.cost_ids.filtered(lambda row: row.line_id == source)
                key = '%s:%s:approved_commitment' % (cost._name, cost.id)
                committed = Entry.search([('company_id', '=', hire.company_id.id), ('source_key', '=', key)], limit=1)
                if not committed:
                    continue
                mine = bills.filtered(lambda line: line.purchase_line_id == term)
                row = rows.get(term.id, {'quantity': 0.0, 'amount': 0.0})
                billed = sum(mine.mapped('balance'))
                billed_quantity = sum((-1 if line.move_id.move_type == 'in_refund' else 1) * line.quantity for line in mine)
                used = max(billed, row['amount'])
                if currency.compare_amounts(committed.amount, used) <= 0:
                    continue
                Entry.with_company(hire.company_id)._record(
                    name=self.env._('%s closed', hire.name), company=hire.company_id, project=hire.project_id, wbs=hire.wbs_id,
                    entry_type='commitment', amount=used - committed.amount,
                    quantity=max(billed_quantity, row['quantity']) - committed.quantity, source_model=hire._name, source_id=hire.id,
                    source_key='%s:%s:release:%s' % (hire._name, hire.id, term.id), entry_date=hire._jakh_today(),
                    partner=hire.partner_id, contract=source.contract_line_id.contract_id, contract_line=source.contract_line_id,
                    location=source.location_id, discipline=source.discipline_id, reverses=key,
                    notes=self.env._('Hire closed: what it did not use is no longer committed.'))
                source.request_id._jakh_free_reservation(committed.amount - used)

    # Bill check (critique 45).

    def _jakh_bill_lines(self):
        self.ensure_one()
        return self.env['account.move.line'].sudo().search([
            ('purchase_line_id', 'in', self._jakh_terms().ids), ('parent_state', '=', 'posted'),
            ('move_id.move_type', 'in', ('in_invoice', 'in_refund')), ('display_type', '=', 'product')])

    def _jakh_bill_check(self, extra=None):
        """(check, billed quantity, billed amount, quantity billed beyond, note) for the posted bills on the hire's
        order lines, and ``extra`` bill lines not posted yet. After off-hire, a term may be billed up to its days on
        hire to the off-hire (at least its minimum); before, up to the greater of its days on hire to date and the
        quantity ordered, so bills in advance within the hire ordered pass. Bills keep the order's rate (jakh_operations
        refuses them otherwise), so the days billed are what is checked, to the decimals of bill lines."""
        self.ensure_one()
        _ = self.env._
        hire = self.sudo()
        digits = unit_digits(self.env)
        lines = hire._jakh_bill_lines()
        if extra:
            lines |= extra.filtered(lambda line: line.purchase_line_id in hire._jakh_terms())
        off_at = hire._jakh_off_hire()
        rows = hire._jakh_term_rows(None if off_at else fields.Datetime.now()) if hire.on_hire_at else []
        by_term = {row['term'].id: row for row in rows}
        billed_quantity = billed_amount = excess = 0.0
        notes = []
        for term in hire._jakh_terms():
            mine = lines.filtered(lambda line: line.purchase_line_id == term)
            sign = lambda line: -1 if line.move_id.move_type == 'in_refund' else 1
            quantity = sum(sign(line) * line.quantity for line in mine)
            billed_quantity += quantity
            billed_amount += sum(mine.mapped('balance'))
            row = by_term.get(term.id, {'quantity': 0.0, 'basis': hire.rate_basis, 'ordered': term.product_qty})
            limit = row['quantity'] if off_at else max(row['quantity'], row['ordered'])
            over = float_round(quantity - limit, precision_digits=digits)
            if over > 0:
                excess += over
                notes.append('%g %s' % (over, hire._jakh_unit_label(row['basis'])))
        if not notes:
            return 'ok', billed_quantity, billed_amount, 0.0, False
        if off_at:
            note = _('%(hire)s: %(excess)s billed after the off-hire reference %(reference)s of %(day)s.', hire=hire.name,
                     excess=', '.join(notes), reference=hire.off_hire_reference or '', day=format_date(self.env, hire._jakh_local_date(off_at)))
            return 'after_off_hire', billed_quantity, billed_amount, excess, note
        note = _('%(hire)s: %(excess)s billed beyond both the days on hire and the hire ordered.', hire=hire.name, excess=', '.join(notes))
        return 'ahead', billed_quantity, billed_amount, excess, note

    def _jakh_unbilled_terms(self):
        """'billed/days unit' for each term whose posted bills (net of credits) do not cover its days on hire to the
        off-hire (at least its minimum), to the decimals of bill lines."""
        self.ensure_one()
        hire = self.sudo()
        digits = unit_digits(self.env)
        bills = hire._jakh_bill_lines()
        short = []
        for row in hire._jakh_term_rows():
            mine = bills.filtered(lambda line: line.purchase_line_id == row['term'])
            billed = sum((-1 if line.move_id.move_type == 'in_refund' else 1) * line.quantity for line in mine)
            if float_compare(billed, row['quantity'], precision_digits=digits) < 0:
                short.append('%g/%g %s' % (billed, row['quantity'], hire._jakh_unit_label(row['basis'])))
        return short

    def _jakh_refresh_bill_check(self, notify=False):
        """Store the bill check. ``notify``: a hire-in newly flagged tells its project's manager with a to-do."""
        for hire in self.sudo():
            check, quantity, amount, excess, note = hire._jakh_bill_check()
            flagged = check != 'ok' and hire.bill_check == 'ok'
            super(HireOrder, hire).write({'bill_check': check, 'billed_quantity': quantity, 'billed_amount': amount,
                                          'bill_excess': excess, 'bill_note': note})
            if notify and flagged:
                hire.message_post(body=note)
                manager = hire.project_id.user_id
                if manager and not manager.share:
                    hire._jakh_todo(manager, self.env._('Supplier bill to check'), note)

    # Workflow.

    def _jakh_bookings(self):
        self.ensure_one()
        resources = self.sudo().with_context(active_test=False).resource_ids
        return self.env['jakh.resource.assignment'].sudo().search([('resource_id', 'in', resources.ids)], order='start_at, id')

    def _jakh_book(self, resource, start, end):
        """Book a hired unit to the hire's project and WBS line, at its zero internal rate: it commits nothing. Wet hire
        is worked by the supplier's operator; dry hire by ours, the one its last booking named, else the hire-in's."""
        self.ensure_one()
        Booking = self.env['jakh.resource.assignment'].sudo().with_context(_jakh_server_booking=SERVER_BOOKING)
        last = Booking.search([('resource_id', '=', resource.id), ('state', 'in', ('approved', 'completed'))], order='end_at desc', limit=1)
        operator = last.operator_employee_id or self.sudo().operator_employee_id
        mode = 'supplier' if self.operator_included else 'own' if operator else 'none'
        booking = Booking.create({'name': '%s · %s' % (self.name, resource.name), 'resource_id': resource.id,
                                  'project_id': self.project_id.id, 'wbs_id': self.wbs_id.id, 'start_at': start, 'end_at': end,
                                  'capacity_percent': 100, 'site_reference': self.name, 'operator_mode': mode,
                                  'operator_employee_id': operator.id if mode == 'own' else False})
        booking._jakh_allocate()
        return booking

    def _jakh_register_units(self, moment):
        """Each unit of a machine type a machine of the maintenance register and a plant register entry owned by the
        supplier at a zero internal rate, booked from ``moment`` to the hire's last day."""
        self.ensure_one()
        _ = self.env._
        hire = self.sudo()
        category = hire.equipment_category_id
        if not category:
            return
        if hire.units != int(hire.units):
            raise UserError(_('%s hires machines of a type: hire them as whole units.', hire.name))
        ownership = OWNERSHIP_BY_ACQUISITION[hire.acquisition]
        for index in range(1, int(hire.units) + 1):
            name = '%s · %s' % (category.name, hire.name) + (' (%d)' % index if hire.units > 1 else '')
            equipment = self.env['maintenance.equipment'].sudo().create({
                'name': name, 'category_id': category.id, 'company_id': hire.company_id.id, 'partner_id': hire.partner_id.id,
                'partner_ref': hire.unit_reference or False})
            resource = self.env['jakh.site.resource'].sudo().create({
                'name': name, 'kind': 'plant', 'company_id': hire.company_id.id, 'equipment_id': equipment.id, 'ownership': ownership,
                'owner_partner_id': hire.partner_id.id, 'source_reference': '%s-%d' % (hire.name, index), 'jakh_hire_order_id': hire.id})
            hire._jakh_book(resource, moment, hire._jakh_planned_end())

    def _jakh_check_open(self):
        for hire in self:
            lock_records(hire, budget=True)
            hire.project_id._jakh_assert_open()

    def action_on_hire(self):
        """The unit arrived: put it on hire (its machines in the registers and booked, for a machine type)."""
        require_role(self.env, HIRE_ROLES)
        refuse_read_only(self.env)
        _ = self.env._
        now = fields.Datetime.now()
        for hire in self.with_context(clean_context(self.env.context)):
            hire._jakh_check_open()
            if hire.state != 'draft':
                raise UserError(_('%s is not waiting for its unit.', hire.name))
            moment = hire.on_hire_at or now
            if moment > now:
                raise UserError(_('Put %s on hire when the unit arrives, not before.', hire.name))
            if moment >= hire.sudo()._jakh_planned_end():
                raise UserError(_('%(hire)s ended on %(day)s, before its unit arrived: extend it on a new requisition first.',
                                  hire=hire.name, day=format_date(self.env, hire.hire_to)))
            hire._jakh_register_units(moment)
            super(HireOrder, hire.sudo()).write({'state': 'on_hire', 'on_hire_at': moment, 'on_hire_by': self.env.user.id})
            self.env['jakh.audit.event']._append(hire.company_id, 'hire_order.on_hire', hire, {'at': fields.Datetime.to_string(moment)})
            hire.message_post(body=_('On hire from %(moment)s, put on hire by %(user)s.', moment=local_moment(hire.company_id, moment),
                                     user=self.env.user.name))
        return True

    def action_request_off_hire(self):
        """The supplier was asked to take the unit off hire: from the off-hire moment the hire stops, its bookings end
        and are completed, and days billed after it are flagged."""
        require_role(self.env, HIRE_ROLES)
        refuse_read_only(self.env)
        _ = self.env._
        now = fields.Datetime.now()
        for hire in self.with_context(clean_context(self.env.context)):
            hire._jakh_check_open()
            if hire.state != 'on_hire':
                raise UserError(_('Request the off-hire of a unit on hire.'))
            reference = (hire.off_hire_reference or '').strip()
            if not reference:
                raise UserError(_('Enter the supplier\'s off-hire reference of %s.', hire.name))
            moment = hire.off_hire_at or now
            if moment <= hire.on_hire_at:
                raise UserError(_('%s goes off hire after it went on hire.', hire.name))
            if moment > now:
                # The hire stops when the supplier's off-hire is called, not before: until then the unit is on hire and booked.
                raise UserError(_('Request the off-hire of %s when the hire stops, not before.', hire.name))
            reason = _('Off hire on %(hire)s, reference %(reference)s', hire=hire.name, reference=reference)
            for booking in hire._jakh_bookings().filtered(lambda row: row.state == 'approved'):
                if booking.start_at >= moment:
                    hire._jakh_drop_booking(booking)
                    continue
                if booking.end_at > moment:
                    booking._jakh_close_at(moment, reason)
                hire._jakh_complete(booking, reference)
            super(HireOrder, hire.sudo()).write({'state': 'off_hire_requested', 'off_hire_at': moment, 'off_hire_reference': reference,
                                                 'off_hire_requested_at': now, 'off_hire_requested_by': self.env.user.id})
            self.env['jakh.audit.event']._append(hire.company_id, 'hire_order.off_hire_requested', hire, {
                'at': fields.Datetime.to_string(moment), 'reference': reference})
            hire.message_post(body=_('Off hire from %(moment)s, reference %(reference)s, requested by %(user)s.',
                                     moment=local_moment(hire.company_id, moment), reference=reference, user=self.env.user.name))
            hire._jakh_sync_received()
            hire._jakh_refresh_bill_check(notify=True)
        return True

    @api.model
    def _jakh_drop_booking(self, booking):
        """Cancel a hired unit's booking of days that never came (after its off-hire, or of an extension cancelled
        before it started). At its zero rate nothing was committed or charged; a rate Finance gave is released."""
        booking = booking.sudo()
        booking._transition(state='cancelled')
        booking._jakh_commit(0.0, 0.0)

    def _jakh_complete(self, booking, reference):
        """Complete a hired unit's booking at its off-hire: at its zero rate nothing is charged. One Finance gave a
        rate on purpose that cannot be completed now (hours to enter) is left for the project manager, with a note."""
        booking = booking.sudo().with_context(_jakh_server_booking=SERVER_BOOKING)
        if not booking.completion_reference:
            booking.write({'completion_reference': reference})
        try:
            with self.env.cr.savepoint():
                booking._jakh_complete_by_charges()
        except UserError as error:
            booking.message_post(body=self.env._('Off hire: complete this booking with its evidence. %s', error.args[0]))

    def action_collect(self):
        """The supplier took the unit away: its machines leave the plant and maintenance registers."""
        require_role(self.env, HIRE_ROLES)
        refuse_read_only(self.env)
        _ = self.env._
        now = fields.Datetime.now()
        for hire in self.with_context(clean_context(self.env.context)):
            hire._jakh_check_open()
            if hire.state != 'off_hire_requested':
                raise UserError(_('Record the collection of a unit whose off-hire was requested.'))
            moment = hire.collected_at or now
            if moment > now or moment < hire.off_hire_at:
                raise UserError(_('Record a collection that has happened, at or after the unit\'s off-hire.'))
            resources = hire.sudo().with_context(active_test=False).resource_ids
            resources.equipment_id.write({'active': False})
            resources.write({'active': False})
            super(HireOrder, hire.sudo()).write({'state': 'collected', 'collected_at': moment, 'collected_by': self.env.user.id})
            self.env['jakh.audit.event']._append(hire.company_id, 'hire_order.collected', hire, {'at': fields.Datetime.to_string(moment)})
            hire.message_post(body=_('Collected on %(moment)s, recorded by %(user)s.', moment=local_moment(hire.company_id, moment),
                                     user=self.env.user.name))
        return True

    def action_close(self):
        """The supplier's bills are in: close the hire-in, its last days on hire recorded and what its terms did not use
        released. Its posted bills must cover its days on hire; Finance closes one they do not cover only with a reason.
        Final closure of the project then counts its order lines complete."""
        require_role(self.env, CLOSERS)
        refuse_read_only(self.env)
        _ = self.env._
        for hire in self.with_context(clean_context(self.env.context)):
            hire._jakh_check_open()
            if hire.state != 'collected':
                raise UserError(_('Close a hire-in once its unit is collected and its bills are in.'))
            short = hire._jakh_unbilled_terms()
            reason = (hire.sudo().close_reason or '').strip() if short else ''
            if short and not (reason and any(self.env.user.has_group('jakh_core.' + group) for group in BILL_WAIVERS)):
                raise UserError(_('%(hire)s: the supplier\'s posted bills do not cover its days on hire yet (billed/on hire: %(short)s). '
                                  'Close it when they do, or Finance closes it with the reason to close without full bills.',
                                  hire=hire.name, short=', '.join(short)))
            hire._jakh_record_exposure(hire._jakh_today())
            hire._jakh_refresh_bill_check()
            hire._jakh_release_unused()
            super(HireOrder, hire.sudo()).write({'state': 'closed', 'closed_at': fields.Datetime.now(), 'closed_by': self.env.user.id})
            self.env['jakh.audit.event']._append(hire.company_id, 'hire_order.closed', hire, {
                'bill_check': hire.bill_check, **({'unbilled': short, 'reason': reason} if short else {})})
            hire.message_post(body=_('Closed by %s.', self.env.user.name))
        return True

    # Extensions (critique 22).

    def action_jakh_extend(self):
        """Ask for the days after the hire's last day on a new requisition, which procurement prices and which is
        approved like any other. The hire's last day moves when that requisition's order is confirmed."""
        require_role(self.env, HIRE_ROLES)
        refuse_read_only(self.env)
        _ = self.env._
        made = self.env['jakh.purchase.request']
        for hire in self.with_context(clean_context(self.env.context)):
            hire._jakh_check_open()
            record = hire.sudo()
            if hire.state not in ('draft', 'on_hire'):
                raise UserError(_('Extend a hire-in that is waiting for its unit or on hire.'))
            if not hire.extend_to or hire.extend_to <= record.hire_to:
                raise UserError(_('Enter the new last day of %s, after its current last day.', hire.name))
            if record._jakh_open_extension():
                raise UserError(_('%s is being extended already: its extension requisition is not confirmed yet.', hire.name))
            if hire.acquisition == 'lease' and over_twelve_months(record.hire_from, hire.extend_to):
                raise UserError(_('Extended to %s, the lease would run over 12 months: a lease that long is bought through the company '
                                  'route and charged by internal hire (decision 12).', format_date(self.env, hire.extend_to)))
            original = record.purchase_line_id.jakh_request_line_id
            first = record.hire_to + timedelta(days=1)
            requisition = self.env['jakh.purchase.request'].sudo().create({
                'name': _('%(hire)s extension to %(day)s', hire=hire.name, day=fields.Date.to_string(hire.extend_to)),
                'project_id': record.project_id.id, 'wbs_id': record.wbs_id.id, 'required_date': first,
                'material_plan_reference': hire.name, 'supplier_id': record.partner_id.id, 'jakh_hire_order_id': hire.id,
                'line_ids': [Command.create({
                    'name': _('%(product)s, extension of %(hire)s from %(first)s to %(last)s', product=record.product_id.display_name,
                              hire=hire.name, first=fields.Date.to_string(first), last=fields.Date.to_string(hire.extend_to)),
                    'product_id': record.product_id.id, 'uom_id': record.product_id.uom_id.id, 'jakh_acquisition': hire.acquisition,
                    'hire_units': record.units, 'hire_from': first, 'hire_to': hire.extend_to,
                    'hire_rate_basis': (record._jakh_terms()[-1:].jakh_request_line_id.hire_rate_basis or record.rate_basis),
                    'operator_included': record.operator_included, 'fuel_by': record.fuel_by,
                    'contract_line_id': original.contract_line_id.id, 'location_id': original.location_id.id,
                    'discipline_id': original.discipline_id.id})]})
            super(HireOrder, record).write({'extend_to': False})
            self.env['jakh.audit.event']._append(hire.company_id, 'hire_order.extension_raised', hire, {'requisition': requisition.id})
            note = _('Extension to %(day)s asked for on %(requisition)s by %(user)s. Procurement prices it; the hire runs longer once its '
                     'order is confirmed.', day=format_date(self.env, requisition.line_ids.hire_to), requisition=requisition.name,
                     user=self.env.user.name)
            hire.message_post(body=note)
            requisition.message_post(body=note)
            made |= requisition
        if len(made) == 1 and made.has_access('read'):
            return form_action(made)
        return True

    def _jakh_open_extension(self):
        """An extension requisition of the hire that is not cancelled and whose order line is not a term yet."""
        self.ensure_one()
        terms = self._jakh_terms()
        return self.sudo().extension_ids.filtered(
            lambda requisition: requisition.state != 'cancelled' and not (requisition.purchase_order_id.order_line & terms))

    def _jakh_check_extension(self, requisition):
        """An extension asks for the same product, units, WBS line and supplier, for the days right after the hire's
        last day, while the hire waits for its unit or is on hire. A lease, extended, still runs 12 months at most
        (decision 12): checked here, at submission, approval and order, since its last day is entered on the
        requisition."""
        self.ensure_one()
        _ = self.env._
        hire = self.sudo()
        request = requisition.sudo()
        lines = request.line_ids
        if hire.state not in ('draft', 'on_hire'):
            raise UserError(_('%(hire)s is %(state)s: it is not extended any more. Cancel %(requisition)s.', hire=hire.name,
                              state=dict(STATES)[hire.state], requisition=request.name))
        if (len(lines) != 1 or lines.jakh_acquisition != hire.acquisition or lines.product_id != hire.product_id
                or float_compare(lines.hire_units, hire.units, precision_digits=4) or request.wbs_id != hire.wbs_id
                or (request.supplier_id and request.supplier_id != hire.partner_id)
                or lines.hire_from != hire.hire_to + timedelta(days=1)):
            raise UserError(_('%(requisition)s extends %(hire)s: one line hiring the same units of %(product)s from %(supplier)s on the '
                              'same WBS line, from the day after its last day (%(day)s).', requisition=request.name, hire=hire.name,
                              product=hire.product_id.display_name, supplier=hire.partner_id.display_name,
                              day=format_date(self.env, hire.hire_to)))
        if hire.acquisition == 'lease' and over_twelve_months(hire.hire_from, lines.hire_to):
            raise UserError(_('Extended to %s, the lease would run over 12 months: a lease that long is bought through the company '
                              'route and charged by internal hire (decision 12).', format_date(self.env, lines.hire_to)))

    def _jakh_add_term(self, line):
        """An extension's order line was confirmed: the hire's last day moves, and units on hire are booked for the extra days."""
        self.ensure_one()
        hire = self.sudo()
        line.sudo().write({'jakh_hire_order_id': hire.id})
        hire.invalidate_recordset(['term_ids', 'hire_from', 'hire_to'])
        if hire.state == 'on_hire':
            end = hire._jakh_planned_end()
            for resource in hire.with_context(active_test=False).resource_ids.filtered('active'):
                held = self.env['jakh.resource.assignment'].sudo().search(
                    [('resource_id', '=', resource.id), ('state', 'in', ('approved', 'completed'))], order='end_at desc', limit=1)
                start = held.end_at if held else max(hire.on_hire_at, fields.Datetime.now())
                if start < end:
                    hire._jakh_book(resource, start, end)
        self.env['jakh.audit.event']._append(hire.company_id, 'hire_order.extended', hire, {'order_line': line.id})
        hire.message_post(body=self.env._('Extended to %(day)s by %(order)s.', day=format_date(self.env, hire.hire_to),
                                          order=line.order_id.name))

    @api.model
    def _jakh_create_from_line(self, line):
        """A hire-in for a confirmed order line that hires, leases or borrows."""
        line = line.sudo()
        source = line.jakh_request_line_id
        requisition = source.request_id
        request_line = source.jakh_equipment_request_line_id
        # The day count in force now is frozen on the hire-in.
        probe = self.env['jakh.resource.assignment'].sudo().new({'project_id': requisition.project_id.id})
        calendar, zone = probe._jakh_calendar()
        hire = self.sudo().create({
            'company_id': line.order_id.company_id.id, 'project_id': requisition.project_id.id, 'wbs_id': requisition.wbs_id.id,
            'partner_id': line.order_id.partner_id.id, 'product_id': line.product_id.id, 'purchase_line_id': line.id,
            'request_id': requisition.id, 'equipment_request_line_id': request_line.id,
            'equipment_category_id': request_line.equipment_category_id.id if request_line.kind == 'machine' else False,
            'acquisition': source.jakh_acquisition, 'units': source.hire_units, 'operator_included': source.operator_included,
            'operator_employee_id': (request_line.operator_employee_id.id if request_line.operator_mode == 'own'
                                     and not source.operator_included else False),
            'fuel_by': source.fuel_by, 'rate_basis': source.hire_rate_basis, 'unit_rate': line.price_unit,
            'minimum_quantity': source.minimum_hire_quantity, 'rate_calendar_id': calendar.id, 'rate_tz': zone.key,
            'rate_month_count': '26_days' if probe._jakh_month_26_days() else 'calendar'})
        line.write({'jakh_hire_order_id': hire.id})
        self.env['jakh.audit.event']._append(hire.company_id, 'hire_order.created', hire, {'order_line': line.id})
        hire.message_post(body=self.env._('Hire-in for %(order)s, confirmed by %(user)s. The plant team puts it on hire when the unit '
                                          'arrives.', order=line.order_id.name, user=self.env.user.name))
        return hire

    # Reminders.

    def _jakh_todo(self, user, summary, note, deadline=None):
        """A to-do for ``user`` on the hire, unless one with the same summary is still open."""
        self.ensure_one()
        if self.activity_ids.filtered(lambda activity: activity.user_id == user and activity.summary == summary):
            return
        self.sudo().activity_schedule('mail.mail_activity_data_todo', user_id=user.id, summary=summary, note=note,
                                      date_deadline=deadline or fields.Date.context_today(self))

    def _jakh_reminder_users(self):
        """The project's manager and the Plant & Equipment Manager: the plant team of the hire's company."""
        self.ensure_one()
        plant = self.env.ref('jakh_core.group_plant').sudo().all_user_ids.filtered(
            lambda user: self.company_id in user.company_ids and not user.share and user.active)
        return (self.project_id.user_id | plant).filtered(lambda user: not user.share)

    @api.model
    def _cron_jakh_hire_reminders(self):
        """Daily: to-dos for hires due to end within the company's reminder days or past their last day, and for
        units off hire not collected that many days after their off-hire."""
        _ = self.env._
        for hire in self.sudo().search([('state', 'in', ('on_hire', 'off_hire_requested'))]):
            days = hire.company_id.jakh_hire_reminder_days or DEFAULT_REMINDER_DAYS
            today = hire._jakh_today()
            summary = note = None
            if hire.state == 'on_hire' and hire.hire_to and (hire.hire_to - today).days <= days:
                if hire.hire_to >= today:
                    summary = _('Off-hire due')
                    note = _('%(hire)s (%(supplier)s) ends on %(day)s: request its off-hire, or extend it on a new requisition.',
                             hire=hire.name, supplier=hire.partner_id.name, day=format_date(self.env, hire.hire_to))
                else:
                    summary = _('Off-hire overdue')
                    note = _('%(hire)s (%(supplier)s) ended on %(day)s and is still on hire: request its off-hire, or extend it.',
                             hire=hire.name, supplier=hire.partner_id.name, day=format_date(self.env, hire.hire_to))
            elif hire.state == 'off_hire_requested' and hire.off_hire_at:
                off = hire._jakh_local_date(hire.off_hire_at)
                if (today - off).days >= days:
                    summary = _('Collect the hired unit')
                    note = _('%(hire)s went off hire on %(day)s (reference %(reference)s) and is not collected: ask %(supplier)s to '
                             'collect it.', hire=hire.name, day=format_date(self.env, off), reference=hire.off_hire_reference,
                             supplier=hire.partner_id.name)
            if summary:
                for user in hire._jakh_reminder_users():
                    hire._jakh_todo(user, summary, note)
        return True


class PurchaseRequest(models.Model):
    _inherit = 'jakh.purchase.request'

    jakh_hire_order_id = fields.Many2one('jakh.hire.order', string='Extends hire-in', readonly=True, copy=False, index='btree_not_null',
                                         help='This requisition asks for more days of a hire-in.')

    @api.model_create_multi
    def create(self, values_list):
        if has_server_defaults(self.env, {'jakh_hire_order_id'}) or (
                not self.env.su and any(values.get('jakh_hire_order_id') for values in values_list)):
            raise AccessError(self.env._('A hire-in is extended from the hire-in itself.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su and 'jakh_hire_order_id' in values:
            raise AccessError(self.env._('A hire-in is extended from the hire-in itself.'))
        return super().write(values)

    def action_submit(self):
        for requisition in self.filtered('jakh_hire_order_id'):
            requisition.sudo().jakh_hire_order_id._jakh_check_extension(requisition)
        return super().action_submit()

    def action_approve(self):
        # Its lines can still change while it is submitted: an extension is checked again before it commits.
        for requisition in self.filtered(lambda row: row.jakh_hire_order_id and row.state == 'submitted'):
            requisition.sudo().jakh_hire_order_id._jakh_check_extension(requisition)
        return super().action_approve()

    def action_cancel(self):
        # Cancelling a released requisition cancels its order without the order's own button: the hire-in rules of
        # that button apply here too.
        if self.env.context.get('_jakh_hire_cancel') is _HIRE_CANCEL:
            return super().action_cancel()
        orders = self.sudo().purchase_order_id.filtered(lambda order: order.state != 'cancel')
        prepared = orders._jakh_hire_cancel_check()
        result = super(PurchaseRequest, self.with_context(_jakh_hire_cancel=_HIRE_CANCEL)).action_cancel()
        orders._jakh_hire_cancelled(prepared)
        return result


class PurchaseRequestLine(models.Model):
    _inherit = 'jakh.purchase.request.line'

    jakh_equipment_request_line_id = fields.Many2one('jakh.equipment.request.line', string='Equipment request line', readonly=True,
                                                     copy=False, index='btree_not_null', ondelete='set null',
                                                     help='The line of the approved equipment and tool request this requisition line hires.')

    @api.model_create_multi
    def create(self, values_list):
        if has_server_defaults(self.env, {'jakh_equipment_request_line_id'}) or (
                not self.env.su and any(values.get('jakh_equipment_request_line_id') for values in values_list)):
            raise AccessError(self.env._('Requisitions for a request are raised by its Fulfil.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su and 'jakh_equipment_request_line_id' in values:
            raise AccessError(self.env._('Requisitions for a request are raised by its Fulfil.'))
        return super().write(values)


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    jakh_hire_count = fields.Integer(string='Hire-in count', compute='_compute_jakh_hire_count')

    def _compute_jakh_hire_count(self):
        for order in self:
            order.jakh_hire_count = len(order.sudo().order_line.jakh_hire_order_id)

    def _jakh_hire_lines(self):
        """Lines of requisition orders that hire, lease or borrow."""
        return self.sudo().order_line.filtered(lambda line: line.jakh_request_line_id.jakh_acquisition in TIME_BASED)

    def button_approve(self, force=False):
        # Confirming an order approves it (or a manager does, under double validation): its hire lines become hire-ins
        # then, and an extension is checked against its hire-in first.
        for line in self._jakh_hire_lines():
            requisition = line.jakh_request_line_id.request_id
            if requisition.jakh_hire_order_id:
                requisition.jakh_hire_order_id._jakh_check_extension(requisition)
        result = super().button_approve(force=force)
        Hire = self.env['jakh.hire.order'].sudo().with_context(clean_context(self.env.context))
        for line in self.filtered(lambda order: order.state in ('purchase', 'done'))._jakh_hire_lines().filtered(
                lambda row: not row.jakh_hire_order_id):
            extended = line.jakh_request_line_id.request_id.jakh_hire_order_id
            if extended:
                extended.with_context(clean_context(self.env.context))._jakh_add_term(line)
            else:
                Hire._jakh_create_from_line(line)
        return result

    def _jakh_hire_cancel_check(self):
        """Refuse cancelling the order of a hire-in's days that ran, or of a closed hire-in, whose release already
        netted what its terms did not use (cancelling would release it again). Returns what cancelling then does:
        (hire lines, bookings of days that never came to drop, [(booking, moment, reason)] to end early when they
        run into a cancelled extension's days)."""
        _ = self.env._
        now = fields.Datetime.now()
        drop = self.env['jakh.resource.assignment'].sudo()
        shorten = []
        lines = self.sudo().order_line.filtered(lambda line: line.jakh_hire_order_id and line.order_id.state != 'cancel')
        for line in lines:
            hire = line.jakh_hire_order_id
            if hire.state in ('draft', 'cancelled'):
                continue
            if hire.state == 'closed':
                raise UserError(_('%s is closed: what its orders did not use is released already, so they are not cancelled any more.',
                                  hire.name))
            source = line.jakh_request_line_id
            start = local_days(hire.company_id, source.hire_from, source.hire_from)[0] if source.hire_from else now
            off_at = hire._jakh_off_hire()
            started = start <= now and not (off_at and start >= off_at)
            if line == hire.purchase_line_id or started:
                raise UserError(_('%(hire)s is %(state)s: request its off-hire rather than cancel the order of its days.', hire=hire.name,
                                  state=dict(STATES)[hire.state]))
            for booking in hire._jakh_bookings().filtered(lambda booking: booking.state == 'approved' and booking.end_at > start):
                if booking.start_at >= start:
                    drop |= booking
                else:
                    # Put on hire after the extension was confirmed, the unit was booked in one through its days.
                    shorten.append((booking, start, _('Extension of %s cancelled', hire.name)))
        return lines, drop, shorten

    def _jakh_hire_cancelled(self, prepared):
        """After cancelling: drop and shorten the bookings of days that never came, and cancel hire-ins whose own order went."""
        _ = self.env._
        lines, drop, shorten = prepared
        Hire = self.env['jakh.hire.order']
        for booking in drop.filtered(lambda booking: booking.state == 'approved'):
            Hire._jakh_drop_booking(booking)
        for booking, moment, reason in shorten:
            if booking.state == 'approved' and booking.start_at < moment < booking.end_at:
                booking.sudo()._jakh_close_at(moment, reason)
        for hire in lines.jakh_hire_order_id:
            if hire.state == 'draft' and hire.purchase_line_id in lines:
                super(HireOrder, hire).write({'state': 'cancelled'})
                hire.message_post(body=_('Cancelled with %s.', hire.purchase_line_id.order_id.name))
            elif hire.state != 'cancelled':
                hire.message_post(body=_('An extension order was cancelled: the hire ends on %s.', format_date(self.env, hire.hire_to)))

    def button_cancel(self):
        """A hire-in waiting for its unit is cancelled with its order. One on hire is taken off hire, not cancelled; the
        order of an extension may be cancelled while its days have not started (or start after the off-hire), and its
        bookings with it; a closed hire-in's orders are not cancelled. Cancelling its requisition does the same."""
        if self.env.context.get('_jakh_hire_cancel') is _HIRE_CANCEL:
            return super().button_cancel()
        prepared = self._jakh_hire_cancel_check()
        result = super(PurchaseOrder, self.with_context(_jakh_hire_cancel=_HIRE_CANCEL)).button_cancel()
        self._jakh_hire_cancelled(prepared)
        return result

    def action_jakh_hire_orders(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('jakh_resources.action_hire_orders')
        return action | {'domain': [('id', 'in', self.sudo().order_line.jakh_hire_order_id.ids)], 'context': {}}


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    jakh_hire_order_id = fields.Many2one('jakh.hire.order', string='Hire-in', readonly=True, copy=False, index='btree_not_null',
                                         ondelete='restrict', help='The hire-in whose units, or extra days, this line hires.')

    def _jakh_hire_closed(self):
        self.ensure_one()
        return self.sudo().jakh_hire_order_id.state == 'closed'

    def _prepare_account_move_line(self, move=False):
        """Once a unit is off hire, a new bill starts from its days on hire not billed yet, not from the whole quantity of
        the order: 87 days to June were proposed for a machine that had left in April. The supplier's own figure can still
        be typed, and the hire-in flags what goes beyond the days."""
        values = super()._prepare_account_move_line(move=move)
        hire = self.sudo().jakh_hire_order_id
        off_at = hire and hire._jakh_off_hire()
        if off_at and not (move and move.move_type == 'in_refund'):
            row = next((row for row in hire._jakh_term_rows() if row['term'] == self.sudo()), None)
            billed = sum((-1 if line.move_id.move_type == 'in_refund' else 1) * line.quantity
                         for line in self.sudo().invoice_lines if line.parent_state != 'cancel')
            left = float_round((row['quantity'] if row else 0.0) - billed, precision_digits=unit_digits(self.env))
            if 0 < left < values['quantity']:
                values['quantity'] = left
        return values

    @api.model_create_multi
    def create(self, values_list):
        if has_server_defaults(self.env, {'jakh_hire_order_id'}) or (
                not self.env.su and any(values.get('jakh_hire_order_id') for values in values_list)):
            raise AccessError(self.env._('Order lines join a hire-in when their order is confirmed.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su and 'jakh_hire_order_id' in values:
            raise AccessError(self.env._('Order lines join a hire-in when their order is confirmed.'))
        return super().write(values)


class SiteResource(models.Model):
    _inherit = 'jakh.site.resource'

    jakh_hire_order_id = fields.Many2one('jakh.hire.order', string='Hire-in', readonly=True, copy=False, index='btree_not_null',
                                         ondelete='restrict', help='The hire-in that brought this unit: hired in, or borrowed.')

    @api.model_create_multi
    def create(self, values_list):
        if has_server_defaults(self.env, {'jakh_hire_order_id'}) or (
                not self.env.su and any(values.get('jakh_hire_order_id') for values in values_list)):
            raise AccessError(self.env._('Hired units join the plant register when their hire-in goes on hire.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su and 'jakh_hire_order_id' in values:
            raise AccessError(self.env._('Hired units join the plant register when their hire-in goes on hire.'))
        return super().write(values)


class AccountMove(models.Model):
    _inherit = 'account.move'

    jakh_hire_bill_note = fields.Text(string='Hire-in check', compute='_compute_jakh_hire_bill_note',
                                      help='Days this bill charges beyond the days on hire of its hire-ins.')

    def _jakh_hire_orders(self):
        return self.sudo().invoice_line_ids.purchase_line_id.jakh_hire_order_id

    @api.depends('state', 'move_type', 'invoice_line_ids.quantity', 'invoice_line_ids.price_unit', 'invoice_line_ids.purchase_line_id')
    def _compute_jakh_hire_bill_note(self):
        for move in self:
            notes = []
            if move.move_type in ('in_invoice', 'in_refund'):
                for hire in move._jakh_hire_orders():
                    if move.state == 'draft':
                        check, _quantity, _amount, _excess, note = hire._jakh_bill_check(extra=move.sudo().invoice_line_ids)
                    else:
                        check, note = hire.bill_check, hire.bill_note
                    if check != 'ok' and note:
                        notes.append(note)
            move.jakh_hire_bill_note = '\n'.join(notes) or False

    def _post(self, soft=True):
        result = super()._post(soft=soft)
        self.filtered(lambda move: move.move_type in ('in_invoice', 'in_refund'))._jakh_hire_orders()._jakh_refresh_bill_check(notify=True)
        return result

    def button_draft(self):
        hires = self._jakh_hire_orders()
        result = super().button_draft()
        hires._jakh_refresh_bill_check()
        return result

    def button_cancel(self):
        hires = self._jakh_hire_orders()
        result = super().button_cancel()
        hires._jakh_refresh_bill_check()
        return result


class ProjectControlEntry(models.Model):
    _inherit = 'jakh.project.control.entry'

    @api.model
    def _jakh_infer_dimensions(self, entry_type, source_model, source):
        """The month-end exposure of a hire-in, and its supplier's bills, name its machine when it hired one."""
        values = super()._jakh_infer_dimensions(entry_type, source_model, source)
        hire = None
        if source_model == 'jakh.hire.order':
            hire = source.sudo()
        elif source_model == 'account.move.line':
            hire = source.sudo().purchase_line_id.jakh_hire_order_id
        if hire:
            machines = hire.with_context(active_test=False).resource_ids.equipment_id
            if len(machines) == 1:
                values['equipment_id'] = machines
        return values


class ResourceAssignment(models.Model):
    _inherit = 'jakh.resource.assignment'

    jakh_hire_order_id = fields.Many2one(related='resource_id.jakh_hire_order_id', string='Hire-in')


class DataQualityIssue(models.Model):
    _inherit = 'jakh.data.quality.issue'
    _depends = {
        'jakh.hire.order': ['company_id', 'project_id', 'wbs_id', 'name', 'bill_check', 'billed_amount', 'off_hire_at', 'on_hire_at', 'state',
                            'create_date'],
        'purchase.order.line': ['order_id', 'company_id', 'jakh_wbs_id', 'jakh_cost_type', 'jakh_hire_order_id', 'product_id',
                                'price_subtotal', 'jakh_request_line_id'],
        'purchase.order': ['state', 'date_order', 'name', 'jakh_company_purchase'],
        'jakh.purchase.request.line': ['jakh_acquisition'],
        'product.product': ['product_tmpl_id'],
        'product.template': ['type', 'categ_id'],
        'product.category': ['parent_path', 'jakh_cost_type', 'jakh_is_transport'],
    }

    kind = fields.Selection(selection_add=[('hire_bill_to_check', 'Hire-in billed beyond its days on hire'),
                                           ('hire_without_order', 'Plant hire charged to a project without a hire-in')])

    @api.model
    def _jakh_quality_queries(self):
        # Critique 45 and 59: bills checked against the days on hire, and plant hired outside the hire-in control
        # (ordered from 1 November 2026, when hire-ins began). Plant hire is what the ledger reports as hired in
        # (ProjectControlEntry._jakh_purchase_cost_source): a service of the equipment cost type that is not haulage,
        # judged by its product category's own cost type on a preliminaries line (critique 29), and not hired,
        # leased or borrowed through a requisition, whose confirmed order makes a hire-in.
        return super()._jakh_quality_queries() + [
            SQL("""SELECT hire.id::bigint * 100 + 6, 'hire_bill_to_check', hire.company_id, hire.project_id, hire.wbs_id,
                          COALESCE(CASE WHEN hire.state IN %s THEN hire.off_hire_at END, hire.on_hire_at, hire.create_date)::date,
                          hire.name::varchar,
                          'jakh.hire.order'::varchar, hire.id, hire.billed_amount
                     FROM jakh_hire_order hire
                    WHERE hire.bill_check <> 'ok'""", OFF_STATES),
            SQL("""SELECT line.id::bigint * 100 + 7, 'hire_without_order', line.company_id, wbs.project_id, line.jakh_wbs_id,
                          po.date_order::date, po.name::varchar, 'purchase.order'::varchar, po.id, line.price_subtotal
                     FROM purchase_order_line line
                     JOIN purchase_order po ON po.id = line.order_id
                     JOIN jakh_wbs wbs ON wbs.id = line.jakh_wbs_id
                     JOIN product_product variant ON variant.id = line.product_id
                     JOIN product_template template ON template.id = variant.product_tmpl_id
                     JOIN product_category category ON category.id = template.categ_id
                LEFT JOIN jakh_purchase_request_line request_line ON request_line.id = line.jakh_request_line_id
                    WHERE po.state IN ('purchase', 'done') AND line.jakh_hire_order_id IS NULL AND template.type = 'service'
                      AND NOT COALESCE(po.jakh_company_purchase, FALSE) AND po.date_order >= %s
                      AND COALESCE(request_line.jakh_acquisition, 'purchase') = 'purchase'
                      AND NOT EXISTS (SELECT 1 FROM product_category haulage
                                       WHERE haulage.jakh_is_transport AND category.parent_path LIKE haulage.parent_path || '%%')
                      AND CASE WHEN COALESCE(line.jakh_cost_type, 'preliminaries') = 'preliminaries'
                               THEN (SELECT own.jakh_cost_type FROM product_category own
                                      WHERE own.jakh_cost_type IS NOT NULL AND category.parent_path LIKE own.parent_path || '%%'
                                      ORDER BY length(own.parent_path) DESC LIMIT 1)
                               ELSE line.jakh_cost_type END = 'equipment'""", HIRE_INS_FROM),
        ]


# Hire-ins began on 1 November 2026: plant hired before is not listed as hired outside them.
HIRE_INS_FROM = datetime(2026, 11, 1)


class ResCompany(models.Model):
    _inherit = 'res.company'

    jakh_hire_reminder_days = fields.Integer(
        string='Off-hire reminders (days)', default=DEFAULT_REMINDER_DAYS,
        help='The project manager and the plant team get a to-do this many days before a hire-in ends, and when a unit off hire is '
             'not collected this many days after its off-hire.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_hire_reminder_days = fields.Integer(related='company_id.jakh_hire_reminder_days', readonly=False)
