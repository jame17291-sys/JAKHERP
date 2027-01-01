"""Made-up drawing office files: one table, one model and two machine files of the same small frame. No Odoo here."""

CSV = """Made-up frame;;;;;;;
Assembly;Part;No.;Profile;Grade;Length;Width;Weight
B1;;2;;;;;
;p1;1;HEA200;S355;6000;;
;p2;4;PL10*200;S355;300;;
C1;;1;;;;;
;p3;1;HEB 200;S355;4000;;
;p2;1;PL10*200;S355;300;;
Total;;;;;;;
"""


def dstv(mark='p1', profile='HEA200', grade='S355', length=6000.0, quantity=2, code='I', sizes=(190, 200, 10, 6.5, 18), holes=2, end=True):
    lines = ['ST', '** %s.nc1' % mark, '  ORDER', '  1', '  1', '  %s' % mark, '  %s' % grade, '  %s' % quantity, '  %s' % profile, '  %s' % code, '  %.2f' % length]
    lines += ['  %.2f' % size for size in sizes] + ['  42.300', '  1.136', '  0.000', '  0.000', '  0.000', '  0.000', '', '', '', '']
    if holes:
        lines += ['BO'] + ['  v   %d.00u   95.00   22.00' % (100 * (index + 1)) for index in range(holes)]
    return ('\n'.join(lines + (['EN'] if end else [])) + '\n').encode()


class Ifc:
    """Writes a small IFC4 file: assemblies with swept beams, and one plate as a closed shell."""

    def __init__(self, unit='.MILLI.'):
        self.rows, self.number = [], 0
        self.zero, self.up, self.along = self.add('IFCCARTESIANPOINT((0.,0.,0.))'), self.add('IFCDIRECTION((0.,0.,1.))'), self.add('IFCDIRECTION((1.,0.,0.))')
        self.flat = self.add('IFCCARTESIANPOINT((0.,0.))')
        self.frame = self.add('IFCAXIS2PLACEMENT3D(#%s,$,$)' % self.zero)
        length = self.add('IFCSIUNIT(*,.LENGTHUNIT.,%s,.METRE.)' % unit)
        self.add('IFCUNITASSIGNMENT((#%s))' % length)

    def add(self, text):
        self.number += 1
        self.rows.append('#%d=%s;' % (self.number, text))
        return self.number

    def refs(self, items):
        return '(%s)' % ','.join('#%s' % item for item in items)

    def place(self, x, y, z):
        point = self.add('IFCCARTESIANPOINT((%s,%s,%s))' % (float(x), float(y), float(z)))
        return self.add('IFCLOCALPLACEMENT($,#%s)' % self.add('IFCAXIS2PLACEMENT3D(#%s,#%s,#%s)' % (point, self.up, self.along)))

    def product(self, kind, guid, name, place, shape):
        return self.add("%s('%s',$,'BEAM','%s',$,#%s,%s,$%s)" % (kind, guid, name, place, '#%s' % shape if shape else '$', ',$' if kind != 'IFCELEMENTASSEMBLY' else ',$,$'))

    def swept(self, length, high, wide, web, flange):
        profile = self.add("IFCISHAPEPROFILEDEF(.AREA.,'X',#%s,%s,%s,%s,%s,$,$,$)" % (
            self.add('IFCAXIS2PLACEMENT2D(#%s,$)' % self.flat), *(float(size) for size in (wide, high, web, flange))))
        solid = self.add('IFCEXTRUDEDAREASOLID(#%s,#%s,#%s,%s)' % (profile, self.frame, self.up, float(length)))
        return self.body([solid], 'SweptSolid')

    def body(self, items, kind):
        shape = self.add("IFCSHAPEREPRESENTATION($,'Body','%s',%s)" % (kind, self.refs(items)))
        return self.add('IFCPRODUCTDEFINITIONSHAPE($,$,(#%s))' % shape)

    def block(self, x, y, z):
        corners = [self.add('IFCCARTESIANPOINT((%s,%s,%s))' % (float(a), float(b), float(c))) for c in (0, z) for a, b in ((0, 0), (x, 0), (x, y), (0, y))]
        faces = []
        for side in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            loop = self.add('IFCPOLYLOOP(%s)' % self.refs(corners[k] for k in side))
            faces.append(self.add('IFCFACE((#%s))' % self.add('IFCFACEOUTERBOUND(#%s,.T.)' % loop)))
        return self.body([self.add('IFCFACETEDBREP(#%s)' % self.add('IFCCLOSEDSHELL(%s)' % self.refs(faces)))], 'Brep')

    def facts(self, element, **values):
        rows = [self.add("IFCPROPERTYSINGLEVALUE('%s',$,%s,$)" % (name, 'IFCLABEL(\'%s\')' % value if isinstance(value, str) else 'IFCREAL(%s)' % float(value)))
                for name, value in values.items()]
        group = self.add("IFCPROPERTYSET('%022d',$,'Tekla',$,%s)" % (self.number, self.refs(rows)))
        self.add("IFCRELDEFINESBYPROPERTIES('%022d',$,$,$,(#%s),#%s)" % (self.number, element, group))

    def text(self):
        return ('ISO-10303-21;\nHEADER;\nFILE_SCHEMA((\'IFC4\'));\nENDSEC;\nDATA;\n%s\nENDSEC;\nEND-ISO-10303-21;\n' % '\n'.join(self.rows)).encode()


def model(beams=2, length=6000, marks=True):
    """The same frame as the table: beams B1 and one column C1, each with its plates."""
    file = Ifc()
    grade = file.add("IFCMATERIAL('STEEL/S355',$,$)")
    members = []
    for index, (mark, part, sizes, size, plates) in enumerate([('B1', 'p1', (190, 200, 6.5, 10), length, 4)] * beams + [('C1', 'p3', (200, 200, 9, 15), 4000, 1)]):
        place = file.place(index * 3000, 0, 0)
        own = [file.product('IFCBEAM', 'PART%018d' % (index * 10), 'HEA200' if part == 'p1' else 'HEB200', place, file.swept(size, *sizes))]
        file.facts(own[0], **{'Part mark': part})
        for plate in range(plates):
            own.append(file.product('IFCPLATE', 'PART%018d' % (index * 10 + plate + 1), 'PL10*200', place, file.block(300, 200, 10)))
            file.facts(own[-1], **{'Part mark': 'p2', 'Length': 300})
        whole = file.product('IFCELEMENTASSEMBLY', 'PIECE%017d' % index, mark, place, None)
        if marks:
            file.facts(whole, **{'Assembly/Cast unit Mark': mark, 'Phase': '1'})
        file.add("IFCRELAGGREGATES('AGG%019d',$,$,$,#%s,%s)" % (index, whole, file.refs(own)))
        members += own
    file.add("IFCRELASSOCIATESMATERIAL('MAT%019d',$,$,$,%s,#%s)" % (0, file.refs(members), grade))
    return file.text()
