"""Overtime into pay (HR Phase 1, HR-03).

Odoo 20's time rules (``hr.time.rule``) split an approved attendance into the hours the schedule expects and output
attendances for the excess: each output carries ``time_rule_id``, is validated with its source, and is marked
``source_stale`` when its source changes. Payroll pays the validated excess outputs of a month by band (normal, night,
rest day, public holiday, plus the hours past the shortened Ramadan day), at the hourly wage on basic times the
band's rate. A rule that credits time off (``leave_compensation_rate`` and ``allocation_type_id``) is never also paid
(decision D6). For work on a rest day or a public holiday, HR chooses on the attendance between pay and a substitute
day (D7). Shift workers are flagged on the contract and paid at the same rates until a lawyer says which premium the
law removes (D8).
"""
from collections import defaultdict
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
import json
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.translate import LazyTranslate

from .overtime import OvertimePay, hourly_rate, ramadan_extra, split_bands

_lt = LazyTranslate('jakh_resources')
# Overtime approved after its month's payroll was prepared is paid by a later payroll within this many days.
LATE_DAYS = 100
REST_DAY_CHOICES = [('pay', 'Pay at the rest-day rate'), ('substitute', 'A substitute day off')]


def _union_hours(spans):
    """Hours covered by ``spans`` (start, end), overlaps counted once."""
    total, current_start, current_end = timedelta(0), None, None
    for start, end in sorted(spans):
        if current_end is None or start > current_end:
            if current_end is not None:
                total += current_end - current_start
            current_start, current_end = start, end
        else:
            current_end = max(current_end, end)
    if current_end is not None:
        total += current_end - current_start
    return Decimal(int(total.total_seconds())) / Decimal(3600)


class PayrollRamadan(models.Model):
    _name = 'jakh.payroll.ramadan'
    _description = 'Ramadan dates for overtime'
    _order = 'date_from desc'

    settings_id = fields.Many2one('jakh.payroll.settings', string='Payroll settings', required=True, ondelete='cascade',
                                  index=True)
    company_id = fields.Many2one(related='settings_id.company_id', store=True, index=True)
    date_from = fields.Date(string='First day', required=True)
    date_to = fields.Date(string='Last day', required=True)

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for period in self:
            if period.date_to < period.date_from or (period.date_to - period.date_from).days > 31:
                raise ValidationError(self.env._(_lt('Ramadan runs from its first day to its last, 29 or 30 days.')))


class VersionShift(models.Model):
    _inherit = 'hr.version'

    jakh_shift_worker = fields.Boolean(
        string='Shift worker', groups='hr.group_hr_manager', tracking=1,
        help='The UAE rule on overtime does not apply to shift workers. Until a lawyer says which premium that removes, '
             'shift workers are paid overtime at the same rates as everyone else; the flag is kept on each payslip.')


class AttendanceOvertime(models.Model):
    _inherit = 'hr.attendance'

    jakh_rest_day_choice = fields.Selection(
        REST_DAY_CHOICES, string='Rest day or holiday work', default='pay', required=True,
        groups='hr_attendance.group_hr_attendance_officer,hr.group_hr_manager',
        help='For overtime on a rest day or a public holiday: paid at the rest-day rate, or a substitute day off that '
             'HR grants as time off. A substitute day is not also paid.')


class TimeRuleUse(models.Model):
    _inherit = 'hr.time.rule'

    jakh_overtime_use = fields.Selection(
        [('pay', 'Paid in payroll'), ('time_off', 'Time off, not paid'), ('none', 'Not overtime')],
        string='Excess hours are', compute='_compute_jakh_overtime_use',
        help='JAKH payroll pays the excess hours of a rule unless the rule credits them as time off: never both.')

    @api.depends('threshold_operator', 'leave_compensation_rate', 'allocation_type_id')
    def _compute_jakh_overtime_use(self):
        for rule in self:
            rule.jakh_overtime_use = ('none' if rule.threshold_operator != 'exceed' else 'time_off'
                                      if rule.leave_compensation_rate > 0 and rule.allocation_type_id else 'pay')


class PayslipOvertime(models.Model):
    _inherit = 'jakh.payroll.slip'

    overtime = fields.Monetary(string='Overtime', readonly=True)
    overtime_snapshot = fields.Text(string='Overtime details', groups='hr.group_hr_manager,jakh_core.group_finance', readonly=True, copy=False)


def _holiday_dates(env, employee, first, last):
    """The company's public holidays (Odoo's own records, entered by HR each year) on the worker's schedule, as local
    dates between ``first`` and ``last``."""
    zone = ZoneInfo(employee._get_tz())
    calendar = employee.resource_calendar_id
    holidays = env['resource.calendar.leaves'].sudo().search([
        ('resource_id', '=', False), ('company_id', 'in', [employee.company_id.id, False]),
        ('date_from', '<=', datetime.combine(last + timedelta(days=1), time())),
        ('date_to', '>=', datetime.combine(first - timedelta(days=1), time()))])
    dates = set()
    for holiday in holidays.filtered(lambda holiday: not holiday.calendar_id or holiday.calendar_id == calendar):
        start = holiday.date_from.replace(tzinfo=timezone.utc).astimezone(zone).date()
        end = holiday.date_to.replace(tzinfo=timezone.utc).astimezone(zone).date()
        dates.update(start + timedelta(days=offset) for offset in range((end - start).days + 1))
    return dates


def overtime_review(env, employees, start, end, settings, issue):
    """{employee id: OvertimePay} for the month, and the issues: ``issue(employee, record, problem, fix, stop)``
    builds one. Reads attendance with sudo: payroll needs every worker's approved hours whatever the reviewer's
    attendance rights."""
    result, issues = {}, []
    if not employees:
        return result, issues
    rates = {'normal': settings.overtime_normal_rate, 'night': settings.overtime_night_rate,
             'rest_day': settings.overtime_rest_day_rate, 'public_holiday': settings.overtime_public_holiday_rate,
             'ramadan': settings.overtime_normal_rate}
    ramadan_days = set()
    for period in settings.ramadan_ids:
        day = max(period.date_from, start)
        while day <= min(period.date_to, end):
            ramadan_days.add(day)
            day += timedelta(days=1)
    # Earlier months with a prepared payroll: their overtime approved too late for it is paid now, once. The ids
    # frozen on their payslips say what was paid.
    prior = env['jakh.payroll'].sudo().search([
        ('company_id', '=', settings.company_id.id), ('state', 'not in', ('draft', 'reversed')),
        ('month', '<', start), ('month', '>=', start - timedelta(days=LATE_DAYS))])
    prior_months = [(payroll.month, payroll._month_end()) for payroll in prior]
    paid_before = set()
    for slip in prior.line_ids:
        paid_before.update(json.loads(slip.overtime_snapshot or '{}').get('attendances', []))
    first = min([month for month, _end in prior_months] + [start])
    attendances = env['hr.attendance'].sudo().search([
        ('employee_id', 'in', employees.ids), ('check_in', '>=', datetime.combine(first - timedelta(days=1), time())),
        ('check_in', '<', datetime.combine(end + timedelta(days=2), time()))], order='check_in, id')
    for employee, records in attendances.grouped('employee_id').items():
        employee = employee.sudo()
        zone = ZoneInfo(employee._get_tz())

        def local(moment):
            return moment.replace(tzinfo=timezone.utc).astimezone(zone).replace(tzinfo=None)

        def late(record):
            day = local(record.check_in).date()
            return (day < start and record.id not in paid_before and record.time_rule_id.jakh_overtime_use == 'pay'
                    and any(month <= day <= month_end for month, month_end in prior_months))

        records = records.filtered(lambda record: start <= local(record.check_in).date() <= end or late(record))
        calendar = employee.resource_calendar_id
        holidays = _holiday_dates(env, employee, first, end)
        late_days = set()

        def day_kind(day):
            if day in holidays:
                return 'holiday'
            return 'rest' if calendar and not calendar._works_on_date(day) else 'work'

        pay, limit_hours, time_off_hours = OvertimePay(), defaultdict(Decimal), Decimal(0)
        output_spans, worked_spans, breaks = defaultdict(list), defaultdict(list), defaultdict(Decimal)
        for record in records:
            day = local(record.check_in).date()
            if day >= start and record.state == 'draft' and not record.time_rule_id and not record.source_attendance_id:
                issues.append(issue(employee, record, env._(_lt(
                    'The attendance of %(name)s on %(date)s is waiting for approval.', name=employee.name,
                    date=fields.Date.to_string(day))), env._(_lt(
                    'Approve or refuse it in Attendances, so that its overtime is paid or not.')), True))
                continue
            if record.state != 'validated' or not record.check_out:
                continue
            if not record.source_attendance_id:
                breaks[day] += Decimal(str(record.break_duration or 0))
            worked_spans[day].append((local(record.check_in), local(record.check_out)))
            rule = record.time_rule_id
            if not rule or rule.threshold_operator != 'exceed':
                continue
            if record.source_attendance_id and record.source_attendance_id.state != 'validated':
                continue
            output_spans[day].append((local(record.check_in), local(record.check_out)))
            if record.source_stale:
                issues.append(issue(employee, record, env._(_lt(
                    'The overtime of %(name)s on %(date)s no longer matches its attendance.', name=employee.name,
                    date=fields.Date.to_string(day))), env._(_lt(
                    'Review the attendance and mark the overtime reviewed, or correct it.')), True))
                continue
            if rule.leave_compensation_rate > 0 and rule.allocation_type_id:
                time_off_hours += Decimal(str(record.worked_hours or 0))
                continue
            version = employee._get_version(day)
            try:
                hourly = hourly_rate(version.wage, settings.overtime_days_per_month, settings.overtime_hours_per_day)
            except ValueError:
                continue
            paid = False
            for band, hours in split_bands(local(record.check_in), local(record.check_out), day_kind,
                                           settings.night_start, settings.night_end).items():
                if band in ('rest_day', 'public_holiday') and record.jakh_rest_day_choice == 'substitute':
                    continue
                pay.add(band, hours, hourly, rates[band])
                paid = True
                if band in ('normal', 'night'):
                    limit_hours[day] += hours
            if paid:
                pay.attendance_ids.append(record.id)
                if day < start:
                    late_days.add(day)
        for day in sorted(ramadan_days):
            if day_kind(day) != 'work' or not worked_spans.get(day):
                continue
            worked = _union_hours(worked_spans[day]) - breaks[day]
            extra = ramadan_extra(worked, settings.overtime_hours_per_day, settings.ramadan_reduction_hours,
                                  _union_hours(output_spans.get(day, [])))
            if extra > 0:
                version = employee._get_version(day)
                hourly = hourly_rate(version.wage, settings.overtime_days_per_month, settings.overtime_hours_per_day)
                pay.add('ramadan', extra, hourly, rates['ramadan'])
                limit_hours[day] += extra
        for day, hours in sorted(limit_hours.items()):
            if hours > Decimal(str(settings.overtime_daily_limit)) + Decimal('0.0001'):
                issues.append(issue(employee, employee, env._(_lt(
                    '%(name)s worked %(hours)s hours of overtime on %(date)s, more than the daily limit.',
                    name=employee.name, hours='{:g}'.format(float(round(hours, 2))),
                    date=fields.Date.to_string(day))), env._(_lt(
                    'Check the hours with the site; they are paid as recorded.')), False))
        if late_days:
            issues.append(issue(employee, employee, env._(_lt(
                'Overtime of %(name)s from %(dates)s was approved after its month\'s payroll; it is paid this month.',
                name=employee.name, dates=', '.join(fields.Date.to_string(day) for day in sorted(late_days)))),
                env._(_lt('Nothing to do: it is paid once, with this month.')), False))
        if time_off_hours:
            issues.append(issue(employee, employee, env._(_lt(
                '%(hours)s hours of overtime of %(name)s were credited as time off, so they are not paid.',
                hours='{:g}'.format(float(round(time_off_hours, 2))), name=employee.name)), env._(_lt(
                'A time rule credits either time off or pay, never both.')), False))
        if pay.hours:
            result[employee.id] = pay
    return result, issues
