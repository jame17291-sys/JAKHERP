"""HR-08 (HR Phase 1, December 2026): payroll cost against the labour charged to projects, per employee.

A synthetic company: one worker with project time at an hourly cost, one paid without project time, one with project
time and no payslip (another company's payroll is not read). Report only: no journal entry is created.
"""
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from .test_payroll_inputs import MONTH, PayrollCase, day


@tagged('post_install', '-at_install', 'jakh')
class TestPayrollLabour(PayrollCase):
    def time(self, employee, hours, on):
        return self.env['account.analytic.line'].create({
            'name': 'QA HR-08 site work', 'project_id': self.project.id, 'employee_id': employee.id,
            'unit_amount': hours, 'date': on})

    def test_payroll_cost_beside_project_labour(self):
        self.project = self.env['project.project'].create({
            'name': 'QA HR-08 tower', 'company_id': self.company.id, 'privacy_visibility': 'employees',
            'allow_timesheets': True})
        mason = self.employee('Mason')
        clerk = self.employee('Clerk')
        mason.hourly_cost = 40
        self.time(mason, 100, day(10))
        self.time(mason, 60, day(20))
        self.time(mason, 8, MONTH.replace(month=12))                  # next month: not counted
        payroll = self.payroll()
        payroll.action_prepare()
        moves = self.env['account.move'].search_count([])
        # Project time without a payslip: someone joined after payroll was prepared.
        late = self.employee('Late joiner')
        late.hourly_cost = 25
        self.time(late, 16, day(28))

        report = self.env['jakh.payroll.labour.report'].with_user(self.preparer).create({
            'company_id': self.company.id, 'month': day(15)})
        report.action_show()
        self.assertEqual(report.month, MONTH)
        self.assertEqual((report.payroll_id, report.payroll_state), (payroll, 'review'))
        rows = {line.employee_id: line for line in report.line_ids}
        self.assertEqual(set(rows), {mason, clerk, late})

        slip = self.slip(payroll, mason)
        row = rows[mason]
        self.assertAlmostEqual(row.gross, slip.gross, places=2)
        self.assertEqual(row.hours, 160)
        self.assertAlmostEqual(row.project_cost, 6400, places=2)                  # 160 h x 40
        self.assertAlmostEqual(row.payroll_cost, slip.gross, places=2)            # no provision prepared
        self.assertAlmostEqual(row.gap, slip.gross - 6400, places=2)
        self.assertAlmostEqual(row.covered, round(6400 * 100 / slip.gross, 1), places=1)
        self.assertFalse(row.note)
        self.assertEqual((rows[clerk].hours, rows[clerk].note), (0, 'no_project_time'))
        self.assertEqual((rows[late].gross, rows[late].project_cost, rows[late].note), (0, 400, 'no_payslip'))
        self.assertAlmostEqual(report.payroll_cost, sum(report.line_ids.mapped('payroll_cost')), places=2)
        self.assertAlmostEqual(report.project_cost, 6800, places=2)
        self.assertEqual(self.env['account.move'].search_count([]), moves)       # nothing posted

        # Shown again, the rows are replaced, not added to.
        report.action_show()
        self.assertEqual(len(report.line_ids), 3)
        # Finance reads it too; someone without payroll rights does not.
        finance = self.env['jakh.payroll.labour.report'].with_user(self.finance).create({
            'company_id': self.company.id, 'month': MONTH})
        finance.action_show()
        self.assertEqual(len(finance.line_ids), 3)
        outsider = new_test_user(self.env, login='qa.hr08.outsider', groups='base.group_user',
                                 company_id=self.company.id, company_ids=[(6, 0, self.company.ids)])
        with self.assertRaises(AccessError):
            self.env['jakh.payroll.labour.report'].with_user(outsider).create({
                'company_id': self.company.id, 'month': MONTH})
