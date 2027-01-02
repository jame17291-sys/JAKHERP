"""HR-13 (HR Phase 2, December 2026): site attendance becomes project timesheets.

A worker's attendance carries the work package (released WBS line) it was worked on, by default the worker's site
work package set on the employee. "Book attendance to timesheets" turns each validated, completed attendance with a
work package into one timesheet line on that project (its hours, on its local day), once. From there the existing
labour charge puts the hours, at the employee's hourly cost, into project cost, and the payroll true-up
(payroll_trueup) adds the rest of the month's payroll cost. An attendance corrected after booking corrects its
timesheet line, until the line is charged to project cost: then the attendance is locked like the line.

Odoo's time rules cut an attendance into parts: the attendance up to its overtime, then the overtime and any rest,
each linked to it and on the same work package. Each part is booked on its own line, so the hours add up to the day;
the record a minimum-hours rule adds for hours missing is not worked time and is not booked.
"""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.translate import LazyTranslate

_lt = LazyTranslate('jakh_resources')

OFFICERS = 'hr_attendance.group_hr_attendance_officer,hr.group_hr_user'
SYNCED = ('check_in', 'check_out', 'break_duration', 'jakh_wbs_id', 'employee_id', 'state')


class EmployeeSite(models.Model):
    _inherit = 'hr.employee'

    jakh_site_wbs_id = fields.Many2one(
        'jakh.wbs', string='Site work package', groups=OFFICERS, tracking=True, check_company=True,
        # Not read along with other fields: an attendance officer outside HR reads people by their public profile,
        # which has no such field, and could not open their own leave or training.
        prefetch=False,
        domain="[('state', '=', 'released')]",
        help='The released WBS line this worker is on now. New attendance is booked to it; an attendance officer '
             'can change it on each attendance.')


class AttendanceTimesheet(models.Model):
    _inherit = 'hr.attendance'

    jakh_wbs_id = fields.Many2one('jakh.wbs', string='Work package', index='btree_not_null', groups=OFFICERS,
                                  domain="[('state', '=', 'released')]",
                                  help='The released WBS line this attendance was worked on; booked to its project.')
    jakh_timesheet_id = fields.Many2one('account.analytic.line', string='Timesheet line', readonly=True, copy=False,
                                        index='btree_not_null', ondelete='set null', groups=OFFICERS)

    @api.onchange('employee_id')
    def _onchange_employee_jakh_wbs(self):
        """An attendance typed by hand starts from the person's site work package, as one from the clock does. The form sent
        its empty box along, so those hours had no package and were left out of the booking in silence (January 2027)."""
        for attendance in self:
            # As superuser: a timekeeper outside HR reads people by their public profile, which has no such field.
            attendance.jakh_wbs_id = attendance.employee_id.sudo().jakh_site_wbs_id

    @api.model_create_multi
    def create(self, vals_list):
        attendances = super().create(vals_list)
        # The work package is for attendance officers; a worker checking in gets it as superuser: the package of the
        # attendance a part was cut from, else the worker's site work package.
        for attendance, vals in zip(attendances.sudo(), vals_list):
            if 'jakh_wbs_id' in vals:
                continue
            wbs = (attendance.source_attendance_id.jakh_wbs_id if attendance.source_attendance_id
                   else attendance.employee_id.jakh_site_wbs_id)
            if wbs:
                attendance.jakh_wbs_id = wbs
        return attendances

    def write(self, vals):
        if 'jakh_timesheet_id' in vals and not self.env.su:
            raise AccessError(self.env._(_lt('Attendance is linked to timesheets by booking it.')))
        if 'jakh_wbs_id' in vals:
            parts = self.sudo().overtime_attendance_ids - self.sudo()
            if parts:
                parts.write({'jakh_wbs_id': vals['jakh_wbs_id']})    # the parts stay on their attendance's package
        booked = self.sudo().filtered('jakh_timesheet_id') if set(vals) & set(SYNCED) else self.browse()
        before = {attendance.id: attendance._jakh_booked_values() for attendance in booked}
        result = super().write(vals)
        for attendance in booked:
            line = attendance.jakh_timesheet_id
            if not line or attendance._jakh_booked_values() == before[attendance.id]:
                continue
            if line._jakh_charged():
                raise UserError(self.env._(_lt(
                    'This attendance is booked to a timesheet line already charged to project cost. Record a '
                    'correcting timesheet line instead.')))
            if attendance._jakh_bookable():
                line.unlink()
            else:
                values = attendance._jakh_timesheet_values()
                values.pop('company_id')
                line.write(values)
        return result

    def unlink(self):
        lines = self.sudo().jakh_timesheet_id
        if lines._jakh_charged():
            raise UserError(self.env._(_lt(
                'This attendance is booked to a timesheet line already charged to project cost. Record a '
                'correcting timesheet line instead.')))
        result = super().unlink()
        lines.exists().unlink()
        return result

    def _jakh_booked_values(self):
        self.ensure_one()
        return (self.check_in, self.check_out, self.break_duration, self.jakh_wbs_id.id, self.employee_id.id,
                self.state, self.worked_hours)

    def _jakh_local_day(self):
        zone = ZoneInfo(self.employee_id._get_tz())
        return self.check_in.replace(tzinfo=ZoneInfo('UTC')).astimezone(zone).date()

    def _jakh_bookable(self):
        """None if the attendance can be booked, else why not ('draft', 'no_wbs', 'not_released', 'no_timesheets')."""
        self.ensure_one()
        if self.state != 'validated':
            return 'draft'
        if not self._jakh_worked():
            return 'not_worked'
        if not self.jakh_wbs_id:
            return 'no_wbs'
        if self.jakh_wbs_id.state != 'released':
            return 'not_released'
        if not self.jakh_wbs_id.project_id.allow_timesheets:
            return 'no_timesheets'
        return None

    def _jakh_timesheet_values(self):
        self.ensure_one()
        return {'name': self.env._(_lt('Attendance')), 'project_id': self.jakh_wbs_id.project_id.id,
                'jakh_wbs_id': self.jakh_wbs_id.id, 'employee_id': self.employee_id.id,
                'date': self._jakh_local_day(), 'unit_amount': self.worked_hours,
                'company_id': self.jakh_wbs_id.project_id.company_id.id}


class AttendanceBooking(models.TransientModel):
    _name = 'jakh.attendance.booking'
    _description = 'Book attendance to timesheets'

    def _default_date_to(self):
        return fields.Date.context_today(self) - timedelta(days=1)

    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    date_to = fields.Date(string='Attendance up to', required=True, default=_default_date_to)
    summary = fields.Text(string='Summary', compute='_compute_summary')

    def _require_officer(self):
        user = self.env.user
        if not (user.has_group('hr_attendance.group_hr_attendance_officer') or user.has_group('hr.group_hr_user')):
            raise AccessError(self.env._(_lt('Attendance officer access is required.')))

    def _candidates(self):
        """The completed, not yet booked, worked attendances (and attendance parts) of the company's workers, up
        to ``date_to`` (local days)."""
        self.ensure_one()
        # sudo: an attendance officer books the attendance of every worker of the company.
        attendances = self.env['hr.attendance'].sudo().search([
            ('employee_id.company_id', '=', self.company_id.id), ('check_out', '!=', False),
            ('jakh_timesheet_id', '=', False),
            ('check_in', '<', datetime.combine(self.date_to + timedelta(days=2), time.min))])
        return attendances.filtered(lambda attendance: attendance._jakh_local_day() <= self.date_to
                                    and attendance.worked_hours > 0 and attendance._jakh_worked())

    @api.depends('company_id', 'date_to')
    def _compute_summary(self):
        for booking in self:
            if not booking.date_to:
                booking.summary = False
                continue
            reasons = booking._candidates().grouped(lambda attendance: attendance._jakh_bookable())
            hours = lambda key: '{:,.1f}'.format(sum(reasons.get(key, self.env['hr.attendance']).mapped('worked_hours')))
            text = [self.env._(_lt('%(hours)s hours of %(count)s attendances are ready to book.', hours=hours(None),
                                   count=len(reasons.get(None, ()))))]
            for key, message in (
                    ('draft', lambda value: _lt('%(hours)s hours are not validated yet.', hours=value)),
                    ('no_wbs', lambda value: _lt(
                        '%(hours)s hours have no work package: set it on the attendance or the employee.', hours=value)),
                    ('not_released', lambda value: _lt('%(hours)s hours are on a work package that is not released.',
                                                       hours=value)),
                    ('no_timesheets', lambda value: _lt('%(hours)s hours are on a project without timesheets.',
                                                        hours=value))):
                if reasons.get(key):
                    text.append(self.env._(message(hours(key))))
            booking.summary = '\n'.join(text)

    def action_book(self):
        self.ensure_one()
        self._require_officer()
        if self.company_id not in self.env.companies:
            raise UserError(self.env._(_lt('Choose one of your selected companies.')))
        ready = self._candidates().filtered(lambda attendance: not attendance._jakh_bookable())
        if not ready:
            raise UserError(self.env._(_lt('No validated attendance with a work package is waiting up to %s.',
                                           self.date_to)))
        Line = self.env['account.analytic.line'].sudo()
        lines = Line.browse()
        for attendance in ready:
            line = Line.create(attendance._jakh_timesheet_values())
            attendance.write({'jakh_timesheet_id': line.id})
            lines |= line
        self.env['jakh.audit.event']._append(self.company_id, 'attendance.booked', self.company_id, {
            'date_to': fields.Date.to_string(self.date_to), 'attendances': len(ready),
            'hours': round(sum(ready.mapped('worked_hours')), 2)})
        # Booking creates lines with elevated rights. Only open them if the caller can read the whole batch.
        if not lines.with_env(self.env).has_access('read'):
            return {'type': 'ir.actions.client', 'tag': 'display_notification',
                    'params': {'type': 'success', 'message': self.env._(_lt('Attendance booked successfully.')),
                               'next': {'type': 'ir.actions.act_window_close'}}}
        return {'type': 'ir.actions.act_window', 'res_model': 'account.analytic.line', 'name': self.env._(_lt('Booked attendance')),
                'view_mode': 'list', 'views': [(False, 'list')], 'domain': [('id', 'in', lines.ids)], 'target': 'current'}
