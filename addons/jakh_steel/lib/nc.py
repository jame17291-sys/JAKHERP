"""Cutting files for saws, drills and plasma tables, in the DSTV form that steel drawing programs write (.nc, .nc1).

The file is read to check it against the parts list. It is never changed: the machine gets the bytes the drawing office sent.
"""
import re

CODES = {'I': 'I', 'U': 'U', 'B': 'plate', 'L': 'L', 'M': 'box', 'RO': 'pipe', 'RU': 'round', 'C': 'C', 'T': 'T', 'SO': 'other'}
MOST = 5 * 1024 * 1024
_NUMBER = re.compile(r'^[+-]?\d*\.?\d+(?:[eE][+-]?\d+)?$')


class NotReadable(ValueError):
    """The message is one of the keys in REASONS; the caller words it for the reader."""


def _number(text, default=0.0):
    text = text.strip().replace(',', '.')
    return float(text) if _NUMBER.match(text) else default


def decode(raw):
    for name in ('utf-8-sig', 'cp1252'):
        try:
            return raw.decode(name)
        except UnicodeDecodeError:
            continue
    return raw.decode('latin-1')


def read(raw):
    """{mark, grade, quantity, profile, code, length, height, width, flange, web, radius, metre_weight, holes, order, drawing, phase}"""
    if len(raw) > MOST:
        raise NotReadable('big')
    if b'\0' in raw:
        raise NotReadable('binary')
    lines = [line.rstrip() for line in decode(raw).splitlines()]
    lines = [line for line in lines if not line.lstrip().startswith('**')]
    start = next((index for index, line in enumerate(lines[:20]) if line.strip().upper() == 'ST'), None)
    if start is None:
        raise NotReadable('start')
    head = [line.strip() for line in lines[start + 1:start + 21]]
    if len(head) < 16:
        raise NotReadable('short')
    order, drawing, phase, mark, grade, quantity, profile, code = head[:8]
    length = head[8].split(',')[0]
    code = code.upper()
    if code not in CODES or not mark:
        raise NotReadable('head')
    sizes = [_number(text) for text in head[9:16]]
    holes, block, ended = 0, '', False
    for line in lines[start + 21:]:
        word = line.strip().upper()
        if word == 'EN':
            ended = True
            break
        if re.match(r'^[A-Z][A-Z0-9]$', word) and not line.startswith(' '):
            block = word
        elif block == 'BO' and word:
            holes += 1
    if not ended:
        raise NotReadable('end')
    result = dict(order=order, drawing=drawing, phase=phase, mark=mark, grade=grade, quantity=int(_number(quantity, 1)) or 1, profile=profile,
                  code=code, length=_number(length), height=sizes[0], width=sizes[1], flange=sizes[2], web=sizes[3], radius=sizes[4],
                  metre_weight=sizes[5], holes=holes)
    if result['length'] <= 0:
        raise NotReadable('length')
    return result


def plate_sizes(found):
    """(width, thickness) of a plate file."""
    return (found['height'], found['web'] or found['flange']) if found['code'] == 'B' else (0.0, 0.0)
