"""Monthly provisions (HR Phase 1, HR-04 gratuity, HR-05 leave salary) with the true-up method (decision D3).

Each month every worker's provision is measured again as if they left at the month end, on the current basic wage, so
a pay rise re-measures all past years; only the difference from what is already booked is posted. A final settlement
posted for a leaver releases what it pays. HR prepares the provision; Finance, not the preparer, posts it.

The leave salary provision holds each worker's unused annual leave at the month end on the current basic wage (what
a leaver would be paid for it); leave taken lowers it, so the true-up releases it. The gratuity provision also shows, for workers in the Alternative End-of-Service Savings Scheme, the employer's monthly
contribution (5.83% or 8.33% of basic) and the day it is due. Nothing is transferred (decision D13). Nationals on a
pension get no gratuity; their pension contribution is not calculated here.
"""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.translate import LazyTranslate

from . import end_of_service
from .final_settlement import annual_leave_balance, service_facts, work_fraction

_lt = LazyTranslate('jakh_resources')
HR = 'hr.group_hr_manager'
FINANCE = 'jakh_core.group_finance'
KINDS = [('gratuity', 'Gratuity'), ('leave', 'Leave salary')]


class PayrollProvision(models.Model):
    _name = 'jakh.payroll.provision'
    _description = 'Monthly provision'
    _inherit = ['mail.thread']
    _order = 'month desc, kind, id desc'
    _check_company_auto = True

    name = fields.Char(compute='_compute_name')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    month = fields.Date(string='Month', required=True, help='The first day of the month provided for.')
    kind = fields.Selection(KINDS, string='Provision', required=True, default='gratuity')
    state = fields.Selection([('draft', 'Draft'), ('review', 'Awaiting posting'), ('posted', 'Posted')],
                             string='Status', default='draft', required=True, readonly=True, tracking=True)
    line_ids = fields.One2many('jakh.payroll.provision.line', 'provision_id', string='Workers', readonly=True)
    owed_total = fields.Monetary(string='Provision at month end', compute='_compute_totals')
    booked_total = fields.Monetary(string='Already booked', compute='_compute_totals')
    movement_total = fields.Monetary(string='To book this month', compute='_compute_totals')
    prepared_by_id = fields.Many2one('res.users', string='Prepared by', readonly=True)
    posted_by_id = fields.Many2one('res.users', string='Posted by', readonly=True)
    move_id = fields.Many2one('account.move', string='Journal entry', readonly=True, check_company=True)
    _period_unique = models.Constraint('UNIQUE(company_id, kind, month)',
                                       'A provision of this kind already exists for this company and month.')

    @api.depends('kind', 'month', 'company_id')
    def _compute_name(self):
        labels = dict(self._fields['kind']._description_selection(self.env))
        for provision in self:
            provision.name = '%s / %s / %s' % (provision.company_id.name or '', labels.get(provision.kind, ''),
                                              provision.month or '')

    @api.depends('line_ids.owed', 'line_ids.booked_before', 'line_ids.movement')
    def _compute_totals(self):
        for provision in self:
            provision.owed_total = sum(provision.line_ids.mapped('owed'))
            provision.booked_total = sum(provision.line_ids.mapped('booked_before'))
            provision.movement_total = sum(provision.line_ids.mapped('movement'))

    @api.model_create_multi
    def create(self, vals_list):
        self._require(HR)
        if any(set(vals) - {'company_id', 'month', 'kind'} for vals in vals_list):
            raise AccessError(self.env._(_lt('Use the provision actions.')))
        for vals in vals_list:
            if vals.get('month'):
                vals['month'] = fields.Date.to_date(vals['month']).replace(day=1)
        return super().create(vals_list)

    def write(self, vals):
        self._require(HR)
        if set(vals) - {'month', 'kind'} or self.filtered(lambda provision: provision.state != 'draft'):
            raise AccessError(self.env._(_lt('A prepared provision is frozen. Use the provision actions.')))
        if vals.get('month'):
            vals['month'] = fields.Date.to_date(vals['month']).replace(day=1)
        return super().write(vals)

    def unlink(self):
        if self.filtered(lambda provision: provision.state != 'draft'):
            raise AccessError(self.env._(_lt('Prepared provisions are retained for audit.')))
        self._require(HR)
        return super().unlink()

    def _require(self, group):
        if not self.env.user.has_group(group):
            raise AccessError(self.env._(_lt('HR Manager access is required.')) if group == HR
                              else self.env._(_lt('Finance access is required.')))

    def _lock(self):
        self.ensure_one()
        self.check_access('write')
        self.env.cr.execute('SELECT id FROM jakh_payroll_provision WHERE id=%s FOR UPDATE', [self.id])
        self.invalidate_recordset()

    def _month_end(self):
        return self.month.replace(day=monthrange(self.month.year, self.month.month)[1])

    def _booked(self, employee):
        """What the books hold for the worker before this month: posted provision movements less what posted final
        settlements paid out of the provision up to this month's end."""
        lines = self.env['jakh.payroll.provision.line'].sudo().search([
            ('employee_id', '=', employee.id), ('provision_id.kind', '=', self.kind),
            ('provision_id.company_id', '=', self.company_id.id), ('provision_id.state', '=', 'posted'),
            ('provision_id.month', '<', self.month)])
        booked = Decimal(str(sum(lines.mapped('movement'))))
        return booked - self._released(employee)

    def _settled(self, employee):
        return self.env['jakh.final.settlement'].sudo().search([
            ('employee_id', '=', employee.id), ('company_id', '=', self.company_id.id),
            ('state', 'in', ('posted', 'paid')), ('end_date', '<=', self._month_end())])

    def _released(self, employee):
        return Decimal(str(sum(self._settled(employee).mapped('gratuity' if self.kind == 'gratuity' else 'leave_pay'))))

    def _workers(self):
        """Workers with a contract in the month, and anyone the books still hold a provision for."""
        start, end = self.month, self._month_end()
        versions = self.env['hr.version'].sudo().search([
            ('employee_id.company_id', '=', self.company_id.id), ('contract_date_start', '!=', False),
            ('contract_date_start', '<=', end), '|', ('contract_date_end', '=', False),
            ('contract_date_end', '>=', start)])
        booked = self.env['jakh.payroll.provision.line'].sudo().search([
            ('provision_id.kind', '=', self.kind), ('provision_id.company_id', '=', self.company_id.id),
            ('provision_id.state', '=', 'posted'), ('provision_id.month', '<', self.month)]).employee_id
        return (versions.employee_id | booked).sorted('name')

    def _line_gratuity(self, employee, settings):
        """{owed, basis, service days, basic, savings rate and contribution} for one worker at the month end."""
        end = self._month_end()
        start, version, unpaid = service_facts(self.env, employee, end)
        values = {'owed': Decimal(0), 'basis': False, 'service_days': 0, 'basic': 0.0}
        if not start or not version or self._settled(employee):
            return values
        version = version.sudo()
        through = min(end, version.contract_date_end or end)
        basic = Decimal(str(version.wage))
        wage = Decimal(str(version.jakh_total_wage or version.wage))
        days = end_of_service.eligible_days(start, through, unpaid)
        basis = version.jakh_end_of_service or 'gratuity'
        values.update(basis=basis, service_days=days, basic=float(basic))
        if basis == 'gratuity':
            values['owed'] = end_of_service.accrued_gratuity(
                basic, days, wage * 24, work_fraction(settings, version),
                from_first_day=settings.gratuity_provision_start == 'first_day')
        elif basis == 'savings' and through >= self.month:
            rate, contribution = end_of_service.savings_contribution(basic, days)
            following = (self.month + timedelta(days=32)).replace(day=1)
            values.update(savings_rate=float(rate), savings_contribution=float(contribution),
                          savings_due=following.replace(day=15))
        return values

    def _line_leave(self, employee, settings):
        """{owed, days, basic} for one worker at the month end: unused annual leave on the current basic wage."""
        end = self._month_end()
        values = {'owed': Decimal(0), 'leave_days': 0.0, 'basic': 0.0}
        version = employee.sudo()._get_version(end)
        if not version or not version.contract_date_start or self._settled(employee):
            return values
        days = max(annual_leave_balance(self.env, employee, end), Decimal(0))
        basic = Decimal(str(version.sudo().wage))
        values.update(owed=end_of_service.leave_pay(days, basic), leave_days=float(days), basic=float(basic))
        return values

    def action_prepare(self):
        self._require(HR)
        self._lock()
        if self.state != 'draft':
            raise UserError(self.env._(_lt('Prepare a draft provision.')))
        settings = self.env['jakh.payroll.settings']._for_company(self.company_id)
        lines = []
        for employee in self._workers():
            values = getattr(self, '_line_' + self.kind)(employee, settings)
            booked = self._booked(employee)
            owed = Decimal(str(values.pop('owed')))
            if not owed and not booked and not values.get('savings_contribution'):
                continue
            lines.append(dict(values, employee_id=employee.id, owed=float(owed), booked_before=float(booked),
                              movement=float(owed - booked)))
        Line = self.env['jakh.payroll.provision.line']
        super(PayrollProvisionLine, Line.sudo()).create([dict(line, provision_id=self.id) for line in lines])
        super().write({'state': 'review', 'prepared_by_id': self.env.uid})
        self.env['jakh.audit.event']._append(self.company_id, 'provision.prepared', self, {
            'kind': self.kind, 'workers': len(lines), 'movement': str(sum(Decimal(str(line['movement']))
                                                                        for line in lines))})

    def action_post(self):
        self._require(FINANCE)
        self._lock()
        if self.state != 'review' or self.env.user == self.prepared_by_id:
            raise UserError(self.env._(_lt('A separate finance reviewer must post the prepared provision.')))
        settings = self.env['jakh.payroll.settings']._for_company(self.company_id)
        journal = settings.provision_journal_id
        expense, provision = self._accounts(settings)
        if not (journal and expense and provision):
            raise UserError(self.env._(_lt('Choose the provisions journal and this provision\'s accounts in the payroll '
                                           'settings first.')))
        movement = Decimal(str(sum(self.line_ids.mapped('movement'))))
        move = False
        if movement:
            amount = float(abs(movement))
            debit, credit = (expense, provision) if movement > 0 else (provision, expense)
            move = self.env['account.move'].with_company(self.company_id).create({
                'move_type': 'entry', 'company_id': self.company_id.id, 'journal_id': journal.id,
                'date': self._month_end(), 'ref': self.name, 'line_ids': [
                    Command.create({'name': self.name, 'account_id': debit.id, 'debit': amount, 'credit': 0}),
                    Command.create({'name': self.name, 'account_id': credit.id, 'debit': 0, 'credit': amount})]})
            move.action_post()
        super().write({'state': 'posted', 'posted_by_id': self.env.uid, 'move_id': move.id if move else False})
        self.env['jakh.audit.event']._append(self.company_id, 'provision.posted', self, {
            'kind': self.kind, 'movement': str(movement), 'move_id': move.id if move else False})

    def _accounts(self, settings):
        if self.kind == 'gratuity':
            return settings.gratuity_expense_account_id, settings.gratuity_provision_account_id
        return settings.leave_expense_account_id, settings.leave_provision_account_id


class PayrollProvisionLine(models.Model):
    _name = 'jakh.payroll.provision.line'
    _description = 'Monthly provision of a worker'
    _order = 'provision_id, employee_id'

    provision_id = fields.Many2one('jakh.payroll.provision', string='Provision', required=True, ondelete='cascade',
                                   index=True)
    company_id = fields.Many2one(related='provision_id.company_id', store=True)
    currency_id = fields.Many2one(related='provision_id.currency_id')
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, index=True)
    basis = fields.Selection([('gratuity', 'End-of-service gratuity'), ('savings', 'Savings scheme'),
                              ('pension', 'Pension')], string='End of service')
    service_days = fields.Integer(string='Days counted')
    leave_days = fields.Float(string='Unused annual leave (days)', digits=(6, 2))
    basic = fields.Monetary(string='Basic wage')
    owed = fields.Monetary(string='Provision at month end')
    booked_before = fields.Monetary(string='Already booked')
    movement = fields.Monetary(string='To book')
    savings_rate = fields.Float(string='Savings scheme rate (%)', digits=(4, 2))
    savings_contribution = fields.Monetary(string='Savings scheme contribution')
    savings_due = fields.Date(string='Contribution due by')

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(self.env._(_lt('Provision lines are calculated when the provision is prepared.')))

    def write(self, vals):
        raise AccessError(self.env._(_lt('Provision lines are frozen.')))


class ProvisionMove(models.Model):
    _inherit = 'account.move'

    def _check_payroll_history(self):
        super()._check_payroll_history()
        domain = [('move_id', 'in', self.ids)]
        if (self.env['jakh.final.settlement'].sudo().search_count(domain, limit=1)
                or self.env['jakh.payroll.provision'].sudo().search_count(domain, limit=1)):
            raise UserError(self.env._(_lt('A posted final settlement or monthly provision is kept as it is; book any '
                                           'correction as a separate entry.')))
