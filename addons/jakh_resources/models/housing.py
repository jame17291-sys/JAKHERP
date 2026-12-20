"""HR-22 (HR Phase 3, December 2026): camps, beds and buses per worker, recharged to the projects.

HR keeps the camps with their beds and the buses with their seats, and gives each worker a bed and a bus seat from a
date. Each camp and bus has a monthly cost from a date (rent, utilities, catering; driver, fuel, hire), set by an HR
manager or Finance. After month end Finance runs "Recharge housing and transport": each worker carries the cost of
their bed and seat for the days held (housing_cost), spread over their work packages by the month's timesheet hours,
as one verified labour cost per work package. It posts when Finance or a Director accepts it, against the housing
and transport recovered account, so camp and bus costs leave overhead as they reach the projects. Empty beds and
seats stay in overhead and the run says how much. Running it again adds only what is still missing. A bed, seat or
cost already recharged is kept as it was: end it, or set a new cost from a later date.
"""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.translate import LazyTranslate

from odoo.addons.jakh_core.models.budget_lines import COST_TYPES
from odoo.addons.jakh_operations.models.procurement import FINANCIAL

from . import housing_cost, labour_trueup

_lt = LazyTranslate('jakh_resources')

KINDS = [('bed', 'Bed'), ('seat', 'Bus seat')]
RECHARGE_COST_TYPES = [(key, label) for key, label in COST_TYPES if key in ('labour', 'preliminaries')]
LOCKED = {'employee_id', 'kind', 'bed_id', 'route_id', 'date_from'}


def _recharged(env, places):
    """The recharge lines (not rejected) that carry the cost of ``places`` (camps, beds, buses or assignments)."""
    assignments = env['jakh.housing.assignment'].sudo()
    for place in places:
        if place._name == 'jakh.camp':
            assignments |= assignments.search([('bed_id.camp_id', '=', place.id)])
        elif place._name == 'jakh.camp.bed':
            assignments |= assignments.search([('bed_id', '=', place.id)])
        elif place._name == 'jakh.transport.route':
            assignments |= assignments.search([('route_id', '=', place.id)])
        else:
            assignments |= place.sudo()
    if not assignments:
        return env['jakh.housing.recharge.line'].sudo()
    return env['jakh.housing.recharge.line'].sudo().search([
        ('assignment_ids', 'in', assignments.ids), ('feed_id.state', '!=', 'rejected')])


def _last_recharged_day(lines):
    return max(housing_cost.month_bounds(month)[1] for month in lines.mapped('month')) if lines else None


class Company(models.Model):
    _inherit = 'res.company'

    jakh_housing_expense_account_id = fields.Many2one('account.account', string='Housing and transport cost account',
                                                      groups=FINANCIAL)
    jakh_housing_recovery_account_id = fields.Many2one('account.account', string='Housing and transport recovered account',
                                                       groups=FINANCIAL)
    jakh_housing_cost_type = fields.Selection(RECHARGE_COST_TYPES, string='Housing and transport cost type',
                                              groups=FINANCIAL)


class Employee(models.Model):
    _inherit = 'hr.employee'

    jakh_housing_ids = fields.One2many('jakh.housing.assignment', 'employee_id', string='Housing and transport',
                                       groups='hr.group_hr_user')


class Camp(models.Model):
    _name = 'jakh.camp'
    _description = 'Camp'
    _inherit = ['mail.thread']
    _order = 'name, id'
    _check_company_auto = True

    name = fields.Char(string='Name', required=True, tracking=True)
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company,
                                 index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    location = fields.Char(string='Location')
    bed_ids = fields.One2many('jakh.camp.bed', 'camp_id', string='Beds')
    rate_ids = fields.One2many('jakh.housing.rate', 'camp_id', string='Monthly cost')
    monthly_cost = fields.Monetary(string='Monthly cost now', compute='_compute_monthly_cost',
                                   help='Rent, utilities, catering and upkeep of the whole camp, from the cost table.')
    bed_count = fields.Integer(string='Beds', compute='_compute_occupancy')
    occupied_count = fields.Integer(string='Occupied today', compute='_compute_occupancy')
    active = fields.Boolean(string='Active', default=True)

    @api.depends('rate_ids.date_from', 'rate_ids.monthly_cost')
    def _compute_monthly_cost(self):
        today = fields.Date.context_today(self)
        for camp in self:
            camp.monthly_cost = camp.rate_ids._jakh_cost_on(today)

    @api.depends('bed_ids.active')
    def _compute_occupancy(self):
        today = fields.Date.context_today(self)
        held = self.env['jakh.housing.assignment']._jakh_held_on(today)
        for camp in self:
            beds = camp.bed_ids.filtered('active')
            camp.bed_count = len(beds)
            camp.occupied_count = len(held.filtered(lambda row: row.bed_id in beds))

    def unlink(self):
        if _recharged(self.env, self):
            raise UserError(self.env._(_lt('Its cost is already recharged to projects. Archive it instead.')))
        return super().unlink()


class CampBed(models.Model):
    _name = 'jakh.camp.bed'
    _description = 'Camp bed'
    _order = 'camp_id, name, id'
    _check_company_auto = True

    name = fields.Char(string='Bed', required=True, help='For example: Block A, room 4, bed 2.')
    camp_id = fields.Many2one('jakh.camp', string='Camp', required=True, ondelete='cascade', index=True,
                              check_company=True)
    company_id = fields.Many2one(related='camp_id.company_id', store=True, index=True)
    active = fields.Boolean(string='Active', default=True)

    _name_in_camp = models.Constraint('UNIQUE(camp_id, name)', 'This camp already has a bed with this name.')

    @api.depends('name', 'camp_id.name')
    def _compute_display_name(self):
        for bed in self:
            bed.display_name = '%s / %s' % (bed.camp_id.name or '', bed.name or '')

    def write(self, values):
        if 'camp_id' in values and _recharged(self.env, self):
            raise UserError(self.env._(_lt('Its cost is already recharged to projects. Archive it instead.')))
        return super().write(values)

    def unlink(self):
        if _recharged(self.env, self):
            raise UserError(self.env._(_lt('Its cost is already recharged to projects. Archive it instead.')))
        return super().unlink()


class TransportRoute(models.Model):
    _name = 'jakh.transport.route'
    _description = 'Worker bus'
    _inherit = ['mail.thread']
    _order = 'name, id'
    _check_company_auto = True

    name = fields.Char(string='Name', required=True, tracking=True, help='For example: Camp 2 to the tower site.')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company,
                                 index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle', check_company=True,
                                 help='Empty for a hired bus.')
    seats = fields.Integer(string='Seats', required=True, default=1, tracking=True)
    rate_ids = fields.One2many('jakh.housing.rate', 'route_id', string='Monthly cost')
    monthly_cost = fields.Monetary(string='Monthly cost now', compute='_compute_monthly_cost',
                                   help='Driver, fuel, upkeep or hire of the bus, from the cost table.')
    occupied_count = fields.Integer(string='Seats taken today', compute='_compute_occupancy')
    active = fields.Boolean(string='Active', default=True)

    @api.depends('rate_ids.date_from', 'rate_ids.monthly_cost')
    def _compute_monthly_cost(self):
        today = fields.Date.context_today(self)
        for route in self:
            route.monthly_cost = route.rate_ids._jakh_cost_on(today)

    def _compute_occupancy(self):
        held = self.env['jakh.housing.assignment']._jakh_held_on(fields.Date.context_today(self))
        for route in self:
            route.occupied_count = len(held.filtered(lambda row: row.route_id == route))

    @api.constrains('seats')
    def _check_seats(self):
        if any(route.seats <= 0 for route in self):
            raise ValidationError(self.env._(_lt('A bus needs at least one seat.')))

    def write(self, values):
        if 'seats' in values and _recharged(self.env, self):
            raise UserError(self.env._(_lt('Its cost is already recharged to projects with these seats. Add a new bus '
                                           'instead.')))
        return super().write(values)

    def unlink(self):
        if _recharged(self.env, self):
            raise UserError(self.env._(_lt('Its cost is already recharged to projects. Archive it instead.')))
        return super().unlink()


class HousingRate(models.Model):
    _name = 'jakh.housing.rate'
    _description = 'Camp or bus monthly cost'
    _order = 'date_from desc, id desc'

    camp_id = fields.Many2one('jakh.camp', string='Camp', ondelete='cascade', index=True)
    route_id = fields.Many2one('jakh.transport.route', string='Bus', ondelete='cascade', index=True)
    company_id = fields.Many2one('res.company', string='Company', compute='_compute_company', store=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    date_from = fields.Date(string='From', required=True, default=lambda self: fields.Date.context_today(self).replace(day=1),
                            help='The cost counts for the whole month it starts in, and after.')
    monthly_cost = fields.Monetary(string='Monthly cost', required=True)

    _camp_month_once = models.Constraint('UNIQUE(camp_id, date_from)', 'This camp already has a cost from this date.')
    _route_month_once = models.Constraint('UNIQUE(route_id, date_from)', 'This bus already has a cost from this date.')

    @api.depends('camp_id.company_id', 'route_id.company_id')
    def _compute_company(self):
        for rate in self:
            rate.company_id = rate.camp_id.company_id or rate.route_id.company_id

    def _jakh_cost_on(self, day):
        """The monthly cost in force in ``day``'s month: the latest that starts on or before its last day."""
        last = housing_cost.month_bounds(day)[1]
        rates = self.filtered(lambda rate: rate.date_from <= last).sorted('date_from', reverse=True)
        return rates[:1].monthly_cost

    @api.constrains('camp_id', 'route_id', 'monthly_cost')
    def _check_rate(self):
        for rate in self:
            if bool(rate.camp_id) == bool(rate.route_id):
                raise ValidationError(self.env._(_lt('A monthly cost belongs to one camp or one bus.')))
            if rate.monthly_cost < 0:
                raise ValidationError(self.env._(_lt('A monthly cost cannot be negative.')))

    def _require_cost_rights(self):
        if not (self.env.su or self.env.user.has_group('hr.group_hr_manager')
                or self.env.user.has_group('jakh_core.group_finance')):
            raise AccessError(self.env._(_lt('An HR manager or Finance sets camp and bus costs.')))

    def _check_not_recharged(self):
        """A cost already carried by a recharge, for its month or later, stays as it was."""
        for rate in self:
            last = _last_recharged_day(_recharged(self.env, rate.camp_id or rate.route_id))
            if last and rate.date_from <= last:
                raise UserError(self.env._(_lt('This cost is already recharged to projects up to %s. Set a new cost '
                                               'from a later month instead.', last.strftime('%m/%Y'))))

    def _audit(self, operation):
        for rate in self:
            place = rate.camp_id or rate.route_id
            self.env['jakh.audit.event']._append(place.company_id, operation, place, {
                'from': fields.Date.to_string(rate.date_from), 'monthly_cost': rate.monthly_cost})

    @api.model_create_multi
    def create(self, vals_list):
        self._require_cost_rights()
        rates = super().create(vals_list)
        rates._check_not_recharged()
        rates._audit('housing.cost_set')
        return rates

    def write(self, values):
        self._require_cost_rights()
        self._check_not_recharged()
        result = super().write(values)
        self._check_not_recharged()
        self._audit('housing.cost_set')
        return result

    def unlink(self):
        self._require_cost_rights()
        self._check_not_recharged()
        self._audit('housing.cost_removed')
        return super().unlink()


class HousingAssignment(models.Model):
    _name = 'jakh.housing.assignment'
    _description = 'Bed or bus seat of a worker'
    _order = 'date_from desc, id desc'
    _check_company_auto = True

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, index=True, check_company=True)
    company_id = fields.Many2one('res.company', string='Company', required=True, index=True,
                                 default=lambda self: self.env.company)
    kind = fields.Selection(KINDS, string='Type', required=True, default='bed')
    bed_id = fields.Many2one('jakh.camp.bed', string='Bed', check_company=True, index='btree_not_null')
    camp_id = fields.Many2one(related='bed_id.camp_id', string='Camp', store=True)
    route_id = fields.Many2one('jakh.transport.route', string='Bus', check_company=True, index='btree_not_null')
    date_from = fields.Date(string='From', required=True, default=fields.Date.context_today)
    date_to = fields.Date(string='Until', help='Empty while the worker still has it.')
    note = fields.Char(string='Note')

    @api.depends('employee_id', 'kind', 'bed_id', 'route_id')
    def _compute_display_name(self):
        for row in self:
            place = row.bed_id if row.kind == 'bed' else row.route_id
            row.display_name = '%s: %s' % (row.employee_id.name or '', place.display_name or '')

    @api.onchange('employee_id')
    def _onchange_employee(self):
        if self.employee_id:
            self.company_id = self.employee_id.company_id

    @api.model_create_multi
    def create(self, vals_list):
        for values in vals_list:
            if values.get('employee_id'):         # a worker's bed or seat is in their own company
                values['company_id'] = self.env['hr.employee'].browse(values['employee_id']).company_id.id
        return super().create(vals_list)

    @api.model
    def _jakh_held_on(self, day):
        return self.search([('date_from', '<=', day), '|', ('date_to', '=', False), ('date_to', '>=', day)])

    def _overlapping(self, domain):
        self.ensure_one()
        return self.search(domain + [('id', '!=', self.id), ('date_from', '<=', self.date_to or '9999-12-31'),
                                     '|', ('date_to', '=', False), ('date_to', '>=', self.date_from)])

    @api.constrains('employee_id', 'kind', 'bed_id', 'route_id', 'date_from', 'date_to', 'company_id')
    def _check_assignment(self):
        for row in self.sudo():
            if row.kind == 'bed' and (not row.bed_id or row.route_id) or row.kind == 'seat' and (not row.route_id or row.bed_id):
                raise ValidationError(self.env._(_lt('Choose a bed for a bed, or a bus for a bus seat.')))
            if row.date_to and row.date_to < row.date_from:
                raise ValidationError(self.env._(_lt('The end date cannot be before the start date.')))
            if row.employee_id.company_id != row.company_id:
                raise ValidationError(self.env._(_lt("The bed or seat belongs to the employee's company.")))
            if row._overlapping([('employee_id', '=', row.employee_id.id), ('kind', '=', row.kind)]):
                name = row.employee_id.name
                message = _lt('%s already has a bed for some of these dates.', name) if row.kind == 'bed' else \
                    _lt('%s already has a bus seat for some of these dates.', name)
                raise ValidationError(self.env._(message))
            if row.kind == 'bed':
                taken = row._overlapping([('bed_id', '=', row.bed_id.id)])
                if taken:
                    raise ValidationError(self.env._(_lt('%(bed)s is already given to %(employee)s for some of these '
                                                         'dates.', bed=row.bed_id.display_name,
                                                         employee=taken[:1].employee_id.name)))
                continue
            others = row._overlapping([('route_id', '=', row.route_id.id)])
            for day in {row.date_from} | {other.date_from for other in others if other.date_from > row.date_from}:
                if row.date_to and day > row.date_to:
                    continue
                riding = 1 + len(others.filtered(lambda other: other.date_from <= day and (not other.date_to or
                                                                                          other.date_to >= day)))
                if riding > row.route_id.seats:
                    raise ValidationError(self.env._(_lt('%(bus)s has %(seats)s seats, all taken on %(day)s.',
                                                         bus=row.route_id.name, seats=row.route_id.seats,
                                                         day=day.strftime('%d/%m/%Y'))))

    def write(self, values):
        recharged = {row: _last_recharged_day(_recharged(self.env, row)) for row in self}
        if any(recharged.values()):
            if set(values) & LOCKED:
                raise UserError(self.env._(_lt('Its cost is already recharged to projects. End it and give a new bed or '
                                               'seat instead.')))
            if 'date_to' in values:
                end = fields.Date.to_date(values['date_to'])
                for row, last in recharged.items():
                    if last and end and end < last:
                        raise UserError(self.env._(_lt('Its cost is already recharged to projects up to %s. End it on '
                                                       'or after that day.', last.strftime('%d/%m/%Y'))))
        return super().write(values)

    def unlink(self):
        if _recharged(self.env, self):
            raise UserError(self.env._(_lt('Its cost is already recharged to projects. End it instead.')))
        return super().unlink()


class ActualFeedHousing(models.Model):
    _inherit = 'jakh.project.actual.feed'

    source_system = fields.Selection(selection_add=[('housing', 'Housing and transport recharge')],
                                     ondelete={'housing': 'set verified'})


class HousingRechargeLine(models.Model):
    _name = 'jakh.housing.recharge.line'
    _description = 'Housing and transport recharged to a work package'
    _order = 'month desc, employee_id, kind, id'

    company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    month = fields.Date(string='Month', required=True, readonly=True, index=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, readonly=True, index=True)
    kind = fields.Selection(KINDS, string='Type', required=True, readonly=True)
    assignment_ids = fields.Many2many('jakh.housing.assignment', string='Beds and seats', readonly=True)
    wbs_id = fields.Many2one('jakh.wbs', string='WBS', required=True, readonly=True)
    project_id = fields.Many2one(related='wbs_id.project_id', string='Project', store=True)
    hours = fields.Float(string='Hours', digits=(10, 2), readonly=True)
    amount = fields.Monetary(string='Amount', readonly=True)
    feed_id = fields.Many2one('jakh.project.actual.feed', string='Project cost', required=True, readonly=True,
                              ondelete='restrict', index=True)
    feed_state = fields.Selection(related='feed_id.state', string='Status')


class HousingRecharge(models.TransientModel):
    _name = 'jakh.housing.recharge'
    _description = 'Recharge housing and transport to projects'

    def _default_month(self):
        return (fields.Date.context_today(self).replace(day=1) - timedelta(days=1)).replace(day=1)

    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    month = fields.Date(string='Month', required=True, default=_default_month,
                        help='Any day of the month; its beds and seats are recharged.')
    journal_id = fields.Many2one('account.journal', domain="[('type', '=', 'general'), ('company_id', '=', company_id)]",
                                 groups=FINANCIAL, default=lambda self: self.env.company.sudo().jakh_labour_journal_id)
    expense_account_id = fields.Many2one('account.account', string='Housing and transport cost account', groups=FINANCIAL,
                                         default=lambda self: self.env.company.sudo().jakh_housing_expense_account_id,
                                         help='Project cost: debited on the work packages.')
    recovery_account_id = fields.Many2one('account.account', string='Housing and transport recovered account',
                                          groups=FINANCIAL,
                                          default=lambda self: self.env.company.sudo().jakh_housing_recovery_account_id,
                                          help='Credited: takes the cost out of camp and bus overhead.')
    cost_type = fields.Selection(RECHARGE_COST_TYPES, string='Cost type', required=True,
                                 default=lambda self: self.env.company.sudo().jakh_housing_cost_type or 'labour',
                                 help='Where the recharge is reported in project budgets.')
    summary = fields.Text(string='Summary', compute='_compute_summary')

    @api.model_create_multi
    def create(self, vals_list):
        if not (self.env.user.has_group('hr.group_hr_manager') or self.env.user.has_group('jakh_core.group_finance')):
            raise AccessError(self.env._(_lt('Finance recharges housing and transport to projects.')))
        return super().create(vals_list)

    def _plan(self):
        """({(employee, kind): labour_trueup.TrueUp}, {(employee, kind): assignments}, {employee: {wbs id: hours}},
        cost of empty places). Read as superuser after the role check: the run shows totals and names only."""
        self.ensure_one()
        first, last = housing_cost.month_bounds(self.month)
        days = last.day
        held = self.env['jakh.housing.assignment'].sudo().search([
            ('company_id', '=', self.company_id.id), ('date_from', '<=', last),
            '|', ('date_to', '=', False), ('date_to', '>=', first)])
        cost, sources = defaultdict(Decimal), defaultdict(lambda: self.env['jakh.housing.assignment'].sudo())
        places = {}
        for row in held:
            place = row.bed_id.camp_id if row.kind == 'bed' else row.route_id
            if place not in places:
                count = len(place.bed_ids) if row.kind == 'bed' else place.seats
                places[place] = (Decimal(str(place.rate_ids._jakh_cost_on(first) or 0)), count)
            monthly, count = places[place]
            share = housing_cost.place_cost(monthly, count, days,
                                            housing_cost.days_held(row.date_from, row.date_to, first, last))
            cost[row.employee_id, row.kind] += share
            sources[row.employee_id, row.kind] |= row
        Camp, Route = self.env['jakh.camp'].sudo(), self.env['jakh.transport.route'].sudo()
        for place in list(Camp.search([('company_id', '=', self.company_id.id)])) + list(Route.search([
                ('company_id', '=', self.company_id.id)])):
            if place not in places:
                places[place] = (Decimal(str(place.rate_ids._jakh_cost_on(first) or 0)), 0)
        empty = sum((monthly for monthly, _count in places.values()), Decimal(0)) - sum(cost.values(), Decimal(0))

        employees = {employee for employee, _kind in cost}
        lines = self.env['account.analytic.line'].sudo().search([
            ('company_id', '=', self.company_id.id), ('project_id', '!=', False),
            ('employee_id', 'in', [employee.id for employee in employees]), ('date', '>=', first), ('date', '<=', last)])
        by_employee = lines.grouped('employee_id')
        earlier = defaultdict(Decimal)
        for line in self.env['jakh.housing.recharge.line'].sudo().search([
                ('company_id', '=', self.company_id.id), ('month', '=', first), ('feed_id.state', '!=', 'rejected')]):
            earlier[line.employee_id, line.kind] += Decimal(str(line.amount))
        results, hours = {}, {}
        for (employee, kind), amount in cost.items():
            mine = by_employee.get(employee, lines.browse())
            wbs_hours = defaultdict(float)
            for line in mine.filtered('jakh_wbs_id'):
                wbs_hours[line.jakh_wbs_id.id] += line.unit_amount
            hours[employee] = dict(wbs_hours)
            results[employee, kind] = labour_trueup.true_up(
                amount, dict(wbs_hours), sum(mine.filtered(lambda line: not line.jakh_wbs_id).mapped('unit_amount')),
                earlier[employee, kind])
        return results, sources, hours, max(empty, Decimal(0))

    @api.depends('company_id', 'month')
    def _compute_summary(self):
        for run in self:
            if not run.month or not run.company_id:
                run.summary = False
                continue
            results, _sources, _hours, empty = run.sudo()._plan()
            if not results:
                run.summary = self.env._(_lt('No worker had a bed or bus seat in %s.',
                                             housing_cost.month_bounds(run.month)[0].strftime('%m/%Y')))
                continue
            amount = sum((sum(result.amounts.values(), Decimal(0)) for result in results.values()), Decimal(0))
            ready = {employee for (employee, _kind), result in results.items() if result.amounts}
            text = [self.env._(_lt('%(amount)s of housing and transport is ready to recharge for %(count)s employees.',
                                   amount='{:,.2f}'.format(amount), count=len(ready)))]
            idle = sorted({employee.name for (employee, _kind), result in results.items()
                           if result.note == 'no_project_time'})
            if idle:
                text.append(self.env._(_lt('No project time this month, so their housing and transport stay in '
                                           'overhead: %(names)s.', names=', '.join(idle))))
            over = sorted({employee.name for (employee, _kind), result in results.items()
                           if result.note == 'over_charged'})
            if over:
                text.append(self.env._(_lt('Already recharged more than their beds and seats now cost: %(names)s. '
                                           'Check the monthly costs.', names=', '.join(over))))
            if empty:
                text.append(self.env._(_lt('%(amount)s of camp and bus cost is for empty beds and seats and stays in '
                                           'overhead.', amount='{:,.2f}'.format(empty))))
            run.summary = '\n'.join(text)

    def action_recharge(self):
        self.ensure_one()
        if not self.env.user.has_group('jakh_core.group_finance'):
            raise AccessError(self.env._(_lt('Finance recharges housing and transport to projects.')))
        if self.company_id not in self.env.companies:
            raise UserError(self.env._(_lt('Choose one of your selected companies.')))
        config = self.sudo()
        if not (config.journal_id and config.expense_account_id and config.recovery_account_id):
            raise UserError(self.env._(_lt('Choose the journal, the housing and transport cost account and the '
                                           'recovered account first.')))
        results, sources, hours, _empty = self._plan()
        per_wbs = defaultdict(list)
        for (employee, kind), result in results.items():
            for wbs_id, amount in result.amounts.items():
                per_wbs[wbs_id].append((employee, kind, hours[employee][wbs_id], amount))
        if not per_wbs:
            raise UserError(self.env._(_lt('Nothing more of this month is waiting to be recharged to projects.')))
        first, last = housing_cost.month_bounds(self.month)
        Feed, Wbs = self.env['jakh.project.actual.feed'], self.env['jakh.wbs'].sudo()
        held, feeds = [], Feed.browse()
        for wbs_id in sorted(per_wbs):
            wbs = Wbs.browse(wbs_id)
            if wbs.state != 'released':
                held.append(self.env._(_lt('%s is not released.', wbs.display_name)))
                continue
            try:
                wbs.project_id._jakh_assert_open()
            except UserError as error:
                held.append(str(error))
                continue
            rows = per_wbs[wbs_id]
            prefix = 'housing:%s:%s' % (fields.Date.to_string(first), wbs.id)
            earlier = Feed.sudo().search_count([('company_id', '=', self.company_id.id), ('source_system', '=', 'housing'),
                                                 ('external_id', '=like', prefix + '%')])
            feed = Feed.create({
                'name': self.env._(_lt('Housing and transport %(month)s to %(wbs)s', month=first.strftime('%m/%Y'),
                                       wbs=wbs.display_name)),
                'source_system': 'housing', 'actual_type': 'labour', 'cost_type': self.cost_type,
                'external_id': '%s:%s' % (prefix, earlier + 1), 'source_reference': first.strftime('%m/%Y'),
                'project_id': wbs.project_id.id, 'wbs_id': wbs.id, 'work_date': last,
                'resource_reference': ', '.join(sorted({employee.name for employee, _k, _h, _a in rows}))[:200],
                'quantity': 1, 'unit_label': 'month',
                'amount': float(sum((amount for _e, _k, _h, amount in rows), Decimal(0))),
                'journal_id': config.journal_id.id, 'expense_account_id': config.expense_account_id.id,
                'offset_account_id': config.recovery_account_id.id,
            })
            self.env['jakh.housing.recharge.line'].sudo().create([{
                'company_id': self.company_id.id, 'month': first, 'employee_id': employee.id, 'kind': kind,
                'assignment_ids': [Command.set(sources[employee, kind].ids)], 'wbs_id': wbs.id, 'hours': worked,
                'amount': float(amount), 'feed_id': feed.id} for employee, kind, worked, amount in rows])
            feed.action_submit()
            feeds |= feed
        if not feeds:
            raise UserError('\n'.join(held))
        # The accounts and cost type chosen are remembered for next month.
        self.company_id.sudo().write({'jakh_housing_expense_account_id': config.expense_account_id.id,
                                      'jakh_housing_recovery_account_id': config.recovery_account_id.id,
                                      'jakh_housing_cost_type': self.cost_type})
        self.env['jakh.audit.event']._append(self.company_id, 'housing.recharged', self.company_id, {
            'month': fields.Date.to_string(first), 'feeds': feeds.ids,
            'amount': float(sum((Decimal(str(feed.amount)) for feed in feeds.sudo()), Decimal(0)))})
        action = {'type': 'ir.actions.act_window', 'res_model': Feed._name, 'view_mode': 'list,form',
                  'views': [(False, 'list'), (False, 'form')], 'name': self.env._(_lt('Housing and transport recharged')),
                  'domain': [('id', 'in', feeds.ids)]}
        if not held:
            return action
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': self.env._(_lt('Some housing and transport was not recharged')),
                           'message': '\n'.join(held), 'type': 'warning', 'sticky': True, 'next': action}}
