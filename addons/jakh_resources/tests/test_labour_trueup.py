"""HR-13 (HR Phase 2, December 2026): site attendance into timesheets, and the rest of payroll cost into project cost.

A synthetic company with a project of two released work packages. Attendance becomes timesheet lines once, corrected
until charged; the parts Odoo's time rules cut from an attendance are booked too. Once the month's payroll is posted,
Finance spreads what payroll cost and the charged timesheet labour do not share over each worker's work packages by
hours; it posts when accepted, and payroll against project labour then shows only the share outside work packages.
"""
from datetime import datetime, timedelta

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from .test_payroll_inputs import END, MONTH, WAGE, HOUSING, PayrollCase, day


@tagged('post_install', '-at_install', 'jakh')
class TestLabourTrueUp(PayrollCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        user = dict(context={'no_reset_password': True}, company_id=cls.company.id,
                    company_ids=[Command.set(cls.company.ids)])
        cls.director = new_test_user(cls.env, login='qa.hr13.director', groups='base.group_user,jakh_core.group_manager',
                                     **user)
        cls.officer = new_test_user(cls.env, login='qa.hr13.officer',
                                    groups='base.group_user,hr_attendance.group_hr_attendance_officer', **user)
        cls.project = cls.env['project.project'].create({
            'name': 'QA HR-13 tower', 'company_id': cls.company.id, 'privacy_visibility': 'employees',
            'allow_timesheets': True})
        cls.wbs = cls.env['jakh.wbs'].create([
            {'name': 'QA HR-13 frame', 'code': 'QA-HR13-1', 'project_id': cls.project.id},
            {'name': 'QA HR-13 blockwork', 'code': 'QA-HR13-2', 'project_id': cls.project.id}])
        cls.wbs.with_user(cls.director).action_release()
        Account = cls.env['account.account']
        cls.labour = Account.create({'name': 'QA HR-13 labour cost', 'code': 'QH1301', 'account_type': 'expense_direct_cost',
                                     'company_ids': [Command.set(cls.company.ids)]})
        cls.clearing = Account.create({'name': 'QA HR-13 payroll clearing', 'code': 'QH1302',
                                       'account_type': 'liability_current', 'company_ids': [Command.set(cls.company.ids)]})
        cls.labour_journal = cls.env['account.journal'].create({'name': 'QA HR-13 labour', 'code': 'QH13', 'type': 'general',
                                                                'company_id': cls.company.id})
        cls.company.sudo().write({'jakh_labour_journal_id': cls.labour_journal.id,
                                  'jakh_labour_expense_account_id': cls.labour.id,
                                  'jakh_labour_clearing_account_id': cls.clearing.id})

    def attend(self, employee, on, start, end, state='validated', **values):
        """An attendance from ``start`` to ``end`` o'clock Dubai time on ``on``; the time rules are not run."""
        moment = lambda hour: datetime.combine(on, datetime.min.time()) + timedelta(hours=hour - 4)
        return self.env['hr.attendance'].with_context(skip_time_rules=True).create({
            'employee_id': employee.id, 'check_in': moment(start), 'check_out': moment(end), 'state': state, **values})

    def charge(self):
        self.env['jakh.labour.charge'].with_user(self.director).create({
            'company_id': self.company.id, 'project_ids': [Command.set(self.project.ids)], 'date_to': END,
            'journal_id': self.labour_journal.id, 'expense_account_id': self.labour.id,
            'clearing_account_id': self.clearing.id}).action_charge()

    def time(self, employee, hours, wbs=None):
        return self.env['account.analytic.line'].create({
            'name': 'QA HR-13 site work', 'project_id': self.project.id, 'employee_id': employee.id,
            'unit_amount': hours, 'date': day(10), 'jakh_wbs_id': wbs.id if wbs else False})

    def test_attendance_is_booked_to_timesheets_once(self):
        mason = self.employee('Mason')
        mason.write({'hourly_cost': 30, 'jakh_site_wbs_id': self.wbs[0].id})
        day_one = self.attend(mason, day(3), 7, 16)                      # on the site work package
        # Odoo's time rules cut overtime from an attendance into a part linked to it, on the same work package.
        overtime = self.attend(mason, day(3), 16, 18, source_attendance_id=day_one.id)
        self.assertEqual(overtime.jakh_wbs_id, self.wbs[0])
        blockwork = self.attend(mason, day(4), 7, 12, jakh_wbs_id=self.wbs[1].id)
        no_package = self.attend(mason, day(5), 7, 15, jakh_wbs_id=False)
        draft = self.attend(mason, day(6), 7, 15, state='draft')
        later = self.attend(mason, day(20), 7, 15)                       # after the booking date

        booking = self.env['jakh.attendance.booking'].with_user(self.officer).create({
            'company_id': self.company.id, 'date_to': day(10)})
        self.assertIn((
            '16.0 ساعة من 3 سجل حضور جاهزة للترحيل.'
            if self.env.lang == 'ar_001' else
            '16.0 hours of 3 attendances are ready to book.'), booking.summary)
        self.assertIn((
            '8.0 ساعة لم تُعتمد بعد.'
            if self.env.lang == 'ar_001' else
            '8.0 hours are not validated yet.'), booking.summary)
        self.assertIn((
            '8.0 ساعة بلا حزمة عمل'
            if self.env.lang == 'ar_001' else
            '8.0 hours have no work package'), booking.summary)
        action = booking.action_book()
        self.assertEqual(action['tag'], 'display_notification')
        self.assertEqual(action['params']['type'], 'success')
        self.assertEqual(action['params']['next']['type'], 'ir.actions.act_window_close')
        self.assertFalse(day_one.jakh_timesheet_id.with_user(self.officer).has_access('read'))
        for attendance, hours, wbs, on in ((day_one, 9, self.wbs[0], day(3)), (overtime, 2, self.wbs[0], day(3)),
                                           (blockwork, 5, self.wbs[1], day(4))):
            line = attendance.jakh_timesheet_id
            self.assertEqual((line.unit_amount, line.jakh_wbs_id, line.project_id, line.employee_id, line.date),
                             (hours, wbs, self.project, mason, on))
            self.assertAlmostEqual(line.amount, -30 * hours, places=2)
        self.assertFalse((no_package | draft | later).jakh_timesheet_id)
        with self.assertRaises(UserError):                               # nothing more is ready: booked once
            self.env['jakh.attendance.booking'].with_user(self.officer).create({
                'company_id': self.company.id, 'date_to': day(10)}).action_book()
        with self.assertRaises(AccessError):
            day_one.with_user(self.officer).write({'jakh_timesheet_id': False})

        # Corrected before it is charged: the line follows; refused, the line goes.
        line = blockwork.jakh_timesheet_id
        blockwork.with_context(skip_time_rules=True).write({'check_out': blockwork.check_out + timedelta(hours=1)})
        self.assertEqual(line.unit_amount, 6)
        draft.with_context(skip_time_rules=True).write({'state': 'validated'})
        # An officer who can also review all timesheets keeps the drill-down.
        self.officer.write({'group_ids': [Command.link(self.env.ref('hr_timesheet.group_hr_timesheet_approver').id)]})
        action = self.env['jakh.attendance.booking'].with_user(self.officer).create({
            'company_id': self.company.id, 'date_to': day(10)}).action_book()
        draft_line = draft.jakh_timesheet_id
        self.assertEqual(action['res_model'], 'account.analytic.line')
        self.assertEqual(action['domain'], [('id', 'in', draft_line.ids)])
        draft.with_context(skip_time_rules=True).write({'state': 'refused'})
        self.assertFalse(draft_line.exists())
        self.assertFalse(draft.jakh_timesheet_id)

        # Charged to project cost: the attendance is locked like its line.
        self.charge()
        with self.assertRaises(UserError):
            blockwork.with_context(skip_time_rules=True).write({'check_out': blockwork.check_out + timedelta(hours=1)})
        with self.assertRaises(UserError):
            day_one.unlink()
        # A booking without officer rights is refused.
        outsider = new_test_user(self.env, login='qa.hr13.outsider', groups='base.group_user',
                                 company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        with self.assertRaises(AccessError):
            self.env['jakh.attendance.booking'].with_user(outsider).create({'date_to': day(10)}).action_book()
        # The worker checks in with self-service rights only and still gets the site work package.
        worker = new_test_user(self.env, login='qa.hr13.worker',
                               groups='base.group_user,hr_attendance.group_hr_attendance_own',
                               company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        mason.user_id = worker
        own = self.env['hr.attendance'].with_user(worker).with_context(skip_time_rules=True).create({
            'employee_id': mason.id, 'check_in': datetime.combine(day(25), datetime.min.time()) + timedelta(hours=3)})
        self.assertEqual(own.sudo().jakh_wbs_id, self.wbs[0])

    def test_posted_payroll_is_spread_over_the_work_packages(self):
        mason = self.employee('Spread')
        clerk = self.employee('Office')
        mason.hourly_cost = 30
        self.time(mason, 120, self.wbs[0])
        self.time(mason, 40, self.wbs[1])
        self.time(mason, 20)                                             # project time outside any work package
        payroll = self.payroll()
        payroll.action_prepare()
        slip = self.slip(payroll, mason)
        self.assertAlmostEqual(slip.gross, WAGE + HOUSING, places=2)

        Spread = self.env['jakh.labour.trueup']
        self.assertIn((
            'لم تُرحَّل بعد'
            if self.env.lang == 'ar_001' else
            'not posted yet'), Spread.with_user(self.finance).create({'month': MONTH}).summary)
        payroll.with_user(self.approver).action_approve()
        payroll.with_user(self.finance).action_post()

        # Timesheet labour first: until it is charged, the worker is named and nothing is spread.
        waiting = Spread.with_user(self.finance).create({'month': day(15)})
        self.assertIn((
            'حمّل عمالة الجداول الزمنية للشهر أولاً لكل من: QA HR-01 Spread'
            if self.env.lang == 'ar_001' else
            'Charge the timesheet labour of the month first for: QA HR-01 Spread'), waiting.summary)
        with self.assertRaises(UserError):
            waiting.action_spread()
        self.charge()                                                    # 160 hours x 30 = 4,800

        # 7,200 x 160 of 180 hours = 6,400 belongs to the work packages; 1,600 more, 3 to 1 by hours.
        spread = Spread.with_user(self.finance).create({'month': day(15)})
        self.assertIn((
            '1,600.00 من تكلفة الرواتب جاهزة للتوزيع على 1 موظف.'
            if self.env.lang == 'ar_001' else
            '1,600.00 of payroll cost is ready to spread over 1 employees.'), spread.summary)
        with self.assertRaises(AccessError):                             # HR reviews; Finance spreads
            Spread.with_user(self.preparer).create({'month': day(15)}).action_spread()
        spread.action_spread()
        lines = self.env['jakh.labour.trueup.line'].search([('employee_id', '=', mason.id)])
        self.assertEqual({(line.wbs_id, line.hours, line.amount) for line in lines},
                         {(self.wbs[0], 120, 1200), (self.wbs[1], 40, 400)})
        feeds = lines.feed_id.sudo()
        self.assertEqual(set(feeds.mapped('state')), {'submitted'})
        self.assertEqual(set(feeds.mapped('source_system')), {'payroll'})
        self.assertFalse(self.env['jakh.labour.trueup.line'].search([('employee_id', '=', clerk.id)]))
        self.assertTrue(self.env['jakh.audit.event'].sudo().search_count([
            ('operation', '=', 'payroll.spread_to_projects'), ('resource_model', '=', 'jakh.payroll'),
            ('resource_id', '=', payroll.id)]))
        with self.assertRaises(UserError):                               # run again: nothing more is missing
            Spread.with_user(self.finance).create({'month': day(15)}).action_spread()

        # Accepted, it posts the labour cost against payroll clearing, on the project.
        feeds.with_user(self.finance).action_accept()
        moves = feeds.account_move_id
        self.assertEqual(set(moves.mapped('state')), {'posted'})
        self.assertAlmostEqual(sum(moves.line_ids.filtered(lambda line: line.account_id == self.labour).mapped('debit')),
                               1600, places=2)

        # Payroll against project labour now leaves only the 20 hours outside work packages: their share of payroll
        # cost (800) less their timesheet cost (600).
        report = self.env['jakh.payroll.labour.report'].with_user(self.finance).create({
            'company_id': self.company.id, 'month': MONTH})
        report.action_show()
        row = report.line_ids.filtered(lambda line: line.employee_id == mason)
        self.assertAlmostEqual(row.project_cost, 30 * 180 + 1600, places=2)
        self.assertAlmostEqual(row.gap, WAGE + HOUSING - 30 * 180 - 1600, places=2)
