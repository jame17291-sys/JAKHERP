"""Controlled UAE payroll accrual and payslips for one company and month."""
from calendar import monthrange
import json

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, RedirectWarning, UserError
from odoo.tools.translate import LazyTranslate
from odoo.addons.jakh_core.workflow import has_server_defaults

# Protected modules use an import alias and synthetic filenames. Pin the native
# translation catalog explicitly rather than inferring it from a Python frame.
_lt = LazyTranslate('jakh_resources')

from .payroll_inputs import payroll_review

# How many stops the refusal message lists; the pre-check lists them all.
LISTED_STOPS = 12


class Payroll(models.Model):
    _name = 'jakh.payroll'
    _description = 'Payroll period'
    # Approved through preparation, approval, posting and reversal: its history stays in the chatter (R44 rule).
    _inherit = ['mail.thread']
    _check_company_auto = True
    _order = 'month desc, id desc'

    name = fields.Char(compute='_compute_name')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    month = fields.Date(required=True)
    journal_id = fields.Many2one('account.journal', required=True, check_company=True)
    expense_account_id = fields.Many2one('account.account', required=True, check_company=True)
    payable_account_id = fields.Many2one('account.account', required=True, check_company=True)
    deduction_account_id = fields.Many2one('account.account', required=True, check_company=True)
    state = fields.Selection([('draft','Draft'),('review','Awaiting approval'),('approved','Approved'),
                              ('posted','Posted'),('reversed','Reversed')], string='Status', default='draft', required=True, readonly=True, tracking=True)
    line_ids = fields.One2many('jakh.payroll.slip', 'payroll_id', readonly=True)
    prepared_by_id = fields.Many2one('res.users', readonly=True)
    approved_by_id = fields.Many2one('res.users', readonly=True)
    move_id = fields.Many2one('account.move', readonly=True, check_company=True)
    reversal_id = fields.Many2one('account.move', readonly=True, check_company=True)
    wps_status = fields.Char(string='WPS status', compute='_compute_wps_status', readonly=True)
    _period_unique = models.Constraint('UNIQUE(company_id, month)', 'A payroll period already exists for this company.')

    @api.depends_context('lang')
    @api.depends('company_id', 'company_id.jakh_wps_settings_ids.provider',
                 'company_id.jakh_wps_settings_ids.status')
    def _compute_wps_status(self):
        # Provider acceptance concerns file generation only, never payment.
        for payroll in self:
            settings = self.env['jakh.wps.company'].search([('company_id', '=', payroll.company_id.id)])
            payroll.wps_status = (self.env._(_lt('Pending agent selection')) if not settings or settings.provider == 'none'
                else self.env._(_lt('Provider test acceptance recorded')) if settings.status == 'accepted'
                else self.env._(_lt('Production WPS pending')))

    @api.depends('company_id', 'month')
    def _compute_name(self):
        for row in self:
            row.name = ' / '.join(str(part) for part in (row.company_id.name, row.month) if part)

    @api.model_create_multi
    def create(self, values):
        self._require_hr()
        allowed = {'company_id','month','journal_id','expense_account_id','payable_account_id','deduction_account_id'}
        if has_server_defaults(self.env, set(self._fields) - allowed) or any(set(v) - allowed for v in values):
            raise AccessError(self.env._(_lt('Use payroll actions to change the period.')))
        records = super().create(values)
        records._validate_settings()
        return records

    def _require_hr(self):
        if not self.env.user.has_group('hr.group_hr_manager'):
            raise AccessError(self.env._(_lt('HR Manager access is required.')))

    def _second_hr_managers(self):
        """HR Managers of the company who did not prepare this payroll."""
        self.ensure_one()
        return self.env.ref('hr.group_hr_manager').sudo().all_user_ids.filtered(
            lambda user: user.active and not user.share and self.company_id in user.company_ids and user != self.prepared_by_id)

    def _approver(self):
        """The payroll for the person who may approve it: another HR Manager; or, where the company chose so and has no second
        HR Manager, a Construction Director, who gets no other right over payroll."""
        self.ensure_one()
        if (not self.env.user.has_group('hr.group_hr_manager') and self.env.user.has_group('jakh_core.group_manager')
                and self.company_id.sudo().jakh_payroll_director):
            self.check_access('read')
            if self._second_hr_managers():
                raise UserError(self.env._(_lt('This company has another HR Manager, who approves the prepared payroll.')))
            return self.sudo()
        self._require_hr()
        return self

    def _tell_directors(self):
        for payroll in self.sudo():
            if payroll.company_id.jakh_payroll_director and not payroll._second_hr_managers():
                directors = self.env.ref('jakh_core.group_manager').sudo().all_user_ids.filtered(
                    lambda user, payroll=payroll: user.active and not user.share and payroll.company_id in user.company_ids
                    and user != payroll.prepared_by_id)
                payroll.message_notify(partner_ids=directors.partner_id.ids, subject=payroll.name,
                                       body=self.env._(_lt('This payroll waits for your approval: there is no second HR Manager.')))

    def _lock(self):
        self.ensure_one()
        self.check_access('write')
        self.env.cr.execute('SELECT id FROM jakh_payroll WHERE id=%s FOR UPDATE', [self.id])
        self.invalidate_recordset()

    def _validate_settings(self):
        for row in self:
            if (row.company_id.country_id.code != 'AE' or row.currency_id.name != 'AED'
                    or row.month.day != 1 or row.journal_id.type != 'general'
                    or row.journal_id.company_id != row.company_id
                    or row.journal_id.currency_id and row.journal_id.currency_id != row.currency_id
                    or len({row.expense_account_id.id, row.payable_account_id.id, row.deduction_account_id.id}) != 3):
                raise UserError(self.env._(_lt('Choose a UAE AED company, the first day of the month, a general journal and three distinct payroll accounts.')))
            if (row.expense_account_id.account_type not in ('expense','expense_direct_cost')
                    or row.payable_account_id.account_type != 'liability_current'
                    or row.deduction_account_id.account_type != 'asset_current'):
                raise UserError(self.env._(_lt('Choose a payroll expense, current liability for wages payable and current asset for salary recoveries.')))
            for account in (row.expense_account_id, row.payable_account_id, row.deduction_account_id):
                if row.company_id not in account.company_ids or not account.active:
                    raise UserError(self.env._(_lt('Choose active accounts belonging to the payroll company.')))

    def write(self, values):
        self._require_hr()
        allowed = {'month','journal_id','expense_account_id','payable_account_id','deduction_account_id'}
        if set(values)-allowed or any(row.state != 'draft' for row in self):
            raise AccessError(self.env._(_lt('Calculated payroll is frozen. Use the controlled payroll actions.')))
        result = super().write(values)
        self._validate_settings()
        return result

    def unlink(self):
        raise AccessError(self.env._(_lt('Payroll periods are retained for audit.')))

    def _jakh_controlled_write(self, values):
        """Write fields that only the controlled payroll actions set (wage protection, HR-02), past the guard on
        write; tracking still applies."""
        return super().write(values)

    def _month_end(self):
        return self.month.replace(day=monthrange(self.month.year, self.month.month)[1])

    def _review(self):
        """What this month's payroll pays and every record that stops or concerns it (payroll_inputs)."""
        self.ensure_one()
        try:
            return payroll_review(self.env, self.company_id.id, self.month, self._month_end())
        except ValueError as error:
            raise UserError(self.env._(_lt('Review the dated salary inputs before preparing payroll.'))) from error

    def action_prepare(self):
        self._require_hr()
        self._lock()
        if self.state != 'draft':
            raise UserError(self.env._(_lt('Prepare a draft payroll period.')))
        self._validate_settings()
        review = self._review()
        if review.stops:
            lines = ['• %s %s' % (issue.problem, issue.fix) for issue in review.stops[:LISTED_STOPS]]
            if len(review.stops) > LISTED_STOPS:
                lines.append(self.env._(_lt('… and %(count)s more.', count=len(review.stops) - LISTED_STOPS)))
            message = '\n'.join([self.env._(_lt('Payroll was not prepared. Fix these records first:'))] + lines)
            raise RedirectWarning(message, self.env.ref('jakh_resources.payroll_precheck_server_action').id,
                                  self.env._(_lt('Open the payroll check')),
                                  {'active_id': self.id, 'active_ids': self.ids, 'active_model': self._name})
        Recharge = self.env['jakh.employee.recharge']
        for line in review.pays:
            employee, pay, paid = line.employee, line.pay, line.paid_fractions.values()
            slip = super(Payslip,self.env['jakh.payroll.slip']).create({'payroll_id':self.id,'employee_id':employee.id,
                'employee_name':employee.name,'basic':float(pay.basic),'allowances':float(pay.allowances),
                'gross':float(pay.gross),'deductions':float(pay.deducted),'net':float(pay.net),
                # HR-03: overtime is the variable pay; its bands and attendance records are frozen with the slip.
                'overtime':float(pay.variable),
                'overtime_snapshot':json.dumps(dict(line.overtime.snapshot(),
                    shift_worker=bool(employee.sudo().version_id.jakh_shift_worker))) if line.overtime else False,
                # 'unpaid' counts whole unpaid days; 'half_pay' marks any day paid in part (half pay, half days),
                # which the current WPS profile refuses until a provider accepts a mapping for it.
                'wps_snapshot':json.dumps({'schema':1,'person':employee.jakh_wps_person_id or '',
                    'routing':employee.jakh_wps_routing or '', 'account':employee.jakh_wps_account or '',
                    'start':line.start.isoformat(), 'end':line.end.isoformat(),
                    'unpaid':sum(fraction == 0 for fraction in paid), 'half_pay':any(0 < fraction < 1 for fraction in paid)}),
                'deduction_snapshot':json.dumps([{'id':int(d.reference),'applied':str(d.applied),'before':Recharge.browse(int(d.reference)).amount_deducted} for d in pay.deductions])})
            # HR-06: the payslip's itemised lines, which add up to its totals (payroll_lines).
            slip._jakh_record_lines(line)
        super().write({'state':'review','prepared_by_id':self.env.uid})
        self._tell_directors()
        if review.notes:
            heading = self.env._(_lt('Prepared with these notes:'))
            self.message_post(body=Markup('<p>%s</p><ul>%s</ul>') % (heading, Markup('').join(
                Markup('<li>%s %s</li>') % (issue.problem, issue.fix) for issue in review.notes)))
        self.env['jakh.audit.event']._append(self.company_id,'payroll.prepared',self,
                                             {'slips':len(self.line_ids), 'notes':len(review.notes)})

    def action_precheck(self):
        """List every record that would stop or concern this month's payroll: HR runs it on any day of the month."""
        self._require_hr()
        self.ensure_one()
        self.check_access('read')
        return self.env['jakh.payroll.check']._open_for(self)

    def action_payroll_settings(self):
        self._require_hr()
        self.ensure_one()
        self.check_access('read')
        Settings = self.env['jakh.payroll.settings']
        settings = Settings.search([('company_id', '=', self.company_id.id)], limit=1)
        if not settings:
            settings = Settings.create({'company_id': self.company_id.id})
        return {'type': 'ir.actions.act_window', 'res_model': Settings._name, 'res_id': settings.id,
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current',
                'name': self.env._(_lt('Payroll settings'))}

    def action_approve(self):
        self = self._approver()  # noqa: PLW0642
        self._lock()
        if self.state != 'review' or self.prepared_by_id == self.env.user:
            raise UserError(self.env._(_lt('Another HR Manager must approve the prepared payroll.')))
        super().write({'state':'approved','approved_by_id':self.env.uid})
        self.env['jakh.audit.event']._append(self.company_id,'payroll.approved',self)

    def action_post(self):
        self._lock()
        if not self.env.user.has_group('jakh_core.group_finance'):
            raise AccessError(self.env._(_lt('Finance access is required to post payroll.')))
        if self.state != 'approved' or self.env.uid in (self.prepared_by_id.id,self.approved_by_id.id):
            raise UserError(self.env._(_lt('A separate finance reviewer must post approved payroll.')))
        self._validate_settings()
        lines = []
        for slip in self.line_ids:
            for account, debit, credit in ((self.expense_account_id,slip.gross,0),
                    (self.payable_account_id,0,slip.net),(self.deduction_account_id,0,slip.deductions)):
                if debit or credit:
                    lines.append((0,0,{'name':self.name,'account_id':account.id,'debit':debit,'credit':credit}))
        self._settle_recharges()
        move = self.env['account.move'].with_company(self.company_id).create({'move_type':'entry',
            'company_id':self.company_id.id,'journal_id':self.journal_id.id,
            'date':self.month.replace(day=monthrange(self.month.year,self.month.month)[1]),'ref':self.name,'line_ids':lines})
        move.action_post()
        super().write({'state':'posted','move_id':move.id})
        self.env['jakh.audit.event']._append(self.company_id,'payroll.posted',self,{'move_id':move.id})

    def _settle_recharges(self, reverse=False):
        items = [item for slip in self.line_ids for item in json.loads(slip.deduction_snapshot)]
        ids = sorted(item['id'] for item in items)
        if ids:
            self.env.cr.execute('SELECT id FROM jakh_employee_recharge WHERE id = ANY(%s) ORDER BY id FOR UPDATE', [ids])
        for item in items:
            recharge = self.env['jakh.employee.recharge'].sudo().browse(item['id'])
            recharge.invalidate_recordset()
            applied = float(item['applied'])
            expected = item['before'] + applied if reverse else item['before']
            if (recharge.company_id != self.company_id or recharge.state not in ('approved','deducted')
                    or self.currency_id.compare_amounts(recharge.amount_deducted, expected)
                    or not reverse and self.currency_id.compare_amounts(recharge.balance, applied) < 0):
                raise UserError(self.env._(_lt('Salary recovery changed after payroll preparation. Review the payroll before posting or reversal.')))
            amount = item['before'] if reverse else item['before'] + applied
            # Payroll holds the row lock. The private settlement changes only the
            # recovery balance, under the finance reviewer's original access.
            super(RechargePayroll, recharge).write({'amount_deducted':amount,
                'state':'deducted' if self.currency_id.compare_amounts(amount,recharge.amount)>=0 else 'approved'})

    def action_reverse(self):
        self._lock()
        if not self.env.user.has_group('jakh_core.group_finance'):
            raise AccessError(self.env._(_lt('Finance access is required to reverse payroll.')))
        if self.state != 'posted' or self.move_id.state != 'posted':
            raise UserError(self.env._(_lt('Reverse a posted payroll period.')))
        self._settle_recharges(reverse=True)
        reversal = self.move_id._reverse_moves([{'date':fields.Date.context_today(self),'ref':self.env._(_lt('Payroll reversal'))}],cancel=False)
        reversal.action_post()
        super().write({'state':'reversed','reversal_id':reversal.id})
        self.env['jakh.audit.event']._append(self.company_id,'payroll.reversed',self,{'move_id':reversal.id})


class Payslip(models.Model):
    _name = 'jakh.payroll.slip'
    _description = 'Payroll payslip'
    _rec_name = 'employee_name'
    _check_company_auto = True
    payroll_id = fields.Many2one('jakh.payroll',required=True,ondelete='restrict')
    company_id = fields.Many2one(related='payroll_id.company_id',store=True)
    currency_id = fields.Many2one(related='payroll_id.currency_id')
    employee_id = fields.Many2one('hr.employee',required=True,check_company=True)
    employee_name = fields.Char(required=True)
    month = fields.Date(related='payroll_id.month',store=True)
    state = fields.Selection(related='payroll_id.state',store=True,string='Status')
    basic = fields.Monetary()
    allowances = fields.Monetary()
    gross = fields.Monetary()
    deductions = fields.Monetary()
    net = fields.Monetary()
    deduction_snapshot = fields.Text(groups='hr.group_hr_manager,jakh_core.group_finance')
    wps_snapshot = fields.Text(groups='hr.group_hr_manager,jakh_core.group_finance', copy=False)
    _employee_unique = models.Constraint('UNIQUE(payroll_id, employee_id)', 'Only one payslip per employee and payroll period.')

    def action_print(self):
        self.ensure_one()
        self.check_access('read')
        return self.env.ref('jakh_resources.payslip_report').report_action(self)

    def action_project_timesheets(self):
        """Trace this employee's project hours without widening timesheet access."""
        self.ensure_one()
        self.check_access('read')
        Timesheet = self.env['account.analytic.line']
        Timesheet.check_access('read')
        end = self.month.replace(day=monthrange(self.month.year, self.month.month)[1])
        return {
            'type': 'ir.actions.act_window', 'name': self.env._(_lt('Project timesheets')),
            'res_model': Timesheet._name, 'view_mode': 'list,form',
            'views': [(self.env.ref('hr_timesheet.timesheet_view_tree_user').id, 'list'),
                      (self.env.ref('hr_timesheet.timesheet_view_form_user').id, 'form')],
            'search_view_id': self.env.ref('hr_timesheet.hr_timesheet_line_search').id,
            'domain': [('employee_id', '=', self.employee_id.id),
                       ('company_id', '=', self.company_id.id),
                       ('project_id', '!=', False),
                       ('date', '>=', self.month), ('date', '<=', end)],
            'context': {'is_timesheet': True, 'create': False, 'edit': False, 'delete': False},
        }

    @api.model_create_multi
    def create(self, values):
        raise AccessError(self.env._(_lt('Prepare payslips through the payroll period.')))

    def write(self, values):
        raise AccessError(self.env._(_lt('Prepared payslips are immutable.')))

    def _jakh_controlled_write(self, values):
        """Set the payment status fields that only the controlled payroll actions write (HR-02). The amounts of a
        prepared payslip never change."""
        frozen = {'payroll_id', 'employee_id', 'employee_name', 'basic', 'allowances', 'gross', 'deductions', 'net',
                  'deduction_snapshot', 'wps_snapshot'}
        if frozen & set(values):
            raise AccessError(self.env._(_lt('Prepared payslips are immutable.')))
        return super().write(values)

    def unlink(self):
        raise AccessError(self.env._(_lt('Prepared payslips are retained for audit.')))


class RechargePayroll(models.Model):
    _inherit = 'jakh.employee.recharge'

    def write(self, values):
        if 'amount_deducted' in values or values.get('state') == 'deducted':
            raise AccessError(self.env._(_lt('Payroll settlement controls recovered salary amounts.')))
        return super().write(values)


class PayrollMove(models.Model):
    _inherit = 'account.move'

    def _check_payroll_history(self):
        if self.env['jakh.payroll'].sudo().search_count([
                '|', ('move_id', 'in', self.ids), ('reversal_id', 'in', self.ids)], limit=1):
            raise UserError(self.env._(_lt('Use the payroll reversal action to correct payroll accounting.')))

    def write(self, values):
        if {'state', 'date', 'journal_id', 'company_id', 'line_ids'} & set(values):
            self._check_payroll_history()
        return super().write(values)

    def button_draft(self):
        self._check_payroll_history()
        return super().button_draft()

    def button_cancel(self):
        self._check_payroll_history()
        return super().button_cancel()

    def unlink(self):
        self._check_payroll_history()
        return super().unlink()


class PayrollReport(models.Model):
    _inherit = 'ir.actions.report'

    @api.model
    def _jakh_governed_reports(self):
        return super()._jakh_governed_reports() | {'jakh_resources.payslip_document'}
