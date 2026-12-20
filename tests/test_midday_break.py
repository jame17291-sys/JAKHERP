"""HR-12: the part of a worked span inside the summer midday break (pure, no ORM)."""
from datetime import date, datetime, time
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('hr12_midday_break', ROOT / 'addons/jakh_resources/models/midday_break.py')
midday = importlib.util.module_from_spec(spec)
spec.loader.exec_module(midday)

SUMMER = midday.Window('summer', date(2027, 6, 15), date(2027, 9, 15), 12.5, 15.0)


def at(month, day, hour, minute=0):
    return datetime(2027, month, day, hour, minute)


class MiddayBreak(unittest.TestCase):
    def test_minutes_inside_the_break(self):
        self.assertEqual(midday.overlaps(at(7, 6, 7), at(7, 6, 16), [SUMMER]),
                         [midday.Overlap('summer', date(2027, 7, 6), 150)])
        self.assertEqual(midday.overlaps(at(7, 6, 13, 15), at(7, 6, 13, 45, ), [SUMMER])[0].minutes, 30)

    def test_touching_the_edge_or_outside_the_summer_is_not_in_the_break(self):
        self.assertEqual(midday.overlaps(at(7, 6, 6), at(7, 6, 12, 30), [SUMMER]), [])
        self.assertEqual(midday.overlaps(at(7, 6, 15), at(7, 6, 20), [SUMMER]), [])
        self.assertEqual(midday.overlaps(at(6, 14, 7), at(6, 14, 16), [SUMMER]), [])     # the day before
        self.assertEqual(len(midday.overlaps(at(9, 15, 7), at(9, 15, 16), [SUMMER])), 1)  # the last day counts
        self.assertEqual(midday.overlaps(at(7, 6, 16), at(7, 6, 7), [SUMMER]), [])        # no span

    def test_a_span_over_two_days_counts_each_day(self):
        found = midday.overlaps(at(7, 6, 12), at(7, 7, 14), [SUMMER])
        self.assertEqual([(item.day, item.minutes) for item in found],
                         [(date(2027, 7, 6), 150), (date(2027, 7, 7), 90)])

    def test_hours_as_a_clock(self):
        self.assertEqual(midday.clock(12.5), time(12, 30))
        self.assertEqual(midday.clock(15), time(15, 0))
        with self.assertRaises(ValueError):
            midday.clock(25)


if __name__ == '__main__':
    unittest.main()
