"""The readers of drawing office files and the section weights, without Odoo. Every file here is made up."""
import importlib.util
import io
from pathlib import Path
import sys
import unittest

ADDON = Path(__file__).resolve().parents[1]


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path, submodule_search_locations=[str(path.parent)] if path.name == '__init__.py' else None)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


load(ADDON / 'lib' / '__init__.py', 'jakh_steel_lib')
sections, nc, table, ifc = (importlib.import_module('jakh_steel_lib.' + name) for name in ('sections', 'nc', 'table', 'ifc'))
samples = load(ADDON / 'tests' / 'samples.py', 'jakh_steel_samples')


class TestSections(unittest.TestCase):
    def test_one_spelling(self):
        for text, name in (('HE 200 A', 'HEA200'), ('hea 200', 'HEA200'), ('406x178x60 UKB', 'UB406*178*60'), ('UKC203x203x46', 'UC203*203*46'), ('PL 10 x 200', 'PL10*200'),
                           ('UNP200', 'UPN200'), ('200UB25.4', 'UB200*25.4'), ('SHS90*90*5.0', 'SHS90*90*5'), ('Ø320*10', 'CHS320*10'), ('Ø20', 'D20'), ('M_Beams:W310X28.3', 'W310*28.3'), ('SHS100×100×6,3', 'SHS100*100*6.3'), (None, '')):
            self.assertEqual(sections.normalise(text), name)

    def test_the_table_agrees_with_its_own_sizes(self):
        """Every published weight is the area of the section times the density of steel, within one percent, and five for channels."""
        for name, row in sections.ROLLED.items():
            self.assertAlmostEqual(sections.area_and_surface(name)[0] * sections.DENSITY / 1e6 / row[5], 1, delta=.01, msg=name)
        for name, row in sections.CHANNELS.items():
            self.assertAlmostEqual(sections.area_and_surface(name)[0] * sections.DENSITY / 1e6 / row[4], 1, delta=.045, msg=name)  # Their round inside corners are left out.

    def test_weights(self):
        for name, weight in (('IPE300', 42.2), ('PL10*200', 15.7), ('PL200*10', 15.7), ('CHS168.3*6.3', 25.17), ('RD20', 2.466), ('L100*100*10', 14.915), ('W21X44', 65.479),
                             ('W310X28.3', 28.3), ('UB254*102*28', 28), ('UPN200', 25.3), ('UPE140', 14.5), ('PLATE10*85', 6.673), ('ROR57*5', 6.412), ('PFC200*90*30', 30), ('PFC250*90', 0), ('ZS175*1.5', 0), ('', 0), ('PL12', 0)):
            self.assertAlmostEqual(sections.metre_weight(name), weight, 2, msg=name)
        self.assertAlmostEqual(sections.metre_weight('SHS100*6'), 17.0, 0)
        self.assertAlmostEqual(sections.piece_weight('PL12', 500, 300), 14.13, 2)
        self.assertAlmostEqual(sections.metre_surface('IPE300'), 1.16, 2)
        self.assertEqual([sections.kind(name) for name in ('PL10*200', 'FL100*10', 'IPE300', 'SHS100*6')], ['sheet', 'sheet', 'bar', 'bar'])


class TestMachineFiles(unittest.TestCase):
    def test_head_and_holes(self):
        found = nc.read(samples.dstv())
        self.assertEqual((found['mark'], found['profile'], found['grade'], found['quantity'], found['length'], found['holes']), ('p1', 'HEA200', 'S355', 2, 6000, 2))
        self.assertEqual(nc.read(samples.dstv().replace(b'6000.00', b'6000.00, 6010.00').replace(b'\n', b'\r\n'))['length'], 6000)

    def test_refusals(self):
        for raw, reason in ((b'hello', 'start'), (b'ST\n  1\n', 'short'), (samples.dstv(end=False), 'end'), (samples.dstv(code='Q'), 'head'), (samples.dstv(length=0), 'length'),
                            (b'ST\0', 'binary'), (b'x' * (nc.MOST + 1), 'big')):
            with self.assertRaises(nc.NotReadable) as caught:
                nc.read(raw)
            self.assertEqual(str(caught.exception), reason)


class TestTables(unittest.TestCase):
    def read(self, text):
        return table.read(table.rows_of_csv(text.encode() if isinstance(text, str) else text))

    def test_assembly_rows_with_parts_under_them(self):
        found = self.read(samples.CSV)
        self.assertEqual({mark: row['quantity'] for mark, row in found.items()}, {'B1': 2, 'C1': 1})
        beam = found['B1']['parts']
        self.assertEqual([(part['mark'], part['profile'], part['quantity'], part['length'], part['width']) for part in beam], [('p1', 'HEA200', 1, 6000, 0), ('p2', 'PL10*200', 4, 300, 200)])

    def test_one_row_for_each_part(self):
        found = self.read('Assembly,Part,Assembly qty,Qty,Profile,Length (mm)\nB1,p1,3,1,IPE300,"5,500"\nB1,p2,3,2,PL10*100,100\n')
        self.assertEqual((found['B1']['quantity'], [part['quantity'] for part in found['B1']['parts']], found['B1']['parts'][0]['length']), (3, [1, 2], 5500))

    def test_a_list_of_single_members(self):
        for head in ('Mark', 'Part'):
            found = self.read('%s,Qty,Profile,Length\nB1,3,IPE300,5500\nB2,1,IPE300,4000\n' % head)
            self.assertEqual([(mark, row['quantity'], row['parts'][0]['quantity']) for mark, row in found.items()], [('B1', 3, 1), ('B2', 1, 1)])

    def test_a_report_of_the_drawing_program(self):
        """Lines above the heading, decimal commas, quantities for the whole project and marks that are out of date."""
        head = 'REPORT\r\nProject:;Made-up;\r\n\r\nPHASE;ASSEMBLY_POS;PART_POS;QTY;NAME;PROFILE;MATERIAL;LENGTH;WEIGHT\r\n'
        found = self.read(head + '1;B1;1101;18;RAFTER;IPE400;S355;11.905;789,3\r\n1;B1;1102;36;PLATE;PL10*150;S235;200;2,125\r\n\r\nTOTAL;;;54;;;;;\r\n')
        self.assertEqual([(part['length'], part['weight']) for part in found['B1']['parts']], [(11.905, 789.3), (200, 2.125)])
        self.assertTrue(found['B1']['uncounted'])
        stale = head + '1;B1(?);1101;18;RAFTER;IPE400;S355;11905;789,3\r\n'
        with self.assertRaises(table.Problem) as caught:
            self.read(stale)
        self.assertEqual(caught.exception.args, ('unsure', 5, 'B1(?)'))
        self.assertEqual(len(table.read(table.rows_of_csv(stale.encode()), marks=False)), 1)

    def test_arabic_headings_in_an_old_encoding(self):
        text = 'رقم التجميعة;رقم القطعة;الكمية;المقطع;الطول\nB1;p1;1;IPE300;5500\n'
        for raw in (text.encode('utf-8-sig'), text.encode('cp1256')):
            self.assertEqual(self.read(raw)['B1']['parts'][0]['length'], 5500)

    @unittest.skipUnless(importlib.util.find_spec('openpyxl'), 'openpyxl is not installed here')
    def test_excel_with_a_cover_sheet(self):
        from openpyxl import Workbook
        book, raw = Workbook(), io.BytesIO()
        book.active.append(['Project list'])
        sheet = book.create_sheet('Parts')
        for row in (['Assembly mark', 'Part mark', 'Quantity', 'Profile', 'Material', 'Length mm', 'Weight kg'], ['B1', 1001, 2, 'IPE300', 'S355', 5500, 232.1]):
            sheet.append(row)
        book.save(raw)
        part = table.read(table.rows_of_xlsx(raw.getvalue()))['B1']['parts'][0]
        self.assertEqual((part['mark'], part['quantity'], part['weight']), ('1001', 2, 232.1))

    def test_every_problem_names_its_row(self):
        head = 'Assembly;Part;No.;Profile;Length\n'
        for text, reason, row in (('a;b\n1;2\n', 'heading', 0), (head + 'B1;p1;1;IPE300;abc\n', 'number', 2), (head + 'B1;p1;1.5;IPE300;100\n', 'quantity', 2),
                                  (head + 'B1;p1;1;;100\n', 'profile', 2), (head + 'B1;p1;1;IPE300;\n', 'length', 2), (head + 'B1;;1;;\n;p1;1;IPE300;9\nB1;;1;;\n', 'twice', 4),
                                  (head + 'B1;;1;;\n;;1;IPE300;9\n', 'mark', 3), (head, 'nothing', 0),
                                  (head + 'B1;;0;;\n;p1;1;IPE300;9\n', 'zero', 2), (head + 'B1;;1;;\n;p1;0;IPE300;9\n', 'zero', 3), (head + 'B1;p1;0;IPE300;9\n', 'zero', 2),
                                  ('Assembly;Part;Qty;Assembly qty;Profile;Length\nB1;p1;1;0;IPE300;9\n', 'zero', 2), ('Mark;Qty;Profile;Length\nB1;0;IPE300;9\n', 'zero', 2),
                                  ('Part;Qty;Profile;Length\np1;-1;IPE300;9\n', 'quantity', 2)):
            with self.assertRaises(table.Problem) as caught:
                self.read(text)
            self.assertEqual(caught.exception.args[:2], (reason, row), text)

    def test_an_empty_quantity_counts_as_one_and_is_named(self):
        head = 'Assembly;Part;No.;Profile;Length\n'
        for text, blank in ((head + 'B1;;;;\n;p1;;IPE300;9\n;p2;2;IPE300;9\n', [2, 3]), (head + 'B1;;1;;\n;p1;1;IPE300;9\n', []),
                            ('Mark;Qty;Profile;Length\nB1;;IPE300;9\n', [2]), ('Mark;Profile;Length\nB1;IPE300;9\n', []),
                            ('Assembly;Part;Qty;Assembly qty;Profile;Length\nB1;p1;1;3;IPE300;9\nB1;p2;1;;IPE300;9\n', [])):
            self.assertEqual(self.read(text)['B1']['blank'], blank, text)


class TestModels(unittest.TestCase):
    def test_pieces_parts_and_shapes(self):
        found = ifc.read(samples.model())
        self.assertEqual([(piece['mark'], piece['phase'], len(piece['parts'])) for piece in found['pieces']], [('B1', '1', 5), ('B1', '1', 5), ('C1', '1', 2)])
        beam, plate = found['pieces'][1]['parts'][:2]
        self.assertEqual((beam['mark'], beam['profile'], beam['grade'], beam['length']), ('p1', 'HEA200', 'S355', 6000))
        self.assertEqual((plate['mark'], plate['profile'], plate['length'], plate['width']), ('p2', 'PL10*200', 300, 200))
        self.assertEqual((len(plate['points']), len(plate['faces'])), (8, 12))
        self.assertEqual((min(p[0] for p in beam['points']), max(p[2] for p in beam['points'])), (2900, 6000))  # Second beam, 3 m along.
        self.assertEqual((found['unread'], found['unnamed']), (0, 0))

    def test_an_outline_with_inward_corners(self):
        outline = [(0, 0), (4, 0), (4, 1), (1, 1), (1, 4), (0, 4)]
        area = sum(abs((outline[b][0] - outline[a][0]) * (outline[c][1] - outline[a][1]) - (outline[b][1] - outline[a][1]) * (outline[c][0] - outline[a][0])) / 2
                   for a, b, c in ifc.triangles(outline))
        self.assertAlmostEqual(area, 7)
        self.assertAlmostEqual(len(ifc.triangles(outline[::-1])), 4)

    def test_metres_and_missing_marks(self):
        self.assertEqual(ifc.Model(samples.Ifc('$').text()).scale, 1000)
        self.assertEqual(ifc.read(samples.model(marks=False))['unnamed'], 3)
        stale = samples.model().replace(b"'C1'", b"'C1(?)'")  # Changed after the last numbering.
        found = ifc.read(stale)
        self.assertEqual((found['unnamed'], found['loose']), (1, False))

    def test_refusals(self):
        for raw, reason in ((b'PK', 'start'), (b'ISO-10303-21;\nDATA;\n', 'empty'), (samples.Ifc().text(), 'nothing')):
            with self.assertRaises(ifc.NotReadable) as caught:
                ifc.read(raw)
            self.assertEqual(caught.exception.args[0], reason)
        self.assertEqual(ifc._text(r'\X2\062F0628064A\X0\ It''s'), 'دبي Its')


if __name__ == '__main__':
    unittest.main()
