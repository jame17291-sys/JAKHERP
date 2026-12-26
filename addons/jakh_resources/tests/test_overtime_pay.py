"""HR-03 (HR Phase 1, December 2026): approved overtime is paid by band and never twice.

Attendances and the time rule outputs are created as Odoo 20's time rules write them (``skip_time_rules``: an output
carries ``time_rule_id`` and its source), so each case is exact. Basic 6,000 a month makes the hourly wage 25 on the
default basis (basic / 30 / 8). In November 2043 the 1st is a Sunday; the company's schedule works Monday to Friday.
Synthetic company, workers and records only.
"""
from datetime import date, datetime, timedelta
import json

from odoo import Command
from odoo.exceptions import RedirectWarning
from odoo.tests import tagged

from .test_payroll_inputs import WAGE, YEAR, PayrollCase

HOURLY = WAGE / 30 / 8  # 25


def local(day, hour, minute=0):
    """A Dubai time in November 2043 as the naive UTC datetime Odoo stores."""
    return datetime(YEAR, 11, day, hour, minute) - timedelta(hours=4)


@tagged('post_install', '-at_install', 'jakh')
class TestOvertimePay(PayrollCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        WorkType = cls.env['hr.work.entry.type']
        cls.attendance_type = WorkType.create({'name': 'QA HR-03 attendance', 'code': 'QAHR03ATT'})
        cls.paid_rule = cls.rule('paid', 'QAHR03OT')
        cls.time_off_rule = cls.rule('time off', 'QAHR03TO', leave_compensation_rate=100,
                                     allocation_type_id=cls.types['unpaid'].id)

    @classmethod
    def rule(cls, name, code, **values):
        output = cls.env['hr.work.entry.type'].create({'name': 'QA HR-03 overtime ' + name, 'code': code})
        return cls.env['hr.time.rule'].create({
            'name': 'QA HR-03 %s overtime' % name, 'company_id': cls.company.id, 'work_entry_type_id': output.id,
            'condition_work_entry_type_ids': [Command.set(cls.attendance_type.ids)], **values})

    def attendance(self, employee, day, start, end, rule=None, source=None, state='validated', **values):
        """A worked span (Dubai hours) and, with ``rule``, the time rule output for its excess."""
        Attendance = self.env['hr.attendance'].with_context(skip_time_rules=True)
        check_out = local(day, end) if end < 24 else local(day + 1, end - 24)
        return Attendance.create({
            'employee_id': employee.id, 'check_in': local(day, start), 'check_out': check_out, 'state': state,
            'work_entry_type_id': (rule.work_entry_type_id if rule else self.attendance_type).id,
            'time_rule_id': rule.id if rule else False, 'source_attendance_id': source.id if source else False,
            **values})

    def worked(self, employee, day, start, end, overtime_from=None, rule=None, **values):
        """A shift and, from ``overtime_from``, its excess as output."""
        source = self.attendance(employee, day, start, end)
        if overtime_from is not None:
            self.attendance(employee, day, overtime_from, end, rule=rule or self.paid_rule, source=source, **values)
        return source

    def holiday(self, day):
        self.env['resource.calendar.leaves'].create({
            'name': 'QA HR-03 public holiday', 'company_id': self.company.id, 'resource_id': False,
            'date_from': local(day, 0), 'date_to': local(day, 23, 59)})

    def prepared(self, month=None):
        payroll = self.payroll()
        if month:
            payroll.month = month
        payroll.action_prepare()
        return payroll

    def overtime(self, slip):
        return json.loads(slip.sudo().overtime_snapshot or '{}')

    def test_each_band_is_paid_at_its_rate(self):
        # The public holiday first: Odoo re-reads the time of a day that becomes a holiday.
        self.holiday(4)
        worker = self.employee('Bands')
        self.worked(worker, 2, 8, 19, overtime_from=17)          # Monday: 2 normal hours
        self.worked(worker, 3, 13, 23, overtime_from=21)         # Tuesday: 1 normal, 1 night hour
        self.worked(worker, 4, 9, 11, overtime_from=9)           # public holiday: 2 hours
        self.worked(worker, 7, 8, 12, overtime_from=8)           # Saturday, a rest day: 4 hours
        payroll = self.prepared()
        slip = self.slip(payroll, worker)
        details = self.overtime(slip)
        self.assertEqual(details['hours'], {'normal': '3.0000', 'night': '1.0000', 'public_holiday': '2.0000',
                                            'rest_day': '4.0000'})
        self.assertEqual(details['amounts'], {'normal': '93.75', 'night': '37.50', 'public_holiday': '75.00',
                                              'rest_day': '150.00'})
        self.assertEqual(len(details['attendances']), 4)
        self.assertAlmostEqual(slip.overtime, 356.25, places=2)
        self.assertAlmostEqual(slip.gross, slip.basic + slip.allowances + 356.25, places=2)
        self.assertFalse(details['shift_worker'])

    def test_overtime_credited_as_time_off_is_never_paid_and_a_month_pays_its_own(self):
        worker = self.employee('Time off')
        self.assertEqual((self.paid_rule.jakh_overtime_use, self.time_off_rule.jakh_overtime_use), ('pay', 'time_off'))
        self.worked(worker, 2, 8, 19, overtime_from=17, rule=self.time_off_rule)
        self.worked(worker, 3, 8, 18, overtime_from=17)
        november = self.prepared()
        slip = self.slip(november, worker)
        self.assertAlmostEqual(slip.overtime, 1 * HOURLY * 1.25, places=2)
        self.assertTrue(any((
            'إجازةً، لذلك لا تُدفع'
            if self.env.lang == 'ar_001' else
            'credited as time off') in (message.body or '') for message in november.message_ids))
        # Overtime of 30 November approved after November's payroll was prepared is paid with December, once;
        # November's paid overtime is never paid again.
        self.worked(worker, 30, 8, 19, overtime_from=17)
        december = self.payroll(date(YEAR, 12, 1))
        december.action_prepare()
        late = self.slip(december, worker)
        self.assertAlmostEqual(late.overtime, 2 * HOURLY * 1.25, places=2)
        self.assertTrue(any((
            'بعد إعداد رواتب شهره'
            if self.env.lang == 'ar_001' else
            'approved after its month') in (message.body or '') for message in december.message_ids))
        self.assertFalse(set(self.overtime(slip)['attendances']) & set(self.overtime(late)['attendances']))

    def test_a_substitute_day_is_not_paid_and_shift_workers_get_the_same_rates(self):
        substitute = self.employee('Substitute day')
        shift = self.employee('Shift')
        day = self.employee('Day worker')
        shift.version_id.jakh_shift_worker = True
        self.worked(substitute, 7, 8, 12, overtime_from=8, jakh_rest_day_choice='substitute')
        for worker in (shift, day):
            self.worked(worker, 2, 14, 23, overtime_from=21)
        payroll = self.prepared()
        self.assertFalse(self.slip(payroll, substitute).overtime)
        self.assertEqual(self.slip(payroll, shift).overtime, self.slip(payroll, day).overtime)
        self.assertAlmostEqual(self.slip(payroll, shift).overtime, HOURLY * 1.25 + HOURLY * 1.5, places=2)
        self.assertTrue(self.overtime(self.slip(payroll, shift))['shift_worker'])

    def test_a_ramadan_day_is_two_hours_shorter(self):
        worker = self.employee('Ramadan')
        self.env['jakh.payroll.settings'].with_user(self.preparer).create({
            'company_id': self.company.id,
            'ramadan_ids': [Command.create({'date_from': date(YEAR, 11, 9), 'date_to': date(YEAR, 11, 13)})]})
        self.worked(worker, 9, 8, 16)                      # 8 hours, no excess on the normal schedule
        self.worked(worker, 10, 8, 17, overtime_from=16)   # 9 hours, 1 counted by the rules
        self.worked(worker, 16, 8, 16)                     # after Ramadan: nothing
        details = self.overtime(self.slip(self.prepared(), worker))
        self.assertEqual(details['hours'], {'ramadan': '4.0000', 'normal': '1.0000'})
        self.assertEqual(details['amounts'], {'ramadan': '125.00', 'normal': '31.25'})

    def test_unapproved_or_changed_attendance_stops_payroll_and_long_days_are_noted(self):
        waiting = self.employee('Waiting')
        changed = self.employee('Changed')
        long_day = self.employee('Long day')
        self.attendance(waiting, 2, 8, 18, state='draft')
        self.worked(changed, 3, 8, 18, overtime_from=17, source_stale=True)
        self.worked(long_day, 4, 8, 20, overtime_from=17)
        with self.assertRaises(RedirectWarning) as stop:
            self.prepared()
        self.assertIn(waiting.name, str(stop.exception))
        self.assertIn(changed.name, str(stop.exception))
        self.assertNotIn(long_day.name, str(stop.exception))
        review = self.review()
        notes = [issue.problem for issue in review.notes if issue.employee == long_day]
        self.assertTrue(any((
            'أكثر من الحد اليومي'
            if self.env.lang == 'ar_001' else
            'more than the daily limit') in note for note in notes))
