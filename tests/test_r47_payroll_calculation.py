from datetime import date
from decimal import Decimal
import importlib.util
from pathlib import Path
import sys
import unittest


PAYROLL_FILE = (Path(__file__).resolve().parents[1] / 'addons/jakh_resources/models/payroll_calculation.py')
spec = importlib.util.spec_from_file_location('r47_payroll_calculation', PAYROLL_FILE)
payroll = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = payroll
spec.loader.exec_module(payroll)
D = Decimal
START = date(2026, 11, 1)
END = date(2026, 11, 30)


class PayrollCalculationTests(unittest.TestCase):
    def test_full_pay_fixed_and_variable(self):
        pay = payroll.monthly_pay(START, START, END, [payroll.ContractPay(START, END, D('6000'), D('1200'))],
                                  variable=D('250.005'))
        self.assertEqual((pay.basic, pay.allowances, pay.variable, pay.gross, pay.net),
                         (D('6000.00'), D('1200.00'), D('250.01'), D('7450.01'), D('7450.01')))

    def test_join_exit_and_midmonth_change_with_unpaid_days(self):
        join, amendment, exit_date = (date(2026, 11, n) for n in (6, 16, 25))
        versions = [
            payroll.ContractPay(join, date(2026, 11, 15), D('6000'), D('900')),
            payroll.ContractPay(amendment, END, D('7500'), D('1200')),
        ]
        pay = payroll.monthly_pay(START, join, exit_date, versions,
                                  unpaid_days=[date(2026, 11, 9), date(2026, 11, 20)])
        self.assertEqual((pay.basic, pay.allowances, pay.net), (D('4050.00'), D('630.00'), D('4680.00')))

    def test_half_and_unpaid_days_apply_to_the_effective_contract(self):
        old_half, new_unpaid = date(2026, 11, 10), date(2026, 11, 22)
        versions = [
            payroll.ContractPay(START, date(2026, 11, 15), D('6000'), D('1200')),
            payroll.ContractPay(date(2026, 11, 16), END, D('9000'), D('1800')),
        ]
        pay = payroll.monthly_pay(START, START, END, versions,
                                  unpaid_days=[new_unpaid], half_pay_days=[old_half])
        self.assertEqual((pay.basic, pay.allowances, pay.net), (D('7100'), D('1420'), D('8520')))
        with self.assertRaises(ValueError):
            payroll.monthly_pay(START, START, END, versions,
                                unpaid_days=[old_half], half_pay_days=[old_half])

    def test_partial_days_match_the_whole_day_rules(self):
        """A half day of unpaid leave withholds half a day; a half day of half-pay sick leave a quarter."""
        versions = [payroll.ContractPay(START, END, D('6000'), D('1200'))]
        whole = payroll.monthly_pay(START, START, END, versions, unpaid_days=[date(2026, 11, 3)],
                                    half_pay_days=[date(2026, 11, 4)])
        same = payroll.monthly_pay(START, START, END, versions,
                                   paid_fractions={date(2026, 11, 3): 0, date(2026, 11, 4): D('0.5')})
        self.assertEqual((same.basic, same.allowances, same.net), (whole.basic, whole.allowances, whole.net))
        partial = payroll.monthly_pay(START, START, END, versions, unpaid_days=[date(2026, 11, 3)],
                                      paid_fractions={date(2026, 11, 5): D('0.5'), date(2026, 11, 6): D('0.75')})
        # 30 days less 1 + 0.5 + 0.25 withheld: 28.25 / 30 of the month.
        self.assertEqual((partial.basic, partial.allowances, partial.net), (D('5650.00'), D('1130.00'), D('6780.00')))
        for fractions in ({date(2026, 11, 3): 0}, {date(2026, 11, 9): 1}, {date(2026, 11, 9): -1},
                          {date(2026, 11, 9): 'half'}, {date(2026, 12, 1): 0}):
            with self.subTest(fractions=fractions), self.assertRaises(ValueError):
                payroll.monthly_pay(START, START, END, versions, unpaid_days=[date(2026, 11, 3)],
                                    paid_fractions=fractions)

    def test_deduction_aggregate_caps_and_balances(self):
        versions = [payroll.ContractPay(START, END, D('6000'))]
        items = [
            payroll.Deduction('one', 'disciplinary', D('800'), D('400'), D('400')),
            payroll.Deduction('two', 'disciplinary', D('300'), D('200'), D('200')),
            payroll.Deduction('three', 'overpayment', D('1200'), D('1200'), D('1400')),
            payroll.Deduction('four', 'consented_loan', D('800'), D('400'), D('350')),
            payroll.Deduction('five', 'consented_loan', D('2200'), D('1400'), D('1400')),
            payroll.Deduction('six', 'consented_loan', D('999'), D('500'), D('500')),
        ]
        pay = payroll.monthly_pay(START, START, END, versions, deductions=items)
        self.assertEqual([x.applied for x in pay.deductions], [D(n) for n in ('300','0','1200','350','1150','0')])
        self.assertEqual([x.remaining for x in pay.deductions], [D(n) for n in ('500','300','0','450','1050','999')])
        self.assertEqual((pay.deducted, pay.net), (D('3000.00'), D('3000.00')))

    def test_coverage_invalid_deductions_and_inconsistent_unpaid_dates_refused(self):
        initial = payroll.ContractPay(START, END, D('6000'))
        for versions in ([initial, initial], [payroll.ContractPay(START, date(2026, 11, 18), D('6000'))]):
            with self.assertRaises(ValueError):
                payroll.monthly_pay(START, START, END, versions)
        item = payroll.Deduction('duplicate', 'damage', D('600'), D('150'), D('200'))
        with self.assertRaises(ValueError):
            payroll.monthly_pay(START, START, END, [initial], deductions=[item, item])
        with self.assertRaises(ValueError):
            payroll.monthly_pay(START, START, END, [initial], unpaid_days=[date(2026, 12, 1)])

    def test_reviewed_gratuity_tiers_part_year_and_explicit_cap(self):
        check = payroll.traditional_gratuity
        self.assertEqual(check('6000', 364, two_year_wage_limit='144000'), D('0.00'))
        self.assertEqual(check('6000', 365, two_year_wage_limit='144000'), D('4200.00'))
        self.assertEqual(check('6000', 365 * 5, two_year_wage_limit='144000'), D('21000.00'))
        self.assertEqual(check('6000', 365 * 6 + 182, two_year_wage_limit='144000'), D('29991.78'))
        self.assertEqual(check('6000', 365 * 40, two_year_wage_limit='167400'), D('167400.00'))


if __name__ == '__main__':
    unittest.main()
