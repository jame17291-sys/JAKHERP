"""HR-08: the payroll cost against project labour arithmetic (pure, no ORM)."""
from decimal import Decimal
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('hr08_labour_gap', ROOT / 'addons/jakh_resources/models/labour_gap.py')
gap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gap)


class LabourGap(unittest.TestCase):
    def rows(self, payslips, provisions, time):
        return {row.employee: row for row in gap.gap_rows(payslips, provisions, time)}

    def test_payroll_cost_includes_provisions_and_the_gap_is_what_projects_do_not_carry(self):
        rows = self.rows({'mason': {'gross': 7556.25, 'overtime': 356.25}},
                         {'mason': {'end_of_service': 420, 'leave': 200}},
                         {'mason': {'hours': 160, 'cost': 6400, 'charged': 3200}})
        row = rows['mason']
        self.assertEqual(row.payroll_cost, Decimal('8176.25'))
        self.assertEqual((row.project_cost, row.charged_cost), (Decimal('6400.00'), Decimal('3200.00')))
        self.assertEqual(row.gap, Decimal('1776.25'))
        self.assertEqual(row.covered, Decimal('78.3'))
        self.assertIsNone(row.note)

    def test_each_missing_piece_is_named(self):
        rows = self.rows({'clerk': {'gross': 5000}, 'helper': {'gross': 3000}}, {},
                         {'helper': {'hours': 20, 'cost': 0}, 'joiner': {'hours': 16, 'cost': 400}})
        self.assertEqual(rows['clerk'].note, 'no_project_time')
        self.assertEqual(rows['helper'].note, 'no_hourly_cost')
        self.assertEqual(rows['joiner'].note, 'no_payslip')
        self.assertIsNone(rows['joiner'].covered)                 # no payroll cost to compare with
        self.assertEqual(rows['joiner'].gap, Decimal('-400.00'))

    def test_a_released_provision_lowers_the_month_cost_and_totals_add_up(self):
        rows = gap.gap_rows({'a': {'gross': 1000}, 'b': {'gross': 2000}}, {'a': {'end_of_service': -150}},
                            {'a': {'hours': 10, 'cost': 500}, 'b': {'hours': 40, 'cost': 2000}})
        total = gap.totals(rows)
        self.assertEqual(total['payroll_cost'], Decimal('2850.00'))
        self.assertEqual(total['gap'], Decimal('350.00'))
        self.assertEqual(total['covered'], Decimal('87.7'))
        self.assertIsNone(gap.totals([])['covered'])


if __name__ == '__main__':
    unittest.main()
