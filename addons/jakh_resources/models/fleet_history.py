"""Vehicle history to fleet best practice, and driver recharges (R45; the owner's decision of 18 November 2026).

The owner: "where is the car history, services done, fines, accidents cost, deduction on the payslip etc".

Per vehicle (fleet form) and per employee (the employee overview):

- who drove it when: the engine's driver history (assignation log);
- services and maintenance with cost: the engine's service log; leases and insurance: the engine's contracts;
- fuel: a fuel log with litres, price, odometer and the consumption since the previous fill;
- traffic fines (police or RTA) and tolls (Salik in Dubai, Darb in Abu Dhabi): who drove at the time (from the
  driver history), black points, who is responsible, paid or not;
- accidents and insurance claims: repair and other costs, the insurer's recovery, the excess, who was at fault and
  the company's net cost;
- the total cost of ownership: purchase value, contracts, services, fuel, fines and accidents the company bears,
  less what drivers repaid.

A fine or damage the driver is responsible for becomes a **recharge** to the employee: recorded by fleet, submitted,
then approved by an HR manager (the JAKH approval inbox lists it; the person who submitted it never approves it).
An approved recharge is a deduction due from the employee's salary, which payroll takes in instalments. HR records
salary advances and employee loans on the same document (the owner: "advances/loans recorded as deductions due"), so
payroll (R47) reads one list of deductions due. The driver
is told before approval (the recharge records when). Recharges and deductions never post accounting by themselves.

Fleet users record fines, tolls, accidents, fuel and recharges for their vehicles; fleet managers too; HR users
read them for the employee overview, and HR managers approve recharges. A driver reads their own fines and the
recharges submitted to them. Everything stays in its company.
"""
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

FLEET_USER = 'fleet.fleet_group_user'
HR_MANAGER = 'hr.group_hr_manager'
FINE_KINDS = [('traffic', 'Traffic fine'), ('parking', 'Parking fine'), ('salik', 'Salik toll'), ('darb', 'Darb toll')]
TOLLS = ('salik', 'darb')
AUTHORITIES = [('dubai_police', 'Dubai Police'), ('rta', 'Roads and Transport Authority (Dubai)'),
               ('abu_dhabi_police', 'Abu Dhabi Police'), ('itc', 'Integrated Transport Centre (Abu Dhabi)'),
               ('sharjah_police', 'Sharjah Police'), ('other_police', 'Police of another emirate')]
FAULTS = [('driver', 'Our driver'), ('third_party', 'Third party'), ('shared', 'Shared'), ('pending', 'Under investigation')]
CLAIM_STATES = [('none', 'No claim'), ('submitted', 'Claim submitted'), ('approved', 'Claim approved'),
                ('rejected', 'Claim rejected'), ('settled', 'Claim settled')]
RECHARGE_STATES = [('draft', 'Draft'), ('submitted', 'Waiting for approval'), ('approved', 'Approved: deduction due'),
                   ('rejected', 'Rejected'), ('deducted', 'Deducted'), ('cancel', 'Cancelled')]
# Recharges still to recover from the employee's salary.
DUE = ('approved',)
# Federal Decree-Law No. 33 of 2021, Article 25(1): (a) amounts the employer advanced (recovered with the worker's
# written consent, no interest); (h) damage caused by the worker's fault (at most five days' wage a month without a
# court's approval). Article 25(2): all deductions together at most half of the wage.
LEGAL_BASES = [('paid_for_employee', 'Amount paid for the employee'), ('damage', 'Damage caused by the employee')]


def driver_at(vehicle, moment):
    """The employee who drove ``vehicle`` on ``moment`` (a date or datetime) per its driver history, else its
    current driver. Read as superuser: the driver history of a vehicle the user may read, to name who drove."""
    if not vehicle:
        return vehicle.env['hr.employee']
    day = fields.Date.to_date(moment) if moment else fields.Date.context_today(vehicle)
    log = vehicle.env['fleet.vehicle.assignation.log'].sudo().search(
        [('vehicle_id', '=', vehicle.id), ('driver_employee_id', '!=', False), '|', ('date_start', '=', False), ('date_start', '<=', day),
         '|', ('date_end', '=', False), ('date_end', '>=', day)], order='date_start desc, id desc', limit=1)
    employee = log.driver_employee_id or vehicle.sudo().driver_employee_id
    return vehicle.env['hr.employee'].browse(employee.id)


class FleetDriverMixin(models.AbstractModel):
    """A vehicle event with the driver at the time, in the vehicle's company."""
    _name = 'jakh.fleet.event.mixin'
    _description = 'Vehicle event'
    _inherit = ['mail.thread']

    company_id = fields.Many2one('res.company', string='Company', required=True, index=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle', required=True, index=True, check_company=True, tracking=True)
    license_plate = fields.Char(related='vehicle_id.license_plate', string='Plate')
    driver_employee_id = fields.Many2one(
        'hr.employee', string='Driver', index=True, tracking=True, compute='_compute_driver_employee_id', store=True,
        readonly=False, precompute=True, help='Who drove the vehicle then, from its driver history. Change it when someone else did.')

    @api.onchange('vehicle_id')
    def _onchange_jakh_vehicle_company(self):
        for row in self:
            if row.vehicle_id.company_id:
                row.company_id = row.vehicle_id.company_id

    def _jakh_event_moment(self):
        return False

    @api.depends('vehicle_id')
    def _compute_driver_employee_id(self):
        """Who drove the vehicle at the event's moment, again whenever the vehicle or the moment changes (then it can
        be corrected by hand)."""
        for row in self:
            row.driver_employee_id = driver_at(row.vehicle_id, row._jakh_event_moment()) if row.vehicle_id else False


class FleetFine(models.Model):
    _name = 'jakh.fleet.fine'
    _description = 'Traffic fine or toll'
    _inherit = ['jakh.fleet.event.mixin', 'mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'
    _check_company_auto = True

    name = fields.Char(string='Fine or toll number', required=True, tracking=True, copy=False,
                       help='The number on the fine notice or toll statement.')
    kind = fields.Selection(FINE_KINDS, string='Type', required=True, default='traffic', tracking=True)
    authority = fields.Selection(AUTHORITIES, string='Issued by', tracking=True,
                                 help='The police force or transport authority that issued it (tolls: the road toll operator).')
    date = fields.Datetime(string='Date and time', required=True, default=fields.Datetime.now, tracking=True)
    location = fields.Char(string='Location')
    description = fields.Char(string='Offence or trip', help='The offence as written on the notice, or the toll gate.')
    black_points = fields.Integer(string='Black points', tracking=True)
    trips = fields.Integer(string='Toll trips', default=1, help='For a toll statement: the number of trips it covers.')
    amount = fields.Monetary(string='Amount', required=True, tracking=True)
    responsibility = fields.Selection([('driver', 'Driver'), ('company', 'Company')], string='Who pays', required=True,
                                      compute='_compute_responsibility', store=True, readonly=False, precompute=True, tracking=True,
                                      help='Traffic and parking fines are the driver\'s unless the company decides otherwise; tolls are '
                                           'the company\'s.')
    state = fields.Selection([('draft', 'Recorded'), ('paid', 'Paid'), ('cancel', 'Cancelled')], string='Status', default='draft',
                             required=True, tracking=True, copy=False)
    paid_date = fields.Date(string='Paid on', tracking=True, copy=False)
    recharge_id = fields.Many2one('jakh.employee.recharge', string='Recharge', readonly=True, copy=False, index='btree_not_null',
                                  check_company=True)
    recharge_state = fields.Selection(RECHARGE_STATES, string='Recharge status', compute='_compute_recharge_state')

    _amount_positive = models.Constraint('CHECK(amount >= 0)', 'A fine or toll cannot be negative.')

    def _jakh_event_moment(self):
        return self.date

    @api.depends('kind')
    def _compute_responsibility(self):
        for fine in self:
            fine.responsibility = 'company' if fine.kind in TOLLS else 'driver'

    @api.depends('vehicle_id', 'date')
    def _compute_driver_employee_id(self):
        super()._compute_driver_employee_id()

    @api.depends('recharge_id.state')
    def _compute_recharge_state(self):
        for fine in self:
            # sudo: the status of the recharge raised from a fine the user may read (fleet users may not read others').
            fine.recharge_state = fine.recharge_id.sudo().state or False

    def action_mark_paid(self):
        self.check_access('write')
        if self.filtered(lambda fine: fine.state != 'draft'):
            raise UserError(self.env._('Only a recorded fine or toll is marked paid.'))
        self.write({'state': 'paid', 'paid_date': fields.Date.context_today(self)})
        return True

    def action_cancel(self):
        self.check_access('write')
        if self.filtered(lambda fine: fine.recharge_id.sudo().state not in (False, 'draft', 'rejected', 'cancel')):
            raise UserError(self.env._('A fine with a recharge in progress cannot be cancelled: cancel the recharge first.'))
        self.write({'state': 'cancel'})
        return True

    def action_reset_to_recorded(self):
        self.check_access('write')
        self.filtered(lambda fine: fine.state == 'cancel').write({'state': 'draft'})
        return True

    def action_jakh_recharge(self):
        """Recharge the fine to the driver who was responsible: a draft recharge for the fine's amount."""
        self.ensure_one()
        return self.env['jakh.employee.recharge']._jakh_from_event(
            self, 'fine', self.amount, self.env._('%(kind)s %(number)s, %(plate)s', kind=dict(self._fields['kind']._description_selection(self.env))[self.kind],
                                                  number=self.name, plate=self.vehicle_id.license_plate or self.vehicle_id.name))


class FleetAccident(models.Model):
    _name = 'jakh.fleet.accident'
    _description = 'Vehicle accident and insurance claim'
    _inherit = ['jakh.fleet.event.mixin', 'mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'
    _check_company_auto = True

    name = fields.Char(string='Reference', required=True, readonly=True, copy=False, default=lambda self: self.env._('New'))
    date = fields.Datetime(string='Date and time', required=True, default=fields.Datetime.now, tracking=True)
    location = fields.Char(string='Location')
    description = fields.Text(string='What happened')
    police_report = fields.Char(string='Police report number', tracking=True)
    fault = fields.Selection(FAULTS, string='At fault', required=True, default='pending', tracking=True)
    injuries = fields.Boolean(string='Injuries', tracking=True)
    repair_cost = fields.Monetary(string='Repair cost', tracking=True, help='What the repair of this vehicle cost or will cost.')
    other_cost = fields.Monetary(string='Other costs', tracking=True, help='Towing, a replacement vehicle, third-party damage paid by the company.')
    insurer_id = fields.Many2one('res.partner', string='Insurer', tracking=True, check_company=True,
                                 compute='_compute_insurer_id', store=True, readonly=False, precompute=True)
    claim_number = fields.Char(string='Claim number', tracking=True)
    claim_state = fields.Selection(CLAIM_STATES, string='Insurance claim', required=True, default='none', tracking=True)
    excess = fields.Monetary(string='Excess', tracking=True, help='The part of the claim the policy leaves to the company (deductible).')
    insurance_recovery = fields.Monetary(string='Recovered from insurance', tracking=True,
                                         help='What the insurer paid or will pay for this accident.')
    company_cost = fields.Monetary(string='Net cost to the company', compute='_compute_company_cost', store=True,
                                   help='Repair and other costs less what insurance recovered (before any recharge to the driver).')
    driver_charge = fields.Monetary(string='Driver\'s share', tracking=True,
                                    help='What the driver is responsible for, for example the excess when they were at fault.')
    service_id = fields.Many2one('fleet.vehicle.log.services', string='Repair', check_company=True,
                                 domain="[('vehicle_id', '=', vehicle_id)]", help='The repair in the vehicle\'s service log.')
    state = fields.Selection([('open', 'Open'), ('closed', 'Closed'), ('cancel', 'Cancelled')], string='Status', default='open',
                             required=True, tracking=True, copy=False)
    recharge_id = fields.Many2one('jakh.employee.recharge', string='Recharge', readonly=True, copy=False, index='btree_not_null',
                                  check_company=True)
    recharge_state = fields.Selection(RECHARGE_STATES, string='Recharge status', compute='_compute_recharge_state')

    _costs_positive = models.Constraint(
        'CHECK(repair_cost >= 0 AND other_cost >= 0 AND excess >= 0 AND insurance_recovery >= 0 AND driver_charge >= 0)',
        'Accident costs and recoveries cannot be negative.')

    def _jakh_event_moment(self):
        return self.date

    @api.depends('vehicle_id', 'date')
    def _compute_driver_employee_id(self):
        super()._compute_driver_employee_id()

    @api.depends('vehicle_id', 'date')
    def _compute_insurer_id(self):
        for accident in self:
            if accident.insurer_id or not accident.vehicle_id:
                continue
            day = fields.Date.to_date(accident.date) or fields.Date.context_today(self)
            contracts = accident.vehicle_id.log_contracts.filtered(
                lambda contract: contract.insurer_id and (not contract.start_date or contract.start_date <= day)
                and (not contract.expiration_date or contract.expiration_date >= day))
            insurance = contracts.filtered(lambda contract: 'insur' in (contract.cost_subtype_id.with_context(lang='en_US').name or '').lower())
            accident.insurer_id = (insurance or contracts)[:1].insurer_id

    @api.depends('repair_cost', 'other_cost', 'insurance_recovery')
    def _compute_company_cost(self):
        for accident in self:
            accident.company_cost = max(accident.repair_cost + accident.other_cost - accident.insurance_recovery, 0.0)

    @api.depends('recharge_id.state')
    def _compute_recharge_state(self):
        for accident in self:
            # sudo: the status of the recharge raised from an accident the user may read.
            accident.recharge_state = accident.recharge_id.sudo().state or False

    @api.constrains('driver_charge', 'repair_cost', 'other_cost')
    def _check_driver_charge(self):
        for accident in self:
            if accident.driver_charge > accident.repair_cost + accident.other_cost:
                raise ValidationError(self.env._('The driver\'s share cannot be more than the accident\'s costs.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == self.env._('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('jakh.fleet.accident') or self.env._('New')
        return super().create(vals_list)

    def action_close(self):
        self.check_access('write')
        self.filtered(lambda accident: accident.state == 'open').write({'state': 'closed'})
        return True

    def action_cancel(self):
        self.check_access('write')
        if self.filtered(lambda accident: accident.recharge_id.sudo().state not in (False, 'draft', 'rejected', 'cancel')):
            raise UserError(self.env._('An accident with a recharge in progress cannot be cancelled: cancel the recharge first.'))
        self.write({'state': 'cancel'})
        return True

    def action_reopen(self):
        self.check_access('write')
        self.filtered(lambda accident: accident.state != 'open').write({'state': 'open'})
        return True

    def action_jakh_recharge(self):
        """Recharge the driver's share of the accident to the driver."""
        self.ensure_one()
        if self.fault not in ('driver', 'shared'):
            raise UserError(self.env._('Only an accident our driver caused, alone or in part, is recharged to the driver.'))
        return self.env['jakh.employee.recharge']._jakh_from_event(
            self, 'accident', self.driver_charge,
            self.env._('Accident %(number)s, %(plate)s', number=self.name, plate=self.vehicle_id.license_plate or self.vehicle_id.name))


class FleetFuel(models.Model):
    _name = 'jakh.fleet.fuel'
    _description = 'Vehicle fuel fill'
    _inherit = ['jakh.fleet.event.mixin', 'mail.thread']
    _order = 'date desc, id desc'
    _check_company_auto = True

    date = fields.Date(string='Date', required=True, default=fields.Date.context_today, tracking=True)
    litres = fields.Float(string='Litres', required=True, digits=(16, 2), tracking=True)
    price_per_litre = fields.Float(string='Price per litre', digits=(16, 3), tracking=True)
    amount = fields.Monetary(string='Amount', required=True, tracking=True, compute='_compute_amount', store=True, readonly=False,
                             precompute=True)
    odometer = fields.Float(string='Odometer', tracking=True, help='The odometer when filling; recorded in the vehicle\'s odometer log.')
    station = fields.Char(string='Station')
    card = fields.Char(string='Fuel card', help='The last digits of the fuel card used, if any.')
    distance = fields.Float(string='Distance since the previous fill', compute='_compute_consumption', store=True)
    consumption = fields.Float(string='Km per litre', compute='_compute_consumption', store=True, digits=(16, 2),
                               help='Distance since the previous fill with an odometer, divided by this fill\'s litres.')
    odometer_id = fields.Many2one('fleet.vehicle.odometer', string='Odometer reading', readonly=True, copy=False)

    _litres_positive = models.Constraint('CHECK(litres > 0 AND amount >= 0)', 'Litres must be positive and the amount not negative.')

    def _jakh_event_moment(self):
        return self.date

    @api.depends('vehicle_id', 'date')
    def _compute_driver_employee_id(self):
        super()._compute_driver_employee_id()

    @api.depends('litres', 'price_per_litre')
    def _compute_amount(self):
        for fill in self:
            if fill.price_per_litre:
                fill.amount = fill.currency_id.round(fill.litres * fill.price_per_litre) if fill.currency_id else fill.litres * fill.price_per_litre

    @api.depends('vehicle_id', 'date', 'odometer', 'litres')
    def _compute_consumption(self):
        for fill in self:
            fill.distance = fill.consumption = 0.0
            if not (fill.vehicle_id and fill.odometer and fill.litres):
                continue
            previous = self.search([('vehicle_id', '=', fill.vehicle_id.id), ('odometer', '>', 0), ('odometer', '<', fill.odometer),
                                    ('id', '!=', fill.id or 0)], order='odometer desc', limit=1)
            if previous:
                fill.distance = fill.odometer - previous.odometer
                fill.consumption = fill.distance / fill.litres

    @api.model_create_multi
    def create(self, vals_list):
        fills = super().create(vals_list)
        for fill in fills.filtered('odometer'):
            if fill.odometer > fill.vehicle_id.odometer:
                fill.odometer_id = self.env['fleet.vehicle.odometer'].create(
                    {'vehicle_id': fill.vehicle_id.id, 'date': fill.date, 'value': fill.odometer, 'driver_id': fill.vehicle_id.driver_id.id})
        return fills


class EmployeeRecharge(models.Model):
    _name = 'jakh.employee.recharge'
    _description = 'Deduction from salary'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'
    _check_company_auto = True

    name = fields.Char(string='Reference', required=True, readonly=True, copy=False, default=lambda self: self.env._('New'))
    company_id = fields.Many2one('res.company', string='Company', required=True, index=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, index=True, check_company=True, tracking=True)
    source = fields.Selection([('fine', 'Traffic fine or toll'), ('accident', 'Accident damage'), ('advance', 'Salary advance'),
                               ('loan', 'Employee loan'), ('other', 'Other')],
                              string='For', required=True, default='other', tracking=True)
    paid_date = fields.Date(string='Paid to the employee on', tracking=True, copy=False,
                            help='For a salary advance or loan: when the company paid it. Advances and loans carry no interest.')
    fine_id = fields.Many2one('jakh.fleet.fine', string='Fine', readonly=True, check_company=True, index='btree_not_null')
    accident_id = fields.Many2one('jakh.fleet.accident', string='Accident', readonly=True, check_company=True, index='btree_not_null')
    vehicle_id = fields.Many2one('fleet.vehicle', string='Vehicle', check_company=True, compute='_compute_vehicle_id', store=True,
                                 readonly=False, precompute=True)
    description = fields.Char(string='Description', required=True, tracking=True)
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today, tracking=True)
    amount = fields.Monetary(string='Amount', required=True, tracking=True)
    instalments = fields.Integer(string='Monthly instalments', default=1, required=True, tracking=True,
                                 help='Over how many monthly salaries the amount is deducted; payroll also keeps each month within '
                                      'the legal limit on deductions.')
    instalment_amount = fields.Monetary(string='Per month', compute='_compute_instalment_amount')
    legal_basis = fields.Selection(LEGAL_BASES, string='Deducted as', required=True, tracking=True,
                                   compute='_compute_legal_basis', store=True, readonly=False, precompute=True,
                                   help='How payroll may deduct it under Federal Decree-Law No. 33 of 2021, Article 25: an amount the '
                                        'company paid for the employee (a fine) is recovered like a loan, with the employee\'s written '
                                        'consent; damage the employee caused by their fault is deducted at most five days\' wage a month. '
                                        'All deductions together stay within half of the wage.')
    informed_date = fields.Date(string='Employee informed on', tracking=True, copy=False,
                                help='When the employee was told about the recharge and its reason, and, for an amount paid for '
                                     'them, gave their written consent. Required before submitting.')
    # HR Phase 1: payroll deducts a fine the company paid only with the employee's signed consent attached
    # (Article 25(1)(a)), not on the date they were told alone.
    consent_attachment_ids = fields.Many2many(
        'ir.attachment', 'jakh_employee_recharge_consent_rel', 'recharge_id', 'attachment_id',
        string='Written consent', copy=False,
        help='The employee\'s signed consent to the deduction. Payroll deducts a fine the company paid for the employee '
             'only when it is attached.')
    state = fields.Selection(RECHARGE_STATES, string='Status', default='draft', required=True, tracking=True, copy=False)
    submitted_by_id = fields.Many2one('res.users', string='Submitted by', readonly=True, copy=False)
    approved_by_id = fields.Many2one('res.users', string='Approved by', readonly=True, copy=False, tracking=True)
    approved_date = fields.Datetime(string='Approved on', readonly=True, copy=False)
    amount_deducted = fields.Monetary(string='Deducted so far', readonly=True, copy=False,
                                      help='Deducted from the employee\'s salaries by payroll.')
    balance = fields.Monetary(string='Still to deduct', compute='_compute_balance', store=True)

    _amount_positive = models.Constraint('CHECK(amount > 0)', 'A recharge must have a positive amount.')
    _instalments_positive = models.Constraint('CHECK(instalments > 0)', 'A recharge needs at least one instalment.')

    @api.depends('fine_id.vehicle_id', 'accident_id.vehicle_id')
    def _compute_vehicle_id(self):
        for recharge in self:
            vehicle = recharge.fine_id.vehicle_id or recharge.accident_id.vehicle_id
            if vehicle:
                recharge.vehicle_id = vehicle

    @api.depends('source')
    def _compute_legal_basis(self):
        for recharge in self:
            recharge.legal_basis = 'damage' if recharge.source == 'accident' else 'paid_for_employee'

    @api.depends('amount', 'instalments')
    def _compute_instalment_amount(self):
        for recharge in self:
            recharge.instalment_amount = recharge.amount / (recharge.instalments or 1)

    @api.depends('amount', 'amount_deducted', 'state')
    def _compute_balance(self):
        for recharge in self:
            recharge.balance = max(recharge.amount - recharge.amount_deducted, 0.0) if recharge.state in DUE else 0.0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == self.env._('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('jakh.employee.recharge') or self.env._('New')
        return super().create(vals_list)

    def write(self, vals):
        locked = {'employee_id', 'amount', 'instalments', 'source', 'description', 'company_id', 'legal_basis'}
        if locked & set(vals) and self.filtered(lambda recharge: recharge.state not in ('draft', 'rejected')):
            raise UserError(self.env._('A submitted or approved recharge cannot be changed: return it to draft or cancel it.'))
        return super().write(vals)

    @api.model
    def _jakh_from_event(self, event, source, amount, description):
        """A draft recharge of ``amount`` to the driver of a fine or accident (one per event)."""
        event.check_access('write')
        if event.state == 'cancel':
            raise UserError(self.env._('A cancelled record is not recharged.'))
        if source == 'fine' and event.responsibility != 'driver':
            raise UserError(self.env._('This fine is the company\'s to pay: set "Who pays" to the driver to recharge it.'))
        if not event.driver_employee_id:
            raise UserError(self.env._('Set the driver first.'))
        if amount <= 0:
            raise UserError(self.env._('Set the amount the driver is responsible for first.'))
        if event.recharge_id and event.recharge_id.sudo().state not in ('rejected', 'cancel'):
            raise UserError(self.env._('This is already recharged (%(name)s).', name=event.recharge_id.sudo().name))
        recharge = self.create({'employee_id': event.driver_employee_id.id, 'company_id': event.company_id.id, 'source': source,
                                '%s_id' % source: event.id, 'vehicle_id': event.vehicle_id.id, 'description': description,
                                'amount': amount, 'date': fields.Date.to_date(event.date) or fields.Date.context_today(self)})
        event.recharge_id = recharge
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': recharge.id, 'views': [[False, 'form']],
                'target': 'current', 'name': recharge.name}

    def _jakh_require_states(self, states, message):
        if self.filtered(lambda recharge: recharge.state not in states):
            raise UserError(message)

    def action_submit(self):
        self.check_access('write')
        self._jakh_require_states(('draft', 'rejected'), self.env._('Submit a draft recharge.'))
        missing = self.filtered(lambda recharge: not recharge.informed_date)
        if missing:
            raise UserError(self.env._('Tell the employee about the recharge and its reason (and, for an amount paid for them, get '
                                       'their written consent), and record when, before submitting it.'))
        self.write({'state': 'submitted', 'submitted_by_id': self.env.user.id})
        return True

    def action_approve(self):
        """An HR manager's approval: the amount becomes a deduction due from the employee's salary. Whoever submitted
        a recharge never approves it."""
        if not self.env.user.has_group(HR_MANAGER):
            raise UserError(self.env._('Only an HR manager approves a recharge.'))
        self._jakh_require_states(('submitted',), self.env._('Approve a submitted recharge.'))
        for recharge in self:
            if recharge.submitted_by_id == self.env.user:
                raise UserError(self.env._('You submitted %(name)s, so another HR manager must approve it.', name=recharge.name))
            # sudo: whose account the employee is, to keep anyone from approving a deduction from their own salary.
            if recharge.employee_id.sudo().user_id == self.env.user:
                raise UserError(self.env._('%(name)s is a deduction from your own salary, so another HR manager must approve it.',
                                           name=recharge.name))
        self.write({'state': 'approved', 'approved_by_id': self.env.user.id, 'approved_date': fields.Datetime.now()})
        for recharge in self:
            self.env['jakh.audit.event']._append(recharge.company_id, 'employee_recharge.approved', recharge,
                                                 {'amount': recharge.amount, 'instalments': recharge.instalments})
        return True

    def action_reject(self):
        if not self.env.user.has_group(HR_MANAGER):
            raise UserError(self.env._('Only an HR manager rejects a recharge.'))
        self._jakh_require_states(('submitted',), self.env._('Reject a submitted recharge.'))
        self.write({'state': 'rejected'})
        return True

    def action_return_to_draft(self):
        self.check_access('write')
        self._jakh_require_states(('submitted', 'rejected'), self.env._('Only a submitted or rejected recharge goes back to draft.'))
        self.write({'state': 'draft', 'submitted_by_id': False})
        return True

    def action_cancel(self):
        self.check_access('write')
        if self.filtered(lambda recharge: recharge.amount_deducted):
            raise UserError(self.env._('Payroll has already deducted part of this recharge: it cannot be cancelled.'))
        self._jakh_require_states(('draft', 'submitted', 'rejected', 'approved'), self.env._('This recharge cannot be cancelled.'))
        if self.filtered(lambda recharge: recharge.state == 'approved') and not self.env.user.has_group(HR_MANAGER):
            raise UserError(self.env._('Only an HR manager cancels an approved recharge.'))
        self.write({'state': 'cancel'})
        return True


class EmployeeRechargeApproval(models.Model):
    """Deductions from salary (recharges, advances, loans) keep their own approval (an HR manager) and are listed in My
    Approvals for HR managers."""
    _name = 'jakh.employee.recharge'
    _inherit = ['jakh.approval.mixin', 'jakh.employee.recharge']
    _jakh_approval = {'groups': (HR_MANAGER,), 'waiting': ('submitted',), 'amount': 'amount', 'project': None,
                      'reject': True, 'return': 'action_return_to_draft', 'sequence': 60, 'rules': False}

    def _jakh_approval_label(self):
        return self.env._('Deduction from salary')


class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    jakh_fine_count = fields.Integer(string='Fines and tolls', compute='_compute_jakh_history_counts')
    jakh_accident_count = fields.Integer(string='Accidents', compute='_compute_jakh_history_counts')
    jakh_fuel_count = fields.Integer(string='Fuel', compute='_compute_jakh_history_counts')
    jakh_cost_acquisition = fields.Monetary(string='Purchase value', compute='_compute_jakh_cost', groups=FLEET_USER,
                                            currency_field='jakh_currency_id')
    jakh_cost_contracts = fields.Monetary(string='Leases and insurance', compute='_compute_jakh_cost', groups=FLEET_USER,
                                          currency_field='jakh_currency_id')
    jakh_cost_services = fields.Monetary(string='Services and repairs', compute='_compute_jakh_cost', groups=FLEET_USER,
                                         currency_field='jakh_currency_id')
    jakh_cost_fuel = fields.Monetary(string='Fuel cost', compute='_compute_jakh_cost', groups=FLEET_USER, currency_field='jakh_currency_id')
    jakh_cost_fines = fields.Monetary(string='Fines and tolls cost', compute='_compute_jakh_cost', groups=FLEET_USER,
                                      currency_field='jakh_currency_id')
    jakh_cost_accidents = fields.Monetary(string='Accidents (net of insurance)', compute='_compute_jakh_cost', groups=FLEET_USER,
                                          currency_field='jakh_currency_id')
    jakh_cost_recovered = fields.Monetary(string='Recharged to drivers', compute='_compute_jakh_cost', groups=FLEET_USER,
                                          currency_field='jakh_currency_id')
    jakh_cost_total = fields.Monetary(string='Total cost of ownership', compute='_compute_jakh_cost', groups=FLEET_USER,
                                      currency_field='jakh_currency_id')
    jakh_cost_per_km = fields.Monetary(string='Running cost per km', compute='_compute_jakh_cost', groups=FLEET_USER,
                                       currency_field='jakh_currency_id',
                                       help='Services, fuel, leases and insurance, fines and accidents, divided by the distance in the '
                                            'odometer log and the fuel fills.')
    jakh_currency_id = fields.Many2one('res.currency', related='company_id.currency_id', string='Company currency')

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_history_counts(self):
        ids = [vehicle.id for vehicle in self if isinstance(vehicle.id, int)]
        counts = {}
        for name, model in (('jakh_fine_count', 'jakh.fleet.fine'), ('jakh_accident_count', 'jakh.fleet.accident'),
                            ('jakh_fuel_count', 'jakh.fleet.fuel')):
            Model = self.env[model]
            counts[name] = {} if not ids or not Model.has_access('read') else {
                vehicle.id: count for vehicle, count in Model._read_group([('vehicle_id', 'in', ids), ('state', '!=', 'cancel')]
                                                                          if 'state' in Model._fields else [('vehicle_id', 'in', ids)],
                                                                          ['vehicle_id'], ['__count'])}
        for vehicle in self:
            for name, values in counts.items():
                vehicle[name] = values.get(vehicle.id, 0)

    @staticmethod
    def _jakh_contract_cost(contract, today):
        """What a lease or insurance contract has cost up to today: its one-off amount and its recurring cost for
        every period started (the engine's contract fields)."""
        total = contract.amount or 0.0
        if contract.cost_generated and contract.cost_frequency and contract.cost_frequency != 'no' and contract.start_date:
            end = min(contract.expiration_date or today, today)
            step = {'daily': relativedelta(days=1), 'weekly': relativedelta(weeks=1), 'monthly': relativedelta(months=1),
                    'yearly': relativedelta(years=1)}.get(contract.cost_frequency)
            if step:
                day, periods = contract.start_date, 0
                while day <= end and periods < 1200:
                    periods += 1
                    day += step
                total += periods * contract.cost_generated
        return total

    @api.depends_context('uid', 'allowed_company_ids')
    def _compute_jakh_cost(self):
        today = fields.Date.context_today(self)
        for vehicle in self:
            if not isinstance(vehicle.id, int):
                for name in ('acquisition', 'contracts', 'services', 'fuel', 'fines', 'accidents', 'recovered', 'total', 'per_km'):
                    vehicle['jakh_cost_' + name] = 0.0
                continue
            contracts = self.env['fleet.vehicle.log.contract'].search([('vehicle_id', '=', vehicle.id), ('state', '!=', 'futur')])
            leased = contracts.filtered(lambda contract: contract.cost_generated and contract.cost_frequency not in (False, 'no'))
            acquisition = 0.0 if leased else (vehicle.net_car_value or vehicle.car_value or 0.0)
            services = sum(self.env['fleet.vehicle.log.services'].search(
                [('vehicle_id', '=', vehicle.id), ('state', '!=', 'cancelled')]).mapped('amount'))
            contract_cost = sum(self._jakh_contract_cost(contract, today) for contract in contracts)
            fuel = sum(self.env['jakh.fleet.fuel'].search([('vehicle_id', '=', vehicle.id)]).mapped('amount'))
            fines = sum(self.env['jakh.fleet.fine'].search([('vehicle_id', '=', vehicle.id), ('state', '!=', 'cancel')]).mapped('amount'))
            accidents = sum(self.env['jakh.fleet.accident'].search(
                [('vehicle_id', '=', vehicle.id), ('state', '!=', 'cancel')]).mapped('company_cost'))
            # sudo: what drivers repaid for this vehicle's fines and accidents (amounts only; fleet users may not read
            # other people's recharges).
            recovered = sum(self.env['jakh.employee.recharge'].sudo().search(
                [('vehicle_id', '=', vehicle.id), ('state', 'in', ('approved', 'deducted'))]).mapped('amount'))
            running = contract_cost + services + fuel + fines + accidents - recovered
            vehicle.jakh_cost_acquisition = acquisition
            vehicle.jakh_cost_contracts = contract_cost
            vehicle.jakh_cost_services = services
            vehicle.jakh_cost_fuel = fuel
            vehicle.jakh_cost_fines = fines
            vehicle.jakh_cost_accidents = accidents
            vehicle.jakh_cost_recovered = recovered
            vehicle.jakh_cost_total = acquisition + running
            # Distance: the odometer log and the fuel fills' odometers, first to last.
            values = self.env['fleet.vehicle.odometer'].search([('vehicle_id', '=', vehicle.id)]).mapped('value')
            values += [value for value in self.env['jakh.fleet.fuel'].search([('vehicle_id', '=', vehicle.id)]).mapped('odometer') if value]
            distance = (max(values) - min(values)) if len(values) > 1 else 0.0
            vehicle.jakh_cost_per_km = running / distance if distance > 0 else 0.0

    def _jakh_open(self, model, name):
        self.ensure_one()
        self.env[model].check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': model, 'name': name, 'domain': [('vehicle_id', '=', self.id)],
                'views': [[False, 'list'], [False, 'form']], 'target': 'current',
                'context': {'default_vehicle_id': self.id, 'default_company_id': self.company_id.id}}

    def action_jakh_open_fines(self):
        return self._jakh_open('jakh.fleet.fine', self.env._('Fines and tolls · %(name)s', name=self.license_plate or self.name))

    def action_jakh_open_accidents(self):
        return self._jakh_open('jakh.fleet.accident', self.env._('Accidents · %(name)s', name=self.license_plate or self.name))

    def action_jakh_open_fuel(self):
        return self._jakh_open('jakh.fleet.fuel', self.env._('Fuel · %(name)s', name=self.license_plate or self.name))
