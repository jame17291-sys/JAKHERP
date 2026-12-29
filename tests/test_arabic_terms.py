"""One Arabic name per term (R45, 19 November 2026; owner standard: one name per thing).

The sales deck showed two Arabic names for the same thing:
- "Retention held" read "المحتجزات المحجوزة" (the same word twice) on the projects summary strip and "المحتجزات القائمة"
  on the portal: every "Retention held" is now "المحتجزات القائمة".
- WBS (work breakdown structure) read "هيكل تجزئة العمل" in most places, and elsewhere "هيكل تقسيم العمل", "هيكل العمل",
  "هيكل الأعمال" or "هيكل أعمال" (for example "Work in progress by WBS" on the project page and the "WBS & Budgets"
  menu). Every one is now "هيكل تجزئة العمل" ("هيكل تجزئة عمل" where the sentence needs the indefinite form).
Checked in every JAKH Arabic catalogue, the documentation handbook and the Excel transfer headings.
"""
from pathlib import Path
import re
import unittest

import polib

ROOT = Path(__file__).resolve().parents[1]
CATALOGUES = sorted((ROOT / 'addons').glob('*/i18n/ar.po'))
OTHER_ARABIC = [ROOT / 'addons/jakh_core/data/documentation/handbook.json', ROOT / 'addons/jakh_core/excel_registry.py']
# "هيكل" followed by any WBS name other than "تجزئة", across a po line break too.
OTHER_WBS_NAMES = re.compile(r'هيكل(?:\s|"\n")+(?:تقسيم|العمل|الأعمال|عمل|أعمال)(?![؀-ۿ])')
WBS = re.compile(r'\bWBS\b|[Ww]ork [Bb]reakdown')


def entries():
    for path in CATALOGUES:
        for entry in polib.pofile(str(path)):
            yield path.relative_to(ROOT).as_posix(), entry


class TestArabicTerms(unittest.TestCase):
    def test_retention_held_has_one_name(self):
        found = {(path, entry.msgstr) for path, entry in entries() if entry.msgid == 'Retention held'}
        self.assertGreaterEqual(len(found), 2)
        self.assertEqual({msgstr for _, msgstr in found}, {'المحتجزات القائمة'}, found)
        self.assertEqual([path for path, entry in entries() if 'المحتجزات المحجوزة' in entry.msgstr], [])

    def test_wbs_has_one_name(self):
        other = [(path, entry.msgid[:60]) for path, entry in entries() if OTHER_WBS_NAMES.search(entry.msgstr)]
        self.assertEqual(other, [])
        for path in OTHER_ARABIC:
            with self.subTest(path=path.name):
                self.assertIsNone(OTHER_WBS_NAMES.search(path.read_text(encoding='utf-8')))

    def test_wbs_messages_use_the_name(self):
        named = [entry for _, entry in entries() if WBS.search(entry.msgid) and 'هيكل تجزئة' in entry.msgstr]
        self.assertGreaterEqual(len(named), 250, 'the WBS messages that name it all use هيكل تجزئة')
        menu = {entry.msgstr for _, entry in entries() if entry.msgid in ('WBS', 'WBS & Budgets', 'WBS & budgets', 'Work in progress by WBS')}
        self.assertTrue(menu and all('هيكل تجزئة العمل' in name for name in menu), menu)

    def test_the_dashboard_target_is_a_goal_not_a_record(self):
        """The gauge took the Arabic of the integration log's "Target", which holds the number of a linked record."""
        core = {entry.msgid: entry.msgstr for path, entry in entries() if path.startswith('addons/jakh_core/')}
        self.assertEqual(core['Target'], 'المستهدف')
        # The label a screen reader speaks for the same gauge uses the same word.
        self.assertIn('المستهدف %(target)s', core['%(label)s: %(value)s, target %(target)s'])


if __name__ == '__main__':
    unittest.main()
