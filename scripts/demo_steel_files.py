"""The drawing office's files for the steel canopy of the demonstration: a 3D model, a parts list, cutting files, a drawing and mill certificates.

Everything is written here from one small table of made-up members. No file of a real project, steel maker or drawing program is used.
This module imports nothing from the ERP, so it can be tested on its own. The same call always gives the same content.
"""
import io

from PIL import Image, ImageDraw

GRADE = 'S355'
# Assembly mark: (name, phase, part mark, section, length, [(plate mark, thickness, width, length, its place along the member)]).
# Plates stand across the member: a base and a cap on each column, an end plate at both ends of each beam.
MARKS = {
    'C1': ('Column', '1', 'c1', 'HEB200', 4200, [('pl1', 20, 320, 320, -20), ('pl2', 12, 200, 200, 4200)]),
    'B1': ('Main beam', '2', 'b1', 'IPE300', 5776, [('pl3', 12, 150, 300, -12), ('pl3', 12, 150, 300, 5776)]),
    'B2': ('Cross beam', '2', 'b2', 'IPE270', 5776, [('pl4', 12, 135, 270, -12), ('pl4', 12, 135, 270, 5776)]),
    'P1': ('Purlin', '3', 't1', 'SHS100*5', 5900, []),
}
# Height, width, web and flange (mm). A hollow section has one wall thickness.
SIZES = {'HEB200': (200, 200, 9, 15), 'IPE300': (300, 150, 7.1, 10.7), 'IPE270': (270, 135, 6.6, 10.2), 'SHS100*5': (100, 100, 5, 5)}
TOP = 4232  # of the columns with their plates
# Mark: [(x, y, z, direction)]. The canopy is 12 m by 6 m: six columns, two rows of beams, three cross beams, six purlins.
PLACES = {
    'C1': [(x, y, 20, 'up') for x in (0, 6000, 12000) for y in (0, 6000)],
    'B1': [(x + 112, y, TOP + 150, 'x') for y in (0, 6000) for x in (0, 6000)],
    'B2': [(x, 112, TOP + 135, 'y') for x in (0, 6000, 12000)],
    'P1': [(x + 50, y, TOP + 320, 'x') for y in (1000, 3000, 5000) for x in (0, 6000)],
}
AXES = {'up': ((0, 0, 1), (1, 0, 0)), 'x': ((1, 0, 0), (0, 1, 0)), 'y': ((0, 1, 0), (-1, 0, 0))}
STAIRS = (('ST1', 'Stair string', 1, (('s1', 'UPN200', 4650, '', 1), ('s2', 'PL10*200', 240, '', 2))),
          ('TR1', 'Stair tread', 14, (('s3', 'PL6*280', 1000, '', 1),)),
          ('HR1', 'Handrail', 2, (('h1', 'CHS42.4*3.2', 4700, '', 2), ('h2', 'CHS42.4*3.2', 1050, '', 5))))


class Model:
    """Writes the canopy as an IFC4 file, with the assembly and part marks where drawing programs put them."""

    def __init__(self):
        self.rows, self.known = [], {}
        self.flat = self.add('IFCAXIS2PLACEMENT2D(#%s,$)' % self.add('IFCCARTESIANPOINT((0.,0.))'))
        self.add('IFCUNITASSIGNMENT((#%s))' % self.add('IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.)'))

    def add(self, text):
        """The number of this line. A line that was written before is used again."""
        if text not in self.known:
            self.known[text] = len(self.rows) + 1
            self.rows.append('#%d=%s;' % (self.known[text], text))
        return self.known[text]

    def refs(self, items):
        return '(%s)' % ','.join('#%s' % item for item in items)

    def triple(self, kind, values):
        return self.add('%s((%s))' % (kind, ','.join(str(float(value)) for value in values)))

    def frame(self, origin, axis=(0, 0, 1), side=(1, 0, 0)):
        return self.add('IFCAXIS2PLACEMENT3D(#%s,#%s,#%s)' % (
            self.triple('IFCCARTESIANPOINT', origin), self.triple('IFCDIRECTION', axis), self.triple('IFCDIRECTION', side)))

    def solid(self, profile, start, length):
        solid = self.add('IFCEXTRUDEDAREASOLID(#%s,#%s,#%s,%s)' % (profile, self.frame((0, 0, start)), self.triple('IFCDIRECTION', (0, 0, 1)), float(length)))
        return self.add('IFCPRODUCTDEFINITIONSHAPE($,$,(#%s))' % self.add("IFCSHAPEREPRESENTATION($,'Body','SweptSolid',(#%s))" % solid))

    def section(self, name):
        high, wide, web, flange = (float(size) for size in SIZES[name])
        if name.startswith('SHS'):
            return self.add("IFCRECTANGLEHOLLOWPROFILEDEF(.AREA.,'%s',#%s,%s,%s,%s,$,$)" % (name, self.flat, wide, high, web))
        return self.add("IFCISHAPEPROFILEDEF(.AREA.,'%s',#%s,%s,%s,%s,%s,$,$,$)" % (name, self.flat, wide, high, web, flange))

    def product(self, kind, guid, name, place, shape=None):
        tail = ',$,$' if kind == 'IFCELEMENTASSEMBLY' else ',$'
        return self.add("%s('%s',$,'%s','%s',$,#%s,%s,$%s)" % (kind, guid, name, name, place, '#%s' % shape if shape else '$', tail))

    def facts(self, element, guid, **values):
        rows = [self.add("IFCPROPERTYSINGLEVALUE('%s',$,%s,$)" % (key.replace('_', ' '), "IFCLABEL('%s')" % value if isinstance(value, str) else 'IFCREAL(%s)' % float(value)))
                for key, value in values.items()]
        group = self.add("IFCPROPERTYSET('S%s',$,'Drawing office',$,%s)" % (guid[1:], self.refs(rows)))
        self.add("IFCRELDEFINESBYPROPERTIES('R%s',$,$,$,(#%s),#%s)" % (guid[1:], element, group))

    def write(self):
        members, count = [], 0
        for mark, places in PLACES.items():
            name, phase, part, section, length, plates = MARKS[mark]
            for x, y, z, direction in places:
                count += 1
                place = self.add('IFCLOCALPLACEMENT($,#%s)' % self.frame((x, y, z), *AXES[direction]))
                guid = 'M%018d' % count + '%03d'
                own = [self.product('IFCCOLUMN' if direction == 'up' else 'IFCBEAM', guid % 0, section, place, self.solid(self.section(section), 0, length))]
                self.facts(own[0], guid % 0, Part_mark=part, Length=length)
                for index, (plate, thick, wide, high, along) in enumerate(plates, 1):
                    shape = self.add("IFCRECTANGLEPROFILEDEF(.AREA.,'%s',#%s,%s,%s)" % (plate, self.flat, float(wide), float(high)))
                    own.append(self.product('IFCPLATE', guid % index, 'PL%d*%d' % (thick, wide), place, self.solid(shape, along, thick)))
                    self.facts(own[-1], guid % index, Part_mark=plate, Length=high)
                whole = self.product('IFCELEMENTASSEMBLY', guid % 900, name, place)
                self.facts(whole, guid % 900, Assembly_mark=mark, Phase=phase)
                self.add("IFCRELAGGREGATES('G%s',$,$,$,#%s,%s)" % ((guid % 900)[1:], whole, self.refs(own)))
                members += own
        self.add("IFCRELASSOCIATESMATERIAL('H%021d',$,$,$,%s,#%s)" % (0, self.refs(members), self.add("IFCMATERIAL('STEEL/%s',$,$)" % GRADE)))
        return ("ISO-10303-21;\nHEADER;\nFILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n%s\nENDSEC;\nEND-ISO-10303-21;\n" % '\n'.join(self.rows)).encode()


def model():
    return Model().write()


def table(rows):
    """A parts list as a CSV file. rows: (mark, name, pieces, [(part, section, length, width, quantity)])"""
    lines = ['Assembly,Name,Part,Qty,Profile,Grade,Length,Width']
    for mark, name, pieces, parts in rows:
        lines.append('%s,%s,,%s,,,,' % (mark, name, pieces))
        lines += [',,%s,%s,%s,%s,%s,%s' % (part, count, section, GRADE, length, width) for part, section, length, width, count in parts]
    return ('\n'.join(lines) + '\n').encode()


def canopy_rows(times=1):
    """The canopy's own members, `times` over, for the tender that asks for more canopies like it."""
    rows = []
    for mark, (name, _phase, part, section, length, plates) in MARKS.items():
        parts = {}
        for plate, thick, wide, high, _along in plates:
            parts[plate, 'PL%d*%d' % (thick, wide), high] = parts.get((plate, 'PL%d*%d' % (thick, wide), high), 0) + 1
        rows.append((mark, name, len(PLACES[mark]) * times, [(part, section, length, '', 1)] + [(*plate, '', count) for plate, count in parts.items()]))
    return rows


def stairs():
    return table((mark, name, count, parts) for mark, name, count, parts in STAIRS)


def cutting_file(part, section, length, quantity, holes=()):
    """One member in the DSTV form that saws and drilling lines read. holes: (distance from the start, diameter)."""
    high, wide, web, flange = SIZES[section]
    head = ['ST', '** %s.nc1' % part, '  CANOPY', '  1', '  1', '  %s' % part, '  %s' % GRADE, '  %d' % quantity, '  %s' % section,
            '  %s' % ('M' if section.startswith('SHS') else 'I'), '  %.2f' % length]
    head += ['  %.2f' % size for size in (high, wide, flange, web, 0)] + ['  0.000'] * 6 + ['', '', '', '']
    if holes:
        head += ['BO'] + ['  v  %8.2fu %7.2f %6.2f' % (along, high / 2, size) for along, size in holes]
    return ('\n'.join(head + ['EN']) + '\n').encode()


def cutting_files():
    """{file name: content} for every member. The purlin's file is from before the length changed, so the ERP must refuse it."""
    files = {}
    for mark, (_name, _phase, part, section, length, _plates) in MARKS.items():
        holes = [(at, 22) for at in range(1000, length - 500, 2000)] if section.startswith('IPE') else ()
        files[part + '.nc1'] = cutting_file(part, section, length if part != 't1' else 5850, len(PLACES[mark]), holes)
    return files


def sheet(title, rows, footer):
    """One white A4 page with a heading, lines of text and a footer."""
    image = Image.new('RGB', (1240, 1754), 'white')
    draw = ImageDraw.Draw(image)
    draw.rectangle((60, 60, 1180, 1694), outline='#1f3a5f', width=4)
    draw.text((100, 100), title, fill='#1f3a5f', font_size=44)
    for index, row in enumerate(rows):
        for column, text in enumerate(row):
            draw.text((100 + column * 265, 220 + index * 56), str(text), fill='#222222', font_size=27)
    draw.text((100, 1630), footer, fill='#8a1f1f', font_size=26)
    return image, draw


def as_pdf(image):
    raw = io.BytesIO()
    image.save(raw, 'PDF', resolution=150)
    return raw.getvalue()


def certificate(number, mill, heats):
    """heats: [(heat, section, carbon, manganese, yield, tensile, elongation)]. The page says that it is an example."""
    rows = [('Certificate', number), ('Steel maker', mill), ('Type', 'EN 10204 type 3.1'), ('Grade', GRADE + 'J2'), (),
            ('Heat', 'Section'), *((heat, section) for heat, section, *_rest in heats), (),
            ('Heat', 'Carbon %', 'Manganese %'), *((row[0], row[2], row[3]) for row in heats), (),
            ('Heat', 'Yield MPa', 'Tensile MPa', 'Elongation %'), *((row[0], *row[4:]) for row in heats)]
    return as_pdf(sheet('Mill certificate', rows, 'Example for the demonstration. These are not the results of a real test.')[0])


def column_drawing():
    """The workshop drawing of column C1, as a PDF page."""
    image, draw = sheet('SC-101   Column C1   rev 1', [('6 pieces', 'Steel ' + GRADE, 'Weight 277 kg each')], 'Example drawing for the demonstration. Not for construction.')
    ink = '#1b1b1b'
    draw.rectangle((470, 420, 610, 1400), outline=ink, width=4)
    for side in (486, 594):
        draw.line((side, 420, side, 1400), fill=ink, width=2)
    draw.rectangle((470, 406, 610, 420), outline=ink, width=4)
    draw.rectangle((430, 1400, 650, 1420), outline=ink, width=4)
    draw.line((350, 420, 350, 1400), fill=ink, width=2)
    for end in (420, 1400):
        draw.line((335, end, 365, end), fill=ink, width=3)
    draw.text((230, 890), '4200', fill=ink, font_size=34)
    for place, text in ((395, 'pl2  PL12 x 200 x 200'), (890, 'c1  HEB200'), (1395, 'pl1  PL20 x 320 x 320')):
        draw.line((615 if place == 890 else 655, place + 15, 720, place + 15), fill=ink, width=2)
        draw.text((735, place), text, fill=ink, font_size=30)
    draw.text((735, 1440), 'Weld all round, 6 mm', fill=ink, font_size=30)
    return as_pdf(image)
