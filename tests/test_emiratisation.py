"""HR-20: an establishment's Emiratisation position against figures entered for the year (pure, no ORM).

The figures here are synthetic, chosen to make the arithmetic plain; they are not the ministry's.
"""
from decimal import Decimal
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('hr20_emiratisation', ROOT / 'addons/jakh_resources/models/emiratisation.py')
emiratisation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(emiratisation)

FIGURES = {'large_from': 50, 'target_percent': 5, 'small_from': 20, 'small_minimum': 1,
           'monthly_contribution': 1000, 'rounding': 'down'}


class Position(unittest.TestCase):
    def test_a_larger_establishment_has_the_percentage_of_its_skilled_workers(self):
        # 70 skilled of 120: 5% is 3.5 positions.
        for rounding, required in (('down', 3), ('nearest', 4), ('up', 4)):
            with self.subTest(rounding=rounding):
                result = emiratisation.position(120, 70, 1, {**FIGURES, 'rounding': rounding})
                self.assertEqual((result.rule, result.required, result.gap), ('percent', required, required - 1))
                self.assertEqual(result.monthly, Decimal(1000 * (required - 1)))
                self.assertEqual(result.yearly, result.monthly * 12)
        met = emiratisation.position(120, 70, 4, FIGURES)
        self.assertEqual((met.required, met.gap, met.monthly), (3, 0, Decimal('0.00')))   # more than required: no gap

    def test_a_smaller_establishment_has_the_minimum_only_in_a_listed_activity(self):
        small = emiratisation.position(30, 10, 0, FIGURES, listed=True)
        self.assertEqual((small.rule, small.required, small.gap), ('minimum', 1, 1))
        self.assertEqual(emiratisation.position(30, 10, 0, FIGURES).rule, None)                 # activity not listed
        self.assertEqual(emiratisation.position(19, 10, 0, FIGURES, listed=True).rule, None)    # below the size
        self.assertEqual(emiratisation.position(50, 10, 0, FIGURES, listed=True).rule, 'percent')

    def test_no_figure_means_no_position(self):
        result = emiratisation.position(500, 400, 0, {})
        self.assertEqual((result.rule, result.required, result.gap, result.monthly), (None, 0, 0, Decimal('0.00')))
        # A target without a contribution still shows the gap, with nothing at stake.
        result = emiratisation.position(120, 70, 0, {**FIGURES, 'monthly_contribution': 0})
        self.assertEqual((result.gap, result.yearly), (3, Decimal('0.00')))

    def test_rounding_of_part_positions(self):
        self.assertEqual(emiratisation.required_positions(41, 2, 'down'), 0)     # 0.82
        self.assertEqual(emiratisation.required_positions(41, 2, 'up'), 1)
        self.assertEqual(emiratisation.required_positions(75, 2, 'nearest'), 2)  # 1.5
        self.assertEqual(emiratisation.required_positions(100, 2, 'down'), 2)


if __name__ == '__main__':
    unittest.main()
