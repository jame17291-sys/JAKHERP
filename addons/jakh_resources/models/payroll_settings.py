"""Payroll rules each company sets for itself (HR Phase 1, December 2026).

Rates, day counts and choices a lawyer or accountant may answer differently live here, not in the code, so an answer
changes the company's settings. Every change is tracked and recorded as an audit event: these rules change pay.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools.translate import LazyTranslate

_lt = LazyTranslate('jakh_resources')

REST_DAYS = [('reduced', 'Reduced like the days around them'),
             ('paid', 'Paid in full: only the days the leave counts are reduced')]


class PayrollSettings(models.Model):
    _name = 'jakh.payroll.settings'
    _description = 'Payroll settings'
    _inherit = ['mail.thread']
    _rec_name = 'company_id'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True,
                                 default=lambda self: self.env.company, ondelete='restrict')
    rest_days_in_leave = fields.Selection(
        REST_DAYS, string='Rest days and public holidays inside a reduced-pay leave', required=True, default='reduced',
        tracking=True,
        help='A reduced-pay leave, such as unpaid leave by agreement or half-pay sick leave, counts its working days or '
             'its calendar days less public holidays, as its type says. Pay is worked out by calendar day, so by default '
             'the rest days and public holidays between its first and last counted day are reduced like the days '
             'around them. To be confirmed by the company\'s lawyer.')
    deduct_road_tolls = fields.Boolean(
        string='Deduct road tolls from salary', tracking=True,
        help='Salik and Darb tolls are the company\'s by default and are never deducted. When set, a toll recharged to '
             'the driver is deducted like a traffic fine: once the company has paid it and the employee\'s written '
             'consent is attached.')
    # HR-02: wage protection (Ministerial Resolution 340 of 2026, as published on u.ae on 14 October 2026).
    wage_due_day = fields.Integer(
        string='Wages due on day', required=True, default=1, tracking=True,
        help='The day of the month after the payroll month on which the month\'s wages are due. The UAE Government '
             'portal gives the 1st, with no grace period.')
    agent_cutoff_days = fields.Integer(
        string='Days the WPS agent needs', required=True, default=2, tracking=True,
        help='How many days before the due date the salary file and the funds must reach the WPS agent. Ask the agent '
             'for its cut-off times.')
    warning_days = fields.Integer(
        string='Warn days before the cut-off', required=True, default=5, tracking=True,
        help='Payroll and the payroll preparer are warned from this many days before the agent\'s cut-off.')
    minimum_paid_percent = fields.Float(
        string='Share of wages due to transfer (%)', required=True, default=85.0, digits=(5, 2), tracking=True,
        help='The UAE Government portal: at least 85% of total wages due is transferred where lawful deductions '
             'apply. Below it, the approving HR manager records a reason; payroll is never blocked. Workers below it '
             'are listed as a warning. To be confirmed by the company\'s lawyer.')
    # HR-03: overtime. The rates and the night window are the UAE Government portal's (working hours, updated
    # 12 August 2026); the hourly basis and public holiday work are for the company's lawyer to confirm.
    overtime_days_per_month = fields.Float(
        string='Hourly basis: days a month', required=True, default=30.0, tracking=True,
        help='The hourly wage for overtime is the basic wage divided by these days and by the hours a day. To be '
             'confirmed by the company\'s lawyer.')
    overtime_hours_per_day = fields.Float(
        string='Hourly basis: hours a day', required=True, default=8.0, tracking=True,
        help='The normal working day: 8 hours in UAE law. In Ramadan the normal day is shorter by the Ramadan '
             'reduction.')
    overtime_normal_rate = fields.Float(
        string='Overtime rate', required=True, default=1.25, digits=(4, 2), tracking=True,
        help='Times the hourly wage on basic: 1.25 is the normal hourly wage plus 25%.')
    overtime_night_rate = fields.Float(
        string='Night overtime rate', required=True, default=1.5, digits=(4, 2), tracking=True,
        help='Times the hourly wage on basic for overtime in the night window: plus 50%.')
    night_start = fields.Float(string='Night from', required=True, default=22.0, tracking=True)
    night_end = fields.Float(string='Night until', required=True, default=4.0, tracking=True)
    overtime_rest_day_rate = fields.Float(
        string='Rest day rate', required=True, default=1.5, digits=(4, 2), tracking=True,
        help='Times the hourly wage on basic for work on a rest day, unless HR gives a substitute day instead.')
    overtime_public_holiday_rate = fields.Float(
        string='Public holiday rate', required=True, default=1.5, digits=(4, 2), tracking=True,
        help='Treated like a rest day until the company\'s lawyer confirms the pay for public holiday work. Public '
             'holidays are the ones HR enters each year in the working schedules.')
    overtime_daily_limit = fields.Float(
        string='Overtime hours a day before a warning', required=True, default=2.0, tracking=True,
        help='UAE law allows at most 2 hours of overtime a day. More is paid as recorded and noted on the payroll.')
    ramadan_reduction_hours = fields.Float(
        string='Ramadan: hours shorter each day', required=True, default=2.0, tracking=True,
        help='Hours worked past the shortened day are overtime, even when the schedule was not changed for Ramadan.')
    # HR-12: the summer midday break of each year (jakh.midday.break, in midday_flags).
    midday_break_ids = fields.One2many('jakh.midday.break', 'settings_id', string='Summer midday break',
                                       help='Each year: the first and last day of the midday break and its hours, as '
                                            'published. Outdoor workers clocked in during it are flagged.')
    ramadan_ids = fields.One2many('jakh.payroll.ramadan', 'settings_id', string='Ramadan dates',
                                  help='The first and last day of Ramadan each year, entered by HR.')
    # HR-04: end of service. The provision uses the true-up method (decision D3): each month the provision is
    # re-measured on the current basic and only the difference is booked.
    gratuity_provision_start = fields.Selection(
        [('first_day', 'From the first day of service'), ('after_year', 'After the first year of service')],
        string='Gratuity provision starts', required=True, default='first_day', tracking=True,
        help='Gratuity is owed only after a year of service; the provision can still build up from the first day. '
             'To be agreed with the company\'s accountant.')
    provision_journal_id = fields.Many2one('account.journal', string='Provisions and settlements journal',
                                           check_company=True, tracking=True, domain="[('type', '=', 'general')]")
    gratuity_expense_account_id = fields.Many2one('account.account', string='Gratuity expense', check_company=True,
                                                  tracking=True)
    gratuity_provision_account_id = fields.Many2one('account.account', string='Gratuity provision', check_company=True,
                                                    tracking=True)
    # HR-05: the leave salary provision.
    leave_expense_account_id = fields.Many2one('account.account', string='Leave salary expense', check_company=True,
                                               tracking=True)
    leave_provision_account_id = fields.Many2one(
        'account.account', string='Leave salary provision', check_company=True, tracking=True,
        help='Unused annual leave a leaver is paid comes out of this provision when it is set.')
    settlement_expense_account_id = fields.Many2one(
        'account.account', string='Final settlement expense', check_company=True, tracking=True)
    settlement_payable_account_id = fields.Many2one(
        'account.account', string='Final settlements payable', check_company=True, tracking=True)
    settlement_deduction_account_id = fields.Many2one(
        'account.account', string='Recoveries from final settlements', check_company=True, tracking=True)
    _company_unique = models.Constraint('UNIQUE(company_id)', 'Choose one payroll settings record per company.')
    _overtime_positive = models.Constraint(
        'CHECK(overtime_days_per_month > 0 AND overtime_hours_per_day > 0 AND overtime_normal_rate >= 1 AND '
        'overtime_night_rate >= 1 AND overtime_rest_day_rate >= 1 AND overtime_public_holiday_rate >= 1 AND '
        'overtime_daily_limit >= 0 AND ramadan_reduction_hours >= 0)',
        'Overtime is paid at least at the hourly wage, on a positive hourly basis.')
    _night_hours = models.Constraint('CHECK(night_start >= 0 AND night_start < 24 AND night_end >= 0 AND night_end < 24)',
                                     'The night window starts and ends at an hour of the day.')
    _wage_due_day_range = models.Constraint('CHECK(wage_due_day BETWEEN 1 AND 28)',
                                            'Choose a due day from 1 to 28.')
    _wage_days_positive = models.Constraint('CHECK(agent_cutoff_days >= 0 AND warning_days >= 0)',
                                            'The cut-off and warning days cannot be negative.')
    _minimum_paid_range = models.Constraint('CHECK(minimum_paid_percent > 0 AND minimum_paid_percent <= 100)',
                                            'Choose a share above 0 and at most 100%.')

    _editable = {'rest_days_in_leave', 'deduct_road_tolls', 'wage_due_day', 'agent_cutoff_days', 'warning_days',
                 'minimum_paid_percent', 'overtime_days_per_month', 'overtime_hours_per_day', 'overtime_normal_rate',
                 'overtime_night_rate', 'night_start', 'night_end', 'overtime_rest_day_rate',
                 'overtime_public_holiday_rate', 'overtime_daily_limit', 'ramadan_reduction_hours', 'ramadan_ids',
                 'midday_break_ids',
                 'gratuity_provision_start', 'provision_journal_id', 'gratuity_expense_account_id',
                 'gratuity_provision_account_id', 'settlement_expense_account_id', 'settlement_payable_account_id',
                 'settlement_deduction_account_id', 'leave_expense_account_id', 'leave_provision_account_id'}

    @staticmethod
    def _audit_value(record, name):
        value = record[name]
        if isinstance(value, models.BaseModel):
            if name == 'midday_break_ids':
                return [[str(line.date_from), str(line.date_to), line.hour_from, line.hour_to] for line in value]
            return [[str(line.date_from), str(line.date_to)] for line in value] if name == 'ramadan_ids' else value.ids
        return value

    def action_late_steps(self):
        self._require_hr()
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.wage.late.step', 'view_mode': 'list',
                'views': [(False, 'list')], 'target': 'current', 'name': self.env._(_lt('Steps after late wages'))}

    def _require_hr(self):
        if not self.env.user.has_group('hr.group_hr_manager'):
            raise AccessError(self.env._(_lt('HR Manager access is required.')))

    @api.model
    def _for_company(self, company):
        """The company's settings, or the defaults when none were saved (read only: never created here)."""
        settings = self.search([('company_id', '=', company.id)], limit=1)
        return settings or self.new({'company_id': company.id})

    @api.model_create_multi
    def create(self, vals_list):
        self._require_hr()
        if any(set(vals) - self._editable - {'company_id'} for vals in vals_list):
            raise AccessError(self.env._(_lt('Use the payroll settings form.')))
        records = super().create(vals_list)
        for record in records:
            self.env['jakh.audit.event']._append(record.company_id, 'payroll.settings_changed', record,
                                                 {field: self._audit_value(record, field)
                                                  for field in sorted(self._editable)})
        return records

    def write(self, vals):
        self._require_hr()
        if set(vals) - self._editable:
            raise AccessError(self.env._(_lt('Use the payroll settings form.')))
        result = super().write(vals)
        for record in self:
            self.env['jakh.audit.event']._append(record.company_id, 'payroll.settings_changed', record,
                                                 {field: self._audit_value(record, field)
                                                  for field in sorted(set(vals))})
        return result

    def unlink(self):
        raise AccessError(self.env._(_lt('Payroll settings are retained for audit.')))
