"""HR-12 (HR Phase 2, December 2026): outdoor workers clocked in during the summer midday break are flagged.

Each year HR enters the midday break on the payroll settings: its first and last day and its hours. A worker marked
as working outdoors whose attendance runs into the break gets a flag. HR records each flag as an allowed exception,
with the reason (the rules allow some, such as a concrete pour that cannot stop), or as not allowed, with what was
done. Both are audit events. Flags are kept. The flag is a record for HR, not a legal ruling: which work is excepted
is HR's call, under the published rules.
"""
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.translate import LazyTranslate

from . import midday_break

_lt = LazyTranslate('jakh_resources')

REVIEWERS = 'hr.group_hr_user,hr_attendance.group_hr_attendance_officer'


class EmployeeOutdoor(models.Model):
    _inherit = 'hr.employee'

    jakh_outdoor_work = fields.Boolean(
        string='Works outdoors', groups='hr.group_hr_user', tracking=True,
        help='Works outdoors in the sun, for example on site. Attendance during the summer midday break set in the '
             'payroll settings is flagged for HR.')


class MiddayBreak(models.Model):
    _name = 'jakh.midday.break'
    _description = 'Summer midday break'
    _order = 'date_from desc'

    settings_id = fields.Many2one('jakh.payroll.settings', string='Payroll settings', required=True, ondelete='cascade',
                                  index=True)
    company_id = fields.Many2one(related='settings_id.company_id', store=True, index=True)
    date_from = fields.Date(string='First day', required=True)
    date_to = fields.Date(string='Last day', required=True)
    hour_from = fields.Float(string='From', required=True, default=12.5)
    hour_to = fields.Float(string='To', required=True, default=15.0)

    @api.constrains('date_from', 'date_to', 'hour_from', 'hour_to')
    def _check_window(self):
        for window in self:
            if window.date_to < window.date_from or (window.date_to - window.date_from).days > 183:
                raise ValidationError(self.env._(_lt('The midday break runs from its first day to its last, in one summer.')))
            if not 0 <= window.hour_from < window.hour_to <= 24:
                raise ValidationError(self.env._(_lt('The midday break starts before it ends, within the day.')))


class MiddayFlag(models.Model):
    _name = 'jakh.midday.flag'
    _description = 'Work during the midday break'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    attendance_id = fields.Many2one('hr.attendance', string='Attendance', readonly=True, index=True,
                                    ondelete='set null')
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True, readonly=True, index=True)
    company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True, index=True)
    window_id = fields.Many2one('jakh.midday.break', string='Midday break', readonly=True, ondelete='set null')
    date = fields.Date(string='Day', required=True, readonly=True)
    check_in = fields.Datetime(string='Check in', readonly=True)
    check_out = fields.Datetime(string='Check out', readonly=True)
    minutes = fields.Integer(string='Minutes in the break', readonly=True)
    state = fields.Selection([('to_review', 'To review'), ('exception', 'Allowed exception'),
                              ('not_allowed', 'Not allowed')], string='Status', default='to_review', required=True,
                             readonly=True, tracking=True)
    reason = fields.Text(string='Reason or action', tracking=True,
                         help='For an allowed exception, why the work could not stop; otherwise what was done.')
    reviewed_by_id = fields.Many2one('res.users', string='Reviewed by', readonly=True)
    reviewed_on = fields.Date(string='Reviewed on', readonly=True)

    _attendance_once = models.UniqueIndex('(attendance_id) WHERE attendance_id IS NOT NULL',
                                          'An attendance is flagged once.')

    @api.depends('employee_id', 'date')
    def _compute_display_name(self):
        for flag in self:
            flag.display_name = '%s, %s' % (flag.employee_id.name or '', flag.date or '')

    def unlink(self):
        raise AccessError(self.env._(_lt('Midday break flags are kept.')))

    def _review(self, state, operation):
        for flag in self:
            if flag.state != 'to_review':
                raise UserError(self.env._(_lt('This flag has already been reviewed.')))
            if not (flag.reason or '').strip():
                raise UserError(self.env._(_lt('Give the reason, or what was done, first.')))
            flag.write({'state': state, 'reviewed_by_id': self.env.uid,
                        'reviewed_on': fields.Date.context_today(self)})
            flag.activity_unlink(['mail.mail_activity_data_todo'])
            self.env['jakh.audit.event']._append(flag.company_id, operation, flag, {
                'employee_id': flag.employee_id.id, 'date': fields.Date.to_string(flag.date),
                'minutes': flag.minutes})
        return True

    def action_exception(self):
        """An allowed exception: the reason says why the work could not stop."""
        return self._review('exception', 'midday.exception')

    def action_not_allowed(self):
        """Not allowed: the reason says what was done about it."""
        return self._review('not_allowed', 'midday.not_allowed')


class AttendanceMidday(models.Model):
    _inherit = 'hr.attendance'

    @api.model_create_multi
    def create(self, vals_list):
        attendances = super().create(vals_list)
        attendances._jakh_midday_flag()
        return attendances

    def write(self, vals):
        result = super().write(vals)
        if {'check_in', 'check_out', 'employee_id', 'time_rule_id', 'source_attendance_id'} & set(vals):
            self._jakh_midday_flag()
        return result

    def unlink(self):
        sources = self.sudo().source_attendance_id
        result = super().unlink()
        sources.exists()._jakh_midday_flag()
        return result

    def _jakh_worked(self):
        """True for time worked: the attendance itself, a part the time rules cut from it or its overtime, not the
        record a minimum-hours rule adds for the hours missing."""
        self.ensure_one()
        return not (self.time_rule_id and self.time_rule_id.threshold_operator != 'exceed')

    def _jakh_midday_flag(self):
        """Flag, or update the unreviewed flag of, each completed attendance of an outdoor worker that runs into the
        midday break of its company. Odoo's time rules cut an attendance into parts (the attendance up to its
        overtime, then the overtime and any rest, each linked to it): the parts are counted together, on the first
        attendance."""
        Flag = self.env['jakh.midday.flag'].sudo()
        for attendance in self.sudo().mapped(lambda record: record.source_attendance_id or record):
            spans = (attendance | attendance.overtime_attendance_ids).filtered(
                lambda part: part.check_out and part._jakh_worked())
            if not attendance.check_out:
                continue
            employee = attendance.employee_id
            existing = Flag.search([('attendance_id', '=', attendance.id)], limit=1)
            found = []
            if employee.jakh_outdoor_work:
                settings = self.env['jakh.payroll.settings'].sudo().search(
                    [('company_id', '=', employee.company_id.id)], limit=1)
                windows = [midday_break.Window(window.id, window.date_from, window.date_to, window.hour_from,
                                               window.hour_to) for window in settings.midday_break_ids]
                zone = ZoneInfo(employee._get_tz())
                local = lambda moment: moment.replace(tzinfo=ZoneInfo('UTC')).astimezone(zone).replace(tzinfo=None)
                for part in spans:
                    found += midday_break.overlaps(local(part.check_in), local(part.check_out), windows)
                found.sort(key=lambda overlap: overlap.day)
            if existing and existing.state != 'to_review':
                continue                                   # a reviewed flag stays as it was reviewed
            if not found:
                if existing:
                    super(MiddayFlag, existing).unlink()   # the attendance was corrected before review
                continue
            values = {'employee_id': employee.id, 'company_id': employee.company_id.id, 'window_id': found[0].key,
                      'date': found[0].day, 'check_in': min(spans.mapped('check_in')),
                      'check_out': max(spans.mapped('check_out')),
                      'minutes': sum(overlap.minutes for overlap in found)}
            if existing:
                existing.write(values)
                continue
            flag = Flag.create(dict(values, attendance_id=attendance.id))
            owner = self.env['jakh.document.renewal']._jakh_default_owner(employee)
            if owner:
                flag.activity_schedule(
                    'mail.mail_activity_data_todo', date_deadline=fields.Date.context_today(self), user_id=owner.id,
                    summary=flag.with_context(lang=owner.lang or self.env.lang).env._(_lt(
                        '%(employee)s worked %(minutes)s minutes in the midday break', employee=employee.name,
                        minutes=flag.minutes)))
