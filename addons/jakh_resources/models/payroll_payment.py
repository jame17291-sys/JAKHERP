"""Wage protection on the payroll: due date, the share transferred through WPS and payment status (HR Phase 1, HR-02).

The rules come from ``wage_protection`` and the company's payroll settings; the steps after a late payment are data
(``jakh.wage.late.step``). Workers left out of WPS (unpaid leave with documents at MOHRE, a wage complaint referred to
the courts, a work abandonment report) are left out of the check and of the salary file. Approval never blocks: a
company total below the share needs a reason from the approving HR manager, recorded in the audit trail; workers below
it are a warning. Finance records payment with evidence. Generating or downloading a salary file never marks anything
paid, and nothing here contacts a bank, an agent or MOHRE.
"""
from datetime import timedelta
from decimal import Decimal
import json
import re

from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.translate import LazyTranslate

from . import wage_protection

_lt = LazyTranslate('jakh_resources')
HR = 'hr.group_hr_manager'
FINANCE = 'jakh_core.group_finance'
EXCLUSIONS = [('unpaid_leave', 'Unpaid leave with documents at MOHRE'),
              ('court_complaint', 'Wage complaint referred to the courts'),
              ('abandonment', 'Work abandonment report')]
PAYMENT_STATES = [('due', 'Not paid yet'), ('paid', 'Paid through WPS'), ('partial', 'Part paid through WPS'),
                  ('held', 'Held'), ('outside', 'Paid outside WPS')]
RECORDED_STATES = [state for state in PAYMENT_STATES if state[0] != 'due']
DUE_STATES = [('scheduled', 'Scheduled'), ('due_soon', 'Due soon'), ('cutoff_passed', "Past the agent's cut-off"),
              ('late', 'Late'), ('paid', 'Paid on time'), ('paid_late', 'Paid late'), ('none', 'Nothing to pay')]
UNSETTLED = ('due', 'held', 'partial')
# Alerts are raised for recent months only, so a database's older payrolls never fill the to-do lists.
ALERT_MONTHS_BACK = 75


def _money(value):
    return Decimal(str(value or 0)).quantize(Decimal('0.01'))


class WageLateStep(models.Model):
    _name = 'jakh.wage.late.step'
    _description = 'Step after late wages'
    _order = 'day, id'

    day = fields.Integer(string='From day', required=True,
                         help='The day of the month after the payroll month from which this step applies, as published.')
    name = fields.Char(string='What happens', required=True, translate=True)

    _day_positive = models.Constraint('CHECK(day > 0)', 'A step starts on a day of the month after the payroll month.')

    def unlink(self):
        raise AccessError(self.env._(_lt('Steps after late wages are kept; change their text or day instead.')))


class WPSExclusion(models.Model):
    """A worker left out of WPS and of its checks, with evidence: a wage complaint referred to the courts or a work
    abandonment report. Unpaid leave with documents at MOHRE is read from the time off itself."""
    _name = 'jakh.wps.exclusion'
    _description = 'Worker left out of WPS'
    _inherit = ['mail.thread']
    _order = 'date_from desc, id desc'
    _rec_name = 'employee_id'

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, index=True, tracking=True)
    company_id = fields.Many2one(related='employee_id.company_id', string='Company', store=True, index=True)
    reason = fields.Selection([state for state in EXCLUSIONS if state[0] != 'unpaid_leave'], string='Reason',
                              required=True, tracking=True)
    date_from = fields.Date(string='From', required=True, tracking=True,
                            help='When the complaint was referred to the courts, or the report was filed.')
    date_to = fields.Date(string='Until', tracking=True,
                          help='When the case closed or the report was withdrawn. Leave empty while it stands.')
    document_ids = fields.Many2many('ir.attachment', 'jakh_wps_exclusion_document_rel', 'exclusion_id', 'attachment_id',
                                    string='Evidence', help='The court referral or the report, as filed.')
    note = fields.Text(string='Notes')

    @api.constrains('date_from', 'date_to', 'document_ids')
    def _check_exclusion(self):
        for exclusion in self:
            if exclusion.date_to and exclusion.date_to < exclusion.date_from:
                raise ValidationError(self.env._(_lt('The end date cannot be before the start date.')))
            if not exclusion.document_ids:
                raise ValidationError(self.env._(_lt('Attach the evidence: the court referral or the report.')))

    def _audit(self):
        for exclusion in self:
            self.env['jakh.audit.event']._append(exclusion.company_id, 'payroll.wps_exclusion_changed', exclusion, {
                'employee_id': exclusion.employee_id.id, 'reason': exclusion.reason,
                'from': str(exclusion.date_from), 'until': str(exclusion.date_to or '')})

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.user.has_group(HR):
            raise AccessError(self.env._(_lt('HR Manager access is required.')))
        records = super().create(vals_list)
        records._audit()
        return records

    def write(self, vals):
        if not self.env.user.has_group(HR):
            raise AccessError(self.env._(_lt('HR Manager access is required.')))
        result = super().write(vals)
        self._audit()
        return result

    def unlink(self):
        raise AccessError(self.env._(_lt('Records of workers left out of WPS are retained for audit; set the end date '
                                         'instead.')))


class Version(models.Model):
    _inherit = 'hr.version'

    jakh_mohre_registered_wage = fields.Monetary(
        string='Wage registered with MOHRE', groups='hr.group_hr_manager', tracking=1,
        help='Optional: the monthly wage of the contract registered with MOHRE. The payroll\'s check of the share '
             'transferred through WPS also compares each worker\'s transfer with it.')


class PayslipPayment(models.Model):
    _inherit = 'jakh.payroll.slip'

    wps_exclusion = fields.Selection(EXCLUSIONS, string='Left out of WPS', readonly=True, copy=False)
    payment_state = fields.Selection(PAYMENT_STATES, string='Payment', default='due', required=True, readonly=True,
                                     copy=False)
    paid_amount = fields.Monetary(string='Paid through WPS', readonly=True, copy=False)
    paid_date = fields.Date(string='Paid on', readonly=True, copy=False)
    payment_reference = fields.Char(string='WPS agent reference', readonly=True, copy=False)
    payment_note = fields.Char(string='Payment note', readonly=True, copy=False)
    days_late = fields.Integer(string='Days late', compute='_compute_days_late')

    @api.depends('payment_state', 'paid_date', 'payroll_id.month', 'payroll_id.company_id')
    def _compute_days_late(self):
        today = fields.Date.context_today(self)
        for slip in self:
            due = slip.payroll_id._wage_due_dates()[0] if slip.payroll_id.month else None
            if not due or slip.wps_exclusion or slip.net <= 0:
                slip.days_late = 0
                continue
            on = slip.paid_date if slip.payment_state in ('paid', 'outside') else today
            slip.days_late = max((on - due).days, 0) if on else 0

    def _wps_ready(self):
        """The frozen salary file identifiers are present: a worker without them cannot be paid through WPS."""
        self.ensure_one()
        snapshot = json.loads(self.sudo().wps_snapshot or '{}')
        return bool(re.fullmatch('[0-9]{14}', snapshot.get('person') or '')
                    and re.fullmatch('[0-9]{9}', snapshot.get('routing') or '') and snapshot.get('account'))

    def _wps_transfer(self):
        """What is or will be transferred through WPS: the net pay while unpaid if the worker can be paid through WPS,
        then what Finance recorded."""
        self.ensure_one()
        if self.payment_state == 'due':
            return _money(self.net) if self._wps_ready() else Decimal(0)
        return _money(self.paid_amount) if self.payment_state in ('paid', 'partial') else Decimal(0)

    def _registered_wage(self):
        self.ensure_one()
        end = self.payroll_id._month_end()
        # sudo: the registered wage is for HR managers; Finance's check reads it without showing it.
        version = self.employee_id.sudo()._get_version(end)
        return _money(version.jakh_mohre_registered_wage) if version.jakh_mohre_registered_wage else None


class PayrollPayment(models.Model):
    _name = 'jakh.payroll'
    _inherit = ['jakh.payroll', 'mail.activity.mixin']

    wage_due_date = fields.Date(string='Wages due on', compute='_compute_wage_due')
    agent_cutoff_date = fields.Date(string="WPS agent's cut-off", compute='_compute_wage_due')
    wage_due_state = fields.Selection(DUE_STATES, string='Wage payment', compute='_compute_wage_due')
    days_late = fields.Integer(string='Days late', compute='_compute_wage_due')
    late_step_id = fields.Many2one('jakh.wage.late.step', string='Step reached', compute='_compute_wage_due')
    next_late_step_id = fields.Many2one('jakh.wage.late.step', string='Next step', compute='_compute_wage_due')
    next_late_step_date = fields.Date(string='Next step on', compute='_compute_wage_due')
    wps_due_total = fields.Monetary(string='Wages due through WPS', compute='_compute_wps_transfer')
    wps_transfer_total = fields.Monetary(string='To transfer through WPS', compute='_compute_wps_transfer')
    wps_transfer_percent = fields.Float(string='Share transferred (%)', digits=(5, 2), compute='_compute_wps_transfer')
    wps_minimum_percent = fields.Float(string='Minimum share (%)', digits=(5, 2), compute='_compute_wps_transfer')
    wps_short = fields.Boolean(string='Below the minimum share', compute='_compute_wps_transfer')
    wps_short_worker_count = fields.Integer(string='Workers below the share', compute='_compute_wps_transfer')
    wps_excluded_count = fields.Integer(string='Workers left out of WPS', compute='_compute_wps_transfer')
    shortfall_reason = fields.Text(string='Reason for the shortfall', readonly=True, tracking=True, copy=False)
    payment_reference = fields.Char(string='WPS agent reference', readonly=True, tracking=True, copy=False)
    payment_evidence_ids = fields.Many2many('ir.attachment', 'jakh_payroll_payment_evidence_rel', 'payroll_id',
                                            'attachment_id', string='Payment evidence', readonly=True, copy=False)
    wage_alert_stage = fields.Char(string='Last wage alert', readonly=True, copy=False)

    def _wage_due_dates(self):
        self.ensure_one()
        # sudo: the company's payroll rules are not private; the due date shows wherever the payroll does.
        settings = self.env['jakh.payroll.settings'].sudo()._for_company(self.company_id)
        due = wage_protection.due_date(self.month, settings.wage_due_day)
        return due, wage_protection.cutoff_date(due, settings.agent_cutoff_days), settings

    @api.depends('month', 'company_id', 'state', 'line_ids.payment_state', 'line_ids.paid_date',
                 'line_ids.wps_exclusion', 'line_ids.net')
    @api.depends_context('uid')
    def _compute_wage_due(self):
        today = fields.Date.context_today(self)
        steps = [(step.day, step) for step in self.env['jakh.wage.late.step'].sudo().search([])]
        Step = self.env['jakh.wage.late.step']
        for payroll in self:
            values = {'wage_due_date': False, 'agent_cutoff_date': False, 'wage_due_state': 'none', 'days_late': 0,
                      'late_step_id': Step, 'next_late_step_id': Step, 'next_late_step_date': False}
            if payroll.month and payroll.company_id:
                due, cutoff, settings = payroll._wage_due_dates()
                values.update(wage_due_date=due, agent_cutoff_date=cutoff)
                slips = payroll.line_ids.filtered(lambda slip: not slip.wps_exclusion and slip.net > 0)
                if payroll.state != 'reversed' and (slips or not payroll.line_ids):
                    settled = bool(slips) and not slips.filtered(lambda slip: slip.payment_state in UNSETTLED)
                    settled_on = max(slips.mapped('paid_date'), default=False) if settled else False
                    state = wage_protection.due_state(today, due, cutoff, settings.warning_days, settled, settled_on)
                    on = settled_on if settled else today
                    values.update(wage_due_state=state, days_late=max((on - due).days, 0) if on else 0)
                    if values['days_late']:
                        reached, upcoming, upcoming_on = wage_protection.late_steps(payroll.month, steps, on)
                        values.update(late_step_id=reached or Step)
                        if not settled:
                            values.update(next_late_step_id=upcoming or Step, next_late_step_date=upcoming_on or False)
            payroll.update(values)

    def _wps_exclusions(self):
        """{slip id: reason} for the workers left out of WPS this month: unpaid leave covering their whole month with
        documents at MOHRE by the end of the month, or a wage complaint referred to the courts or a work abandonment
        report in force on a day from the first of the month to the due date."""
        self.ensure_one()
        start, end = self.month, self._month_end()
        due = self._wage_due_dates()[0]
        employees = self.line_ids.employee_id
        # sudo: payroll reads the evidence of every worker of the company whatever the reviewer's time off rights.
        standing = self.env['jakh.wps.exclusion'].sudo().search([
            ('employee_id', 'in', employees.ids), ('date_from', '<=', due),
            '|', ('date_to', '=', False), ('date_to', '>=', start)], order='date_from, id')
        reasons = {exclusion.employee_id.id: exclusion.reason for exclusion in standing}
        leaves = self.env['hr.leave'].sudo().search([
            ('employee_id', 'in', employees.ids), ('state', '=', 'validate'), ('jakh_unpaid', '=', True),
            ('jakh_mohre_submitted_date', '!=', False), ('jakh_mohre_submitted_date', '<=', end),
            ('request_date_from', '<=', end), ('request_date_to', '>=', start)])
        result = {}
        for slip in self.line_ids:
            if slip.employee_id.id in reasons:
                result[slip.id] = reasons[slip.employee_id.id]
                continue
            snapshot = json.loads(slip.sudo().wps_snapshot or '{}')
            if not snapshot.get('start') or not snapshot.get('end'):
                continue
            first, last = fields.Date.to_date(snapshot['start']), fields.Date.to_date(snapshot['end'])
            covered = set()
            for leave in leaves.filtered(lambda leave: leave.employee_id == slip.employee_id
                                         and leave.jakh_mohre_document_ids):
                day = max(first, leave.request_date_from)
                while day <= min(last, leave.request_date_to):
                    covered.add(day)
                    day += timedelta(days=1)
            if len(covered) == (last - first).days + 1:
                result[slip.id] = 'unpaid_leave'
        return result

    def _wps_transfer_check(self, exclusions=None):
        """The share check over the workers not left out of WPS: (check, number left out). ``exclusions`` replaces the
        stored ones (at approval)."""
        self.ensure_one()
        settings = self.env['jakh.payroll.settings']._for_company(self.company_id)
        lines, left_out = [], 0
        for slip in self.line_ids:
            if (exclusions.get(slip.id) if exclusions is not None else slip.wps_exclusion):
                left_out += 1
                continue
            lines.append(wage_protection.TransferLine(slip.id, _money(slip.net), slip._wps_transfer(),
                                                      slip._registered_wage()))
        return wage_protection.transfer_check(lines, settings.minimum_paid_percent), left_out

    @api.depends('line_ids.net', 'line_ids.payment_state', 'line_ids.paid_amount', 'line_ids.wps_exclusion',
                 'company_id', 'state')
    def _compute_wps_transfer(self):
        for payroll in self:
            if not payroll.line_ids or not payroll.company_id:
                payroll.update({'wps_due_total': 0, 'wps_transfer_total': 0, 'wps_transfer_percent': 0,
                                'wps_minimum_percent': 0, 'wps_short': False, 'wps_short_worker_count': 0,
                                'wps_excluded_count': 0})
                continue
            # Until the approval records who is left out, show who will be.
            exclusions = payroll._wps_exclusions() if payroll.state in ('draft', 'review') and payroll.month else None
            check, left_out = payroll._wps_transfer_check(exclusions)
            payroll.update({'wps_due_total': float(check.due), 'wps_transfer_total': float(check.transfer),
                            'wps_transfer_percent': float(check.percent), 'wps_minimum_percent': float(check.minimum),
                            'wps_short': check.short, 'wps_short_worker_count': len(check.short_keys),
                            'wps_excluded_count': left_out})

    def action_approve(self):
        """The second HR manager's approval, with the share check: a company total below the minimum share needs the
        approver's reason (asked in a dialog, never a block); workers below it are listed on the payroll."""
        self.ensure_one()
        self = self._approver()  # noqa: PLW0642
        if self.state != 'review' or self.prepared_by_id == self.env.user:
            raise UserError(self.env._(_lt('Another HR Manager must approve the prepared payroll.')))
        exclusions = self._wps_exclusions()
        check, left_out = self._wps_transfer_check(exclusions)
        reason = (self.env.context.get('jakh_shortfall_reason') or '').strip()
        if check.short and not reason:
            return self.env['jakh.payroll.shortfall']._open_for(self, check)
        result = super().action_approve()
        for reason_code in {code for code in exclusions.values()}:
            # sudo: HR managers create payslips but do not edit them; this sets only the payment status fields.
            self.line_ids.filtered(lambda slip: exclusions.get(slip.id) == reason_code).sudo()._jakh_controlled_write(
                {'wps_exclusion': reason_code})
        details = {'due': str(check.due), 'transfer': str(check.transfer), 'percent': str(check.percent),
                   'minimum': '{:g}'.format(float(check.minimum)), 'left_out': left_out, 'workers_below': len(check.short_keys)}
        if check.short:
            self._jakh_controlled_write({'shortfall_reason': reason})
            details['reason'] = reason
        self.env['jakh.audit.event']._append(self.company_id, 'payroll.wps_share_checked', self, details)
        if check.short_keys:
            names = self.env['jakh.payroll.slip'].browse(check.short_keys).mapped('employee_name')
            heading = self.env._(_lt('These workers receive less than %(share)s of their wages due, or of the wage '
                                     'registered with MOHRE, through WPS:', share='{:g}%'.format(float(check.minimum))))
            self.message_post(body=Markup('<p>%s</p><ul>%s</ul>') % (heading, Markup('').join(
                Markup('<li>%s</li>') % name for name in names)))
        return result

    def action_record_payment(self):
        self._jakh_require_payment_recorder()
        return self.env['jakh.payroll.payment']._open_for(self)

    def _jakh_require_payment_recorder(self):
        self.ensure_one()
        if not self.env.user.has_group(FINANCE):
            raise AccessError(self.env._(_lt('Finance access is required to record salary payments.')))
        self.check_access('write')
        if self.state not in ('approved', 'posted'):
            raise UserError(self.env._(_lt('Record payment of approved payroll.')))
        if self.env.user in (self.prepared_by_id | self.approved_by_id):
            raise UserError(self.env._(_lt('Whoever prepared or approved the payroll does not record its payment.')))

    @api.model
    def _cron_wage_due_alerts(self):
        """A to-do for the payroll's preparer when the wages come due, pass the agent's cut-off or are late: once per
        stage, for recent months only."""
        today = fields.Date.context_today(self)
        payrolls = self.search([('state', '!=', 'reversed'),
                                ('month', '>=', today - timedelta(days=ALERT_MONTHS_BACK))])
        for payroll in payrolls:
            state = payroll.wage_due_state
            if state not in ('due_soon', 'cutoff_passed', 'late') or payroll.wage_alert_stage == state:
                continue
            day = fields.Date.to_string(payroll.wage_due_date)
            summary = (_lt('Wages due on %(date)s', date=day) if state == 'due_soon'
                       else _lt('Past the WPS agent\'s cut-off: wages due on %(date)s', date=day)
                       if state == 'cutoff_passed' else _lt('Wages late since %(date)s', date=day))
            user = payroll.prepared_by_id or payroll.create_uid
            summary = payroll.with_context(lang=user.lang or self.env.lang).env._(summary)
            payroll.activity_schedule('mail.mail_activity_data_todo', date_deadline=max(payroll.agent_cutoff_date, today)
                                      if state == 'due_soon' else today, summary=summary, user_id=user.id)
            payroll._jakh_controlled_write({'wage_alert_stage': state})


class PayrollShortfall(models.TransientModel):
    _name = 'jakh.payroll.shortfall'
    _description = 'Reason for a WPS shortfall'

    payroll_id = fields.Many2one('jakh.payroll', string='Payroll', required=True, ondelete='cascade')
    currency_id = fields.Many2one(related='payroll_id.currency_id')
    due = fields.Monetary(string='Wages due through WPS', readonly=True)
    transfer = fields.Monetary(string='To transfer through WPS', readonly=True)
    percent = fields.Float(string='Share transferred (%)', digits=(5, 2), readonly=True)
    minimum = fields.Float(string='Minimum share (%)', digits=(5, 2), readonly=True)
    reason = fields.Text(string='Reason for the shortfall')

    @api.model
    def _open_for(self, payroll, check):
        wizard = self.create({'payroll_id': payroll.id, 'due': float(check.due), 'transfer': float(check.transfer),
                              'percent': float(check.percent), 'minimum': float(check.minimum)})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': wizard.id, 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new', 'name': self.env._(_lt('Approve with a shortfall'))}

    def action_approve(self):
        self.ensure_one()
        if not (self.reason or '').strip():
            raise UserError(self.env._(_lt('Give the reason the share transferred through WPS is below the minimum.')))
        self.payroll_id.with_context(jakh_shortfall_reason=self.reason).action_approve()
        return {'type': 'ir.actions.act_window_close'}


class PayrollPaymentWizard(models.TransientModel):
    _name = 'jakh.payroll.payment'
    _description = 'Record salary payment'

    payroll_id = fields.Many2one('jakh.payroll', string='Payroll', required=True, ondelete='cascade')
    currency_id = fields.Many2one(related='payroll_id.currency_id')
    paid_date = fields.Date(string='Paid on', required=True, default=fields.Date.context_today)
    reference = fields.Char(string='WPS agent reference')
    evidence_ids = fields.Many2many('ir.attachment', 'jakh_payroll_payment_wizard_evidence_rel', 'wizard_id',
                                    'attachment_id', string='Payment evidence')
    line_ids = fields.One2many('jakh.payroll.payment.line', 'wizard_id', string='Workers')

    @api.model
    def _open_for(self, payroll):
        slips = payroll.line_ids.filtered(lambda slip: not slip.wps_exclusion and slip.payment_state in UNSETTLED)
        if not slips:
            raise UserError(self.env._(_lt('Every worker of this payroll is already recorded as paid.')))
        wizard = self.create({'payroll_id': payroll.id, 'line_ids': [Command.create({
            'slip_id': slip.id, 'state': 'paid', 'amount': float(_money(slip.net) - _money(slip.paid_amount))})
            for slip in slips.sorted('employee_name')]})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': wizard.id, 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new', 'name': self.env._(_lt('Record salary payment'))}

    def action_confirm(self):
        self.ensure_one()
        payroll = self.payroll_id
        payroll._jakh_require_payment_recorder()
        payroll._lock()
        reference = (self.reference or '').strip()
        if not reference and not self.evidence_ids:
            raise UserError(self.env._(_lt('Record the WPS agent\'s reference or attach the evidence of payment.')))
        # Every line is checked before any is written.
        updates = []
        for line in self.line_ids:
            slip = line.slip_id
            if slip.payroll_id != payroll or slip.wps_exclusion or slip.payment_state not in UNSETTLED:
                raise UserError(self.env._(_lt('The payroll changed while you recorded its payment. Start again.')))
            remaining = _money(slip.net) - _money(slip.paid_amount)
            amount = _money(line.amount)
            note = (line.note or '').strip()
            if line.state != 'paid' and not note:
                raise UserError(self.env._(_lt('Give the reason for %(name)s: only a full payment through WPS needs '
                                               'none.', name=slip.employee_name)))
            values = {'payment_state': line.state, 'payment_note': note or False, 'payment_reference': reference or False}
            if line.state == 'paid':
                values.update(paid_amount=float(_money(slip.net)), paid_date=self.paid_date)
            elif line.state == 'partial':
                if not 0 < amount < remaining:
                    raise UserError(self.env._(_lt('A part payment to %(name)s is more than nothing and less than what '
                                                   'is due.', name=slip.employee_name)))
                values.update(paid_amount=float(_money(slip.paid_amount) + amount), paid_date=self.paid_date)
            elif line.state == 'outside':
                values.update(paid_date=self.paid_date)
            updates.append((slip, values))
        recorded = {}
        for slip, values in updates:
            # sudo: Finance reads payslips but does not edit them; this sets only the payment status fields, after
            # the Finance, payroll access and separation checks above.
            slip.sudo()._jakh_controlled_write(values)
            recorded[slip.id] = values['payment_state']
        # The evidence belongs to the payroll, not to this dialog, which is removed later.
        self.evidence_ids.sudo().write({'res_model': payroll._name, 'res_id': payroll.id})
        payroll._jakh_controlled_write({'payment_reference': reference or payroll.payment_reference,
                                        'payment_evidence_ids': [Command.link(attachment.id)
                                                                 for attachment in self.evidence_ids]})
        payroll.env['jakh.audit.event']._append(payroll.company_id, 'payroll.payment_recorded', payroll, {
            'paid_date': str(self.paid_date), 'reference': reference, 'evidence': self.evidence_ids.ids,
            'slips': {str(key): value for key, value in recorded.items()}})
        return {'type': 'ir.actions.act_window_close'}


class PayrollPaymentLine(models.TransientModel):
    _name = 'jakh.payroll.payment.line'
    _description = 'Salary payment of a worker'

    wizard_id = fields.Many2one('jakh.payroll.payment', required=True, ondelete='cascade')
    slip_id = fields.Many2one('jakh.payroll.slip', string='Payslip', required=True, ondelete='cascade')
    employee_name = fields.Char(related='slip_id.employee_name', string='Employee')
    currency_id = fields.Many2one(related='slip_id.currency_id')
    net = fields.Monetary(related='slip_id.net', string='Net pay')
    state = fields.Selection(RECORDED_STATES, string='Payment', required=True, default='paid')
    amount = fields.Monetary(string='Amount paid')
    note = fields.Char(string='Reason')
