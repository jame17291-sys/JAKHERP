"""HR-12 (HR Phase 2, December 2026): outdoor workers clocked in during the summer midday break are flagged.

The break (12:30 to 15:00, 15 June to 15 September) is entered on the payroll settings for a future summer laid out
like 2026. Synthetic company, workers and attendances only.
"""
from datetime import date, datetime, timedelta

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

YEAR = 2043


def local(month, day, hour):
    """A Dubai time (12.5 is 12:30) as the naive UTC datetime Odoo stores."""
    return datetime(YEAR, month, day) + timedelta(hours=hour - 4)


@tagged('post_install', '-at_install', 'jakh')
class TestMiddayFlags(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({'name': 'QA HR-12 company', 'country_id': cls.env.ref('base.ae').id})
        cls.env = cls.env(context={**cls.env.context, 'allowed_company_ids': [cls.company.id]})
        user = dict(context={'no_reset_password': True}, company_id=cls.company.id,
                    company_ids=[Command.set(cls.company.ids)])
        cls.officer = new_test_user(cls.env, login='qa.hr12.officer', groups='base.group_user,hr.group_hr_user', **user)
        cls.manager = new_test_user(cls.env, login='qa.hr12.manager', groups='base.group_user,hr.group_hr_manager', **user)
        cls.settings = cls.env['jakh.payroll.settings'].with_user(cls.manager).create({
            'company_id': cls.company.id, 'midday_break_ids': [Command.create({
                'date_from': date(YEAR, 6, 15), 'date_to': date(YEAR, 9, 15), 'hour_from': 12.5, 'hour_to': 15.0})]})

    def worker(self, name, outdoor=True):
        return self.env['hr.employee'].create({
            'name': 'QA HR-12 ' + name, 'company_id': self.company.id, 'tz': 'Asia/Dubai',
            'jakh_outdoor_work': outdoor, 'hr_responsible_id': self.officer.id})

    def attend(self, employee, month, day, start, end, **values):
        return self.env['hr.attendance'].create({'employee_id': employee.id, 'check_in': local(month, day, start),
                                                 'check_out': local(month, day, end), **values})

    def flags(self, employee):
        return self.env['jakh.midday.flag'].search([('employee_id', '=', employee.id)], order='id')

    def test_outdoor_work_in_the_break_is_flagged_and_reviewed(self):
        mason = self.worker('Mason')
        clerk = self.worker('Clerk', outdoor=False)
        worked = self.attend(mason, 7, 6, 7, 16)                       # 12:30 to 15:00 inside: 150 minutes
        self.attend(clerk, 7, 6, 7, 16)                                # indoors: not flagged
        self.attend(mason, 7, 7, 6, 12.5)                              # stops as the break starts
        self.attend(mason, 10, 5, 7, 16)                               # after the summer
        flag = self.flags(mason)
        self.assertEqual((flag.attendance_id, flag.date, flag.minutes, flag.state), (worked, date(YEAR, 7, 6), 150, 'to_review'))
        self.assertFalse(self.flags(clerk))
        self.assertEqual(flag.activity_ids.user_id, self.officer)

        # Corrected before review: the flag follows the attendance, and goes once it is out of the break.
        worked.check_out = local(7, 6, 13)
        self.assertEqual(flag.minutes, 30)
        worked.check_out = local(7, 6, 12)
        self.assertFalse(self.flags(mason))

        # Reviewed: a reason is needed, the review is an audit event and the flag is kept as reviewed.
        pour = self.attend(mason, 7, 8, 9, 14)
        flag = self.flags(mason).with_user(self.officer)
        with self.assertRaises(UserError):
            flag.action_exception()
        flag.reason = 'QA: a concrete pour that could not stop, with shade and water on site.'
        flag.action_exception()
        self.assertEqual((flag.state, flag.reviewed_by_id, len(flag.activity_ids)), ('exception', self.officer, 0))
        self.assertTrue(self.env['jakh.audit.event'].sudo().search_count([
            ('operation', '=', 'midday.exception'), ('resource_model', '=', flag._name), ('resource_id', '=', flag.id)]))
        pour.check_out = local(7, 8, 12)
        self.assertEqual((flag.state, flag.minutes), ('exception', 90))
        with self.assertRaises(UserError):
            flag.action_not_allowed()
        with self.assertRaises(AccessError):
            flag.unlink()

    def test_the_parts_of_an_attendance_count_together_and_the_break_is_audited(self):
        # Odoo's time rules cut an attendance at its overtime: 6:00 to 14:00, then overtime 14:00 to 16:00 linked to
        # it. Both parts are in the break; one flag, on the attendance, counts the 150 minutes.
        mason = self.worker('Overtime')
        source = self.attend(mason, 8, 3, 6, 14)
        overtime = self.env['hr.attendance'].with_context(skip_time_rules=True).create({
            'employee_id': mason.id, 'check_in': local(8, 3, 14), 'check_out': local(8, 3, 16),
            'source_attendance_id': source.id})
        flag = self.flags(mason)
        self.assertEqual((len(flag), flag.attendance_id, flag.minutes), (1, source, 150))
        self.assertEqual((flag.check_in, flag.check_out), (local(8, 3, 6), local(8, 3, 16)))
        overtime.unlink()
        self.assertEqual(flag.minutes, 90)
        self.settings.with_user(self.manager).write({'midday_break_ids': [Command.create({
            'date_from': date(YEAR + 1, 6, 15), 'date_to': date(YEAR + 1, 9, 15)})]})
        event = self.env['jakh.audit.event'].sudo().search([
            ('operation', '=', 'payroll.settings_changed'), ('resource_id', '=', self.settings.id)], order='id desc',
            limit=1)
        self.assertIn('%d-06-15' % (YEAR + 1), event.details)
