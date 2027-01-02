"""A parts list from a table: the rows of an Excel or CSV file, as steel drawing programs export them.

Two shapes are read. In the first, every row names its assembly and its part. In the second, a row with an assembly and no part starts an
assembly and the rows below it are its parts. Columns are found by their heading, in any order.
"""
import csv
import io
import re

from . import sections

HEADINGS = {
    'assembly': ('assembly', 'assemblymark', 'assemblypos', 'assemblyposition', 'assemblyno', 'mainmark', 'mark', 'shipmark', 'shippingmark', 'erectionmark',
                 'assemblynumber', 'asspos', 'التجميعة', 'رقمالتجميعة', 'علامةالتجميعة'),
    'part': ('part', 'partmark', 'partpos', 'partposition', 'partno', 'partnumber', 'pos', 'position', 'piecemark', 'singlepart', 'القطعة', 'رقمالقطعة',
             'علامةالقطعة'),
    'quantity': ('quantity', 'qty', 'no', 'number', 'pcs', 'pieces', 'count', 'nos', 'الكمية', 'العدد'),
    'assembly_quantity': ('assemblyqty', 'assemblyquantity', 'qtyassembly', 'noofassemblies', 'assembliesqty', 'عددالتجميعات'),
    'profile': ('profile', 'section', 'size', 'profil', 'description', 'المقطع', 'القطاع'),
    'grade': ('grade', 'material', 'steelgrade', 'quality', 'الرتبة', 'المادة', 'رتبةالفولاذ'),
    'length': ('length', 'lengthmm', 'len', 'الطول', 'الطولمم'),
    'width': ('width', 'widthmm', 'العرض', 'العرضمم'),
    'weight': ('weight', 'weightkg', 'unitweight', 'weightpc', 'weighteach', 'netweight', 'kgpc', 'mass', 'masskg', 'الوزن', 'الوزنكجم', 'وزنالقطعة'),
    'phase': ('phase', 'lot', 'sequence', 'zone', 'المرحلة'),
    'name': ('name', 'type', 'assemblyname', 'الاسم'),
}
_ORDER = [(heading, key) for key, headings in HEADINGS.items() for heading in headings]
_NUMBER = re.compile(r'^[+-]?\d+(?:\.\d+)?$')
_DECIMAL = re.compile(r'^[+-]?(\d+|\d{1,3}(\.\d{3})+),\d+$')
MOST = 20000


class Problem(ValueError):
    """args: (reason key, row number, value)"""


def _plain(text):
    return re.sub(r'[\W_]+', '', str(text if text is not None else '').lower())


def number(value, row):
    if value in (None, ''):
        return 0.0
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    text = re.sub(r'(?i)\s*(mm|kg|pcs)\.?$', '', str(value).strip().replace('\xa0', '').replace(' ', ''))
    if re.match(r'^[+-]?\d{1,3}(,\d{3})+(\.\d+)?$', text):
        text = text.replace(',', '')
    elif re.match(r'^[+-]?\d+,\d+$', text):
        text = text.replace(',', '.')
    if not _NUMBER.match(text):
        raise Problem('number', row, str(value))
    return float(text)


def rows_of_csv(raw):
    text = None
    for name in ('utf-8-sig', 'cp1256', 'latin-1'):
        try:
            text = raw.decode(name)
            break
        except UnicodeDecodeError:
            continue
    sample = '\n'.join(text.splitlines()[:30])
    mark = max(';,\t', key=sample.count)
    rows = list(csv.reader(io.StringIO(text), delimiter=mark))
    if mark == ';':
        # Computers that separate columns with a semicolon write 7,123 for seven and a bit, never for seven thousand.
        rows = [[re.sub(r'[.,]', lambda sign: '.' if sign[0] == ',' else '', cell) if _DECIMAL.match(cell.strip()) else cell for cell in row] for row in rows]
    return rows


def rows_of_xlsx(raw):
    from openpyxl import load_workbook
    book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    try:
        # The first sheet with a heading row that is understood. A cover sheet in front of it is passed over.
        fallback = []
        for sheet in book.worksheets:
            rows = [list(row) for _index, row in zip(range(MOST + 50), sheet.iter_rows(values_only=True))]
            fallback = fallback or rows
            if heading_row(rows)[0] is not None:
                return rows
        return fallback
    finally:
        book.close()


def heading_row(rows):
    """(index, {field: column}) of the heading. It needs a profile, a mark and a length or a weight."""
    for index, row in enumerate(rows[:40]):
        words = [_plain(cell) for cell in row]
        columns = {}
        for word, key in _ORDER:
            if key not in columns and word in words and words.index(word) not in columns.values():
                columns[key] = words.index(word)
        if 'profile' in columns and {'assembly', 'part'} & set(columns) and {'length', 'weight'} & set(columns):
            return index, columns
    return None, {}


def read(rows, marks=True):
    """{assembly mark: {quantity, name, phase, parts: [{mark, profile, grade, length, width, quantity, weight, row}]}}

    Quantities of parts are for one assembly. A list without assemblies gives every part an assembly of its own name.
    An empty quantity counts as one, and its row is named in 'blank' so that nobody misses it. A zero is never guessed at."""
    start, columns = heading_row(rows)
    if start is None:
        raise Problem('heading', 0, '')
    if len(rows) - start > MOST:
        raise Problem('long', 0, str(MOST))

    def cell(row, key):
        place = columns.get(key)
        return row[place] if place is not None and place < len(row) else None

    def text(row, key):
        value = cell(row, key)
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        return re.sub(r'\s+', ' ', str(value if value is not None else '')).strip()

    def count(row, key, place, mark):
        """(whole number, [this row when its cell is empty])"""
        value = number(text(row, key), place) if text(row, key) else None
        if value is None:
            return 1, [place] if key in columns else []
        if value != int(value) or value < 0:
            raise Problem('quantity', place, text(row, key))
        if not value:
            raise Problem('zero', place, mark)
        return int(value), []

    found, current = {}, None
    for place, row in enumerate(rows[start + 1:], start + 2):
        assembly, part, profile = (text(row, key) for key in ('assembly', 'part', 'profile'))
        if _plain(assembly or part) in ('total', 'totals', 'grandtotal', 'sum', 'المجموع', 'الإجمالي') or not (assembly or part):
            if not (assembly or part) and profile and current:
                raise Problem('mark', place, profile)
            continue
        if assembly and not part and 'part' in columns and not (profile and number(cell(row, 'length'), place)):
            # The heading of an assembly. Its parts follow.
            if assembly in found:
                raise Problem('twice', place, assembly)
            several, blank = count(row, 'assembly_quantity' if 'assembly_quantity' in columns else 'quantity', place, assembly)
            current = found[assembly] = dict(quantity=several, name=text(row, 'name') or profile, phase=text(row, 'phase'), parts=[], blank=blank)
            continue
        quantity, blank = count(row, 'quantity', place, part or assembly)
        if assembly:
            fresh = assembly not in found
            if fresh:
                several, unsaid = count(row, 'assembly_quantity', place, assembly)
                blank = sorted({*blank, *unsaid})
                found[assembly] = dict(quantity=several, name=text(row, 'name'), phase=text(row, 'phase'), parts=[], blank=[],
                                       uncounted='part' in columns and 'assembly_quantity' not in columns)
            current = found[assembly]
            if fresh and 'part' not in columns:
                # A list of single members: the quantity counts members, and each is one part.
                current['quantity'], quantity = quantity, 1
            elif not fresh and 'part' not in columns:
                raise Problem('twice', place, assembly)
        elif current is None or 'assembly' not in columns:
            current = found.setdefault(part, dict(quantity=0, name='', phase=text(row, 'phase'), parts=[], blank=[]))
            if current['parts']:
                raise Problem('twice', place, part)
            current['quantity'], quantity = quantity, 1
        if marks and '(?)' in assembly + part:
            raise Problem('unsure', place, assembly or part)
        if not profile:
            raise Problem('profile', place, part or assembly)
        line = dict(mark=part or assembly, profile=sections.normalise(profile), grade=text(row, 'grade'), length=number(cell(row, 'length'), place),
                    width=number(cell(row, 'width'), place), quantity=quantity, weight=number(cell(row, 'weight'), place), row=place)
        if line['length'] <= 0:
            raise Problem('length', place, line['mark'])
        if not line['width']:
            line['width'] = sections.plate_sizes(profile)[1]
        current['parts'].append(line)
        current['blank'] += blank
        if current is not None and not assembly and 'assembly' not in columns:
            current = None
    found = {mark: row for mark, row in found.items() if row['parts'] or row['name']}
    empty = next((mark for mark, row in found.items() if not row['parts']), None)
    if empty:
        raise Problem('empty', 0, empty)
    if not found:
        raise Problem('nothing', 0, '')
    return found
