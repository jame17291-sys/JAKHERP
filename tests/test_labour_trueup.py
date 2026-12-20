"""HR-13: the rest of a month's payroll cost, spread over the work packages by hours (pure, no ORM)."""
from decimal import Decimal
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('hr13_labour_trueup', ROOT / 'addons/jakh_resources/models/labour_trueup.py')
trueup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trueup)

D = Decimal


class Spread(unittest.TestCase):
    def test_parts_add_up_to_the_cent(self):
        parts = trueup.spread(D('100.00'), {'a': 1, 'b': 1, 'c': 1})
        self.assertEqual(parts, {'a': D('33.34'), 'b': D('33.33'), 'c': D('33.33')})
        parts = trueup.spread(D('2400'), {'frame': 120, 'block': 40})
        self.assertEqual(parts, {'block': D('600.00'), 'frame': D('1800.00')})
        odd = trueup.spread(D('0.05'), {'x': 2, 'y': 1, 'z': 1})
        self.assertEqual(sum(odd.values()), D('0.05'))

    def test_nothing_to_spread(self):
        self.assertEqual(trueup.spread(D('0'), {'a': 1}), {})
        self.assertEqual(trueup.spread(D('10'), {}), {})
        self.assertEqual(trueup.spread(D('10'), {'a': 0}), {})


class TrueUp(unittest.TestCase):
    def test_the_rest_of_payroll_cost_goes_to_the_work_packages(self):
        # 7,200 payroll, 160 hours charged at 30 (4,800): 2,400 more, 3 to 1 by hours.
        result = trueup.true_up(7200, {'frame': 120, 'block': 40}, 0, 4800)
        self.assertEqual((result.target, result.note), (D('7200.00'), None))
        self.assertEqual(result.amounts, {'block': D('600.00'), 'frame': D('1800.00')})
        # Run again after it was put in: nothing more.
        again = trueup.true_up(7200, {'frame': 120, 'block': 40}, 0, 7200)
        self.assertEqual((again.amounts, again.note), ({}, None))

    def test_hours_without_a_work_package_keep_their_share_outside(self):
        result = trueup.true_up(7200, {'frame': 150}, 30, 4500)
        self.assertEqual(result.target, D('6000.00'))            # 150 of 180 hours
        self.assertEqual(result.amounts, {'frame': D('1500.00')})

    def test_no_project_time_and_over_charged_are_not_posted(self):
        self.assertEqual(trueup.true_up(7200, {}, 0, 0).note, 'no_project_time')
        self.assertEqual(trueup.true_up(7200, {}, 20, 0).note, 'no_project_time')
        over = trueup.true_up(3000, {'frame': 160}, 0, 4800)
        self.assertEqual((over.note, over.amounts, over.target), ('over_charged', {}, D('3000.00')))


if __name__ == '__main__':
    unittest.main()
