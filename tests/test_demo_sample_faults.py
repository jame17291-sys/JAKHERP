"""Faults of the sample scripts that docs/FAULTS.md records (30 December 2026)."""
from datetime import date, timedelta
from pathlib import Path
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from uae_calendar import next_leave_day  # noqa: E402


class SampleFaults(unittest.TestCase):
    def test_the_leave_balance_covers_the_leave_on_every_day_of_the_year(self):
        today = date(2026, 1, 1)
        while today < date(2028, 1, 1):
            day, until = next_leave_day(today)
            self.assertTrue(today < day <= until and day.weekday() < 5, today)
            today += timedelta(days=1)
        self.assertEqual(next_leave_day(date(2026, 12, 30)), (date(2027, 1, 11), date(2027, 12, 31)))
        self.assertIn('next_leave_day(today)', (SCRIPTS / 'demo_supporting_examples.py').read_text())

    def test_report_coverage_repeats_nothing_after_the_full_expansion(self):
        source = (SCRIPTS / 'complete_demo_report_coverage.py').read_text()
        guard = source.index('if not params.get_str(EXPANDED_KEY):')
        self.assertLess(guard, source.index('            coverage.plant()'))
        self.assertLess(guard, source.index('            coverage.supporting_examples()'))
        self.assertLess(source.index("('serial_no', '=', 'JSD-PL-EXAMPLE')"), source.index('            plant_examples(coverage)'))

    def test_only_an_employee_claims_an_expense(self):
        source = (SCRIPTS / 'demo_people_and_contracts.py').read_text()
        claims = source[source.index('def expense_claims'):source.index('def claimant')]
        self.assertIn('env = self.claimant(code)', claims)
        self.assertNotIn('self.by(code)', claims)
        self.assertIn("'Taxi to the consultant', 48.0, 'hr_expense.expense_product_travel_accommodation'", claims)


if __name__ == '__main__':
    unittest.main()
