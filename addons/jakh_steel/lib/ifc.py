"""The steel in a 3D model file (IFC, the STEP text form): its assemblies, its parts and a light shape of each part.

Read without any other program. Shapes are for looking at progress, not for making anything: a cope, a hole or a bevel may be missing, and a
part whose shape is described in a way that is not read here is counted and reported.
"""
import math
import re
from collections import defaultdict

from . import sections

MOST_BYTES = 30 * 1024 * 1024
MOST_PARTS = 20000
MOST_FACES = 3000  # of one part; a part with more is shown as its box
OTHER = re.compile(r'concrete|cast.in.place|precast|timber|wood|masonry|brick|glass?\b|elastomer|neoprene|grout|beton|béton|holz|خرسان|خشب|زجاج', re.I)  # not made in a steel workshop
PARTS = ('IFCBEAM', 'IFCBEAMSTANDARDCASE', 'IFCCOLUMN', 'IFCCOLUMNSTANDARDCASE', 'IFCMEMBER', 'IFCMEMBERSTANDARDCASE', 'IFCPLATE', 'IFCPLATESTANDARDCASE',
         'IFCBUILDINGELEMENTPROXY', 'IFCDISCRETEACCESSORY', 'IFCRAILING', 'IFCSTAIRFLIGHT')
MARKS = {
    'assembly': ('assemblycastunitmark', 'assemblymark', 'assemblyposition', 'assemblypositioncode', 'castunitpositioncode', 'assemblypos', 'assemblycastunitpositioncode',
                 'preliminarymark', 'piecemark', 'mark'),
    'part': ('partmark', 'partposition', 'partpositioncode', 'partpos', 'positionnumber', 'reference'),
    'phase': ('phase', 'phasenumber', 'phasename'),
}
UNSURE = '(?)'  # Tekla writes B12(?) when the model changed after its last numbering.
_LINE = re.compile(r"#(\d+)\s*=\s*([A-Za-z0-9_]+)\s*\(((?:[^';]|'(?:[^']|'')*')*)\)\s*;")
_TOKEN = re.compile(r"\s*(?:'((?:[^']|'')*)'|#(\d+)|\.([A-Za-z0-9_]+)\.|([+-]?\d+\.?\d*(?:[eE][+-]?\d+)?)|([A-Za-z_][A-Za-z0-9_]*)\s*\(|(\()|(\))|(,)|(\$|\*))")


class NotReadable(ValueError):
    """args[0] is the reason key."""


class Ref(int):
    __slots__ = ()


def _text(raw):
    """STEP writes letters outside ASCII as \\X2\\....\\X0\\."""
    raw = raw.replace("''", "'")
    raw = re.sub(r'\\X2\\([0-9A-Fa-f]+)\\X0\\', lambda m: bytes.fromhex(m[1][:len(m[1]) // 4 * 4]).decode('utf-16-be', 'replace'), raw)
    raw = re.sub(r'\\X\\([0-9A-Fa-f]{2})', lambda m: bytes.fromhex(m[1]).decode('latin-1'), raw)
    return re.sub(r'\\S\\(.)', lambda m: chr(ord(m[1]) + 128), raw)


def _arguments(raw):
    stack, place = [[]], 0
    while place < len(raw):
        found = _TOKEN.match(raw, place)
        if not found:
            if raw[place:].strip():
                raise NotReadable('text')
            break
        place = found.end()
        text, ref, enum, number, typed, opened, closed, _comma, empty = found.groups()
        if text is not None:
            stack[-1].append(_text(text))
        elif ref is not None:
            stack[-1].append(Ref(ref))
        elif enum is not None:
            stack[-1].append(enum.upper())
        elif number is not None:
            stack[-1].append(float(number))
        elif typed is not None or opened:
            stack.append([])
            stack[-2].append(('typed', stack[-1]) if typed is not None else stack[-1])
        elif closed:
            if len(stack) == 1:
                raise NotReadable('text')
            stack.pop()
        elif empty:
            stack[-1].append(None)
    if len(stack) != 1:
        raise NotReadable('text')
    return stack[0]


def _value(item):
    return item[1][0] if isinstance(item, tuple) and item[1] else item


# ------------------------------------------------------------------ small matrices: rows of a 3 x 4 placement

SAME = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0))


def _times(one, two):
    return tuple(tuple(sum(one[r][k] * two[k][c] for k in range(3)) + (one[r][3] if c == 3 else 0) for c in range(4)) for r in range(3))


def _move(matrix, point):
    x, y, z = point
    return tuple(row[0] * x + row[1] * y + row[2] * z + row[3] for row in matrix)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a, default):
    long = math.sqrt(sum(x * x for x in a))
    return tuple(x / long for x in a) if long > 1e-12 else default


def _frame(origin, axis, ref):
    z = _unit(axis, (0, 0, 1))
    along = ref if ref else ((1, 0, 0) if abs(z[0]) < .9 else (0, 1, 0))
    dot = sum(a * b for a, b in zip(along, z))
    x = _unit(tuple(a - dot * b for a, b in zip(along, z)), (1, 0, 0) if abs(z[0]) < .9 else (0, 1, 0))
    y = _cross(z, x)
    return tuple((x[i], y[i], z[i], origin[i]) for i in range(3))


def triangles(outline):
    """Cut a flat outline, which may have corners that turn inwards, into triangles (ear clipping)."""
    if len(outline) == 3:
        return [(0, 1, 2)]
    points = list(range(len(outline)))
    area = sum(outline[i][0] * outline[(i + 1) % len(outline)][1] - outline[(i + 1) % len(outline)][0] * outline[i][1] for i in points)
    if area < 0:
        points.reverse()
    done = []

    def turn(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    guard = len(points) ** 2 + 10
    while len(points) > 3 and guard:
        guard -= 1
        for place in range(len(points)):
            one, two, three = points[place - 1], points[place], points[(place + 1) % len(points)]
            a, b, c = outline[one], outline[two], outline[three]
            if turn(a, b, c) <= 1e-9:
                continue
            if any(turn(a, b, outline[k]) >= 0 and turn(b, c, outline[k]) >= 0 and turn(c, a, outline[k]) >= 0
                   for k in points if k not in (one, two, three) and outline[k] not in (a, b, c)):
                continue
            done.append((one, two, three))
            points.pop(place)
            break
        else:
            # Only straight corners are left.
            points.pop(next((i for i in range(len(points))
                             if abs(turn(outline[points[i - 1]], outline[points[i]], outline[points[(i + 1) % len(points)]])) <= 1e-9), 0))
    if len(points) == 3:
        done.append(tuple(points))
    return done


def box(corners, matrix):
    """A plain box in place of a shape with very many faces, such as a grating or a part with all its bolt holes."""
    if not corners:
        return [], []
    low, high = ([pick(p[k] for p in corners) for k in range(3)] for pick in (min, max))
    places = [_move(matrix, (x, y, z)) for z in (low[2], high[2]) for x, y in ((low[0], low[1]), (high[0], low[1]), (high[0], high[1]), (low[0], high[1]))]
    return places, [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]


class Model:
    def __init__(self, raw):
        if len(raw) > MOST_BYTES:
            raise NotReadable('big')
        text = raw.decode('latin-1')
        if 'ISO-10303-21' not in text[:400]:
            raise NotReadable('start')
        text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
        self.raw, self.kinds, self.read, self.cache = {}, defaultdict(list), {}, {}
        for found in _LINE.finditer(text, max(text.find('DATA'), 0)):
            number, kind = int(found[1]), found[2].upper()
            self.raw[number] = (kind, found[3])
            self.kinds[kind].append(number)
        if not self.raw:
            raise NotReadable('empty')
        self.scale = self._scale()
        self.unread = 0

    def kind(self, number):
        return self.raw.get(number, ('', ''))[0]

    def args(self, number):
        if number not in self.read:
            self.read[number] = _arguments(self.raw[number][1]) if number in self.raw else []
        return self.read[number]

    def get(self, number, place):
        args = self.args(number) if number is not None else []
        return args[place] if place < len(args) else None

    def _scale(self):
        """Millimetres in one length unit of the file."""
        for assignment in self.kinds['IFCUNITASSIGNMENT']:
            for unit in self.get(assignment, 0) or []:
                if self.kind(unit) == 'IFCSIUNIT' and self.get(unit, 1) == 'LENGTHUNIT':
                    return {'MILLI': 1.0, 'CENTI': 10.0, 'DECI': 100.0, None: 1000.0}.get(self.get(unit, 2), 1.0)
                if self.kind(unit) == 'IFCCONVERSIONBASEDUNIT' and self.get(unit, 1) == 'LENGTHUNIT':
                    measure = self.get(unit, 3)
                    factor, base = _value(self.get(measure, 0)), self.get(measure, 1)
                    size = {'MILLI': 1.0, 'CENTI': 10.0, 'DECI': 100.0, None: 1000.0}.get(self.get(base, 2), 1.0)
                    return float(factor or 1) * size
        return 1.0

    # -------------------------------------------------------------- places

    def point(self, number):
        values = [float(x) for x in self.get(number, 0) or []]
        return tuple((values + [0.0, 0.0, 0.0])[:3])

    def placed(self, number):
        """The matrix of an axis placement."""
        kind = self.kind(number)
        if kind == 'IFCAXIS2PLACEMENT3D':
            axis, ref = self.get(number, 1), self.get(number, 2)
            return _frame(self.point(self.get(number, 0)), self.point(axis) if axis else (0, 0, 1), self.point(ref) if ref else None)
        if kind == 'IFCAXIS2PLACEMENT2D':
            ref = self.get(number, 1)
            return _frame(self.point(self.get(number, 0)), (0, 0, 1), self.point(ref) if ref else (1, 0, 0))
        return SAME

    def placement(self, number, depth=0):
        if number is None or self.kind(number) != 'IFCLOCALPLACEMENT' or depth > 60:
            return SAME
        if ('place', number) not in self.cache:
            self.cache['place', number] = _times(self.placement(self.get(number, 0), depth + 1), self.placed(self.get(number, 1)))
        return self.cache['place', number]

    # -------------------------------------------------------------- shapes

    def outline(self, number):
        """The outside line of a section, as flat points."""
        kind = self.kind(number)
        size = [x if isinstance(x, float) else 0.0 for x in self.args(number)]
        if kind == 'IFCISHAPEPROFILEDEF':
            w, h, web, flange = size[3] / 2, size[4] / 2, size[5] / 2, size[6]
            points = [(-w, -h), (w, -h), (w, -h + flange), (web, -h + flange), (web, h - flange), (w, h - flange), (w, h), (-w, h), (-w, h - flange),
                      (-web, h - flange), (-web, -h + flange), (-w, -h + flange)]
        elif kind in ('IFCRECTANGLEPROFILEDEF', 'IFCRECTANGLEHOLLOWPROFILEDEF', 'IFCROUNDEDRECTANGLEPROFILEDEF'):
            w, h = size[3] / 2, size[4] / 2
            points = [(-w, -h), (w, -h), (w, h), (-w, h)]
        elif kind in ('IFCCIRCLEPROFILEDEF', 'IFCCIRCLEHOLLOWPROFILEDEF'):
            points = [(size[3] * math.cos(i * math.pi / 8), size[3] * math.sin(i * math.pi / 8)) for i in range(16)]
        elif kind == 'IFCLSHAPEPROFILEDEF':
            h, w, t = size[3] / 2, (size[4] or size[3]) / 2, size[5]
            points = [(-w, -h), (w, -h), (w, -h + t), (-w + t, -h + t), (-w + t, h), (-w, h)]
        elif kind in ('IFCUSHAPEPROFILEDEF', 'IFCCSHAPEPROFILEDEF'):
            h, w, web = size[3] / 2, size[4] / 2, size[5]
            flange = size[6] if kind == 'IFCUSHAPEPROFILEDEF' else size[5]
            points = [(-w, -h), (w, -h), (w, -h + flange), (-w + web, -h + flange), (-w + web, h - flange), (w, h - flange), (w, h), (-w, h)]
        elif kind == 'IFCTSHAPEPROFILEDEF':
            h, w, web, flange = size[3] / 2, size[4] / 2, size[5] / 2, size[6]
            points = [(-web, -h), (web, -h), (web, h - flange), (w, h - flange), (w, h), (-w, h), (-w, h - flange), (-web, h - flange)]
        elif kind in ('IFCARBITRARYCLOSEDPROFILEDEF', 'IFCARBITRARYPROFILEDEFWITHVOIDS'):
            return self.curve(self.get(number, 2))
        else:
            return []
        place = self.get(number, 2)
        matrix = self.placed(place) if isinstance(place, Ref) else SAME
        return [_move(matrix, (x, y, 0))[:2] for x, y in points]

    def curve(self, number, depth=0):
        kind, points = self.kind(number), []
        if kind == 'IFCPOLYLINE':
            points = [self.point(p)[:2] for p in self.get(number, 0) or []]
        elif kind == 'IFCINDEXEDPOLYCURVE':
            points = [tuple(p[:2]) for p in self.get(self.get(number, 0), 0) or []]
        elif kind == 'IFCCOMPOSITECURVE' and depth < 3:
            for segment in self.get(number, 0) or []:
                part = self.curve(self.get(segment, 2), depth + 1)
                points += part if self.get(segment, 1) != 'F' else part[::-1]
        elif kind == 'IFCTRIMMEDCURVE' and depth < 4:
            for trim in (self.get(number, 1), self.get(number, 2)):
                points += [self.point(p)[:2] for p in trim or [] if isinstance(p, Ref)]
        clean = []
        for point in points:
            if not clean or max(abs(point[0] - clean[-1][0]), abs(point[1] - clean[-1][1])) > 1e-6:
                clean.append(point)
        if len(clean) > 1 and max(abs(clean[0][0] - clean[-1][0]), abs(clean[0][1] - clean[-1][1])) <= 1e-6:
            clean.pop()
        return clean

    def extruded(self, number, matrix):
        points = self.outline(self.get(number, 0))
        if len(points) < 3:
            return [], []
        matrix = _times(matrix, self.placed(self.get(number, 1)))
        way, deep = _unit(self.point(self.get(number, 2)), (0, 0, 1)), float(self.get(number, 3) or 0)
        count = len(points)
        corners = [_move(matrix, (x, y, 0)) for x, y in points] + [
            _move(matrix, (x + way[0] * deep, y + way[1] * deep, way[2] * deep)) for x, y in points]
        faces = []
        for a, b, c in triangles(points):
            faces += [(a, c, b), (a + count, b + count, c + count)]
        for i in range(count):
            j = (i + 1) % count
            faces += [(i, j, j + count), (i, j + count, i + count)]
        return corners, faces

    def flat_face(self, points):
        """Triangles of a flat face in space: look at it from the side on which it is largest."""
        normal = [0.0, 0.0, 0.0]
        for i, a in enumerate(points):
            b = points[(i + 1) % len(points)]
            normal[0] += (a[1] - b[1]) * (a[2] + b[2])
            normal[1] += (a[2] - b[2]) * (a[0] + b[0])
            normal[2] += (a[0] - b[0]) * (a[1] + b[1])
        drop = max(range(3), key=lambda k: abs(normal[k]))
        keep = [k for k in range(3) if k != drop]
        return triangles([(p[keep[0]], p[keep[1]]) for p in points])

    def shape(self, number, matrix, depth=0):
        kind = self.kind(number)
        if depth > 12:
            return [], []
        if kind == 'IFCEXTRUDEDAREASOLID':
            return self.extruded(number, matrix)
        if kind in ('IFCBOOLEANCLIPPINGRESULT', 'IFCBOOLEANRESULT'):
            return self.shape(self.get(number, 1), matrix, depth + 1)
        if kind == 'IFCCSGSOLID':
            return self.shape(self.get(number, 0), matrix, depth + 1)
        if kind == 'IFCMAPPEDITEM':
            source, target = self.get(number, 0), self.get(number, 1)
            origin = self.placed(self.get(source, 0))
            x, y, z = (self.get(target, k) for k in (0, 1, 4))
            big = self.get(target, 3) or 1.0
            ax = _unit(self.point(x), (1, 0, 0)) if x else (1, 0, 0)
            az = _unit(self.point(z), (0, 0, 1)) if z else (_unit(_cross(ax, self.point(y)), (0, 0, 1)) if y else (0, 0, 1))
            frame = _frame(self.point(self.get(target, 2)), az, ax)
            frame = tuple(tuple(v * big for v in row[:3]) + (row[3],) for row in frame)
            return self.items(self.get(source, 1), _times(_times(matrix, frame), origin), depth + 1)
        if kind in ('IFCFACETEDBREP', 'IFCFACETEDBREPWITHVOIDS'):
            return self.shell([self.get(number, 0)], matrix)
        if kind in ('IFCSHELLBASEDSURFACEMODEL', 'IFCFACEBASEDSURFACEMODEL'):
            return self.shell(self.get(number, 0) or [], matrix)
        if kind in ('IFCTRIANGULATEDFACESET', 'IFCPOLYGONALFACESET'):
            places = [_move(matrix, (p + [0.0, 0.0])[:3]) for p in self.get(self.get(number, 0), 0) or []]
            if kind == 'IFCTRIANGULATEDFACESET':
                return places, [tuple(int(k) - 1 for k in face) for face in self.get(number, 3) or []]
            faces = []
            for face in self.get(number, 2) or []:
                corner = [int(k) - 1 for k in self.get(face, 0) or []]
                if len(corner) > 2:
                    faces += [tuple(corner[k] for k in three) for three in self.flat_face([places[k] for k in corner])]
            return places, faces
        return [], []

    def shell(self, shells, matrix):
        places, faces, known = [], [], {}
        if sum(len(self.get(shell, 0) or []) for shell in shells) > MOST_FACES:
            corners = [self.point(point) for shell in shells for face in self.get(shell, 0) or [] for bound in self.get(face, 0) or []
                       for point in self.get(self.get(bound, 0), 0) or []]
            return box(corners, matrix)
        for shell in shells:
            for face in self.get(shell, 0) or []:
                bounds = self.get(face, 0) or []
                outer = [b for b in bounds if self.kind(b) == 'IFCFACEOUTERBOUND'] or bounds[:1]
                for bound in outer:
                    loop = self.get(self.get(bound, 0), 0) or []
                    if len(loop) < 3:
                        continue
                    for point in loop:
                        if point not in known:
                            known[point] = len(places)
                            places.append(_move(matrix, self.point(point)))
                    faces += [tuple(known[loop[k]] for k in three) for three in self.flat_face([places[known[p]] for p in loop])]
        return places, faces

    def items(self, representation, matrix, depth=0):
        places, faces = [], []
        for item in self.get(representation, 3) or []:
            more, sides = self.shape(item, matrix, depth)
            start = len(places)
            places += more
            faces += [tuple(k + start for k in side) for side in sides]
        return places, faces

    def mesh(self, product):
        """([points in mm], [triangles]) of one element."""
        body = None
        for representation in self.get(self.get(product, 6), 2) or []:
            name = self.get(representation, 1)
            if name in ('Body', 'Facetation') or body is None and name not in ('Axis', 'Box', 'FootPrint', 'Annotation'):
                body = representation if name == 'Body' or body is None else body
        if body is None:
            return [], []
        places, faces = self.items(body, self.placement(self.get(product, 5)))
        if len(faces) > MOST_FACES:
            places, faces = box(places, SAME)
        return [tuple(round(x * self.scale) for x in p) for p in places], faces

    # -------------------------------------------------------------- facts

    def facts(self):
        """{element: {plain property name: value}}"""
        found = defaultdict(dict)
        for relation in self.kinds['IFCRELDEFINESBYPROPERTIES']:
            group = self.get(relation, 5)
            kind = self.kind(group)
            values = {}
            if kind == 'IFCPROPERTYSET':
                for prop in self.get(group, 4) or []:
                    if self.kind(prop) == 'IFCPROPERTYSINGLEVALUE':
                        values[re.sub(r'[\W_]+', '', str(self.get(prop, 0) or '').lower())] = _value(self.get(prop, 2))
            elif kind == 'IFCELEMENTQUANTITY':
                for row in self.get(group, 5) or []:
                    if self.kind(row) in ('IFCQUANTITYWEIGHT', 'IFCQUANTITYLENGTH'):
                        name = re.sub(r'[\W_]+', '', str(self.get(row, 0) or '').lower())
                        value = self.get(row, 3)
                        values[name] = value * self.scale if self.kind(row) == 'IFCQUANTITYLENGTH' and isinstance(value, float) else value
            for element in self.get(relation, 4) or []:
                for name, value in values.items():
                    if value not in (None, ''):
                        found[element].setdefault(name, value)
        return found

    def grades(self):
        found = {}
        for relation in self.kinds['IFCRELASSOCIATESMATERIAL']:
            material = self.get(relation, 5)
            for _step in range(6):
                kind = self.kind(material)
                if kind == 'IFCMATERIAL':
                    name = str(self.get(material, 0) or '')
                    for element in self.get(relation, 4) or []:
                        found[element] = name.split('/')[-1].strip()
                    break
                place = {'IFCMATERIALPROFILESETUSAGE': 0, 'IFCMATERIALPROFILESET': 2, 'IFCMATERIALPROFILE': 2, 'IFCMATERIALLIST': 0}.get(kind)
                if place is None:
                    break
                material = self.get(material, place)
                material = material[0] if isinstance(material, list) and material else material
        return found


def _named(facts, key):
    for name in MARKS[key]:
        value = facts.get(name)
        if value not in (None, ''):
            return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value).strip()
    return ''


def _profile(model, part):
    """The section name: the description or type when it reads as one, otherwise the name of the section that was drawn."""
    words = [model.get(part, 3), model.get(part, 4), model.get(part, 2)]
    for representation in model.get(model.get(part, 6), 2) or []:
        items = model.get(representation, 3) or []
        for _step in range(8):
            if not items or not isinstance(items[0], Ref):
                break
            kind = model.kind(items[0])
            if kind == 'IFCEXTRUDEDAREASOLID':
                words.append(model.get(model.get(items[0], 0), 1))
                break
            if kind == 'IFCMAPPEDITEM':
                items = model.get(model.get(model.get(items[0], 0), 1), 3) or []
            elif kind in ('IFCBOOLEANCLIPPINGRESULT', 'IFCBOOLEANRESULT'):
                items = [model.get(items[0], 1)]
            else:
                break
    words = [str(word).strip() for word in words if word]
    return next((sections.normalise(word) for word in words if sections.normalise(word) in sections.ROLLED or sections.parts(word)[1]),
                sections.normalise(words[0]) if words else '')


def _length(points):
    """The longest side of the part in its own direction: the longest distance between two corners along one edge line is close enough."""
    if not points:
        return 0.0
    low = [min(p[k] for p in points) for k in range(3)]
    high = [max(p[k] for p in points) for k in range(3)]
    return round(math.sqrt(sum((a - b) ** 2 for a, b in zip(low, high))) if sum(a - b > 1 for a, b in zip(high, low)) > 1 else max(
        a - b for a, b in zip(high, low)), 1)


def _extrusion(model, part):
    """The length the drawing program swept the section over, when the part was drawn that way."""
    for representation in model.get(model.get(part, 6), 2) or []:
        items = model.get(representation, 3) or []
        for _step in range(8):
            if not items or not isinstance(items[0], Ref):
                break
            kind = model.kind(items[0])
            if kind == 'IFCEXTRUDEDAREASOLID':
                return float(model.get(items[0], 3) or 0) * model.scale
            if kind == 'IFCMAPPEDITEM':
                items = model.get(model.get(model.get(items[0], 0), 1), 3) or []
            elif kind in ('IFCBOOLEANCLIPPINGRESULT', 'IFCBOOLEANRESULT'):
                items = [model.get(items[0], 1)]
            else:
                break
    return 0.0


def read(raw):
    """{'pieces': [{guid, mark, name, phase, parts: [{mark, profile, grade, length, width, weight, guid, points, faces}]}], 'unread': n}

    Each piece is one assembly as it stands in the building. Two pieces with one mark are two of the same."""
    model = Model(raw)
    facts, grades = model.facts(), model.grades()
    parts = [number for kind in PARTS for number in model.kinds[kind]
             if not OTHER.search(' '.join(str(word) for word in (grades.get(number), model.get(number, 2), model.get(number, 4)) if word))]
    if not parts:
        raise NotReadable('nothing')
    if len(parts) > MOST_PARTS:
        raise NotReadable('many')
    wanted, home = set(parts), {}
    for relation in model.kinds['IFCRELAGGREGATES']:
        whole = model.get(relation, 4)
        if model.kind(whole) == 'IFCELEMENTASSEMBLY':
            for part in model.get(relation, 5) or []:
                home[part] = whole
    groups = defaultdict(list)
    for part in parts:
        whole, seen = part, set()
        while whole in home and whole not in seen:
            seen.add(whole)
            whole = home[whole]
        groups[whole].append(part)
    pieces, unread, unnamed = [], 0, 0
    for whole, members in groups.items():
        members = [part for part in members if part in wanted]
        mark = _named(facts.get(whole, {}), 'assembly') or next(filter(None, (_named(facts.get(p, {}), 'assembly') for p in members)), '')
        tag = model.get(whole, 7)
        # The tag may hold the mark. It may also hold an id, or the material when somebody set the export up that way.
        if not mark and re.search(r'\d', str(tag or '')) and not re.match(r'^(ID)?[0-9A-Fa-f-]{20,}$', str(tag)) and tag not in [grades.get(p) for p in members]:
            mark = str(tag).strip()
        if not mark or UNSURE in mark:
            unnamed += 1
        rows = []
        for part in members:
            own = facts.get(part, {})
            points, faces = model.mesh(part)
            unread += not faces
            profile = _profile(model, part)
            thick, wide = sections.plate_sizes(profile)
            length = next((own[name] for name in ('length', 'netlength', 'grosslength') if isinstance(own.get(name), float) and own[name] > 0), 0.0)
            length = length or _extrusion(model, part) or _length(points)
            if thick and points and model.kind(part) in ('IFCPLATE', 'IFCPLATESTANDARDCASE') and length <= thick * 1.01:
                length = _length(points)
            rows.append(dict(
                mark=_named(own, 'part') or mark, profile=profile, grade=grades.get(part, ''), length=round(length, 1), width=wide,
                weight=next((own[name] for name in ('weight', 'netweight', 'grossweight') if isinstance(own.get(name), float)), 0.0),
                guid=str(model.get(part, 0) or ''), points=points, faces=faces))
        name = str(model.get(whole, 2) or '').strip()
        if re.match(r'(?i)^(steel )?assembly$', name):
            # Tekla names every assembly so. The name of its heaviest part says what it is.
            name = str(model.get(max(zip(members, rows), key=lambda pair: pair[1]['weight'] or pair[1]['length'])[0], 2) or name).strip()
        pieces.append(dict(guid=str(model.get(whole, 0) or ''), mark=mark, name=name, phase=_named(facts.get(whole, {}), 'phase'), parts=rows))
    # Loose parts without any assembly come from an export that left the assemblies out.
    return dict(pieces=pieces, unread=unread, unnamed=unnamed, loose=not any(model.kind(whole) == 'IFCELEMENTASSEMBLY' for whole in groups))
