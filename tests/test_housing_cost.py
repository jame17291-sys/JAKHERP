"""HR-22: what a worker's bed or bus seat costs in a month (pure, no ORM)."""
from datetime import date
from decimal import Decimal
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('hr22_housing_cost', ROOT / 'addons/jakh_resources/models/housing_cost.py')
housing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(housing)

NOV = (date(2026, 11, 1), date(2026, 11, 30))


class DaysHeld(unittest.TestCase):
    def test_days_held_count_only_the_month(self):
        self.assertEqual(housing.month_bounds(date(2026, 2, 17)), (date(2026, 2, 1), date(2026, 2, 28)))
        self.assertEqual(housing.days_held(date(2026, 1, 1), None, *NOV), 30)           # still held
        self.assertEqual(housing.days_held(date(2026, 11, 16), None, *NOV), 15)
        self.assertEqual(housing.days_held(date(2026, 10, 1), date(2026, 11, 10), *NOV), 10)
        self.assertEqual(housing.days_held(date(2026, 11, 5), date(2026, 11, 5), *NOV), 1)  # one night
        self.assertEqual(housing.days_held(date(2026, 12, 1), None, *NOV), 0)           # from next month
        self.assertEqual(housing.days_held(date(2026, 1, 1), date(2026, 10, 31), *NOV), 0)


class PlaceCost(unittest.TestCase):
    def test_places_share_the_monthly_cost_day_by_day(self):
        # A camp of 10 beds at 3,000 a month: a bed is 300 a month, 10 a day.
        self.assertEqual(housing.place_cost(3000, 10, 30, 30), Decimal('300.00'))
        self.assertEqual(housing.place_cost(3000, 10, 30, 10), Decimal('100.00'))
        # A bus of 15 seats at 4,500 a month, half the month.
        self.assertEqual(housing.place_cost(4500, 15, 30, 15), Decimal('150.00'))
        # To the cent: 1,000 over 3 beds and 31 days, for 7 days.
        self.assertEqual(housing.place_cost(1000, 3, 31, 7), Decimal('75.27'))

    def test_nothing_to_share_costs_nothing(self):
        for args in ((0, 10, 30, 30), (3000, 0, 30, 30), (3000, 10, 30, 0), (-5, 10, 30, 30)):
            with self.subTest(args=args):
                self.assertEqual(housing.place_cost(*args), Decimal('0.00'))


if __name__ == '__main__':
    unittest.main()
