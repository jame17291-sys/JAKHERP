"""HR-06: itemised payslip lines add up to the payslip's totals, whatever the month holds."""
from datetime import date
from decimal import Decimal
import importlib
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / 'addons/jakh_resources/models'
package = types.ModuleType('hr06_models')
package.__path__ = [str(MODELS)]
sys.modules.setdefault('hr06_models', package)
lines = importlib.import_module('hr06_models.payslip_lines')
calculation = importlib.import_module('hr06_models.payroll_calculation')
D = Decimal
MONTH, FIRST, LAST = date(2043, 11, 1), date(2026, 1, 1), date(2043, 11, 30)


def pay(segments, paid=None, variable=D(0)):
    contracts = [calculation.ContractPay(start, end, D(str(parts['basic'])), sum(
        (D(str(value)) for code, value in parts.items() if code != 'basic'), D(0))) for start, end, parts in segments]
    first, last = min(start for start, _end, _parts in segments), max(end for _start, end, _parts in segments)
    return calculation.monthly_pay(MONTH, first, last, contracts, paid_fractions=paid or {}, variable=variable)


def total(items):
    return sum((item[-1] for item in items), D(0))


class Lines(unittest.TestCase):
    def test_a_full_month(self):
        segments = [(FIRST, LAST, {'basic': 6000, 'housing': 1200})]
        totals = pay(segments)
        items = lines.earning_lines(MONTH, FIRST, LAST, segments, {}, totals.basic, totals.allowances)
        self.assertEqual(items, [('basic', D(30), 'days', D('6000.00')), ('housing', D(30), 'days', D('1200.00'))])

    def test_unpaid_and_part_paid_days_are_their_own_lines(self):
        segments = [(FIRST, LAST, {'basic': 6000, 'housing': 1200})]
        paid = {date(2043, 11, day): 0 for day in range(5, 11)}
        paid[date(2043, 11, 11)] = D('0.75')
        totals = pay(segments, paid)
        items = lines.earning_lines(MONTH, FIRST, LAST, segments, paid, totals.basic, totals.allowances)
        self.assertEqual(items[2:], [('unpaid_days', D(6), 'days', D('-1440.00')),
                                     ('reduced_pay_days', D('0.25'), 'days', D('-60.00'))])
        self.assertEqual(total(items), totals.basic + totals.allowances)

    def test_a_rise_in_the_month_still_adds_up_to_the_cent(self):
        segments = [(FIRST, date(2043, 11, 14), {'basic': 6000, 'housing': 1000, 'transport': 333}),
                    (date(2043, 11, 15), LAST, {'basic': 7000, 'housing': 1100, 'transport': 333, 'other_allowance': 77})]
        totals = pay(segments, {date(2043, 11, 20): 0})
        items = lines.earning_lines(MONTH, FIRST, LAST, segments, {date(2043, 11, 20): 0}, totals.basic,
                                    totals.allowances)
        self.assertEqual(total(items), totals.basic + totals.allowances)
        self.assertEqual([item[0] for item in items],
                         ['basic', 'housing', 'transport', 'other_allowance', 'unpaid_days'])

    def test_joining_in_the_month_counts_only_the_days_employed(self):
        segments = [(date(2043, 11, 16), LAST, {'basic': 6000, 'housing': 1200})]
        totals = pay(segments)
        items = lines.earning_lines(MONTH, date(2043, 11, 16), LAST, segments, {}, totals.basic, totals.allowances)
        self.assertEqual(items, [('basic', D(15), 'days', D('3000.00')), ('housing', D(15), 'days', D('600.00'))])

    def test_overtime_by_band_and_deductions_with_their_basis(self):
        segments = [(FIRST, LAST, {'basic': 6000})]
        snapshot = {'hours': {'normal': '2.0000', 'night': '1.0000'}, 'amounts': {'normal': '62.50', 'night': '37.50'}}
        totals = pay(segments, variable=D('100.00'))
        items = lines.earning_lines(MONTH, FIRST, LAST, segments, {}, totals.basic, totals.allowances, snapshot)
        self.assertEqual(items[1:], [('overtime_normal', D(2), 'hours', D('62.50')),
                                     ('overtime_night', D(1), 'hours', D('37.50'))])
        deductions = lines.deduction_lines([('RCH-1', 'paid_for_employee', D('500')), ('RCH-2', 'damage', D('0'))])
        self.assertEqual(deductions, [('RCH-1', 'paid_for_employee', D('500.00'))])
        self.assertTrue(lines.check_totals(items, deductions, totals.gross, D('500')))
        self.assertFalse(lines.check_totals(items, deductions, totals.gross + D('0.01'), D('500')))

    def test_lines_are_frozen_and_old_payslips_keep_their_totals(self):
        source = (MODELS / 'payroll_lines.py').read_text()
        self.assertIn("raise AccessError(self.env._(_lt('Payslip lines are frozen.')))", source)
        self.assertNotIn('migrations', source)
        report = (ROOT / 'addons/jakh_resources/report/payslip.xml').read_text()
        self.assertIn('t-if="o.item_ids"', report)
        self.assertIn('Basic pay', report)


if __name__ == '__main__':
    unittest.main()
