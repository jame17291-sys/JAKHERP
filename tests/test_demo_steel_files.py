"""The made-up drawing office files of the steel sample job fit each other, and the ERP's own readers understand them. No Odoo here."""
import importlib.util
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
try:
    import demo_steel_files as office
except ImportError as error:  # Pillow draws the PDF pages
    raise unittest.SkipTest('Pillow is not here') from error


def library(name):
    path = ROOT / 'addons/jakh_steel/lib/__init__.py'
    if 'jakh_steel_demo_files' not in sys.modules:
        spec = importlib.util.spec_from_file_location('jakh_steel_demo_files', path, submodule_search_locations=[str(path.parent)])
        sys.modules['jakh_steel_demo_files'] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules['jakh_steel_demo_files'])
    return importlib.import_module('jakh_steel_demo_files.' + name)


class DemoSteelFiles(unittest.TestCase):
    def setUp(self):
        self.model = library('ifc').read(office.model())
        self.pieces = Counter(piece['mark'] for piece in self.model['pieces'])

    def rows(self, raw):
        return library('table').read(library('table').rows_of_csv(raw))

    def test_the_model_holds_the_whole_canopy(self):
        self.assertEqual(self.pieces, {'C1': 6, 'B1': 4, 'B2': 3, 'P1': 6})
        self.assertEqual((self.model['unnamed'], self.model['unread'], bool(self.model['loose'])), (0, 0, False))
        points = [point for piece in self.model['pieces'] for part in piece['parts'] for point in part['points']]
        self.assertEqual([(round(min(point[axis] for point in points)), round(max(point[axis] for point in points))) for axis in range(3)],
                         [(-160, 12160), (-160, 6160), (0, 4602)])

    def test_the_tender_list_has_the_same_steel(self):
        weigh = library('sections')
        listed = self.rows(office.table(office.canopy_rows(4)))
        self.assertEqual({mark: row['quantity'] for mark, row in listed.items()}, {mark: count * 4 for mark, count in self.pieces.items()})
        for piece in self.model['pieces']:
            mine = sorted((part['mark'], part['profile'], part['length']) for part in piece['parts'])
            theirs = sorted((part['mark'], part['profile'], part['length']) for part in listed[piece['mark']]['parts'] for _one in range(part['quantity']))
            self.assertEqual(mine, theirs)
            self.assertTrue(all(weigh.metre_weight(part['profile']) for part in piece['parts']), piece['mark'])
        self.assertEqual({mark: row['quantity'] for mark, row in self.rows(office.stairs()).items()}, {'ST1': 1, 'TR1': 14, 'HR1': 2})

    def test_one_cutting_file_is_out_of_date(self):
        members = {part: (section, length) for _name, _phase, part, section, length, _plates in office.MARKS.values()}
        wrong = []
        for name, raw in office.cutting_files().items():
            found = library('nc').read(raw)
            self.assertEqual(found['profile'], members[found['mark']][0], name)
            wrong += [found['mark']] if found['length'] != members[found['mark']][1] else []
        self.assertEqual(wrong, ['t1'])

    def test_papers_open_and_say_what_they_are(self):
        for raw in (office.column_drawing(), office.certificate('MC-1', 'Amber Coast Steelworks', [('HEAT-1', 'HEB200', .16, 1.4, 380, 520, 26)])):
            self.assertTrue(raw.startswith(b'%PDF'))
        source = (ROOT / 'scripts/demo_steel_files.py').read_text(encoding='utf-8')
        self.assertIn('Not for construction', source)
        self.assertIn('not the results of a real test', source)


if __name__ == '__main__':
    unittest.main()
