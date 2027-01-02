"""The demonstration seeds follow the UAE calendar only; no Odoo or database needed."""
from datetime import date, datetime, timedelta
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

PACKAGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE / 'scripts'))
import uae_calendar as calendar

# The occasions of Cabinet Resolution No. 27 of 2024.
OCCASIONS = {"New Year's Day", 'Eid Al Fitr', 'Arafat Day', 'Eid Al Adha', 'Hijri New Year',
             "Prophet Muhammad's Birthday", 'Eid Al Etihad (National Day)'}


class UaeCalendar(unittest.TestCase):
    def test_holidays_are_the_resolution_occasions_in_order_without_overlap(self):
        self.assertEqual({occasion for _first, _last, occasion in calendar.PUBLIC_HOLIDAYS}, OCCASIONS)
        previous = calendar.COVERED_FROM - timedelta(days=1)
        for first, last, occasion in calendar.PUBLIC_HOLIDAYS:
            with self.subTest(first=first, occasion=occasion):
                self.assertLess(previous, first)
                self.assertLessEqual(first, last)
                self.assertLessEqual(last, calendar.COVERED_UNTIL)
                previous = last
        for year in (2025, 2026):
            with self.subTest(year=year):
                self.assertEqual({o for f, _l, o in calendar.PUBLIC_HOLIDAYS if f.year == year}, OCCASIONS)

    def test_announced_private_sector_days(self):
        days = calendar.HOLIDAY_DATES
        expected = {date(2025, 3, 30), date(2025, 4, 1), date(2025, 12, 1), date(2025, 12, 2), date(2026, 3, 19),
                    date(2026, 3, 22), date(2026, 5, 26), date(2026, 5, 29), date(2026, 6, 15), date(2026, 8, 28)}
        self.assertLessEqual(expected, days)
        # Moved days are not holidays on the date of the occasion itself.
        self.assertTrue({date(2025, 12, 3), date(2026, 6, 16), date(2026, 8, 25)}.isdisjoint(days))
        self.assertEqual(len([day for day in days if day.year == 2026]), 13)

    def test_working_days_follow_the_uae_week(self):
        monday = date(2026, 10, 19)
        self.assertEqual([calendar.is_working_day(monday + timedelta(days=n)) for n in range(7)], [True] * 5 + [False] * 2)
        self.assertEqual([calendar.is_working_day(monday + timedelta(days=n), six_day=True) for n in range(7)], [True] * 6 + [False])
        # Eid Al Fitr 2026 ran from Thursday 19 to Sunday 22 March.
        self.assertEqual(calendar.working_day(date(2026, 3, 22)), date(2026, 3, 18))
        self.assertEqual(calendar.working_day(date(2026, 3, 22), back=2), date(2026, 3, 16))
        self.assertEqual(calendar.working_days(date(2026, 3, 18), 3, six_day=True),
                         [date(2026, 3, 18), date(2026, 3, 23), date(2026, 3, 24)])

    def test_days_outside_the_reviewed_list_are_refused(self):
        after = calendar.COVERED_UNTIL + timedelta(days=1)
        with patch.object(calendar, 'today', lambda: after):
            for day in (calendar.COVERED_FROM - timedelta(days=1), after, after + timedelta(days=90)):
                with self.subTest(day=day), self.assertRaisesRegex(ValueError, 'official MoHRE dates'):
                    calendar.is_working_day(day)

    def test_days_to_come_may_lie_after_the_last_announcement(self):
        """1 January 2027: the plans of a new sample company reach 60 days ahead, past the end of the list."""
        with patch.object(calendar, 'today', lambda: calendar.COVERED_UNTIL):
            ahead = [calendar.COVERED_UNTIL + timedelta(days=n) for n in range(1, 8)]
            self.assertEqual([calendar.is_working_day(day) for day in ahead], [day.weekday() < 5 for day in ahead])

    def test_seeds_use_only_the_uae_calendar(self):
        for name in ('seed_sales_demo.py', 'seed_sales_demo_resources.py', 'seed_sales_demo_field.py', 'uae_calendar.py'):
            text = (PACKAGE / 'scripts' / name).read_text()
            with self.subTest(name=name):
                self.assertEqual(set(re.findall(r"ref\('base\.([a-z]{2})'\)", text)) - {'ae'}, set())
                # Neither upstream's per-country holiday files nor the generic holidays package.
                self.assertNotRegex(text, r"(?m)public_holidays_[a-z]{2}\.csv|^\s*(import|from) holidays\b")
        resources = (PACKAGE / 'scripts/seed_sales_demo_resources.py').read_text()
        self.assertIn("'hr_work_entry.uae_public_holiday_entry_type'", resources)

    def test_portal_seed_dates_are_working_days_and_parties_are_fictional(self):
        """The consultant portal seed: every frozen date is a UAE working day and fictional firms use clean presentation labels."""
        text = (PACKAGE / 'scripts/seed_sales_demo_field.py').read_text()
        start, end = text.index('    def portals(self, tower):'), text.index('def diary_photos(')
        portals = text[start:end]
        self.assertIn('Al Noor Engineering Consultants', portals)
        self.assertIn('Coastline MEP Consultants', portals)
        self.assertIn("_prepare_portal_persona('portal.consultant'", portals)
        self.assertIn('jakh_branding.demonstration_database', portals)
        frozen = re.findall(r'demo\.at\(([^\n]+)', portals)
        self.assertGreaterEqual(len(frozen), 8)
        for call in frozen:
            with self.subTest(call=call):
                self.assertTrue(call.startswith('working_day('), call)
        for name in re.findall(r"'name': '([^']+)', 'is_company': True", portals):
            with self.subTest(name=name):
                self.assertNotRegex(name, r'(?i)\bdemo\b')
        for name in re.findall(r"'name': '([^']+)', 'parent_id'", portals):
            with self.subTest(name=name):
                self.assertNotRegex(name, r'(?i)\bdemo\b')

    def test_a_sample_step_waits_until_the_product_allows_it(self):
        """The rehearsal of 30 December 2026: casting and leaving the mould fell on one working day."""
        cast = calendar.working_moment(date(2026, 12, 30), 12, 6)
        self.assertEqual(calendar.working_moment(date(2026, 12, 30), 10, 6), cast)
        for offset in range((calendar.COVERED_UNTIL - date(2026, 12, 1)).days + 1):
            today = date(2026, 12, 1) + timedelta(days=offset)
            for cast_ago, next_ago, hours in ((30, 28, 16), (12, 10, 16), (17, 15, 16), (25, 21, 72)):
                with self.subTest(today=today, cast_ago=cast_ago):
                    ready = calendar.working_moment(today, cast_ago, 6) + timedelta(hours=hours)
                    step = calendar.working_moment(today, next_ago, 6, ready)
                    self.assertGreaterEqual(step, ready)
                    self.assertTrue(calendar.is_working_day(step.date()))
                    self.assertLess(step, datetime.combine(today, datetime.min.time()))
        self.assertEqual(calendar.working_moment(date(2027, 1, 2), 0, 5), datetime(2027, 1, 2, 5))  # today stays today


if __name__ == '__main__':
    unittest.main()
