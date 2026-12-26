"""HR-06 (HR Phase 1, December 2026): every payslip shows what makes up its pay, and the lines add up.

The basic wage and each allowance for the days employed, less unpaid days and pay withheld for days paid in part, and
each deduction with its legal basis; the lines add up to the payslip's totals, are frozen and print in the reader's
language. A payslip without lines (prepared before) prints its totals as before. Synthetic records only.
"""
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .test_payroll_inputs import HOUSING, WAGE, PayrollCase, day


@tagged('post_install', '-at_install', 'jakh')
class TestPayslipLines(PayrollCase):
    def lines(self, slip, kind):
        return [(line.code, round(line.quantity, 4), round(line.amount, 2))
                for line in slip.item_ids.filtered(lambda line: line.kind == kind)]

    def test_lines_add_up_and_name_each_reduction_and_deduction(self):
        unpaid = self.employee('Lines unpaid')
        self.leave(unpaid, 'unpaid', day(5), day(10))                  # 6 calendar days
        sick = self.employee('Lines sick')
        self.types['sick_half'].request_unit = 'half_day'
        self.leave(sick, 'sick_half', day(11), request_duration='am', request_date_from_period='am',
                   request_date_to_period='am')                       # a quarter of a day withheld
        driver = self.employee('Lines driver')
        fined = self.fine(driver, 'traffic', 500)
        self.consent(fined)
        self.approve(fined)
        payroll = self.payroll()
        payroll.action_prepare()

        daily = (WAGE + HOUSING) / 30
        for slip in payroll.line_ids:
            earned = sum(slip.item_ids.filtered(lambda line: line.kind == 'earning').mapped('amount'))
            deducted = sum(slip.item_ids.filtered(lambda line: line.kind == 'deduction').mapped('amount'))
            self.assertAlmostEqual(earned, slip.gross, places=2)
            self.assertAlmostEqual(deducted, slip.deductions, places=2)
        self.assertEqual(self.lines(self.slip(payroll, unpaid), 'earning'),
                         [('basic', 30, WAGE), ('housing', 30, HOUSING), ('unpaid_days', 6, round(-6 * daily, 2))])
        self.assertEqual(self.lines(self.slip(payroll, sick), 'earning')[-1],
                         ('reduced_pay_days', 0.25, round(-0.25 * daily, 2)))
        recovery = self.slip(payroll, driver).item_ids.filtered(lambda line: line.kind == 'deduction')
        self.assertEqual((recovery.code, recovery.reference, recovery.legal_basis, recovery.amount),
                         ('recovery', fined.name, 'paid_for_employee', 500))
        self.assertIn(('المادة 25(1)(أ)' if self.env.lang == 'ar_001' else 'Article 25(1)(a)'), recovery._article())

        # Frozen: nobody writes, adds or removes a line.
        with self.assertRaises(AccessError):
            recovery.write({'amount': 1})
        with self.assertRaises(AccessError):
            recovery.sudo().unlink()
        with self.assertRaises(AccessError):
            self.env['jakh.payroll.slip.line'].sudo().create({'slip_id': recovery.slip_id.id, 'kind': 'earning',
                                                              'code': 'basic', 'amount': 1})

        Report = self.env['ir.actions.report'].with_user(self.preparer).with_context(lang='en_US')
        html = Report._render_qweb_html('jakh_resources.payslip_report', self.slip(payroll, unpaid).ids)[0].decode()
        for text in ('Basic wage', 'Housing allowance', 'Unpaid days'):
            self.assertIn(text, html)
        html = Report._render_qweb_html('jakh_resources.payslip_report', self.slip(payroll, driver).ids)[0].decode()
        self.assertIn(fined.name, html)
        if self.env['res.lang']._lang_get('ar_001'):
            arabic = Report.with_context(lang='ar_001')._render_qweb_html(
                'jakh_resources.payslip_report', self.slip(payroll, driver).ids)[0].decode()
            self.assertIn('dir="rtl"', arabic)

        # A payslip prepared before HR-06 has no lines: it prints its totals, as before, and is not rewritten.
        older = self.slip(payroll, sick)
        self.env.cr.execute('DELETE FROM jakh_payroll_slip_line WHERE slip_id = %s', [older.id])
        older.invalidate_recordset(['item_ids'])
        html = Report._render_qweb_html('jakh_resources.payslip_report', older.ids)[0].decode()
        self.assertIn('Basic pay', html)
        self.assertFalse(older.item_ids)
