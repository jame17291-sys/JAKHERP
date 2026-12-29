"""Cutting plans: every piece is placed once, nothing overlaps, and offcuts are used first when they save new material."""
import importlib.util
import random
import time
import unittest
from collections import Counter
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / 'addons' / 'jakh_manufacturing' / 'cutting_math.py'
spec = importlib.util.spec_from_file_location('cutting_math', SOURCE)
cutting = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cutting)


class BarTest(unittest.TestCase):
    def check(self, pieces, stock, kerf, trim):
        bars, left = cutting.plan_bars(pieces, stock, kerf, trim)
        placed = Counter(key for _stock, _length, cuts in bars for key, _cut in cuts)
        for key, _length, count in pieces:
            self.assertEqual(placed[key] + left.get(key, 0), count)
        for _key, length, cuts in bars:
            self.assertLessEqual(sum(cut for _piece, cut in cuts) + kerf * (len(cuts) - 1) + 2 * trim, length)
        used = Counter(key for key, _length, _cuts in bars)
        for key, _length, count, _old in stock:
            if count is not None:
                self.assertLessEqual(used[key], count)
        return bars, left

    def test_full_bars(self):
        bars, left = self.check([('a', 20000, 6), ('b', 30000, 4)], [('new', 60000, None, False)], 0, 0)
        self.assertEqual((len(bars), left), (4, {}))

    def test_the_saw_blade_counts(self):
        self.assertEqual(len(self.check([('a', 20000, 3)], [('new', 60000, None, False)], 0, 0)[0]), 1)
        self.assertEqual(len(self.check([('a', 20000, 3)], [('new', 60000, None, False)], 30, 0)[0]), 2)
        self.assertEqual(len(self.check([('a', 20000, 3)], [('new', 60060, None, False)], 30, 0)[0]), 1)
        self.assertEqual(len(self.check([('a', 20000, 3)], [('new', 60060, None, False)], 30, 10)[0]), 2)

    def test_offcuts_first_when_they_save_a_new_bar(self):
        bars, _left = self.check([('a', 25000, 5)], [('new', 60000, None, False), ('old', 26000, 1, True)], 30, 0)
        self.assertEqual(sorted(key for key, _length, _cuts in bars), ['new', 'new', 'old'])

    def test_an_offcut_that_saves_nothing_stays(self):
        bars, _left = self.check([('a', 25000, 2)], [('new', 60000, None, False), ('old', 26000, 1, True)], 30, 0)
        self.assertEqual([key for key, _length, _cuts in bars], ['new'])

    def test_what_does_not_fit_is_reported(self):
        _bars, left = self.check([('long', 70000, 2), ('a', 10000, 1)], [('new', 60000, None, False)], 30, 0)
        self.assertEqual(left, {'long': 2})
        _bars, left = self.check([('a', 50000, 4)], [('new', 60000, 3, False)], 30, 0)
        self.assertEqual(left, {'a': 1})
        self.assertEqual(self.check([('a', 100, 1)], [], 30, 0), ([], {'a': 1}))

    def test_random_plans_are_close_to_the_lower_limit(self):
        random.seed(7)
        for _round in range(25):
            pieces = [(index, random.randint(3000, 32000), random.randint(1, 12)) for index in range(random.randint(2, 9))]
            bars, left = self.check(pieces, [('new', 60000, None, False)], 30, 50)
            self.assertFalse(left)
            lowest = -(-sum((length + 30) * count for _key, length, count in pieces) // (60000 - 100 + 30))
            long = sum(count for _key, length, count in pieces if length * 2 + 30 > 59900)
            self.assertLessEqual(len(bars), max(lowest, long) * 1.12 + 1)

    def test_a_large_list_stays_quick(self):
        random.seed(3)
        started = time.monotonic()
        self.check([(index, random.randint(3000, 30000), 20) for index in range(40)], [('new', 60000, None, False)], 30, 0)
        self.assertLess(time.monotonic() - started, 20)


class SheetTest(unittest.TestCase):
    def check(self, pieces, stock, kerf, trim):
        sheets, left = cutting.plan_sheets(pieces, stock, kerf, trim)
        placed = Counter(cut[0] for _key, _length, _width, cuts in sheets for cut in cuts)
        sizes = {key: (length, width, turn) for key, length, width, _count, turn in pieces}
        for key, _length, _width, count, _turn in pieces:
            self.assertEqual(placed[key] + left.get(key, 0), count)
        for _key, length, width, cuts in sheets:
            for index, (key, x, y, long, wide) in enumerate(cuts):
                first, second, turn = sizes[key]
                self.assertTrue((long, wide) == (first, second) or turn and (wide, long) == (first, second))
                self.assertTrue(x >= trim and y >= trim and x + long <= length - trim and y + wide <= width - trim)
                for _other, x2, y2, long2, wide2 in cuts[:index]:
                    self.assertTrue(x + long + kerf <= x2 or x2 + long2 + kerf <= x or y + wide + kerf <= y2 or y2 + wide2 + kerf <= y)
        return sheets, left

    def test_a_full_sheet(self):
        sheets, left = self.check([('a', 12200, 12200, 2, False)], [('new', 24400, 12200, None, False)], 0, 0)
        self.assertEqual((len(sheets), left), (1, {}))

    def test_the_grain_keeps_its_direction(self):
        stock = [('new', 24400, 12200, None, False)]
        self.assertEqual(self.check([('door', 6000, 20000, 1, False)], stock, 40, 0)[1], {'door': 1})
        self.assertEqual(self.check([('door', 6000, 20000, 1, True)], stock, 40, 0)[1], {})

    def test_random_sheets(self):
        random.seed(11)
        for _round in range(15):
            pieces = [(index, random.randint(2000, 12000), random.randint(1500, 9000), random.randint(1, 8), random.random() < .5) for index in range(6)]
            sheets, left = self.check(pieces, [('new', 24400, 12200, None, False), ('old', 9000, 7000, 1, True)], 40, 50)
            self.assertFalse(left)
            area = sum(length * width * count for _key, length, width, count, _turn in pieces)
            new = [row for row in sheets if row[0] == 'new']
            self.assertGreater(area, .45 * sum(row[1] * row[2] for row in new[:-1]))


if __name__ == '__main__':
    unittest.main()
