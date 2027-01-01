"""Final settlement of a leaver (HR Phase 1, HR-04).

What it pays: the gratuity on the last basic wage (service less unpaid days; nothing for the savings scheme or for
nationals on pension), unused annual leave on basic, notice not worked on the full wage, less approved recoveries
within half of what it pays. It never pays salary days (decision D9): the monthly payroll pays up to the contract end,
so the settlement's end date must be the contract's end date. Due 14 days after the contract ends. One HR manager
prepares, a second approves, Finance posts and records payment; each step is an audit event. The statement prints in
the reader's language, English or Arabic (D12).
"""
from datetime import timedelta
from decimal import Decimal
import json

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.translate import LazyTranslate

from . import end_of_service
from .payroll import RechargePayroll
from .payroll_inputs import recharge_deductions

_lt = LazyTranslate('jakh_resources')
HR = 'hr.group_hr_manager'
FINANCE = 'jakh_core.group_finance'
STATES = [('draft', 'Draft'), ('review', 'Awaiting approval'), ('approved', 'Approved'), ('posted', 'Posted'),
          ('paid', 'Paid')]
BASES = [('gratuity', 'End-of-service gratuity'), ('savings', 'Savings scheme'), ('pension', 'Pension')]
DUE_STATES = [('scheduled', 'Scheduled'), ('due_soon', 'Due soon'), ('late', 'Late'), ('paid', 'Paid on time'),
              ('paid_late', 'Paid late')]
FROZEN = ('start_date', 'last_basic', 'monthly_wage', 'basis', 'work_fraction', 'service_days', 'unpaid_days',
          'eligible_days', 'gratuity', 'leave_days', 'leave_pay', 'notice_pay', 'deductions', 'total', 'details')


def _money(value):
    return float(end_of_service.rounded(Decimal(str(value or 0))))


def service_facts(env, employee, end):
    """Start of continuous service, the contract version at ``end`` and the unpaid days in between (calendar days of
    approved unpaid leave). A renewed contract that starts the day after the last one ended, or overlaps it, continues
    the service; a gap starts it again. Read with sudo: HR's settlement reads every contract and leave of the leaver."""
    employee = employee.sudo()
    versions = env['hr.version'].sudo().search([('employee_id', '=', employee.id),
                                                ('contract_date_start', '!=', False),
                                                ('contract_date_start', '<=', end)])
    version = employee._get_version(end)
    start = version.contract_date_start if version and version.contract_date_start else False
    periods = sorted({(item.contract_date_start, item.contract_date_end) for item in versions})
    moved = bool(start)
    while moved:
        moved = False
        for first, last in periods:
            if first < start and (not last or last >= start - timedelta(days=1)):
                start, moved = first, True
    unpaid = 0
    if start:
        for leave in env['hr.leave'].sudo().search([
                ('employee_id', '=', employee.id), ('state', '=', 'validate'), ('jakh_unpaid', '=', True),
                ('request_date_from', '<=', end), ('request_date_to', '>=', start)]):
            first, last = max(leave.request_date_from, start), min(leave.request_date_to, end)
            unpaid += (last - first).days + 1
    return start, version, unpaid


def annual_leave_balance(env, employee, on):
    """Annual leave days allocated (accrued) and not taken by ``on``."""
    annual = env.ref('jakh_resources.uae_leave_annual', raise_if_not_found=False)
    if not annual:
        return Decimal(0)
    allocated = env['hr.leave.allocation'].sudo().search([
        ('employee_id', '=', employee.id), ('work_entry_type_id', '=', annual.id), ('state', '=', 'validate'),
        ('date_from', '<=', on)])
    taken = env['hr.leave'].sudo().search([
        ('employee_id', '=', employee.id), ('work_entry_type_id', '=', annual.id), ('state', '=', 'validate'),
        ('request_date_from', '<=', on)])
    return Decimal(str(sum(allocated.mapped('number_of_days')))) - Decimal(str(sum(taken.mapped('number_of_days'))))


def other_leave_balances(env, employee, on):
    """[(leave type, days)] of other time off allocated and not taken by ``on``: a settlement pays none of it, and says so.

    Days kept under another paid type than the UAE annual leave (a company that used Odoo's own "Legal leave" type before)
    were left out in silence until January 2027, and the leaver was underpaid."""
    annual = env.ref('jakh_resources.uae_leave_annual', raise_if_not_found=False)
    allocations = env['hr.leave.allocation'].sudo().search([
        ('employee_id', '=', employee.id), ('state', '=', 'validate'), ('date_from', '<=', on),
        '|', ('date_to', '=', False), ('date_to', '>=', on)])
    balances = []
    for kind in allocations.work_entry_type_id - (annual or allocations.work_entry_type_id.browse()):
        if kind.unpaid or kind.request_unit == 'hour':
            continue
        taken = env['hr.leave'].sudo().search([
            ('employee_id', '=', employee.id), ('work_entry_type_id', '=', kind.id), ('state', '=', 'validate'),
            ('request_date_from', '<=', on)])
        days = (sum(allocations.filtered(lambda row: row.work_entry_type_id == kind).mapped('number_of_days'))
                - sum(taken.mapped('number_of_days')))
        if days > 0.005:
            balances.append((kind, days))
    return balances


def work_fraction(settings, version):
    """Part-time workers' gratuity pro rata: their hours a day against the full-time day of the payroll settings."""
    if version.jakh_work_pattern != 'part_time' or not version.jakh_daily_hours:
        return Decimal(1)
    return min(Decimal(str(version.jakh_daily_hours)) / Decimal(str(settings.overtime_hours_per_day)), Decimal(1))


class FinalSettlement(models.Model):
    _name = 'jakh.final.settlement'
    _description = 'Final settlement'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'end_date desc, id desc'
    _check_company_auto = True

    name = fields.Char(compute='_compute_name')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, check_company=True, tracking=True)
    end_date = fields.Date(string='Contract ends on', required=True, tracking=True,
                           help='The last day of the contract. The monthly payroll pays the salary up to this day.')
    notice_days_unworked = fields.Integer(string='Notice days not worked', tracking=True,
                                          help='Days of the notice period that were not worked and are paid instead.')
    state = fields.Selection(STATES, string='Status', default='draft', required=True, readonly=True, tracking=True)
    prepared_by_id = fields.Many2one('res.users', string='Prepared by', readonly=True)
    approved_by_id = fields.Many2one('res.users', string='Approved by', readonly=True)
    posted_by_id = fields.Many2one('res.users', string='Posted by', readonly=True)
    move_id = fields.Many2one('account.move', string='Journal entry', readonly=True, check_company=True)
    start_date = fields.Date(string='Service started', readonly=True)
    last_basic = fields.Monetary(string='Last basic wage', readonly=True)
    monthly_wage = fields.Monetary(string='Last monthly wage', readonly=True)
    basis = fields.Selection(BASES, string='End of service', readonly=True)
    work_fraction = fields.Float(string='Share of a full-time day', digits=(5, 4), readonly=True)
    service_days = fields.Integer(string='Days of service', readonly=True)
    unpaid_days = fields.Integer(string='Unpaid days', readonly=True)
    eligible_days = fields.Integer(string='Days counted', readonly=True)
    gratuity = fields.Monetary(string='Gratuity', readonly=True)
    leave_days = fields.Float(string='Unused annual leave (days)', digits=(6, 2), readonly=True)
    leave_pay = fields.Monetary(string='Unused leave pay', readonly=True)
    notice_pay = fields.Monetary(string='Notice pay', readonly=True)
    other_leave = fields.Char(string='Other unused time off', compute='_compute_other_leave',
                              help='Time off of other types that the employee has left. This settlement does not pay it.')
    deductions = fields.Monetary(string='Recoveries', readonly=True)
    total = fields.Monetary(string='Total payable', readonly=True)
    details = fields.Text(readonly=True, groups='hr.group_hr_manager,jakh_core.group_finance')
    due_date = fields.Date(string='Due by', compute='_compute_due')
    due_state = fields.Selection(DUE_STATES, string='Payment', compute='_compute_due')
    paid_date = fields.Date(string='Paid on', readonly=True, tracking=True)
    payment_reference = fields.Char(string='Payment reference', readonly=True, tracking=True)

    @api.depends('employee_id', 'end_date', 'state')
    def _compute_other_leave(self):
        for row in self:
            found = other_leave_balances(self.env, row.employee_id._origin, row.end_date) if row.employee_id and row.end_date else []
            row.other_leave = ', '.join(self.env._(_lt('%(type)s: %(days)s days', type=kind.name, days='{:g}'.format(days)))
                                        for kind, days in found) or False

    @api.depends('employee_id', 'end_date')
    def _compute_name(self):
        for settlement in self:
            settlement.name = ' / '.join(str(part) for part in (settlement.employee_id.name, settlement.end_date) if part)

    @api.depends('end_date', 'state', 'paid_date')
    def _compute_due(self):
        today = fields.Date.context_today(self)
        for settlement in self:
            due = end_of_service.settlement_due(settlement.end_date) if settlement.end_date else False
            settlement.due_date = due
            if not due:
                settlement.due_state = False
            elif settlement.paid_date:
                settlement.due_state = 'paid_late' if settlement.paid_date > due else 'paid'
            else:
                settlement.due_state = 'late' if today > due else 'due_soon' if today >= due - timedelta(days=7) \
                    else 'scheduled'

    # Writes: HR edits the inputs of a draft; every other change goes through the actions.
    @api.model_create_multi
    def create(self, vals_list):
        self._require(HR)
        if any(set(vals) - {'company_id', 'employee_id', 'end_date', 'notice_days_unworked'} for vals in vals_list):
            raise AccessError(self.env._(_lt('Use the settlement actions.')))
        return super().create(vals_list)

    def write(self, vals):
        self._require(HR)
        if set(vals) - {'employee_id', 'end_date', 'notice_days_unworked'} or self.filtered(
                lambda settlement: settlement.state != 'draft'):
            raise AccessError(self.env._(_lt('A prepared settlement is frozen. Use the settlement actions.')))
        return super().write(vals)

    def unlink(self):
        if self.filtered(lambda settlement: settlement.state != 'draft'):
            raise AccessError(self.env._(_lt('Prepared settlements are retained for audit.')))
        self._require(HR)
        return super().unlink()

    def _require(self, group):
        if not self.env.user.has_group(group):
            raise AccessError(self.env._(_lt('HR Manager access is required.')) if group == HR
                              else self.env._(_lt('Finance access is required.')))

    def _controlled_write(self, values):
        return super().write(values)

    def _lock(self):
        self.ensure_one()
        self.check_access('write')
        self.env.cr.execute('SELECT id FROM jakh_final_settlement WHERE id=%s FOR UPDATE', [self.id])
        self.invalidate_recordset()

    def _audit(self, operation, details=None):
        self.env['jakh.audit.event']._append(self.company_id, operation, self, details or {})

    def _calculate(self):
        """Every amount of the settlement, from the contract, the leave and the approved recoveries."""
        self.ensure_one()
        env, employee, end = self.env, self.employee_id, self.end_date
        settings = env['jakh.payroll.settings']._for_company(self.company_id)
        start, version, unpaid = service_facts(env, employee, end)
        if not start or not version:
            raise UserError(self.env._(_lt('%(name)s has no contract with a start date.', name=employee.name)))
        version = version.sudo()
        if version.contract_date_end != end:
            raise UserError(self.env._(_lt(
                'Set the end date of the contract of %(name)s to %(date)s first: the monthly payroll pays the salary '
                'up to the contract end, and the settlement never pays salary days.',
                name=employee.name, date=fields.Date.to_string(end))))
        basic = Decimal(str(version.wage))
        wage = Decimal(str(version.jakh_total_wage or version.wage))
        fraction = work_fraction(settings, version)
        days = end_of_service.eligible_days(start, end, unpaid)
        basis = version.jakh_end_of_service or 'gratuity'
        # Article 51: at most two years' wage. Taken on the full wage until the lawyer confirms the base.
        gratuity = (end_of_service.gratuity(basic, days, wage * 24, fraction) if basis == 'gratuity'
                    else Decimal('0.00'))
        leave_days = max(annual_leave_balance(env, employee, end), Decimal(0))
        leave_pay = end_of_service.leave_pay(leave_days, basic)
        notice = end_of_service.notice_pay(self.notice_days_unworked, wage)
        earned = gratuity + leave_pay + notice
        found, issues = recharge_deductions(env, self.company_id.id, employee, end, settings)
        stops = [issue for issue in issues if issue.stop]
        if stops:
            raise UserError('\n'.join(['%s %s' % (issue.problem, issue.fix) for issue in stops]))
        requested = [(item.reference, item.balance) for item in found.get(employee.id, ())]
        applied = [(reference, amount) for reference, amount in end_of_service.capped_deductions(requested, earned)
                   if amount > 0]
        deducted = sum((amount for _reference, amount in applied), Decimal(0))
        Recharge = env['jakh.employee.recharge'].sudo()
        return {
            'start_date': start, 'last_basic': float(basic), 'monthly_wage': float(wage), 'basis': basis,
            'work_fraction': float(fraction), 'service_days': (end - start).days + 1, 'unpaid_days': unpaid,
            'eligible_days': days, 'gratuity': float(gratuity), 'leave_days': float(leave_days),
            'leave_pay': float(leave_pay), 'notice_pay': float(notice), 'deductions': float(deducted),
            'total': float(earned - deducted),
            'details': json.dumps({'deductions': [{'id': int(reference), 'applied': str(amount),
                                                   'before': Recharge.browse(int(reference)).amount_deducted}
                                                  for reference, amount in applied],
                                   'two_year_limit': str(wage * 24), 'work_fraction': str(fraction)}),
        }

    def action_prepare(self):
        self._require(HR)
        self._lock()
        if self.state != 'draft':
            raise UserError(self.env._(_lt('Prepare a draft settlement.')))
        values = self._calculate()
        self._controlled_write(dict(values, state='review', prepared_by_id=self.env.uid))
        self._audit('settlement.prepared', {key: values[key] for key in ('gratuity', 'leave_pay', 'notice_pay',
                                                                         'deductions', 'total')})

    def action_approve(self):
        self._require(HR)
        self._lock()
        if self.state != 'review' or self.prepared_by_id == self.env.user:
            raise UserError(self.env._(_lt('Another HR Manager must approve the prepared settlement.')))
        self._controlled_write({'state': 'approved', 'approved_by_id': self.env.uid})
        self._audit('settlement.approved')

    def action_reset(self):
        """Back to draft before posting, to correct the inputs; the amounts are calculated again when prepared."""
        self._require(HR)
        self._lock()
        if self.state not in ('review', 'approved'):
            raise UserError(self.env._(_lt('Only a settlement not yet posted goes back to draft.')))
        self._controlled_write({'state': 'draft', 'prepared_by_id': False, 'approved_by_id': False})
        self._audit('settlement.reset')

    def action_post(self):
        self._require(FINANCE)
        self._lock()
        if self.state != 'approved' or self.env.user in (self.prepared_by_id | self.approved_by_id):
            raise UserError(self.env._(_lt('A separate finance reviewer must post the approved settlement.')))
        settings = self.env['jakh.payroll.settings']._for_company(self.company_id)
        accounts = (settings.provision_journal_id, settings.gratuity_provision_account_id,
                    settings.settlement_expense_account_id, settings.settlement_payable_account_id,
                    settings.settlement_deduction_account_id)
        if not all(accounts):
            raise UserError(self.env._(_lt(
                'Choose the provisions journal and the settlement accounts in the payroll settings first.')))
        journal, provision, expense, payable, recovery = accounts
        # The gratuity and the unused leave are paid out of their provisions (unused leave to expense when the company
        # keeps no leave salary provision); the next monthly provision books any difference to expense.
        leave_account = settings.leave_provision_account_id or expense
        lines = [(provision, self.gratuity, 0), (leave_account, self.leave_pay, 0), (expense, self.notice_pay, 0),
                 (recovery, 0, self.deductions), (payable, 0, self.total)]
        move = self.env['account.move'].with_company(self.company_id).create({
            'move_type': 'entry', 'company_id': self.company_id.id, 'journal_id': journal.id, 'date': self.end_date,
            'ref': self.name, 'line_ids': [Command.create({'name': self.name, 'account_id': account.id,
                                                           'debit': debit, 'credit': credit})
                                           for account, debit, credit in lines if debit or credit]})
        move.action_post()
        self._settle_recharges()
        self._controlled_write({'state': 'posted', 'move_id': move.id, 'posted_by_id': self.env.uid})
        self._audit('settlement.posted', {'move_id': move.id})

    def _settle_recharges(self):
        items = json.loads(self.sudo().details or '{}').get('deductions', [])
        if not items:
            return
        self.env.cr.execute('SELECT id FROM jakh_employee_recharge WHERE id = ANY(%s) ORDER BY id FOR UPDATE',
                            [sorted(item['id'] for item in items)])
        for item in items:
            recharge = self.env['jakh.employee.recharge'].sudo().browse(item['id'])
            recharge.invalidate_recordset()
            applied = float(item['applied'])
            if (recharge.state != 'approved' or self.currency_id.compare_amounts(recharge.amount_deducted, item['before'])
                    or self.currency_id.compare_amounts(recharge.balance, applied) < 0):
                raise UserError(self.env._(_lt(
                    'A recovery changed after the settlement was prepared. Send it back to draft and prepare it again.')))
            amount = item['before'] + applied
            # The settlement holds the row lock; only the recovery balance changes, as when payroll posts.
            super(RechargePayroll, recharge).write({'amount_deducted': amount, 'state': 'deducted' if (
                self.currency_id.compare_amounts(amount, recharge.amount) >= 0) else 'approved'})

    def action_record_payment(self):
        self._require(FINANCE)
        self.ensure_one()
        if self.state != 'posted' or self.env.user in (self.prepared_by_id | self.approved_by_id):
            raise UserError(self.env._(_lt('Finance records the payment of a posted settlement.')))
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.final.settlement.payment', 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new', 'name': self.env._(_lt('Record settlement payment')),
                'context': {'default_settlement_id': self.id}}

    def action_print(self):
        self.ensure_one()
        self.check_access('read')
        if self.state == 'draft':
            raise UserError(self.env._(_lt('Prepare the settlement before printing its statement.')))
        return self.env.ref('jakh_resources.final_settlement_report').report_action(self)


class SettlementReport(models.Model):
    _inherit = 'ir.actions.report'

    @api.model
    def _jakh_governed_reports(self):
        return super()._jakh_governed_reports() | {'jakh_resources.final_settlement_document'}


class FinalSettlementPayment(models.TransientModel):
    _name = 'jakh.final.settlement.payment'
    _description = 'Record settlement payment'

    settlement_id = fields.Many2one('jakh.final.settlement', string='Settlement', required=True, ondelete='cascade')
    paid_date = fields.Date(string='Paid on', required=True, default=fields.Date.context_today)
    reference = fields.Char(string='Payment reference', required=True)

    def action_confirm(self):
        self.ensure_one()
        settlement = self.settlement_id
        settlement.action_record_payment()
        settlement._lock()
        settlement._controlled_write({'state': 'paid', 'paid_date': self.paid_date,
                                      'payment_reference': self.reference.strip()})
        settlement._audit('settlement.paid', {'paid_date': str(self.paid_date), 'reference': self.reference.strip()})
        return {'type': 'ir.actions.act_window_close'}
